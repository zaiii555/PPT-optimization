#!/usr/bin/env python3
"""Scan, style, and check native PPTX paragraphs. Python 3.9+, standard library."""
from pathlib import Path
from xml.dom import minidom as dom
from zipfile import ZipFile, BadZipFile
import copy
import argparse
import json
import posixpath
import re
import sys

D = 'http://schemas.openxmlformats.org/drawingml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
RULES = json.loads((Path(__file__).resolve().parents[1]/'references/system.json').read_text(encoding='utf-8'))
LEVELS = ['L1','L2','L3','L4','L5']
TASKS = ['封面','章节','比较','变化','步骤','证据','关系','空间','观点','收束','互动','其他']
FILLS = 'noFill solidFill gradFill blipFill pattFill grpFill'.split()
ORDER = {
    'p': 'pPr r br fld endParaRPr',
    'pPr': 'lnSpc spcBef spcAft buClrTx buClr buSzTx buSzPct buSzPts buFontTx buFont buNone buAutoNum buChar buBlip tabLst defRPr extLst',
    'bodyPr': 'prstTxWarp noAutofit normAutofit spAutoFit scene3d sp3d flatTx extLst',
    'rPr': 'ln noFill solidFill gradFill blipFill pattFill grpFill effectLst effectDag highlight uLnTx uLn uFillTx uFill latin ea cs sym hlinkClick hlinkMouseOver rtl extLst'
}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def children(node, ns=D):
    if node is None:
        return []
    return [n for n in node.childNodes if n.nodeType == n.ELEMENT_NODE and n.namespaceURI == ns]

def child(node, key, ns=D):
    return next((n for n in children(node,ns) if n.localName == key), None)

def get(node, key):
    return node.getAttribute(key) if node is not None else ''

def ensure(node, name):
    found = child(node, name)
    if found is not None:
        return found
    # A local declaration also works for files using nonstandard namespace prefixes.
    el = node.ownerDocument.createElementNS(D, 'a:'+name)
    if node.ownerDocument.documentElement.getAttribute('xmlns:a') != D:
        el.setAttribute('xmlns:a', D)
    order = ORDER.get(node.localName, ORDER['rPr']).split()
    def rank(key):
        return order.index(key) if key in order else len(order)
    before = next((n for n in children(node) if rank(n.localName)>rank(name)),None)
    node.insertBefore(el, before)
    return el

def drop(node, names):
    for n in children(node):
        if n.localName in names:
            node.removeChild(n)

def parsed(raw):
    require(b'<!DOCTYPE' not in raw.upper(), '不接受带 DTD 的 XML')
    return dom.parseString(raw)

def order_of(z):
    require(len(z.namelist())==len(set(z.namelist())), '压缩包有重名条目')
    pres = parsed(z.read('ppt/presentation.xml'))
    rel = parsed(z.read('ppt/_rels/presentation.xml.rels'))
    targets = {get(n,'Id'):get(n,'Target') for n in rel.documentElement.childNodes
               if n.nodeType==n.ELEMENT_NODE and get(n,'Type').endswith('/slide') and get(n,'TargetMode')!='External'}
    files = []
    for node in pres.getElementsByTagNameNS(P,'sldId'):
        path = targets[node.getAttributeNS(R,'id')]
        path = posixpath.normpath(posixpath.join('ppt',path)).lstrip('/')
        require(path.startswith('ppt/slides/') and path in z.namelist(), '幻灯片路径异常')
        files.append(path)
    require(files and len(files)==len(set(files)), '无可识别的标准 PPTX 页面或存在重复关系')
    return files

def text_of(p):
    out = []
    for r in children(p):
        if r.localName=='br':
            out.append('\n')
        elif r.localName in ('r','fld'):
            t = child(r,'t')
            if t is not None:
                out.extend(n.data for n in t.childNodes if n.nodeType in (n.TEXT_NODE,n.CDATA_SECTION_NODE))
    return ''.join(out)

