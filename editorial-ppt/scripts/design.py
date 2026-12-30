"""Plan, replay and verify scoped native PowerPoint edits from an immutable source."""
import argparse,sys,json,copy,io,struct
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import typography as t
from editorial import fields,require,digest,snapshot,load,save
from typography import D,P,R,child,children,get,parsed
from contract import validate
from faces import resolve,face
from styles import rgb,number

def box(o,values):
    require(len(values)==4 and all(number(x,0,10000) for x in values),'框参数错误')
    xf=child(child(o,'spPr',P),'xfrm')
    for key,field,val in zip(('off','off','ext','ext'),('x','y','cx','cy'),values):
        child(xf,key).setAttribute(field,str(round(val*12700)))

def fill(node,color):
    require(rgb(color),'需要 RGB')
    f=child(node,'solidFill')
    require(f is not None,'只支持直接纯色')
    while f.firstChild:f.removeChild(f.firstChild)
    t.ensure(f,'srgbClr').setAttribute('val',color)

def restyle(o,item,s,fonts):
    body=child(o,'txBody',P)
    paras=[p for p in children(body) if p.localName=='p']
    require(paras and not any(body.getElementsByTagNameNS(D,k) for k in ('hlinkClick','hlinkMouseOver','sym','fld','highlight')),'链接或复杂文字请单独处理')
    require(not any(n.localName in ('oMath','AlternateContent') for n in body.getElementsByTagName('*')),'公式请单独处理')
    require(not any(child(child(body,'bodyPr'),k) for k in ('normAutofit','spAutoFit')),'先检查自动适应')
    runs=body.getElementsByTagNameNS(D,'r')
    before=[t.text_of(p) for p in paras]
    name=face(s,fonts,''.join(before))
    require(number(s['size'],1,400),'字号无效')
    props=[child(r,'rPr') for r in runs]
    require(props and all(props),'需显式字面')
    signatures={(get(r,'b'),get(r,'sz'),get(child(r,'ea'),'typeface'),child(r,'solidFill').toxml() if child(r,'solidFill') else None) for r in props}
    require(len(signatures)==1,'混排请按片段处理')
    for r in list(props)+list(body.getElementsByTagNameNS(D,'endParaRPr'))+list(body.getElementsByTagNameNS(D,'defRPr')):
        r.setAttribute('sz',str(round(s['size']*100)))
        r.setAttribute('b','0')
        for field in ('ea','latin','cs'):
            f=t.ensure(r,field)
            f.setAttribute('typeface',name)
            for k in ('panose','charset','pitchFamily'):
                if f.hasAttribute(k):f.removeAttribute(k)
        if s['color'] and (r.localName=='rPr' or child(r,'solidFill')):fill(r,s['color'])
    cuts=item['breaks']
    if cuts:
        require(len(paras)==len(runs)==1 and not body.getElementsByTagNameNS(D,'br'),'断行只适用于单一普通 run')
        text=before[0]
        require(sorted(set(cuts))==cuts and all(type(c)==int and 0<c<len(text) and text[c] not in '，、。；！）' for c in cuts),'断点无效')
        root=paras[0]
        old=runs[0]
        for a,b in zip([0]+cuts,cuts+[len(text)]):
            if a:
                br=o.ownerDocument.createElementNS(D,'a:br')
                br.setAttribute('xmlns:a',D)
                root.insertBefore(br,old)
            new=old.cloneNode(True)
            node=child(new,'t')
            while node.firstChild:node.removeChild(node.firstChild)
            node.appendChild(o.ownerDocument.createTextNode(text[a:b]))
            root.insertBefore(new,old)
        root.removeChild(old)
    require([t.text_of(p).replace(chr(10),'') for p in paras]==[s.replace(chr(10),'') for s in before],'原文不符')

def attach(z,updates,doc,part,art,i):
    fields(art,'file hash rect crop description')
    path=Path(art['file'])
    require(path.suffix.lower()=='.png' and digest(path)==art['hash'],'图源变动')
    raw=path.read_bytes()
    require(raw.startswith(bytes.fromhex('89504e470d0a1a0a')),'仅支持 PNG')
    w,h=struct.unpack('>II',raw[16:24])
    l,u,r,b=art['crop']
    require(0<=l<r<=w and 0<=u<b<=h,'裁剪越界')
    x,y,cx,cy=art['rect']
    require(min(cx,cy)>0 and abs((cx/cy)/((r-l)/(b-u))-1)<.01,'图片变形')
    rel=part.replace('slides/','slides/_rels/')+'.rels'
    rd=parsed(z.read(rel))
    rid='rIdEditorial'+str(i)
    asset='editorial'+str(i)+'.png'
    require('ppt/media/'+asset not in z.namelist() and not any(get(n,'Id')==rid for n in rd.getElementsByTagName('*')),'图片或关系已存在')
    link=rd.createElementNS(rd.documentElement.namespaceURI,'Relationship')
    for k,val in [('Id',rid),('Type',R+'/image'),('Target','../media/'+asset)]:link.setAttribute(k,val)
    rd.documentElement.appendChild(link)
    updates[rel]=rd.toxml(encoding='utf-8')
    updates['ppt/media/'+asset]=raw
    ct=parsed(updates.get('[Content_Types].xml',z.read('[Content_Types].xml')))
    if not any(get(n,'Extension').lower()=='png' for n in ct.getElementsByTagName('*')):
        ext=ct.createElementNS(ct.documentElement.namespaceURI,'Default')
        ext.setAttribute('Extension','png')
        ext.setAttribute('ContentType','image/png')
        ct.documentElement.insertBefore(ext,ct.documentElement.firstChild)
        updates['[Content_Types].xml']=ct.toxml(encoding='utf-8')
    ident=max(int(get(n,'id')) for n in doc.getElementsByTagNameNS(P,'cNvPr'))+1
    crop=[round(v*100000) for v in (l/w,u/h,1-r/w,1-b/h)]
    obj=parsed(f"""<p:pic xmlns:p="{P}" xmlns:a="{D}" xmlns:r="{R}"><p:nvPicPr><p:cNvPr id="{ident}" name="Reference {i}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="{rid}"/><a:srcRect l="{crop[0]}" t="{crop[1]}" r="{crop[2]}" b="{crop[3]}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr><a:xfrm><a:off/><a:ext/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>""".encode()).documentElement
    obj=doc.importNode(obj,True)
    obj.getElementsByTagNameNS(P,'cNvPr')[0].setAttribute('descr',art['description'])
    box(obj,art['rect'])
    tree=doc.getElementsByTagNameNS(P,'spTree')[0]
    tree.insertBefore(obj,child(tree,'extLst',P))

