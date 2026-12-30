"""Version four: scoped paragraph editing and deterministic native replay."""
import re, hashlib, unicodedata
from editorial import fields,require
import typography as t
from typography import child,children,get,P,D
from faces import resolve,face
from styles import number,rgb

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def el(doc,tag,**attrs):
    n=doc.createElementNS(D,'a:'+tag)
    for k,v in attrs.items():n.setAttribute(k,str(v))
    return n

def rect(r):
    require(len(r)==4 and all(number(x,0,10000) for x in r) and min(r[2:])>0,'无效矩形')
    return [round(x*12700) for x in r]

def geometry(o,g):
    fields(g,'rect fill margins')
    sp=child(o,'spPr',P)
    d=o.ownerDocument
    xf=child(sp,'xfrm')
    if not xf:
        xf=el(d,'xfrm')
        xf.appendChild(el(d,'off'));xf.appendChild(el(d,'ext'))
        sp.insertBefore(xf,sp.firstChild)
    for a,k,v in zip(('off','off','ext','ext'),('x','y','cx','cy'),rect(g['rect'])):
        child(xf,a).setAttribute(k,str(v))
    if g['margins'] is not None:
        bp=child(child(o,'txBody',P),'bodyPr')
        require(len(g['margins'])==4,'内边距')
        for a,v in zip('ltrb',g['margins']):
            require(number(v,0,500),'内边距')
            bp.setAttribute(a+'Ins',str(round(v*12700)))
        bp.setAttribute('anchor','ctr')
    if g['fill']:
        require(rgb(g['fill']),'背景')
        geom=child(sp,'prstGeom')
        require(get(geom,'prst') in ('rect','roundRect') and not child(sp,'blipFill'),'仅矩形底色')
        geom.setAttribute('prst','rect')
        for n in list(children(sp)):
            if n.localName in ('noFill','solidFill','gradFill','pattFill','ln'):sp.removeChild(n)
        f=el(d,'solidFill');f.appendChild(el(d,'srgbClr',val=g['fill']))
        ln=el(d,'ln');ln.appendChild(el(d,'noFill'))
        sp.insertBefore(ln,geom.nextSibling);sp.insertBefore(f,ln)

def safety(old,new,guards):
    require(isinstance(new,str) and new.strip() and not re.search(r'[\x00-\x1f]',new),'非法改文')
    tokens=r'[A-Za-z]+(?:-\d+)?|\d+(?:[.:]\d+)*'
    require(re.findall(tokens,old)==re.findall(tokens,new),'编号、数值或单位变化')
    require(type(guards)==list and all(isinstance(x,str) for x in guards),'保护项必须是列表')
    for a in guards:require(a and old.count(a)>0 and old.count(a)==new.count(a),'受保护关系变化 '+a)
    for a in ['不','未','约','才','只','不得','禁止','至少','至多']:
        if a in old:require(new.count(a)>=old.count(a),'限定词缺失 '+a)

