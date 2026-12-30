"""Compare source and rendered content via explicit, reversible mappings."""
from statistics import mean
from typography import require
def trigger(ratios,a,b):
    return any(x is not None and y is not None and min(x,y)>=.8 for x,y in zip(ratios,ratios[1:])) or bool(a and b>=a*1.25)

def metrics(r,ids):
    rows=r['objects'];selected=[rows[k] for k in ids if k in rows]
    def ratio(k):
        row=rows.get(k)
        return row['boundsPt'][3]/row['boxPt'][3] if row and row['boxPt'][3] else None
    w,h=r['canvasPt']
    heights=[ratio(k) for k in ids]
    return dict(chars=sum(len(''.join(v['text'].split())) for v in rows.values()),lines=sum(v['lines'] for v in rows.values()),
        body_lines=sum(v['lines'] for v in selected),height_pct=round(100*mean(heights),1) if heights and None not in heights else None,
        ratios=heights,area_pct=round(100*sum(l['width']*l['height'] for v in rows.values() for l in v.get('perLine',[]))/(w*h),1) if all(len(v.get('perLine',[]))==v['lines'] for v in rows.values()) else None)

def review4(p,r):
    a,b=r['original'],r['final'];actual=b['objects']
    expected={k:v['text'] for k,v in a['objects'].items()}
    errors=[];issues=[];groups=[];ledger={};styles={};pending=['视觉与交互复核']
    for i,page in p['pages'].items():
        prefix=i+'/'
        for group in page['groups']:groups.append([prefix+k for k in group])
        for key,v in p['baseline']['pages'][int(i)-1]['paragraphs'].items():
            k,sub,j=key.split('/')
            edit=page['edits'].get(k,{}).get('paragraphs',{}).get(j)
            target=edit['new'] if edit else v['text']
            ledger[prefix+key]=dict(old=v['text'],new=target,destination=[prefix+k],changed=target!=v['text'])
            if not edit:continue
            ident=prefix+k
            if ident not in expected:
                issues.append([ident,'源未测']);continue
            paragraphs=expected[ident].split(chr(13))
            if int(j)>=len(paragraphs):issues.append([ident,'段落缺失']);continue
            paragraphs[int(j)]=target
            expected[ident]=chr(13).join(paragraphs)
            st=p['styles'][edit['style']]
            styles[ident,int(j)]=[(p['fonts'][next((sp['weight'] for sp in edit['spans'] if sp['start']<=index<sp['end']),st['weight'])]['name'],st['size'],next((sp['color'] for sp in edit['spans'] if sp['start']<=index<sp['end']),st['color'])) for index in range(len(target))]
        for move in page.get('transfers',[]):
            k,j=move['source'].split('/')
            ledger[prefix+k+'/0/'+j]['destination'].append(prefix+move['target'].split('/')[0])
        for chart in page['diagrams']:
            pending.append('图示语义与连接实测')
            expected.pop(prefix+chart['source'].split('/')[0],None)
            dest=[]
            for n in chart['nodes']:
                ident=prefix+str(n['id']+1);dest.append(ident)
                expected[ident]=chr(13).join(n['lines'])
                for j,line in enumerate(n['lines']):
                    styles[ident,j]=[(p['fonts']['Regular' if j else 'Heavy']['name'],n['size']*(1 if j else 1.16),'10374B')]*len(line)
            ledger[prefix+chart['source']]['destination']=dest
    ids=[k for g in groups for k in g]
    ma,mb=metrics(a,ids),metrics(b,ids)
    for g in groups:
        if trigger(metrics(b,g)['ratios'],ma['body_lines'],mb['body_lines']):issues.append([g,'密度预警'])
    missing=sorted(expected.keys()-actual.keys())
    if missing or a['unmeasured'] or b['unmeasured']:issues.append(['未测',missing,a['unmeasured'],b['unmeasured']])
    for k,v in actual.items():
        if k not in expected or v['text'].replace(chr(11),'')!=expected[k].replace(chr(11),''):errors.append([k,'映射不符'])
        x,y,w,h=v['boxPt'];l,t,u,z=v['boundsPt']
        if min(l-x,t-y,x+w-l-u,y+h-t-z)<-1:issues.append([k,'文字边界'])
        measured={}
        for s in v.get('segments',[]):
            chars=s['text'].replace(chr(11),'').replace(chr(13),'')
            measured.setdefault(s['paragraph'],[]).extend([s]*len(chars))
        for (obj,j),seq in styles.items():
            if k!=obj:continue
            seg=measured.get(j,[])
            if len(seg)!=len(seq):issues.append([k,j,'片段未完全覆盖']);continue
            for s,(name,pt,color) in zip(seg,seq):
                if s['face']!=name or s['ea']!=name or s['bold']!=0 or abs(s['size']-pt)>.11 or s['rgb']!=int.from_bytes(bytes.fromhex(color),'little'):
                    issues.append([k,j,'字面或颜色偏差']);break
    if any(v['changed'] for v in ledger.values()):pending.append('逐项核对等义及条件')
    return dict(status='FAIL' if errors else 'REVIEW',errors=errors,issues=issues,pending=pending,ledger=ledger,
        original=ma,final=mb,expected=len(expected),measured=len(actual),missing=missing)

