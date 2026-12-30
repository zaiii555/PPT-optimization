"""Validate design intent independently of slide layer labels."""
from editorial import fields,require
import typography as t

def validate(plan):
    fields(plan,'format source baseline scene scope fonts styles pages')
    require(plan['format']=='editorial-ppt/3','需要第 3 版计划')
    floor=t.RULES['scenes'][plan['scene']]['floor']
    scope=plan['scope']
    require(type(scope)==list and scope and all(type(i)==int and 1<=i<=len(plan['baseline']['pages']) for i in scope)
            and len(set(scope))==len(scope) and set(map(str,scope))==set(plan['pages']),'页面范围不符')
    issues=[]
    for i,page in plan['pages'].items():
        fields(page,'message order mode objects boxes art')
        require(page['message'].strip() and page['order'] and page['mode'] in ('reference','distance'),'缺少阅读目标或模式')
        base=plan['baseline']['pages'][int(i)-1]
        ids={k.split('/')[0] for k in base['paragraphs']}
        require(ids==set(page['objects']),'每个文本对象均需分类，锁定项也须登记')
        require(len(page['order'])==len(set(page['order'])) and set(page['order'])==set(page['objects'].keys()),'阅读顺序与对象不符')
        by_reason={}
        for key,item in page['objects'].items():
            fields(item,'style layer priority far locked breaks')
            style=plan['styles'][item['style']]
            fields(style,'component weight size color reason')
            require(style['reason'].strip() and type(item['far']) is bool and type(item['locked']) is bool and item['priority'] in ('primary','anchor','detail','note'),'缺少角色或目标')
            if not item['locked'] and by_reason.setdefault(style['reason'].strip(),style['component'])!=style['component']:
                issues.append([i,key,'跨组件复用理由，请核实阅读目标'])
            if style['component'] in ('title','conclusion'):
                require(item['priority'] in ('primary','anchor') and item['far'],'标题和结论须独立核对远读')
            if style['weight']=='Serif':
                require(item['priority']=='note' and not item['far'],'辅助字体不得承担远读或正文')
            if item['locked']:
                require(key not in page['boxes'] and not item['breaks'],'锁定对象不可修改')
                if item['far']: issues.append([i,key,'锁定，需核实最终字面'])
            elif item['far'] and style['size']<floor:
                issues.append([i,key,'字号低于远读目标',style['size'],floor])
                require(page['mode']=='reference','严格场景不可降低字号')
    return issues
