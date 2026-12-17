"""Season wardrobe continuity. Codes belong to exactly one person and one look."""
from pipeline import STR, NUM, obj, require
import re

def array(schema):
    return {'type':'array','items':schema}
SCHEMA=obj(people=array(obj(name=STR,lead={'type':'boolean'},looks=array(obj(code=STR,clothes=STR)))),
           schedule=array(obj(ep=NUM,day=STR,scene=STR,wear=array(STR),change=STR,detail=STR)))
RULE=('wardrobe.people 为有服装的出镜人物，姓名与剧本相同，lead 标明主要人物。每个主角至少三套明显不同的完整穿搭，'
      '主角单独编排，禁止只换饰品或只改编号。每套 code 全季唯一，clothes 写清颜色、版型和上下装。'
      'wardrobe.schedule 逐集列满全季，day 用固定剧情日代号，scene 是地点，wear 是当前出镜人物各自唯一的服装编号。'
      '同一剧情日换地方不自动换装，必要换装须在 change 写清换装动作与原因，否则填空。跨日和不同场合自然换装，'
      '主角至少三套要实际出场。detail 记录戒指、证件、麦克风等接戏状态。照片、回忆单独标注，不覆盖当下服装。')

def index(plan):
    return {outfit['code']:(person['name'],outfit['clothes']) for person in plan['people'] for outfit in person['looks']}

def validate(plan,n,cast=None):
    require(isinstance(plan,dict) and plan.get('people') and isinstance(plan.get('schedule'),list),'缺少全季服装表')
    require([r['ep'] for r in plan['schedule']]==list(range(1,n+1)),'换装表集序不完整')
    codes=set()
    leads=set()
    names=set()
    for p in plan['people']:
        name=p['name'].strip()
        require(name and name==p['name'] and name not in names,'服装表人物姓名重复或缺失')
        names.add(name)
        styles=set()
        for look in p['looks']:
            code=look['code']
            desc=re.sub(r'[\W_]+','',look['clothes'].casefold())
            require(code and code==code.strip() and code not in codes and desc and desc not in styles,'服装代号重复或穿搭没有变化')
            codes.add(code)
            styles.add(desc)
        if p['lead']:
            leads.add(name)
            require(len(styles)>=3,name+' 需要至少三套服装')
    require(leads,'服装表未标明主要人物')
    items=index(plan)
    used={name:set() for name in leads}
    continuity={}
    for row in plan['schedule']:
        ep=row['ep']
        require(row['day'].strip() and row['scene'].strip(),'缺少剧情日期或场景')
        who=set()
        for code in row['wear']:
            require(code in items,f'EP{ep} 造型编号不存在')
            person=items[code][0]
            require(person not in who,f'EP{ep} 同一个人物同时穿了两套服装')
            who.add(person)
            if person in used:used[person].add(code)
            key=(row['day'].strip(),person)
            require(continuity.get(key,code)==code or row['change'].strip(),f'EP{ep} {person} 同日换装缺少原因')
            continuity[key]=code
        if cast:
            expected={cast['names'][k] for k in cast['faces'][ep-1]}
            require(expected==who,f'EP{ep} 衣服与出镜名单不符')
    for name,chosen in used.items():
        require(len(chosen)>=3,name+' 全季实际安排的穿搭不足三套')
    return plan

def cue(plan,ep):
    row=plan['schedule'][ep-1]
    items=index(plan)
    clothes='。'.join(f'{items[c][0]} {c} {items[c][1]}' for c in row['wear'])
    return '。'.join(s for s in [row['day'],row['scene'],row['change'],clothes,row['detail']] if s)
