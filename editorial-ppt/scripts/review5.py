"""Measure rendered glyphs, connected endpoints and optical gaps separately."""
from zipfile import ZipFile
from audit import geometry
import xml.etree.ElementTree as ET

def gap_ok(a,b):
    return min(a,b)>=12 and abs(a-b)<=.20*(a+b)+1e-9

def optical(plan,folder,path):
    from PIL import Image
    out={}
    _,geo=geometry(path)
    with ZipFile(path) as z:
        for i,q in plan['pages'].items():
            rec=out[i]=dict(links=[],rules=[],errors=[])
            root=ET.fromstring(z.read(plan['baseline']['pages'][int(i)-1]['part']))
            for obj in root.findall('.//{*}sp'):
                if obj[0][0].get('name') in ('栏头线','行分隔'):
                    rec['rules'].append(geo[i+'/'+obj[0][0].get('id')]['edges'])
            l=q['layout']
            im=Image.open(folder/(i+'.png')).convert('RGB')
            scale=im.width/960
            axis=l['bands'][2]
            top=round((l['bands'][0]+1)*scale)
            bottom=round((l['bands'][4]-15)*scale)
            for k,link in enumerate(root.findall('.//{*}cxnSp')):
                a,b=l['axes'][k:k+2]
                endpoints=[link.find('.//{*}'+key).get('id') for key in ('stCxn','endCxn')]
                if endpoints!=[str(100*(k+1)),str(100*(k+2))]:rec['errors'].append('端口')
                geoLink=geo[i+'/'+link[0][0].get('id')]['edges']
                x=round(geoLink['left']*im.width)
                y=round(geoLink['right']*im.width)
                bounds=[]
                for left,right in [(round(a*scale),x-12),(x-12,y+12),(y+12,round(b*scale))]:
                    points=[(u,v) for u in range(left,right) for v in range(top,bottom) if sum(im.getpixel((u,v)))<510]
                    if points:
                        xx,yy=zip(*points)
                        bounds.append([min(xx),max(xx)+1,min(yy),max(yy)+1])
                if len(bounds)!=3:
                    rec['errors'].append('无法分离墨迹')
                    continue
                prior,arrow,nxt=bounds
                g,h=arrow[0]-prior[1],nxt[0]-arrow[1]
                dx=(arrow[0]+arrow[1])/2/scale-(a+b)/2
                dy=(arrow[2]+arrow[3])/2/scale-axis
                if not gap_ok(g/scale,h/scale) or abs(dx)>.02*(b-a) or abs(dy)>2:rec['errors'].append('箭头偏差')
                rec['links'].append(dict(ports=endpoints,gapsPx=[g,h],dx=dx,dy=dy,length=(y-x)/scale,inkPx=bounds))
            if len(rec['links'])!=2 or abs(rec['links'][0]['length']-rec['links'][1]['length'])>2:rec['errors'].append('连接数量或长度')
    return out

def review5(p,r):
    errors=[];issues=[];groups=[]
    f=r['final'];w,h=f['canvasPt']
    measured=0
    for i,q in p['pages'].items():
        ink=f.get('optical',{}).get(i)
        if not ink:issues.append('缺少光学测量')
        elif ink['errors']:issues.extend(ink['errors'])
        objs={}
        for n,v in q['expected'].items():
            key=i+'/'+v['id']
            t=f['objects'].get(key)
            if not t:
                issues.append([n,'未测']);continue
            measured+=1
            if t['text'].replace(chr(11),'')!=v['text']:errors.append([n,'文本'])
            if t['lines']!=v['lines'] or t['face']!=v['font'] or abs(t['fontPt']-v['size'])>.1:issues.append([n,'字体或换行'])
            x,y,c,d=t['boxPt'];a,b,u,z=t['boundsPt']
            if min(a-x,b-y,x+c-a-u,y+d-b-z,a,b,w-a-u,h-b-z)<-1:issues.append([n,'文字越界'])
            if max(abs(m-o) for m,o in zip(t['boxPt'],v['box']))>1:issues.append([n,'位置变化'])
            for name,(X,Y,C,D) in objs.items():
                if min(a+u,X+C)-max(a,X)>.5 and min(b+z,Y+D)-max(b,Y)>.5:issues.append([name,n,'文字交叉'])
            objs[n]=[a,b,u,z]
        for j,col in enumerate(q['layout']['columns']):
            ratio=w/960
            x,width,v=[k*ratio for k in col['grid']]
            title='栏头'+str(j+1)
            if title not in objs or abs(objs[title][0]-x)>2:issues.append([title,'孤立标题'])
            if ink and not any(line and abs(line['left']*w-x)<=2 and abs(line['right']*w-x-width)<=2 and abs(line['top']*h-q['layout']['bands'][6]*ratio)<=2 for line in ink['rules']):issues.append([title,'栏头线'])
            group=[]
            for row in col['rows']:
                name=row['label']
                values=[objs[c[0]] for c in row['cells'] if c[0] in objs]
                if name not in objs or not values:continue
                a,b,u,z=objs[name]
                start=min(t[0] for t in values)
                cy=(min(t[1] for t in values)+max(t[1]+t[3] for t in values))/2
                if abs(a-x)>2 or abs(start-v)>2 or start-a-u<8*ratio-.1 or abs(cy-b-z/2)>2:issues.append([name,'行内对齐'])
                group.append(dict(row=name,lines=sum(f['objects'][i+'/'+q['expected'][c[0]]['id']]['lines'] for c in row['cells'] if c[0] in objs)))
            groups.append(group)
            for row in group:
                baseline=q.get('lineBaseline',{}).get(row['row'])
                if baseline and row['lines']>=baseline*1.25:issues.append([row['row'],'密度预警'])
    if f['unmeasured']:issues.append('未测对象')
    return dict(status='FAIL' if errors else 'REVIEW',errors=errors,issues=issues,measured=measured,groups=groups,optical=f.get('optical'),pending=['灰度、语义、编辑和实际投影复核'])
