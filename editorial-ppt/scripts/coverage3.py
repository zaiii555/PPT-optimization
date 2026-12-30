"""Compare PowerPoint observations without erasing real content."""
from editorial import load,save
import sys
from pathlib import Path

def compare(original,final):
    a,b=original['objects'],final['objects']
    changed,missing,metrics,breaks=[],[],{},{}
    for k in sorted(set(a)|set(b)|set(original['unmeasured'])|set(final['unmeasured'])):
        if k not in a or k not in b or min(a[k]['lines'],b[k]['lines'])<1:
            missing.append(k)
            continue
        x,y=a[k]['text'],b[k]['text']
        # PowerPoint VT denotes a soft line break. OOXML is independently checked.
        if x.replace(chr(11),'')!=y.replace(chr(11),''):
            changed.append(k)
            continue
        if x!=y:breaks[k]=[x,y]
        metrics[k]=dict(original=a[k]['lines'],lines=b[k]['lines'],tail=b[k]['tail'])
    return dict(expected=len(metrics)+len(changed)+len(missing),matched=len(metrics),
                changed=changed,missing=missing,breaks=breaks,metrics=metrics,delivery='REVIEW')

if __name__=='__main__':
    r=load(Path(sys.argv[1]))
    report=compare(r['original'],r['final'])
    save(Path(sys.argv[2]),report)
    print(report['matched'], '/', report['expected'])
    sys.exit(int(bool(report['missing'] or report['changed'])))