def prepare(src,z,p):
    require(digest(src)==p['source'] and snapshot(z)==p['baseline'],'原稿与基准不匹配')
    if p['format']=='editorial-ppt/4':
        from dense import prepare4
        return prepare4(z,p)
    if p['format']=='editorial-ppt/5':
        from compose5 import prepare5
        return prepare5(z,p)
    issues=validate(p)
    fonts=resolve(p['fonts'])
    updates={}
    for i,page in p['pages'].items():
        part=p['baseline']['pages'][int(i)-1]['part']
        doc=parsed(z.read(part))
        shapes={get(n,'id'):n.parentNode.parentNode for n in doc.getElementsByTagNameNS(P,'cNvPr')}
        for k,v in page['boxes'].items():
            fields(v,'rect fill reason behind')
            o=shapes[k]
            require(o.parentNode.localName=='spTree' and o.localName=='sp' and v['reason'].strip(),'仅支持独立形状')
            if v['behind']:
                require(not child(o,'txBody',P) or not o.getElementsByTagNameNS(D,'t'),'不可移动文字到背景')
                tree=o.parentNode
                tree.insertBefore(o,shapes[v['behind']])
            if v['rect']:box(o,v['rect'])
            if v['fill']:fill(child(o,'spPr',P),v['fill'])
        for k,it in page['objects'].items():
            if not it['locked']:
                require(shapes[k].localName=='sp' and shapes[k].parentNode.localName=='spTree','复杂对象应锁定')
                restyle(shapes[k],it,p['styles'][it['style']],fonts)
        if page['art']:attach(z,updates,doc,part,page['art'],i)
        updates[part]=doc.toxml(encoding='utf-8')
    return updates,issues

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('command',choices=['scan','preview','fix','check'])
    cli.add_argument('original',type=Path)
    cli.add_argument('plan',type=Path)
    cli.add_argument('output',nargs='?',type=Path)
    cli.add_argument('--scene',choices=t.RULES['scenes'],default='classroom')
    cli.add_argument('--v4',action='store_true')
    cli.add_argument('--v5',action='store_true')
    a=cli.parse_args()
    require(not(a.v4 and a.v5),'只能选择一种版本')
    require(a.original.suffix.lower()=='.pptx' and a.plan.suffix.lower()=='.json','需要 PPTX 和 JSON')
    with ZipFile(a.original) as z:
        if a.command=='scan':
            save(a.plan,dict(**(dict(format='editorial-ppt/5',mode='layout') if a.v5 else dict(format='editorial-ppt/4',mode='verbatim') if a.v4 else dict(format='editorial-ppt/3')),source=digest(a.original),baseline=snapshot(z),scene=a.scene,scope=[],fonts={},styles={},pages={}))
            return 0
        p=load(a.plan)
        updates,warnings=prepare(a.original,z,p)
        report=dict(warnings=warnings,parts=list(updates),delivery='REVIEW')
        if a.command=='preview':
            report.update(styles=p['styles'],pages=p['pages'])
            if p['format']=='editorial-ppt/4':
                report['text_proof']={i:{key:[v['new'] for _,v in sorted(page['edits'][key]['paragraphs'].items(),key=lambda pair:int(pair[0]))] for key in page['order']} for i,page in p['pages'].items()}
        else:
            require(a.output and a.output.suffix.lower()=='.pptx','需要新的 PPTX')
            if a.command=='fix':
                require(not any(n.lower().startswith('_xmlsignatures/') or n.lower().endswith('vbaproject.bin') for n in z.namelist()),'禁止签名或宏文件')
                with ZipFile(a.output,'x',compression=ZIP_DEFLATED) as o:
                    for n in z.namelist():o.writestr(n,updates[n] if n in updates else z.read(n))
                    for n in updates:
                        if n not in z.namelist():o.writestr(n,updates[n])
            with ZipFile(a.output) as o:
                expected=set(z.namelist())|set(updates)
                require(not o.testzip() and len(set(o.namelist()))==len(o.namelist()),'压缩包错误')
                report['errors']=sorted(expected^set(o.namelist()))+[n for n in sorted(expected&set(o.namelist())) if o.read(n)!=(updates[n] if n in updates else z.read(n))]
                report['output']=digest(a.output)
        print(json.dumps(report,ensure_ascii=False,indent=2))
        return int(bool(report.get('errors')))
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        print('停止，检查计划或依赖',e,file=sys.stderr)
        sys.exit(2)


