"""Optional local PowerPoint preview. Use only with trusted, non-macro PPTX."""
from pathlib import Path
import argparse,sys
from zipfile import ZipFile
from editorial import digest,save
from typography import require,order_of

def shapes(collection):
    for obj in collection:
        if obj.Type==6:
            yield from shapes(obj.GroupItems)
        else:yield obj

def measure(obj):
    f=obj.TextFrame
    r=f.TextRange
    n=int(r.Lines().Count)
    width=obj.Width-f.MarginLeft-f.MarginRight
    tail=r.Lines(n,1).BoundWidth/width if n>1 and width>0 else None
    rows=[dict(text=r.Lines(i,1).Text,width=r.Lines(i,1).BoundWidth,top=r.Lines(i,1).BoundTop,height=r.Lines(i,1).BoundHeight) for i in range(1,n+1)]
    segments=[]
    for idx in range(1,r.Paragraphs().Count+1):
        para=r.Paragraphs(idx,1)
        for j in range(1,para.Runs().Count+1):
            segment=para.Runs(j,1)
            font=segment.Font
            segments.append(dict(paragraph=idx-1,text=segment.Text,face=font.Name,ea=font.NameFarEast,size=font.Size,bold=font.Bold,rgb=int(font.Color.RGB)))
    return dict(segments=segments,perLine=rows,usableWidth=width,face=r.Font.Name,ea=r.Font.NameFarEast,bold=r.Font.Bold,lines=n,tail=tail if tail is not None and 0<=tail<=1 else None,
                text=r.Text,boundsPt=[r.BoundLeft,r.BoundTop,r.BoundWidth,r.BoundHeight],
                boxPt=[obj.Left,obj.Top,obj.Width,obj.Height],fontPt=r.Font.Size)

def export(app,path,folder):
    with ZipFile(path) as z:
        order_of(z)
        require(path.suffix.lower()=='.pptx' and not any(n.lower().endswith('vbaproject.bin') for n in z.namelist()),'仅支持无宏 PPTX')
    deck=app.Presentations.Open(str(path.resolve()),True,False,False)
    try:
        folder.mkdir()
        W,H=deck.PageSetup.SlideWidth,deck.PageSetup.SlideHeight
        rows,unknown={},[]
        for slide in deck.Slides:
            i=slide.SlideIndex
            slide.Export(str((folder/f'{i}.png').resolve()),'PNG',1600,round(1600*H/W))
            slide.Export(str((folder/f'{i}-small.png').resolve()),'PNG',400,round(400*H/W))
            for obj in shapes(slide.Shapes):
                k=f'{i}/{obj.Id}'
                try:
                    if obj.HasTextFrame and obj.TextFrame.HasText:rows[k]=measure(obj)
                except Exception:unknown.append(k)
        return dict(file=digest(path),canvasPt=[W,H],objects=rows,unmeasured=unknown)
    finally:deck.Close()

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('folder',type=Path)
    cli.add_argument('--plan',type=Path)
    a=cli.parse_args()
    import win32com.client
    a.folder.mkdir()
    app=win32com.client.Dispatch('PowerPoint.Application')
    orig=export(app,a.source,a.folder/'original')
    new=export(app,a.output,a.folder/'final')
    from editorial import load
    if a.plan and load(a.plan)['format']=='editorial-ppt/5':
        from review5 import optical
        new['optical']=optical(load(a.plan),a.folder/'final',a.output)
    save(a.folder/'render.json',dict(version=app.Version,original=orig,final=new,delivery='REVIEW'))
    require(orig['canvasPt']==new['canvasPt'],'画幅变化')
    from coverage3 import compare
    result=compare(orig,new)
    metrics=result.pop('metrics')
    save(a.folder/'coverage.json',result)
    save(a.folder/'settings.json',dict(metrics=metrics,groups=[],reference={}))
    if a.plan:
        from editorial import load
        from proof import review
        plan=load(a.plan)
        require(plan['source']==orig['file'],'源文件不一致')
        report=review(plan,dict(original=orig,final=new))
        save(a.folder/'mapped.json',report)
        print(report['status'],report['issues'],report['errors'])
        return int(bool(report['errors']))
    if a.plan and plan['format']=='editorial-ppt/5':
        print('Mapped',report['measured'],'native text boxes')
        return int(bool(report['errors']))
    print('REVIEW',result['matched'],'/',result['expected'])
    if result['missing'] or result['changed']:sys.exit(1)

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        print('REVIEW: PowerPoint export incomplete',e,file=sys.stderr)
        sys.exit(2)


