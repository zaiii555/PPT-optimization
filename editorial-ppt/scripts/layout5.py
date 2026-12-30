"""Rank process layouts by actual face widths and the supplied reference."""
from functools import lru_cache
from fontTools.ttLib import TTFont
from editorial import require
@lru_cache(maxsize=12)
def widths(path):
    with TTFont(path) as f:
        em=f['head'].unitsPerEm
        return {chr(c):f['hmtx'][g][0]/em for c,g in f.getBestCmap().items()}

def planLayout(q,canvas,fonts):
    t=q['text']
    def measure(n,size,weight):
        glyphs=widths(fonts[weight]['file'])
        lines=t[n] if isinstance(t[n],list) else [t[n]]
        return max(sum(glyphs.get(c,1) for c in line)*size for line in lines),size*1.2*len(lines)
    ref=q['reference']
    choices=q.get('options',[q['layout']])
    logs=[]
    for index,l in enumerate(choices):
        top,end,axis,_,title,caption,rule,footer=l['bands']
        cols=l['columns']
        left,right=cols
        x,w,v=left['grid'];X,W,V=right['grid']
        failures=[]
        def test(ok,reason):
            if not ok:failures.append(reason)
        test(0<=x<v<x+w<X<V<X+W<=960 and X-w-x>=20,'栏沟')
        test(0<top<axis<title<caption<end<rule<footer<=l.get('height',540),'带区')
        test(1.30<=l['headingCol']/l['label']<=1.45,'标题层级')
        test(len(l['axes'])==3 and max(map(abs,l['optical']))<=.02*(l['axes'][1]-l['axes'][0]),'连接中点')
        for n,_,y,cw,ch,fs,wt,*rest in l['header']:
            if n in t:test(measure(n,fs,wt)[0]<=cw+.5 and y+ch<=top+1,n)
        for j in range(1,4):
            for prefix,fs,wt in [('角色',l['heading'],'Heavy'),('职责',l['caption'],'Regular')]:
                n=prefix+str(j)
                mw,mh=measure(n,fs,wt)
                test(mw<=min(b-a for a,b in zip(l['axes'],l['axes'][1:]))-13 and mh<=(28 if prefix=='角色' else 24),n+' 需改节点布局')
        for j,col in enumerate(cols):
            a=rule
            x0,w0,v0=col['grid']
            test(measure('栏头'+str(j+1),l['headingCol'],'Heavy')[0]<=col.get('titleWidth',w0)+.5,'栏题过长')
            test(len(col['rows'])==len(col['ends'])>0,'行数')
            for row,b in zip(col['rows'],col['ends']):
                label=row['label']
                test(measure(label,l['label'],'Bold')[0]+8<=v0-x0+.1,label+' 间距')
                test(b>a and b<footer-10,label+' 行高')
                for key,dx,dy,cw,ch,size,wt,_ in row['cells']:
                    mw,mh=measure(key,size,wt)
                    test(mw+(6 if mh>size*2 and cw>=250 else 0)<=min(cw,x0+w0-v0-dx)+.6 and mh<=ch+1 and abs(dy+ch/2)+ch/2<=(b-a)/2+.1,key+' 容量')
                a=b
        ratio=w/(w+W);flow=(end-top)/(canvas[1]*960/canvas[0])
        logs.append(dict(index=index,left=ratio,flow=flow,errors=failures,score=abs(ratio-ref['left'])+abs(flow-ref['flow'])))
    valid=[r for r in logs if not r['errors']]
    require(valid,'容量不足，调整布局后再试 '+str(logs))
    q['layout']=choices[min(valid,key=lambda r:r['score'])['index']]
    return logs
