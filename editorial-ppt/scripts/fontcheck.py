"""Find verified local main-family candidates without installing fonts."""
from pathlib import Path
import argparse,os,sys
from editorial import digest,save
from faces import inspect,resolve
from typography import RULES

def candidates(paths):
    weights=RULES['editorial3']['weights']
    families={}
    for root in paths:
        for f in root.glob('*'):
            if f.suffix.lower() not in ('.otf','.ttf'):continue
            try:
                family,w,names,cmap=inspect(str(f))
                if not family or not all(ord(ch) in cmap for ch in '中文Aa123。'):continue
                for key,num in weights.items():
                    if w!=num:continue
                    options=[family+' '+key]+([family] if key=='Regular' else [])
                    face=next((s for s in options if s.casefold() in names),None)
                    if face:families.setdefault(family,{})[key]=dict(file=str(f.resolve()),hash=digest(f),name=face)
            except Exception:continue
    for family,data in families.items():
        try:resolve(data)
        except Exception:continue
        yield family,data

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('out',type=Path)
    cli.add_argument('paths',type=Path,nargs='*')
    a=cli.parse_args()
    found=dict(candidates(a.paths or [Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts',Path.home()/'AppData/Local/Microsoft/Windows/Fonts']))
    save(a.out,found)
    print(list(found) or '未找到可确认的三档主字体，需专项核对')
    sys.exit(0 if found else 1)
