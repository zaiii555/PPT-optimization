"""Scoped PPTX edits. Every write is replayed from a pinned, read-only original."""
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from hashlib import sha256
import argparse, json, sys, copy
from xml.parsers.expat import ExpatError
import typography as t
from typography import P,D,child,children,get,require,parsed

def digest(path):
    with path.open('rb') as f:
        h=sha256()
        for chunk in iter(lambda:f.read(1048576),b''):
            h.update(chunk)
        return h.hexdigest()

def load(path):
    def unique(pairs):
        d={}
        for k,v in pairs:
            require(k not in d,'重复字段 '+k)
            d[k]=v
        return d
    return json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)

def save(path,data):
    with path.open('x',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)

def fields(obj,keys):
    require(type(obj) is dict and set(obj)==set(keys.split()),'字段不符，应为 '+keys)

def inventory(doc):
    out={}
    for n in doc.getElementsByTagNameNS(P,'cNvPr'):
        obj=n.parentNode.parentNode
        if obj.localName=='spTree': continue
        k=get(n,'id')
        require(k and k not in out,'对象 ID 缺失或重复')
        group=obj.parentNode
        g=child(child(group,'nvGrpSpPr',P),'cNvPr',P)
        out[k]=dict(kind=obj.localName,name=get(n,'name'),parent=get(g,'id'),
                    fingerprint=sha256(obj.toxml(encoding='utf-8')).hexdigest())
    return out

def snapshot(z):
    pages=[]
    for name in t.order_of(z):
        d=parsed(z.read(name))
        b=t.blocks(d)
        pages.append(dict(part=name,objects=inventory(d),paragraphs={k:v[-1] for k,v in b.items()},
                          review=t.review(d,b)))
    size=child(parsed(z.read('ppt/presentation.xml')).documentElement,'sldSz',P)
    return dict(canvas=[int(get(size,x)) for x in ('cx','cy')],pages=pages,
                parts={n:sha256(z.read(n)).hexdigest() for n in z.namelist()})

def newplan(src,scene):
    with ZipFile(src) as z:
        base=snapshot(z)
    return dict(format='editorial-ppt/2',source=digest(src),baseline=base,
                edit=dict(scene=scene,scope=[],changes=[]))

def prepare(src,z,p):
    fields(p,'format source baseline edit')
    require(p['format']=='editorial-ppt/2' and digest(src)==p['source'],'版本错误或原稿已变化')
    require(snapshot(z)==p['baseline'],'原稿记录不匹配')
    edit=p['edit']
    fields(edit,'scene scope changes')
    require(edit['scene'] in t.RULES['scenes'],'场景错误')
    pages=p['baseline']['pages']
    scope=edit['scope']
    require(type(scope) is list and scope and all(type(i)==int and 1<=i<=len(pages) for i in scope)
            and len(set(scope))==len(scope),'填写不重复的页码 scope')
    require(type(edit['changes']) is list,'changes 应为列表')
    updates,seen={},set()
    for c in edit['changes']:
        fields(c,'page key text reason target component role core background set spans')
        i,k=c['page'],c['key']
        require(type(i)==int and i in scope and isinstance(k,str) and (i,k) not in seen,'越界或重复定位')
        seen.add((i,k))
        require(all(isinstance(c[x],str) and c[x].strip() for x in ('reason','target')),'需说明问题和目标')
        name=pages[i-1]['part']
        if name not in updates:updates[name]=parsed(z.read(name))
        para=t.blocks(updates[name])[k][0]
        require(t.text_of(para)==c['text'],'原文定位失效')
        modify(para,c,edit['scene'])
        require(t.text_of(para)==c['text'],'文字发生变化')
    return {n:d.toxml(encoding='utf-8') for n,d in updates.items()}

def compare(z,actual,updates):
    errors=[]
    require(actual.testzip() is None,'成稿压缩包损坏')
    require(len(actual.namelist())==len(set(actual.namelist())),'成稿部件重名')
    for n in sorted(set(z.namelist())|set(actual.namelist())):
        if n not in z.namelist() or n not in actual.namelist():
            errors.append(n+' 部件增删')
            continue
        expected=updates[n] if n in updates else z.read(n)
        raw=actual.read(n)
        if raw==expected:continue
        errors.append(n+' 与获准输出不一致')
        if n.startswith('ppt/slides/slide') and n.endswith('.xml'):
            a,b=parsed(expected),parsed(raw)
            aa,bb=inventory(a),inventory(b)
            for key in sorted(set(aa)|set(bb)):
                if aa.get(key)!=bb.get(key):errors.append(n+' 对象 '+key+' 变化或缺失')
            ta,tb=t.blocks(a),t.blocks(b)
            for key in sorted(set(ta)|set(tb)):
                if key not in ta or key not in tb or ta[key][-1]['text']!=tb[key][-1]['text']:
                    errors.append(n+' 段落 '+key+' 文字差异')
    return errors

def execute(a):
    src=a.source
    require(src.suffix.lower()=='.pptx' and a.plan.suffix.lower()=='.json','需要 PPTX 和 JSON')
    if a.cmd=='scan':
        save(a.plan,newplan(src,a.scene))
        return dict(status='SCANNED',next='填写 edit.scope 和 edit.changes')
    p=load(a.plan)
    with ZipFile(src) as z:
        updates=prepare(src,z,p)
        changes=p['edit']['changes']
        if a.cmd=='preview':return dict(changes=changes,parts=list(updates))
        require(a.output.suffix.lower()=='.pptx','成稿扩展名错误')
        if a.cmd=='fix':
            require(not any(n.lower().startswith('_xmlsignatures/') or n.lower().endswith('vbaproject.bin')
                            for n in z.namelist()),'不修改签名或宏文件')
            with ZipFile(a.output,'x') as out:
                for n in z.namelist():
                    out.writestr(copy.copy(z.getinfo(n)),updates[n] if n in updates else z.read(n))
        with ZipFile(a.output) as actual:
            errors=compare(z,actual,updates)
        return dict(package_status='FAIL' if errors else 'PASS',errors=errors,
                    delivery='FAIL' if errors else 'REVIEW',output=digest(a.output),
                    review={str(i):p['baseline']['pages'][i-1]['review'] for i in p['edit']['scope']},
                    pending=['核实字体与实际渲染','核实阅读目标及涉及的交互'])

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest='cmd',required=True)
    for name in ('scan','preview','fix','check'):
        s=sub.add_parser(name)
        s.add_argument('source',type=Path)
        s.add_argument('plan',type=Path)
        if name=='scan':s.add_argument('--scene',required=True,choices=t.RULES['scenes'])
        if name in ('fix','check'):s.add_argument('output',type=Path)
    result=execute(cli.parse_args())
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(bool(result.get('errors')))

def modify(p,c,scene):
    import styles
    styles.apply(p,c,scene)

if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,OSError,ExpatError,BadZipFile,RuntimeError) as e:
        print('停止处理，请检查输入和计划',e,file=sys.stderr)
        sys.exit(2)