def paragraph(para,it,p,fonts,bg,rights,moved=''):
    fields(it,'old new style breaks spans guards reason hash')
    old,new=it['old'],it['new']
    require(it['reason'].strip() and it['hash']==sha(new),'缺理由或目标已过期')
    runs=list(children(para))
    require(all(x.localName in ('pPr','r','endParaRPr') for x in runs),'原有特殊段落需保留')
    runs=[x for x in runs if x.localName=='r']
    require(runs and not any(para.getElementsByTagNameNS(D,k) for k in ('hlinkClick','hlinkMouseOver','highlight','fld')),'链接或字段需锁定')
    seq=[''.join(y.data for y in child(x,'t').childNodes) for x in runs]
    require(''.join(seq)==old and all(seq),'原文定位错误')
    for x in runs:
        rp=child(x,'rPr')
        require(rp and not any(re.search('symbol|ding|webdings',get(n,'typeface') or '',re.I) for n in children(rp) if n.localName in ('latin','ea','cs')),'特殊字体需锁定')
    require(not any(unicodedata.category(c) in ('Co','So') for c in old),'特殊符号需锁定')
    if new!=old:
        require(p['mode']=='equivalent' and 'content' in rights and len(runs)==1 and it['guards'],'仅支持有保护项的单 run 等义改写')
        safety(old.replace(moved,"") if moved else old,new,it['guards']);seq=[new]
    require('style' in rights,'段落样式未授权')
    styles=p['styles']
    s=styles[it['style']]
    fields(s,'weight size color after spacing role')
    require(number(s['size'],1,400) and number(s['after'],0,100) and number(s['spacing'],90,200),'样式参数')
    if s['role'] in ('title','conclusion'):require(s['size']>=t.RULES['scenes'][p['scene']]['floor'],'远读字号不足')
    pp=child(para,'pPr')
    require(pp and get(pp,'lvl') in ('','0',None),'继承或列表段落需锁定')
    doc=para.ownerDocument
    for x in list(children(pp)):
        if x.localName in ('lnSpc','spcAft','spcBef'):pp.removeChild(x)
    for tag,sub,v in [('spcAft','spcPts',s['after']),('lnSpc','spcPct',s['spacing']*10)]:
        node=el(doc,tag);node.appendChild(el(doc,sub,val=round(v*100)));pp.insertBefore(node,pp.firstChild)
    cuts=it['breaks'];spans=it['spans'];stop=0
    require(cuts==sorted(set(cuts)) and all(type(b)==int and 0<b<len(new) and new[b] not in '，、；。：）' for b in cuts),'断点不合法')
    boundaries=set(cuts)
    for sp in spans:
        fields(sp,'start end text color weight')
        a,b=sp['start'],sp['end']
        require(type(a)==type(b)==int and stop<=a<b<=len(new) and new[a:b]==sp['text'] and not any(a<x<b for x in cuts),'强调定位错误')
        boundaries.update((a,b));stop=b
    def apply(r,st,txt):
        w=st['weight'];color=st['color']
        require(w!='Serif' or s['role'] in ('note','source','hint'),'辅助字体滥用')
        name=face(dict(weight=w,component=s['role']),fonts,txt)
        require(rgb(color) and rgb(bg) and t.contrast(color,bg)>= (3 if s['size']>=18 else 4.5),'对比度不足')
        for a,v in [('sz',str(round(s['size']*100))),('b','0'),('i','0')]:r.setAttribute(a,v)
        fill=child(r,'solidFill')
        require(fill,'非纯色字体需专项处理')
        while fill.firstChild:fill.removeChild(fill.firstChild)
        fill.appendChild(el(doc,'srgbClr',val=color))
        for a in ('latin','ea','cs'):
            f=t.ensure(r,a)
            for k in list(f.attributes.keys()):f.removeAttribute(k)
            f.setAttribute('typeface',name)
    pos=0
    for run,txt in zip(runs,seq):
        end=pos+len(txt)
        for b in sorted(x for x in boundaries if pos<x<end)+[end]:
            if pos in cuts:para.insertBefore(el(doc,'br'),run)
            clone=run.cloneNode(True);piece=new[pos:b]
            child(clone,'t').firstChild.data=piece
            style=next((a for a in spans if a['start']<=pos<a['end']),s)
            apply(child(clone,'rPr'),style,piece)
            para.insertBefore(clone,run);pos=b
        para.removeChild(run)
    tail=child(para,'endParaRPr')
    if tail and child(tail,'solidFill'):apply(tail,s,new)