def blocks(doc):
    """Return stable keys and DOM nodes for text shapes, group members and table cells."""
    found = {}
    for shape in doc.getElementsByTagNameNS(P,'sp')+doc.getElementsByTagNameNS(P,'graphicFrame')+doc.getElementsByTagNameNS(P,'cxnSp'):
        table = shape.localName=='graphicFrame'
        nv = child(shape,{'graphicFrame':'nvGraphicFramePr','sp':'nvSpPr','cxnSp':'nvCxnSpPr'}[shape.localName],P)
        ident = child(nv,'cNvPr',P)
        kind = get(child(child(nv,'nvPr',P),'ph',P),'type')
        bodies = list(shape.getElementsByTagNameNS(D,'txBody')) if table else [child(shape,'txBody',P)]
        for cell,body in enumerate(bodies):
            if body is None:
                continue
            nonempty = 0
            for i,p in enumerate(n for n in children(body) if n.localName=='p'):
                txt = text_of(p)
                if not txt.strip():
                    continue
                key = f"{get(ident,'id')}/{cell}/{i}"
                require(key not in found, '重复的形状 ID，请重建歧义对象后再扫描')
                role = 'L3'
                if kind in ('title','ctrTitle'):
                    role = 'L1'
                elif kind=='subTitle':
                    role = 'L2'
                elif kind in ('ftr','dt','sldNum','hdr') or re.match(r'^(资料来源|来源|注|Source|Notes?)[:：]',txt,re.I):
                    role = 'L4'
                found[key] = (p,nonempty,table,{'text':txt,'shape':get(ident,'name'),'role':role})
                nonempty += 1
    return found

def family(face):
    s = face.lower().strip()
    for pattern,canon in [(r'^(思源黑体|source han sans)(?:\s+(cn|sc|tc|hk|jp|kr))?\b','han'),
                          (r'^(阿里巴巴普惠体|alibaba puhuiti)\b','puhui'),
                          (r'^(苹方|pingfang)(?:\s+(sc|tc|hk))?\b','pingfang')]:
        match = re.match(pattern,s)
        if match:
            return canon+((match.group(2) or '') if match.lastindex==2 else '')
    return re.sub(r'[\s-]+(regular|medium|semibold|bold|heavy|light|black)$','',s)

def weight(face):
    s = face.casefold().strip()
    for value,labels in [(900,'heavy|black|h'),(700,'bold|b'),(600,'semibold|demibold'),
                        (500,'medium|m'),(400,'regular|normal|r'),(300,'light|l')]:
        if re.search(r'(?:^|[-\s])('+labels+r')$',s):
            return value
    return None

