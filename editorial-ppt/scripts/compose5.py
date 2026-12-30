"""Scoped, deterministic native layout for approved process pages."""
import re,json,hashlib
import xml.etree.ElementTree as E
from editorial import require
from faces import resolve
from drawing5 import draw,A,P
def stamp(o):
    return hashlib.sha256(json.dumps(o,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def source(root):
    out={}
    for shape in root.findall('.//{*}sp'):
        key=shape[0][0].get('id')
        lines=[''.join(t.text or '' for t in p.findall('.//{*}t')) for p in shape.findall('./{*}txBody/{*}p')]
        if any(lines):out[key]=lines
    return out

def notes(z,part,txt):
    require(part=='ppt/slides/slide1.xml' and not any('/notes' in k for k in z.namelist()),'已有备注或非首张需专项保留')
    R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    def rel(i,t,d):return f'<Relationship Id="{i}" Type="{R}/{t}" Target="{d}"/>'
    def rels(s):return ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+s+'</Relationships>').encode()
    def add(n,end,v):
        raw=z.read(n)
        require(end.encode() in raw and b'rIdLayoutNotes' not in raw,'备注关系冲突')
        return raw.replace(end.encode(),(v+end).encode(),1)
    def xml(name,body):
        return f'<p:{name} xmlns:p="{P}" xmlns:a="{A}"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>{body}</p:spTree></p:cSld>'
    from xml.sax.saxutils import escape
    ph='<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes"/><p:cNvSpPr/><p:nvPr><p:ph type="body" idx="3"/></p:nvPr></p:nvSpPr>'
    paras=''.join('<a:p><a:r><a:rPr sz="1100"/><a:t>'+escape(t)+'</a:t></a:r></a:p>' for t in txt.splitlines())
    master=xml('notesMaster',ph+'<p:spPr><a:xfrm><a:off x="400000" y="4500000"/><a:ext cx="6000000" cy="4200000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:sp>')+'<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" '+ ' '.join(f'accent{i}="accent{i}"' for i in range(1,7))+' hlink="hlink" folHlink="folHlink"/></p:notesMaster>'
    slide=xml('notes',ph+'<p:spPr/><p:txBody><a:bodyPr/>'+paras+'</p:txBody></p:sp>')+'</p:notes>'
    m='ppt/notesMasters/notesMaster1.xml';n='ppt/notesSlides/notesSlide1.xml'
    return {m:master.encode(),n:slide.encode(),
     'ppt/notesMasters/_rels/notesMaster1.xml.rels':rels(rel('rId1','theme','../theme/theme1.xml')),
     'ppt/notesSlides/_rels/notesSlide1.xml.rels':rels(rel('rId1','notesMaster','../notesMasters/notesMaster1.xml')+rel('rId2','slide','../slides/slide1.xml')),
     'ppt/presentation.xml':add('ppt/presentation.xml','</p:sldMasterIdLst>','').replace(b'</p:sldMasterIdLst>',b'</p:sldMasterIdLst><p:notesMasterIdLst><p:notesMasterId r:id="rIdLayoutNotes"/></p:notesMasterIdLst>'),
     'ppt/_rels/presentation.xml.rels':add('ppt/_rels/presentation.xml.rels','</Relationships>',rel('rIdLayoutNotes','notesMaster','notesMasters/notesMaster1.xml')),
     'ppt/slides/_rels/slide1.xml.rels':add('ppt/slides/_rels/slide1.xml.rels','</Relationships>',rel('rIdLayoutNotes','notesSlide','../notesSlides/notesSlide1.xml')),
     '[Content_Types].xml':add('[Content_Types].xml','</Types>',''.join(f'<Override PartName="/{file}" ContentType="application/vnd.openxmlformats-officedocument.presentationml.{kind}+xml"/>' for file,kind in [(m,'notesMaster'),(n,'notesSlide')]))}

def checkContent(p,q,src):
    flat={k:''.join(''.join(t).split()) for k,t in q['text'].items()}
    require(q['kind']=='process' and q['edges']==[[1,2],[2,3]],'需要明确的有向三节点关系')
    require(q['grant'].get('rebuild') and q['grant']['content']==stamp(flat),'未授权的页面重构或文字变化')
    if p['mode']=='layout':
        used=[]
        require(set(src)==set(q['mapping']),'缺少源对象')
        for k,seq in q['mapping'].items():
            require(''.join(flat[n] for n in seq)==''.join(''.join(src[k]).split()),'源对象文字或顺序错误 '+k)
            used.extend(seq)
        require(sorted(used)==sorted(flat),'重复或遗漏片段')
        require(not q.get('notes'),'排版不可迁移')
    else:
        require(p['mode']=='supplied' and q['grant'].get('alternate')==stamp(q['text']),'须提供独立文案授权')
        if q.get('notes'):
            require(q['grant'].get('notes') and sorted(q['notes'])==sorted(src),'备注未授权或内容不全')

def prepare5(z,p):
    require(p['mode'] in ('layout','supplied'),'不支持的改文权限')
    require(sorted(map(str,p['scope']))==sorted(p['pages']),'页面范围错误')
    fonts=resolve(p['fonts']);updates={};logs=[]
    for i,q in p['pages'].items():
        require(int(i)>0,'页码错误')
        part=p['baseline']['pages'][int(i)-1]['part']
        raw=z.read(part).decode('utf8')
        root=E.fromstring(raw)
        require(not any(e.tag.split('}')[-1] in 'pic graphicFrame oleObj timing fld hlinkClick hlinkHover videoFile audioFile AlternateContent blip contentPart'.split() for e in root.iter()),'复杂对象不可整页重建')
        require(not root.findall('.//{*}ph') or q['grant'].get('flattenPlaceholders'),'需授权转换占位符')
        src=source(root)
        checkContent(p,q,src)
        if q.get('notes'):updates.update(notes(z,part,'\n\n'.join('\n'.join(src[k]) for k in q['notes'])))
        canvas=[v/12700 for v in p['baseline']['canvas']]
        from layout5 import planLayout
        log=planLayout(q,canvas,p['fonts'])
        body,ledger=draw(q,fonts,canvas)
        require(ledger==q['expected'],'计划与实际生成位置不一致')
        a=raw.index('</p:grpSpPr>')+len('</p:grpSpPr>')
        result=(raw[:a]+body+raw[raw.index('</p:spTree>'):]).encode()
        actual=source(E.fromstring(result))
        require(actual=={v['id']:[v['text']] for v in ledger.values()},'写出文本不符')
        updates[part]=result
        logs.append(dict(page=i,candidates=log,objects=ledger))
    for key,data in updates.items():
        E.fromstring(data)
        if key.startswith('ppt/notesSlides/notesSlide'):
            require(E.fromstring(data).find('.//{*}txBody') is not None,'备注缺失')
    return updates,logs
