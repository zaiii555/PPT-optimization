"""Resolve actual static font faces; never infer a weight from a filename alone."""
from pathlib import Path
from editorial import require,fields,digest
from functools import lru_cache
import typography as t

@lru_cache(maxsize=16)
def inspect(path):
    from fontTools.ttLib import TTFont
    with TTFont(path,lazy=True) as f:
        require('fvar' not in f,'可变字面需先独立验证，不能自动充当三档')
        table=f['name']
        names={n.toUnicode().casefold() for n in table.names if n.nameID in (1,4,6,16)}
        return (table.getDebugName(16) or table.getDebugName(1),f['OS/2'].usWeightClass,names,set(f.getBestCmap()))

def resolve(fonts):
    policy=t.RULES['editorial3']
    require(set(fonts) in (set(policy['weights']),set(policy['weights'])|{'Serif'}),'需要完整 Heavy/Bold/Regular')
    families=set()
    out={}
    for key,s in fonts.items():
        fields(s,'file name hash')
        path=Path(s['file'])
        require(path.suffix.lower() in ('.otf','.ttf') and digest(path)==s['hash'],'字体文件缺失或更换')
        fam,weight,names,cmap=inspect(str(path))
        require(s['name'].casefold() in names and not any(x in n for x in ('yahei','微软雅黑','微軟雅黑') for n in names),'禁止默认字族或别名未核实')
        require(weight==policy['weights'].get(key,400),'真实字重不符')
        if key!='Serif':families.add(fam)
        out[key]=(s['name'],cmap)
    require(len(families)==1,'主字重须同一族')
    return out

def face(style,fonts,text):
    weight=style['weight']
    require(weight!='Serif' or style['component'] in t.RULES['editorial3']['allowedSecondary'],'辅助字体越界')
    name,cmap=fonts[weight]
    missing={x for x in text if not x.isspace() and ord(x) not in cmap}
    require(not missing,'字形缺失 '+str(missing))
    return name