def prepare4(z,p):
    fields(p,'format source baseline scene scope fonts styles pages mode')
    require(p['mode'] in ('verbatim','equivalent') and p['scope'] and set(map(str,p['scope']))==set(p['pages']) and all(type(i)==int and 1<=i<=len(p['baseline']['pages']) for i in p['scope']),'范围或模式不支持，禁止隐式迁移和拆页')
    fonts=resolve(p['fonts']) if p['styles'] else {}
    changes={};warnings=[]
    for i,q in p['pages'].items():
        fields(q,'message order groups grants edits diagrams'+(' transfers' if 'transfers' in q else ''))
        base=p['baseline']['pages'][int(i)-1];part=base['part']
        require(q['message'].strip() and set(q['order'])==set(q['edits']) and len(q['order'])==len(q['edits']),'主旨或阅读顺序不符')
        doc=t.parsed(z.read(part))
        shapes={get(n,'id'):n.parentNode.parentNode for n in doc.getElementsByTagNameNS(P,'cNvPr')}
        moving={}
        for transfer in q.get('transfers',[]):
            fields(transfer,'source target text')
            source,target,txt=[transfer[a] for a in ('source','target','text')]
            def locate(ref):
                k,j=ref.split('/')
                require('content' in q['grants'][k],'迁移权限不足')
                return q['edits'][k]['paragraphs'][j]
            src=locate(source);dst=locate(target)
            require(p['mode']=='equivalent' and txt and source!=target and source not in moving and src['old'].count(txt)==1 and txt not in src['new'] and txt not in dst['old'] and dst['new'].count(txt)==1,'迁移未对应')
            moving[source]=txt


        for g in q['groups']:
            require(type(g)==list and all(k in shapes for k in g),'未知分组')
        count=0
        for k,e in q['edits'].items():
            fields(e,'box background paragraphs')
            rights=q['grants'][k]
            require(set(rights)<=set('style geometry content diagram'.split()),'权限不支持')
            o=shapes[k]
            require(o.localName=='sp' and o.parentNode.localName=='spTree','复杂对象需锁定')
            if e['box']:
                require('geometry' in rights,'几何越权')
                geometry(o,e['box'])
            body=child(o,'txBody',P)
            if e['paragraphs']:
                bp=child(body,'bodyPr')
                require(bp and not child(bp,'normAutofit') and (not child(bp,'spAutoFit') or e['box']),'锁定自动缩放对象')
                fill=child(child(o,'spPr',P),'solidFill')
                if fill and child(fill,'srgbClr'):
                    require(get(child(fill,'srgbClr'),'val').upper()==e['background'].upper(),'实际底色与声明不符')
            paras=[x for x in children(body) if x.localName=='p']
            bg=e['background']
            if e['box'] and e['box']['fill']:require(bg==e['box']['fill'],'底色不符')
            for key,it in e['paragraphs'].items():
                require(str(int(key))==key and 0<=int(key)<len(paras) and base['paragraphs'][k+'/0/'+key]['text']==it['old'],'源段落不符')
                paragraph(paras[int(key)],it,p,fonts,bg,rights,moving.get(k+"/"+key))
                count+=len(it['spans'])
                if it['old']!=it['new']:warnings.append([i,k,key,'等义待复核'])
        if count>2:warnings.append([i,'强调密度复核'])
        if q['diagrams']:
            require(len(set(c['source'] for c in q['diagrams']))==len(q['diagrams']),'重复图示来源')
            from diagrams import draw
            for chart in q['diagrams']:
                k,sub,j=chart['source'].split('/')
                require(p['mode']=='equivalent' and {'diagram','content','style','geometry'}<=set(q['grants'][k]),'图解需要分项授权')
                target=q['edits'][k]['paragraphs'][j]['new']
                require('，'.join(''.join(n['lines']) for n in chart['nodes'])==target,'图示文字映射不完整')
                body=child(shapes[k],'txBody',P)
                require(len([n for n in children(body) if n.localName=='p'])==1 and not doc.getElementsByTagNameNS(P,'timing'),'只支持无动画单段底板')
                shapes[k].removeChild(body)
            draw(doc,q,base,fonts,p['baseline']['canvas'])
        if q['edits'] or q['diagrams']:changes[part]=doc.toxml(encoding='utf-8')
    return changes,warnings





