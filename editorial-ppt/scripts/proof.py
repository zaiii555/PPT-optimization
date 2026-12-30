"""Validate measured geometry, roles, text and typographic consistency."""
from pathlib import Path
import argparse,sys,json,base64
from editorial import load,save,digest,require
from contract import validate
from coverage3 import compare
from typography import RULES
from zipfile import ZipFile
from design import prepare
from html import escape

def review(plan,render):
    if plan['format']=='editorial-ppt/5':
        from review5 import review5
        return review5(plan,render)
    if plan['format']=='editorial-ppt/4':
        from review4 import review4
        return review4(plan,render)
    issues=validate(plan)
    orig,new=render['original'],render['final']
    coverage=compare(orig,new)
    errors=coverage['changed'][:]
    for k in coverage['missing']:issues.append([k,'未覆盖'])
    seen={}
    groups={}
    for page,q in plan['pages'].items():
        for key,item in q['objects'].items():
            label=page+'/'+key
            row=new['objects'].get(label)
            if not row:
                issues.append([label,'需检查原生段落或未支持对象'])
                continue
            if item['far'] and row['fontPt']<RULES['scenes'][plan['scene']]['floor']:
                issues.append([label,'放映字号待复核',row['fontPt']])
            if item['locked']:continue
            style=plan['styles'][item['style']]
            name=plan['fonts'][style['weight']]['name']
            if row.get('face')!=name or row.get('ea')!=name or row.get('bold')!=0 or abs(row['fontPt']-style['size'])>.11:
                issues.append([label,'字面或字重需核实',row.get('face'),row.get('ea'),row.get('bold'),row['fontPt']])
            identity=(row.get('face'),row['fontPt'],row.get('bold'))
            if seen.setdefault(item['style'],identity)!=identity:issues.append([label,'同类组件字面不一致'])
            x,y,w,h=row['boxPt']
            l,t,bw,bh=row['boundsPt']
            if l<x-1 or t<y-1 or l+bw>x+w+1 or t+bh>y+h+1:issues.append([label,'字面越框风险'])
            lines=row.get('perLine',[])
            if len(lines)!=row['lines']:issues.append([label,'缺逐行数据'])
            lengths=[r['width'] for r in lines]
            if lengths:
                group=groups.setdefault(page+'/'+item['style'],{})
                group[label]=dict(maxWidthPt=max(lengths),endApproxPt=l+max(lengths),
                    roomPt=row['usableWidth']-max(lengths),centerOffsetPt=t+bh/2-y-h/2,
                    stepsPt=[b['top']-a['top'] for a,b in zip(lines,lines[1:])])
            if len(lines)==2 and min(lengths)<.65*max(lengths):issues.append([label,'双行宽差异较大'])
            if row['tail'] is not None and row['tail']<.25:issues.append([label,'短尾行'])
            if item['breaks'] and row['lines']!=len(item['breaks'])+1:issues.append([label,'计划外换行'])
    for key,items in groups.items():
        steps=[v for row in items.values() for v in row['stepsPt']]
        if steps and max(steps)-min(steps)>1:issues.append([key,'行距变化超过 1 pt'])
        offsets=[row['centerOffsetPt'] for row in items.values()]
        if offsets and max(offsets)-min(offsets)>2:issues.append([key,'相对框中心偏差变化超过 2 pt'])
    return dict(groups=groups,status='FAIL' if errors else 'REVIEW',errors=errors,issues=issues,coverage=coverage,
                pending=['灰度与缩略图','图文对应及主次','实际投影和交互'])

def gallery(folder,target,out):
    images=[]
    for name,path in [('原稿',folder/'original'),('样页',target),('输出',folder/'final')]:
        if not path:continue
        files=[path] if path.is_file() else sorted(path.glob('[0-9]*.png'),key=lambda f:int(f.stem) if f.stem.isdigit() else 999999)
        for f in files:
            if '-small' in f.name:continue
            images.append('<figure><figcaption>'+name+' · '+escape(f.name)+'</figcaption><img alt="'+name+'" src="data:image/png;base64,'+base64.b64encode(f.read_bytes()).decode()+'"></figure>')
    with out.open('x',encoding='utf8') as h:
        h.write("""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>版式对照</title><style>
body{max-width:1320px;margin:24px auto;background:#f3f1f5;color:#32193c;font:17px/1.7 "思源黑体 CN Regular",sans-serif;padding:0 3%}figure{margin:16px 0}img{display:block;width:100%}#g:checked~main img{filter:grayscale(1)}#s:checked~main{display:grid;grid-template-columns:repeat(4,25%)}#s:checked~main img{width:99%}label{margin-right:2em}input{accent-color:#620d72}figcaption{font-size:15px;padding:6px 0}h1{margin:0;font-size:26px}</style><h1>原稿与成稿对照</h1><input id=g type=checkbox><label for=g>灰度</label><input id=s type=checkbox><label for=s>缩至约 25%</label><main>"""+''.join(images)+'</main></html>')

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('source','plan','output','folder'):cli.add_argument(key,type=Path)
    cli.add_argument('--reference',type=Path)
    a=cli.parse_args()
    p=load(a.plan)
    r=load(a.folder/'render.json')
    require(r['original']['file']==digest(a.source) and r['final']['file']==digest(a.output),'渲染记录不属于本次文件')
    with ZipFile(a.source) as src,ZipFile(a.output) as dst:
        changes,_=prepare(a.source,src,p)
        names=set(src.namelist())|set(changes)
        require(len(dst.namelist())==len(names) and set(dst.namelist())==names and all(dst.read(k)==(changes[k] if k in changes else src.read(k)) for k in names),'文件超出授权范围')
    result=review(p,r)
    save(a.folder/'proof.json',result)
    gallery(a.folder,a.reference,a.folder/'compare.html')
    print(result['status'],result['issues'])
    return int(bool(result['errors'] or result['issues']))
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        print('未通过核验',e,file=sys.stderr)
        sys.exit(2)

