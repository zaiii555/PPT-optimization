"""Perform only explicitly requested paragraph and run changes."""
import re
import typography as t
from typography import require,children,child,get,D

def rgb(s):
    return isinstance(s,str) and re.fullmatch('[0-9A-Fa-f]{6}',s)

def number(n,low,high):
    return type(n) in (int,float) and low<=n<=high

def styled(run,attrs,c,floor):
    rp=child(run,'rPr')
    if rp is None:
        rp=run.ownerDocument.createElementNS(D,'a:rPr')
        rp.setAttribute('xmlns:a',D)
        run.insertBefore(rp,run.firstChild)
    for key,val in attrs.items():
        if key=='size':
            require(number(val,floor,400),'字号低于场景下限或越界')
            rp.setAttribute('sz',str(round(val*100)))
        elif key=='color':
            bg=c['background']
            require(rgb(val) and rgb(bg) and t.contrast(val,bg)>=4.5,'局部背景未知或对比不足')
            t.drop(rp,t.FILLS)
            t.ensure(t.ensure(rp,'solidFill'),'srgbClr').setAttribute('val',val.upper())
        elif key=='bold':
            require(type(val) is bool,'bold 应为布尔值')
            rp.setAttribute('b','1' if val else '0')
        elif key=='face':
            require(isinstance(val,str) and val.strip() and not val.startswith('+'),'需明确字面')
            for lang in ('ea','latin','cs'):t.ensure(rp,lang).setAttribute('typeface',val)
        elif key=='trackingPt':
            require(number(val,-4,4),'字距单位 pt')
            rp.setAttribute('spc',str(round(val*100)))
        else:raise ValueError('不支持的字符属性 '+key)

def apply(p,c,scene):
    require(c['role'] in t.LEVELS and type(c['core']) is bool,'层级错误')
    require(c['component'] in t.RULES['components'],'未知组件')
    require(c['background'] is None or rgb(c['background']),'局部背景无效')
    floor=t.RULES['scenes'][scene]['floor'] if c['core'] or c['role'] in ('L1','L2') else 1
    require(type(c['set']) is dict and type(c['spans']) is list and (c['set'] or c['spans']),'空修改')
    base=c['set'].copy()
    for key,tag in [('linePt','lnSpc'),('beforePt','spcBef'),('afterPt','spcAft'),('align','')]:
        if key not in base:continue
        val=base.pop(key)
        pr=child(p,'pPr')
        if pr is None:
            pr=t.ensure(p,'pPr')
        if not tag:
            require(val in ('l','r','ctr','just'),'对齐值错误')
            pr.setAttribute('algn',val)
        else:
            require(number(val,1 if key=='linePt' else 0,500),'间距单位 pt')
            item=t.ensure(pr,tag)
            t.drop(item,['spcPct','spcPts'])
            t.ensure(item,'spcPts').setAttribute('val',str(round(val*100)))
    spans=c['spans']
    last=0
    for s in spans:
        require(type(s) is dict and set(s)=={'start','end','text','set'},'片段字段错误')
        a,b=s['start'],s['end']
        require(type(a)==type(b)==int and last<=a<b<=len(c['text']) and c['text'][a:b]==s['text'],
                '片段越界、重复、顺序错误或原文不符')
        require(type(s['set']) is dict and s['set'] and '\n' not in s['text'],'片段禁止跨换行')
        last=b
    pos=0
    for run in list(p.childNodes):
        if run.nodeType!=run.ELEMENT_NODE:continue
        require(run.namespaceURI==D and run.localName in ('pPr','r','br','endParaRPr'),'含字段、公式等，请专项编辑')
        if run.localName=='br':pos+=1
        if run.localName!='r':continue
        node=child(run,'t')
        require(node is not None,'缺少文字节点')
        text=''.join(n.data for n in node.childNodes)
        end=pos+len(text)
        cuts=sorted({pos,end}|{s[k] for s in spans for k in ('start','end') if pos<s[k]<end})
        for a,b in zip(cuts,cuts[1:]):
            patch=base.copy()
            for s in spans:
                if s['start']<=a and b<=s['end']:patch.update(s['set'])
            part=run if len(cuts)==2 else run.cloneNode(True)
            if part is not run:
                dest=child(part,'t')
                while dest.firstChild:dest.removeChild(dest.firstChild)
                dest.appendChild(p.ownerDocument.createTextNode(text[a-pos:b-pos]))
                p.insertBefore(part,run)
            if patch:
                require(not any(part.getElementsByTagNameNS(D,k) for k in ('hlinkClick','hlinkMouseOver','sym')),
                        '链接或特殊符号需专项编辑')
                styled(part,patch,c,floor)
        if len(cuts)>2:p.removeChild(run)
        pos=end
    require(pos==len(c['text']),'字符索引未完整覆盖')