def font_warnings(faces):
    """Best-effort local inventory. A registry hit never proves rendering fidelity."""
    if sys.platform!='win32':
        return ['请核对本机与放映设备的字面 '+', '.join(faces)]
    import winreg
    def clean(s):
        s = s.lower().replace('思源黑体','source han sans').replace('阿里巴巴普惠体','alibaba puhuiti')
        return re.sub(r'[\s_-]+','',s)
    names = set()
    for hive in [winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE]:
        try:
            with winreg.OpenKey(hive,r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts') as key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    entry,path,_ = winreg.EnumValue(key,i)
                    names.update(clean(x) for x in re.sub(r'\s*\([^)]*\)$','',entry).split(' & '))
                    names.add(clean(Path(str(path)).stem))
        except OSError:
            continue
    return ['本机字体列表未匹配，请确认或更换字面 '+f for f in faces if clean(f) not in names]

def luminance(color):
    rgb = [int(color[i:i+2],16)/255 for i in range(0,6,2)]
    return sum(k*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
               for k,v in zip([.2126,.7152,.0722],rgb))

def contrast(a,b):
    x,y = sorted([luminance(a),luminance(b)])
    return (y+.05)/(x+.05)

def scan(z, args):
    conf = RULES['scenes'][args.scene]
    plan = dict(scene=args.scene, sizes=conf['sizes'][:], profile=args.profile,
                faces=RULES['profiles'][args.profile][:], colors=RULES['colors'][args.theme].copy(),
                spacing=RULES['spacing'].copy(), pages=[])
    for name in order_of(z):
        doc = parsed(z.read(name))
        items = {k:v[-1] for k,v in blocks(doc).items()}
        plan['pages'].append(dict(part=name,task='',focus='',layout='',items=items))
    return plan

def validate(plan):
    require(not set(plan).intersection({'version','format','edit','locked','spans','scope','changes','baseline'}),
            '旧版不支持新版计划或局部保护字段，请改用 editorial.py')
    for page in plan['pages']:
        for obj in [page,*page['items'].values()]:
            require(not set(obj).intersection({'locked','spans','set','background','component','scope','changes'}),
                    '旧版不支持局部保护，拒绝整段写入')
    sizes = plan['sizes']
    scene = plan['scene']
    spec = RULES['scenes'][scene]
    bounds = [(28,48),(18,28),(12,16),(10,12),(8,10)] if scene=='screen' else [
        (28,44),(20,32 if scene=='hall' else 28),(14,18),(9,11),(8,10)]
    require(len(sizes)==5 and all(lo<=v<=hi for v,(lo,hi) in zip(sizes,bounds)) and
            all(a>b for a,b in zip(sizes,sizes[1:])) and sizes[1]>=spec['floor'],
            '请恢复场景字号，保证 L1 > L2 > L3 > L4 > L5，且 L2 不低于距离下限')
    faces = plan['faces']
    require(len(faces)==3 and all(isinstance(x,str) and x.strip() and not x.startswith('+') for x in faces)
            and len(set(x.lower() for x in faces))==3,'需明确指定三档不同的已核实字重字面名')
    require(len(set(map(family,faces)))<=2, '选用字体超过两族，请统一')
    require(plan['profile'] in RULES['profiles'], '未知字体配置')
    expected_weights = [{700,600},{500},{400}]
    if plan['profile']=='source-han-fallback':
        expected_weights = [{900},{700},{400}]
    require(all(weight(f) is None or weight(f) in allowed for f,allowed in zip(faces,expected_weights)),
            '字面顺序或字重错误，请检查 Bold / Medium / Regular 或指定的替代档')
    s = plan['spacing']
    require(s['zh']==1.2 and s['en']==1 and 1.5<=s['body']<=2 and .8<=s['before']<=1.2,'间距参数越界')
    require(all(-100<=s[k]<=100 for k in ['tracking1000','titleTracking1000']),'检查字距单位，应为千分之一 em')
    c = plan['colors']
    require(set(c)==set(RULES['colors']['light']) and all(re.fullmatch('[0-9A-Fa-f]{6}',x) for x in c.values()),'颜色需为六位 RGB')
    require(all(max(int(c[k][i:i+2],16) for i in (0,2,4))-min(int(c[k][i:i+2],16) for i in (0,2,4))<=18
                for k in ('muted','quiet','ink','paper')), '正文与辅助文字、背景须为中性色')
    require(contrast(c['ink'],c['paper'])>contrast(c['muted'],c['paper'])>=contrast(c['quiet'],c['paper'])>=4.5,
            '辅助文字与底色对比应弱于正文，且至少达到 4.5:1 的内部可读性目标')
    require(min(contrast(c[k],c['paper']) for k in ['accent','primary'])>=4.5,'主色或强调色对比不足')
    for i,page in enumerate(plan['pages'],1):
        require(page['task'] in TASKS and page['focus'].strip() and page['layout'].strip(),
                f'第 {i} 页须填写 task、focus 和 layout')
        roles = [item['role'] for item in page['items'].values()]
        require(roles.count('L1')==1 or (not roles.count('L1') and str(page.get('titleException','')).strip()),
                f'第 {i} 页需一个主标题段，其他情况请说明 titleException')
        for item in page['items'].values():
            require(item['role'] in LEVELS, '未知层级')
            require(not item.get('core') or item['role'] in ('L1','L2'), '核心信息须提升至 L1/L2')
            require(not item.get('accent') or item['role'] in ('L1','L2','L3'),'辅助层不能用强调色')
            require(not item.get('ink') or (not item.get('accent') and item['role'] in ('L1','L2','L3')),
                    '中性正文色只适用于非强调的 L1–L3')
            require(item.get('lang','auto') in ('auto','zh','en'),'未知语言')

def expected(plan, item, after_first):
    idx = LEVELS.index(item['role'])
    size = plan['sizes'][idx]
    s = plan['spacing']
    lang = item.get('lang','auto')
    if lang=='auto':
        lang = 'zh' if re.search(r'[\u3400-\u9fff\u3000-\u303f]',item['text']) else 'en'
    line = s[lang] if idx<2 else (s['body'] if idx==2 else 1.2)
    before = round(size*line*100*s['before']) if after_first else 0
    tracking = s['titleTracking1000' if idx<2 else 'tracking1000']
    color = 'accent' if item.get('accent') else ['primary','primary','ink','muted','quiet'][idx]
    if item.get('ink'):
        color = 'ink'
    return (plan['faces'][min(2,idx)], str(round(size*100)), str(round(size*tracking/10)),
            plan['colors'][color].upper(), [round(size*line*100),before,0])

def examine(p, nonempty, table, spec, fix, families):
    face, size, spc, rgb, space = spec
    errors = set()
    body = child(p.parentNode,'bodyPr')
    if not table:
        if fix:
            body = ensure(p.parentNode,'bodyPr') if body is None else body
            if body is not p.parentNode.firstChild:
                p.parentNode.insertBefore(body,p.parentNode.firstChild)
            drop(body,['normAutofit','spAutoFit'])
            ensure(body,'noAutofit')
        if child(body,'noAutofit') is None or any(child(body,k) is not None for k in ('normAutofit','spAutoFit')):
            errors.add('关闭自动缩字')
    props = ensure(p,'pPr') if fix else child(p,'pPr')
    for name,amount in zip(['lnSpc','spcBef','spcAft'],space):
        if fix:
            node = ensure(props,name)
            drop(node,['spcPct','spcPts'])
            ensure(node,'spcPts').setAttribute('val',str(amount))
        if get(child(child(props,name),'spcPts'),'val')!=str(amount):
            errors.add(name)
    direct = [x for x in children(p) if x.localName in ('r','fld','br')]
    targets = [(props,'defRPr')]+[(r,'rPr') for r in direct]+[(p,'endParaRPr')]
    for parent,key in targets:
        if fix:
            rp = ensure(parent,key)
            rp.setAttribute('sz',size)
            rp.setAttribute('spc',spc)
            rp.setAttribute('b','0')  # Explicit named face already carries weight.
            drop(rp,FILLS)
            ensure(ensure(rp,'solidFill'),'srgbClr').setAttribute('val',rgb)
            for name in ('latin','ea','cs'):
                ensure(rp,name).setAttribute('typeface',face)
        rp = child(parent,key)
        for name in ('latin','ea','cs'):
            actual = get(child(rp,name),'typeface')
            if actual:
                families.add(family(actual))
            if actual != face or get(rp,'b') not in ('0','false'):
                errors.add('字体/字重')
        if get(rp,'sz') != size:
            errors.add('字号')
        if get(rp,'spc') != spc:
            errors.add('字距')
        fill = child(child(rp,'solidFill'),'srgbClr')
        if get(fill,'val').upper()!=rgb or children(fill) or sum(n.localName in FILLS for n in children(rp))!=1:
            errors.add('颜色/弱化')
    return sorted(errors)

def review(doc, blocks_on_slide):
    flags = []
    tags = [(P,'graphicFrame','图表、表格、SmartArt 等图形框'),(P,'pic','图片与内嵌文字'),
            (P,'grpSp','组内缩放'),(D,'sym','符号字体'),(D,'buFont','项目符号'),
            (D,'hlinkClick','超链接样式'),(D,'prstTxWarp','艺术字'),(D,'highlight','文字高亮')]
    for ns,tag,label in tags:
        if doc.getElementsByTagNameNS(ns,tag):
            flags.append(label)
    if any(n.localName in ('oMath','AlternateContent','contentPart') for n in doc.getElementsByTagName('*')):
        flags.append('公式、兼容分支或外部对象')
    if any(not text_of(p).strip() and p.parentNode.localName=='txBody' for p in doc.getElementsByTagNameNS(D,'p')):
        flags.append('空段落可能影响间距')
    if not blocks_on_slide:
        flags.append('无可检查的原生文字')
    return flags

def process(z, plan, dest=None):
    validate(plan)
    names = order_of(z)
    require(names==[page['part'] for page in plan['pages']], '页数或顺序变化，请重新扫描')
    fix = dest is not None
    families,issues,notes,edited = set(),[],font_warnings(plan['faces']),{}
    if any(weight(face) is None for face in plan['faces']):
        notes.append('存在无法按字面名称判断的字重，须核实实际字重和字体家族')
    notes.append('逐页核实母版、图形、背景、放映设备字体与真实渲染效果')
    total = 0
    if plan['spacing']['body']<1.6:
        notes.append('正文低于 1.6 倍，复核密度')
    if plan['profile']=='source-han-fallback':
        notes.append('缺 Medium 时的替代档 Heavy/Bold/Regular，须披露并复查')
    for i,page in enumerate(plan['pages'],1):
        name = page['part']
        doc = parsed(z.read(name))
        block = blocks(doc)
        require(set(block)==set(page['items']),f'第 {i} 页对象结构变化，请重新扫描')
        for label in review(doc,block):
            notes.append(f'P{i} {label}')
        if page.get('titleException'):
            notes.append(f"P{i} 标题例外 {page['titleException']}")
        for key,(p,n,table,raw) in block.items():
            item = page['items'][key]
            require(raw['text']==item['text'],f'第 {i} 页 {key} 的原文已变化，请重新扫描')
            if item['role']=='L1' and re.search(r'[?？]',raw['text']):
                notes.append(f'P{i} 核对疑问式标题的必要性')
            if item['role']=='L3' and any(get(child(r,'rPr'),'b') in ('1','true') for r in children(p)):
                notes.append(f'P{i} {key} 确认原有局部加粗的含义已保留')
            spec = expected(plan,item,bool(n))
            errs = examine(p,n,table,spec,fix,families)
            if errs:
                issues.append(f'P{i} {key} '+', '.join(errs))
            total += 1
        if fix and block:
            edited[name] = doc.toxml(encoding='utf-8')
        doc.unlink()
    if len(families)>3:
        issues.append('实际可检查字体超过三族')
    elif len(families)>2:
        notes.append('实际可检查字体超过两族，请统一')
    if total==0:
        issues.append('没有可检查的文字，先恢复原生文本')
    if fix:
        require(not any(n.lower().startswith('_xmlsignatures/') for n in z.namelist()),'不直接修改签名文件，请使用无签名副本')
        require(not issues, str(issues))
        with ZipFile(dest,'x') as out:
            for info in z.infolist():
                data = edited[info.filename] if info.filename in edited else z.read(info.filename)
                out.writestr(copy.copy(info),data)
    return dict(native_status='FAIL' if issues else 'PASS',slides=len(names),paragraphs=total,
                families=sorted(families),font_family_count=len(families),errors=issues,review=notes,
                scope='仅原生文本与表格段落。另核实字体可用性、母版、图表、图片、背景、几何和视觉效果。')

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='cmd',required=True)
    for cmd in ('scan','fix','check'):
        c = sub.add_parser(cmd)
        c.add_argument('deck',type=Path)
        c.add_argument('plan',type=Path)
        if cmd=='scan':
            c.add_argument('--scene',choices=RULES['scenes'],required=True)
            c.add_argument('--profile',choices=RULES['profiles'],default='source-han')
            c.add_argument('--theme',choices=RULES['colors'],default='light')
        elif cmd=='fix':
            c.add_argument('output',type=Path)
    args = cli.parse_args()
    require(args.deck.suffix.lower()=='.pptx' and args.plan.suffix.lower()=='.json','输入须为 .pptx 和 .json')
    with ZipFile(args.deck) as z:
        if args.cmd=='scan':
            data = scan(z,args)
            with args.plan.open('x',encoding='utf-8') as f:
                json.dump(data,f,ensure_ascii=False,indent=2)
            print(f"{len(data['pages'])} 页。填写逐页任务、结论、布局和层级后再执行 fix。")
            return 0
        plan = json.loads(args.plan.read_text(encoding='utf-8-sig'))
        if args.cmd=='fix':
            require(args.output.suffix.lower()=='.pptx', '输出须为新的 .pptx 路径')
            before = process(z,plan)
            process(z,plan,args.output)
            with ZipFile(args.output) as out:
                require(out.testzip() is None,'输出压缩包校验失败')
                report = process(out,plan)
            report['initial_errors'] = len(before['errors'])
            report['review'] = sorted(set(report['review']+before['review']))
        else:
            report = process(z,plan)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return int(bool(report['errors']))

if __name__=='__main__':
    from xml.parsers.expat import ExpatError
    try:
        sys.exit(main())
    except (OSError,BadZipFile,ValueError,TypeError,KeyError,IndexError,ExpatError,AttributeError) as e:
        print(f'停止处理，请检查文件或计划。{e}',file=sys.stderr)
        sys.exit(2)

