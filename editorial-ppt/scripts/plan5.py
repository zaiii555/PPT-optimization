"""Compile a reviewed process-layout draft into a replayable /5 plan."""
from pathlib import Path
import argparse,copy
from zipfile import ZipFile
from editorial import load,save,require
from design import prepare
from drawing5 import draw
from compose5 import stamp
from layout5 import planLayout
from faces import resolve

def candidates(layout,ratios):
    for ratio in ratios:
        item=copy.deepcopy(layout)
        a,b=item['columns']
        change=round((a['grid'][1]+b['grid'][1])*ratio)-a['grid'][1]
        a['grid'][1]+=change
        b['grid'][0]+=change
        b['grid'][1]-=change
        b['grid'][2]+=change
        for row in b['rows']:
            for cell in row['cells']:
                if cell[1]==0:cell[3]-=change
        yield item

def compile_plan(src,p):
    require(p['format']=='editorial-ppt/5' and p['pages'],'需要非空 /5 草案')
    fonts=resolve(p['fonts'])
    size=[x/12700 for x in p['baseline']['canvas']]
    for q in p['pages'].values():
        if not q.get('options'):
            q['options']=list(candidates(q['layout'],[q['reference']['left'],.5,.45,.40,.382]))
        planLayout(q,size,p['fonts'])
        q['expected']=draw(q,fonts,size)[1]
    with ZipFile(src) as z:prepare(src,z,p)
    return p

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ['source','draft','plan']:cli.add_argument(k,type=Path)
    args=cli.parse_args()
    save(args.plan,compile_plan(args.source,load(args.draft)))
