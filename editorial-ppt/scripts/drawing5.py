from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import xml.etree.ElementTree as E,json,sys
from xml.sax.saxutils import escape,quoteattr
from fontTools.svgLib.path import parse_path
from fontTools.pens.recordingPen import RecordingPen
from itertools import count
A="http://schemas.openxmlformats.org/drawingml/2006/main"
P="http://schemas.openxmlformats.org/presentationml/2006/main"
navy='10374B';body='2F4D5C';teal='076C6A';red='873F46';muted='536E7B'
from faces import face
from editorial import require
import re
def draw(q,fonts,canvas):
 factor=canvas[0]/960
 def pt(x):return round(x*12700*factor)
 def pos(x,y,w,h):return f'<a:off x="{pt(x)}" y="{pt(y)}"/><a:ext cx="{pt(w)}" cy="{pt(h)}"/>'
 ref=E.fromstring(q['art'])
 ids=count(500)
 def nv(i,n):return f'<p:cNvPr id="{i}" name={quoteattr(n)}/>'
 names={}
 def sp(k,n,x,y,w,h,pr,tx='',i=None):
  if i is None:i=next(ids)
  names[str(i)]=n
  return f'<p:sp><p:nvSpPr>{nv(i,n)}<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>{pos(x,y,w,h)}</a:xfrm>{pr}</p:spPr>{tx}</p:sp>'
 def fill(c):
  require(not c or re.fullmatch('[0-9a-fA-F]{6}',c),'颜色格式')
  return f'<a:solidFill><a:srgbClr val="{c}"/></a:solidFill>' if c else '<a:noFill/>'
 def ln(c=None,width=1):return f'<a:ln w="{pt(width)}" cap="rnd">{fill(c)}<a:round/></a:ln>'
 rect='<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
 def group(n,x,y,w,h,inside):
  i=next(ids)
  return f'<p:grpSp><p:nvGrpSpPr>{nv(i,n)}<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm>{pos(x,y,w,h)}<a:chOff x="{pt(x)}" y="{pt(y)}"/><a:chExt cx="{pt(w)}" cy="{pt(h)}"/></a:xfrm></p:grpSpPr>{inside}</p:grpSp>'
 def text(n,x,y,w,h,t,fs,weight='Regular',color=body,al='l',space=100):
  f=face(dict(weight=weight),fonts,''.join(t))
  require(al in ('l','r','ctr'),'对齐方式')
  props=f'<a:rPr lang="zh-CN" sz="{round(100*fs*factor)}" b="0">{fill(color)}<a:latin typeface="{f}"/><a:ea typeface="{f}"/><a:cs typeface="{f}"/></a:rPr>'
  if isinstance(t,str):t=[t]
  s='<a:br/>'.join(f'<a:r>{props}<a:t>{escape(ti)}</a:t></a:r>' for ti in t)
  tx=f'<p:txBody><a:bodyPr wrap="square" lIns="0" rIns="0" tIns="0" bIns="0" anchor="ctr"><a:noAutofit/></a:bodyPr><a:lstStyle/><a:p><a:pPr algn="{al}" eaLnBrk="1" latinLnBrk="0" hangingPunct="0"><a:lnSpc><a:spcPct val="{round(space*1000)}"/></a:lnSpc><a:buNone/></a:pPr>{s}</a:p></p:txBody>'
  require(n not in ledger,'重复文字框 '+n)
  ledger[n]=dict(id=str(nextid:=next(ids)),text=''.join(t),box=[x,y,w,h],size=fs,font=f,lines=len(t))
  return sp('text',n,x,y,w,h,rect+fill(None)+ln(),tx,i=nextid)
 def rule(x,y,w,strong=False):
  return sp('line','栏头线' if strong else '行分隔',x,y,w,0,'<a:prstGeom prst="line"><a:avLst/></a:prstGeom>'+ln('164759' if strong else 'C7D9E0',1.35 if strong else .7))
 def icon(n,cx,cy,z):
  g=ref.findall(".//{*}g[@transform]")[n]
  out=''
  for k,e in enumerate(g):
     cl=e.get('class','')
     col='008781' if 'cyan' in cl else '91C1C3' if 'soft' in cl else '113E52'
     width=float(e.get('stroke-width',2.2 if 'thin' in cl else 2 if 'soft' in cl else 3.5))*z
     fc=e.get('fill','FFFFFF' if 'w' in cl else None)
     if fc:fc=fc.replace('#','').upper().replace('WHITE','FFFFFF')
     stroke=ln(col,width)
     if e.get('stroke-dasharray'):stroke=stroke.replace('<a:round/>','<a:prstDash val="dot"/><a:round/>')
     if e.tag.endswith(('circle','rect')):
         if e.tag.endswith('circle'):
             a=float(e.get('r'));x=float(e.get('cx'))-a;y=float(e.get('cy'))-a;w=h=2*a;shape='ellipse'
         else:
             x,y,w,h=[float(e.get(m)) for m in ('x','y','width','height')];shape='roundRect'
         geom=f'<a:prstGeom prst="{shape}"><a:avLst><a:gd name="adj" fmla="val 6500"/></a:avLst></a:prstGeom>'
     else:
         x=-110;y=-70;w=220;h=140
         pen=RecordingPen();parse_path(e.get('d'),pen)
         bits=[]
         for op,pts in pen.value:
             if op=='endPath':continue
             c=dict(moveTo='moveTo',lineTo='lnTo',curveTo='cubicBezTo',qCurveTo='quadBezTo',closePath='close')[op]
             bits.append(f'<a:{c}>'+''.join(f'<a:pt x="{round((a-x)*100)}" y="{round((b-y)*100)}"/>' for a,b in pts)+f'</a:{c}>')
         geom='<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="l" t="t" r="r" b="b"/><a:pathLst><a:path w="22000" h="14000">'+''.join(bits)+'</a:path></a:pathLst></a:custGeom>'
     out+=sp('stroke',f'节点{n+1}线描{k+1}',cx+x*z,cy+y*z,w*z,h*z,geom+fill(fc)+stroke)
  return out
 ledger={}
 H=canvas[1]/factor
 T=q['text']
 layout=q['layout']
 top,end,cy,scale,headY,capY,ruleY,footer=layout['bands']
 offset=H-layout.get('height',540)
 require(offset>=-0.01,'调整画幅后重新预算')
 footer+=offset
 s=''
 for n,x,y,w,h,size,weight,color,align in layout['header']:
    if n in T:s+=text(n,x,y,w,h,T[n],size,weight,color,align)
 s+=sp('bg','流程带',0,top,960,end-top,rect+'<a:gradFill><a:gsLst><a:gs pos="0">'+'<a:srgbClr val="E8F5F4"/>'+'</a:gs><a:gs pos="100000"><a:srgbClr val="EFF5FA"/></a:gs></a:gsLst><a:lin ang="0" scaled="0"/></a:gradFill>'+ln())

 ports=[100,200,300]
 centers=layout['axes']
 pitch=centers[1]-centers[0]
 require(pitch>0 and abs(centers[2]-centers[1]-pitch)<2,'节点间距')
 width=pitch-13
 length=layout['length']
 starts=[(centers[i]+centers[i+1]-length)/2+layout['optical'][i] for i in range(2)]
 for i,c in enumerate(centers):
    labels=[T[n+str(i+1)] for n in ['角色','职责']]
    left=starts[i-1]+length if i else c-(pitch-length)/2
    right=starts[i] if i<2 else c+(pitch-length)/2
    require(left<c<right,'端口越界')
    g=sp('port',f'连接锚点{i+1}',left,cy-24,right-left,48,rect+fill(None)+ln(),i=ports[i])
    g+=icon(i,c,cy,scale)
    g+=text('角色'+str(i+1),c-width/2,headY-14,width,28,labels[0],layout['heading'],'Heavy',navy,'ctr')
    g+=text('职责'+str(i+1),c-width/2,capY-12,width,24,labels[1],layout['caption'],'Regular',body,'ctr')
    s+=group(labels[0],c-width/2,top,width,end-top,g)
 for i,x in enumerate(starts):
    s+=f'<p:cxnSp><p:nvCxnSpPr>{nv(401+i,"职责关系"+str(i+1))}<p:cNvCxnSpPr><a:stCxn id="{ports[i]}" idx="3"/><a:endCxn id="{ports[i+1]}" idx="1"/></p:cNvCxnSpPr><p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm>{pos(x,cy,length,0)}</a:xfrm><a:prstGeom prst="line"><a:avLst/></a:prstGeom><a:ln w="{pt(1.45)}" cap="rnd">{fill("087F80")}<a:prstDash val="dot"/><a:headEnd type="oval" w="med" len="med"/><a:tailEnd type="arrow" w="lg" len="lg"/></a:ln></p:spPr></p:cxnSp>'

 for j,col in enumerate(layout['columns']):
    x,w,v=col['grid']
    rows=col['rows']
    limits=[ruleY]+[y+offset*(k+1)/len(rows) for k,y in enumerate(col['ends'])]
    bits=text('栏头'+str(j+1),x,ruleY-34,col.get('titleWidth',w),32,T['栏头'+str(j+1)],layout['headingCol'],'Heavy',navy)
    if 'tag' in col:
        dx,tw=col['tag']
        bits+=text('情景限定',x+dx,ruleY-30,tw,27,T['情景限定'],14,'Bold',teal)
    content=group('栏目'+str(j+1),x,ruleY-34,w,35,bits+rule(x,ruleY,w,True))
    for i,row in enumerate(rows):
        a,b=limits[i:i+2]
        n=row['label']
        item=text(n,x,a,v-x-3,b-a,T[n],layout['label'],'Bold',row.get('color',teal))
        for key,dx,dy,cw,ch,fs,weight,color in row['cells']:
            item+=text(key,v+dx,(a+b)/2+dy,cw,ch,T[key],fs,weight,color)
        if i<len(rows)-1:item+=rule(x,b,w)
        content+=group('行 '+n,x,a,w,b-a,item)
    s+=group('清单'+str(j+1),x,ruleY-34,w,limits[-1]-ruleY+34,content)
 s+=text('来源',40,footer-11,880,22,T['来源'],11,'Regular',muted)
 require(set(ledger)==set(T),'存在未使用文本')
 for v in ledger.values():
    v['box']=[k*factor for k in v['box']]
    v['size']*=factor
 return s,ledger
