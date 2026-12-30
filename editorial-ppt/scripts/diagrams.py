"""Editable DrawingML diagrams. Each node owns a vector and a native caption."""
from xml.dom.minidom import parseString
from xml.sax.saxutils import quoteattr,escape
from dense import rect
from typography import P,D,require,get
from editorial import fields
from styles import number,rgb
from faces import face
def paths(parts):
    from fontTools.svgLib.path import parse_path
    from fontTools.pens.recordingPen import RecordingPen
    cmds={'moveTo':'moveTo','lineTo':'lnTo','curveTo':'cubicBezTo','qCurveTo':'quadBezTo','closePath':'close'}
    items=[]
    for spec,color in parts:
        require(rgb(color),'线色')
        pen=RecordingPen();parse_path(spec,pen)
        bits=[]
        for op,pts in pen.value:
            if op=='endPath':continue
            c=cmds[op]
            require(all(-1<=v<=101 for pt in pts for v in pt),'图示超出 100 单位画幅')
            bits.append('<a:'+c+'>'+''.join(f'<a:pt x="{round(x*100)}" y="{round(y*100)}"/>' for x,y in pts)+'</a:'+c+'>')
        items.append((color,''.join(bits)))
    return items

def draw(doc,q,base,fonts,base_canvas):
    tree=doc.getElementsByTagNameNS(P,'spTree')[0]
    ids={int(get(n,'id')) for n in doc.getElementsByTagNameNS(P,'cNvPr')}
    def insert(s):
        n=parseString(f'<root xmlns:a="{D}" xmlns:p="{P}">'+s+'</root>').documentElement.firstChild
        n.setAttribute('xmlns:a',D);n.setAttribute('xmlns:p',P)
        for x in n.getElementsByTagNameNS(P,'cNvPr'):
            i=int(get(x,'id'));require(0<i<2147483647 and i not in ids,'图示 ID 冲突');ids.add(i)
        tree.appendChild(doc.importNode(n,True))
    for chart in q['diagrams']:
        fields(chart,'source kind reason nodes edges')
        key=chart['source']
        require(key in base['paragraphs'] and 'diagram' in q['grants'][key.split('/')[0]] and chart['reason'].strip(),'来源或图示授权缺失')
        require(chart['kind'] in ('roles','parallel','priority','annotation'),'关系未定义')
        nodes={}
        for n in chart['nodes']:
            fields(n,'id label lines rect parts width size')
            i=n['id'];x,y,w,h=rect(n['rect']);size=n['size']
            require(type(i)==int and n['label'] and w>h and number(size,9,64) and number(n['width'],.5,5) and len(n['parts'])<80,'节点参数')
            require(n['lines'] and all(isinstance(line,str) and line.strip() for line in n['lines']) and w-h>76200,'空标签或宽度不足')
            require(x+w<=base_canvas[0] and y+h<=base_canvas[1],'图示越界')
            require(all(x>=a+c or a>=x+w or y>=b+d or b>=y+h for a,b,c,d in nodes.values()),'节点相交')
            nodes[i]=(x,y,w,h)
            nv=f'<p:cNvPr id="{i}" name={quoteattr(n["label"])} descr={quoteattr(chart["reason"])}/>'
            s=f'<p:grpSp><p:nvGrpSpPr>{nv}<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/><a:chOff x="0" y="0"/><a:chExt cx="{w}" cy="{h}"/></a:xfrm></p:grpSpPr>'
            for j,(color,path) in enumerate(paths(n['parts'])):
                s+=f'<p:sp><p:nvSpPr><p:cNvPr id="{i+j+2}" name="Stroke {i+j+2}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{h}" cy="{h}"/></a:xfrm><a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="l" t="t" r="r" b="b"/><a:pathLst><a:path w="10000" h="10000" fill="none">{path}</a:path></a:pathLst></a:custGeom><a:noFill/><a:ln w="{round(n["width"]*12700)}" cap="rnd"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:round/></a:ln></p:spPr></p:sp>'
            tx=''
            for j,line in enumerate(n['lines']):
                name=quoteattr(face(dict(weight='Heavy' if not j else 'Regular'),fonts,line))
                tx+=f'<a:p><a:pPr algn="l"><a:buNone/></a:pPr><a:r><a:rPr lang="zh-CN" sz="{round(size*100*(1.16 if not j else 1))}" b="0"><a:solidFill><a:srgbClr val="10374B"/></a:solidFill><a:latin typeface={name}/><a:ea typeface={name}/></a:rPr><a:t>{escape(line)}</a:t></a:r></a:p>'
            if tx:
                s+=f'<p:sp><p:nvSpPr><p:cNvPr id="{i+1}" name="Label {i}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr><p:txBody><a:bodyPr anchor="ctr" lIns="{h+76200}" tIns="0" rIns="0" bIns="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>{tx}</p:txBody></p:sp>'
            insert(s+'</p:grpSp>')
        for i,a,b in chart['edges']:
            require(chart['kind']!='parallel' and type(i)==int and a!=b,'并列关系不可串联')
            x,y,w,h=nodes[a];u,v,_,hh=nodes[b]
            require(u>x+w and y+h//2==v+hh//2,'只支持向右水平连线')
            tip='none' if chart['kind']=='annotation' else 'triangle'
            insert(f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{i}" name="Link {i}"/><p:cNvCxnSpPr><a:stCxn id="{a+1}" idx="3"/><a:endCxn id="{b+1}" idx="1"/></p:cNvCxnSpPr><p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm><a:off x="{x+w}" y="{y+h//2}"/><a:ext cx="{u-x-w}" cy="0"/></a:xfrm><a:prstGeom prst="line"><a:avLst/></a:prstGeom><a:ln w="19050"><a:solidFill><a:srgbClr val="328987"/></a:solidFill><a:tailEnd type="{tip}"/></a:ln></p:spPr></p:cxnSp>')


