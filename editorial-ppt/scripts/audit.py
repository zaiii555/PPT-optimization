"""Slide geometry, rendering measurements and evidence-based review."""
from pathlib import Path
import sys, argparse, math
from xml.parsers.expat import ExpatError
from zipfile import ZipFile, BadZipFile
import typography as t
from editorial import load,save,digest,fields
from typography import child,children,get,P,D,require,parsed

def pair(x,k,a='x',b='y'):
    n=child(x,k)
    return [int(get(n,j)) for j in (a,b)]

def rect(obj):
    prop=child(obj,'spPr',P)
    xf=child(prop,'xfrm') if prop else child(obj,'xfrm',P)
    x,y=pair(xf,'off')
    w,h=pair(xf,'ext','cx','cy')
    require(int(get(xf,'rot') or 0)==0,'旋转')
    group=obj.parentNode
    while group.localName=='grpSp':
        g=child(child(group,'grpSpPr',P),'xfrm')
        require(int(get(g,'rot') or 0)==0,'组旋转')
        a,b=pair(g,'off')
        c,d=pair(g,'chOff')
        sw,sh=pair(g,'ext','cx','cy')
        tw,th=pair(g,'chExt','cx','cy')
        x,y,w,h=(x-c)*sw/tw,(y-d)*sh/th,w*sw/tw,h*sh/th
        if get(g,'flipH') in ('1','true'):x=sw-x-w
        if get(g,'flipV') in ('1','true'):y=sh-y-h
        x+=a
        y+=b
        group=group.parentNode
    return x,y,w,h

def geometry(path):
    with ZipFile(path) as z:
        size=child(parsed(z.read('ppt/presentation.xml')).documentElement,'sldSz',P)
        W,H=[int(get(size,k)) for k in ('cx','cy')]
        result={}
        for i,name in enumerate(t.order_of(z),1):
            doc=parsed(z.read(name))
            for n in doc.getElementsByTagNameNS(P,'cNvPr'):
                obj=n.parentNode.parentNode
                if obj.localName in ('spTree','grpSp'):continue
                key=str(i)+'/'+get(n,'id')
                require(key not in result,'对象 ID 重复')
                crop=[e.toxml() for e in obj.getElementsByTagNameNS(D,'srcRect')]
                try:
                    x,y,w,h=rect(obj)
                    edges=dict(left=x/W,top=y/H,right=(x+w)/W,bottom=(y+h)/H,area=w*h/(W*H))
                except (ZeroDivisionError,ValueError,AttributeError):edges=None
                result[key]=dict(kind=obj.localName,edges=edges,crop=crop)
        return W/H,result

def exceeds(a,b):
    return a>b+1e-10

def review(before,after,ref=None,groups=(),metrics=None):
    flags=[]
    def flag(k,why,v=None):
        flags.append(dict(object=k,reason=why,value=v))
    for k in sorted(set(before)|set(after)):
        if k not in before or k not in after:
            flag(k,'对象增删或 ID 改变')
            continue
        a,b=before[k],after[k]
        if a['crop']!=b['crop']:flag(k,'裁剪发生变化')
        u,v=a['edges'],b['edges']
        r=(ref if ref is not None else before).get(k,{}).get('edges')
        if not u or not v or not r:
            flag(k,'几何未知或需重新映射')
            continue
        delta=max(abs(v[j]-r[j]) for j in ('left','right','top','bottom'))
        if exceeds(delta,.01):flag(k,'边缘移动超过 1%',delta)
        if a['kind']=='pic' and u['area']>0:
            loss=1-v['area']/u['area']
            if exceeds(loss,.1):flag(k,'图片面积相对降幅超过 10%',loss)
    for group in groups:
        fields(group,'edge ids')
        edge,ids=group['edge'],group['ids']
        require(edge in ('left','right','top','bottom') and type(ids)==list and len(ids)>1,'对齐组错误')
        values=[(after.get(k,{}).get('edges') or {}).get(edge) for k in ids]
        if None in values:flag(ids,'对齐组未测')
        elif exceeds(max(values)-min(values),.005):flag(ids,'同组边缘偏差超过 0.5%',max(values)-min(values))
    for key,row in (metrics or {}).items():
        fields(row,'original lines tail')
        n,m,f=row['original'],row['lines'],row['tail']
        require(type(n)==type(m)==int and min(n,m)>0,'行数应为正整数')
        if m>n:flag(key,'增行',m-n)
        if m>1:
            if f is None:flag(key,'末行未测')
            else:
                require(type(f) in (int,float) and 0<=f<=1,'末行比例越界')
                if f<.25:flag(key,'末行不足 25%',f)
    return flags

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--settings',type=Path)
    cli.add_argument('--report',type=Path)
    cli.add_argument('--plan',type=Path)
    cli.add_argument('--render',type=Path)
    a=cli.parse_args()
    require(bool(a.plan)==bool(a.render),'请同时提供计划和渲染记录')
    ratio,orig=geometry(a.source)
    newratio,new=geometry(a.output)
    cfg=load(a.settings) if a.settings else dict(groups=[],metrics={},reference={})
    fields(cfg,'groups metrics reference')
    ref=orig.copy()
    for key,edges in cfg['reference'].items():
        fields(edges,'left right top bottom')
        require(key in orig and all(math.isfinite(x) for x in edges.values()),'参考页坐标错误')
        ref[key]=dict(edges=edges)
    flags=review(orig,new,ref,cfg['groups'],cfg['metrics'])
    if not math.isclose(ratio,newratio):flags.append(dict(reason='画幅不一致，需重新比对'))
    report=dict(delivery='REVIEW',source=digest(a.source),output=digest(a.output),flags=flags,
                original=orig,current=new,scope='对象矩形初筛。字形、关系、交互、遮挡和改善目标须另行核验。')
    if a.plan:
        from proof import review as reading
        from design import prepare
        plan,render=load(a.plan),load(a.render)
        require(render['original']['file']==report['source'] and render['final']['file']==report['output'],'渲染记录与文件不匹配')
        with ZipFile(a.source) as src,ZipFile(a.output) as dst:
            changes,_=prepare(a.source,src,plan)
            names=set(src.namelist())|set(changes)
            valid=len(dst.namelist())==len(names) and set(dst.namelist())==names and all(dst.read(k)==(changes[k] if k in changes else src.read(k)) for k in names)
        result=reading(plan,render)
        if plan['format']=='editorial-ppt/5' and valid and ratio==newratio and not a.settings:
            report['sourceGeometryChanges']=flags.copy()
            flags[:]=[f for f in flags if f.get('object','').split('/')[0] not in plan['pages']]
        report.update(protected='PASS' if valid else 'FAIL',targets=cfg['reference'] or '未指定数值目标',reading=result)
        if not valid or result['errors']:report['delivery']='FAIL'
        if report['delivery']=='FAIL' or result['issues']:flags.append(dict(reason='请检查保护项和阅读报告'))
    if a.report:save(a.report,report)
    else:print(t.json.dumps(report,ensure_ascii=False,indent=2))
    return int(bool(flags))

if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,KeyError,TypeError,AttributeError,OSError,BadZipFile,ExpatError) as e:
        print('无法完成几何检查',e,file=sys.stderr)
        sys.exit(2)
