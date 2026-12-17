"""Season-level approval API. The original per-episode store is independent."""
import json, time, threading, uuid
from pathlib import Path
import production as work
import casting, pilot_lock
from pipeline import require
from chatcut_link import safe_message
ROOT=Path(__file__).resolve().parent
STORIES=json.loads((ROOT/('stories.json' if (ROOT/'stories.json').is_file() else 'stories.example.json')).read_text())
SLOTS=threading.BoundedSemaphore(3)
def table(c):
    c.execute("create table if not exists seasons(id text primary key, updated real, data text)")
def load(c,ident):
    table(c)
    item=c.execute('select data from seasons where id=?',(ident,)).fetchone()
    require(item,'找不到这部剧')
    return json.loads(item[0])
def put(db,c,p):
    p['rev']+=1
    c.execute('insert or replace into seasons values(?,?,?)',(p['id'],time.time(),db.js(p)))
def event(db,p,msg):
    p['events'].append([db.now(),msg])
def state(db,ident=None):
    with db.txn() as c:
        table(c)
        index=[]
        for row in c.execute("select data from seasons order by updated desc"):
            p=json.loads(row[0])
            index.append({k:p[k] for k in ['id','title','gate','demo','running','error','progress']})
        return dict(stories=STORIES,projects=index,current=load(c,ident) if ident else None,
                    qc=None)
def recover(db):
    with db.txn() as c:
        table(c)
        for row in c.execute("select data from seasons").fetchall():
            p=json.loads(row[0])
            if p['running']:
                p.update(running=False,error='服务曾中断，未自动重发。请在恢复前检查任务。')
                put(db,c,p)
def operate(db,a):
    op=a['op']
    with db.txn() as c:
        table(c)
        if op=='A':
            demo=a.get('demo') is True
            story=next((s for s in STORIES if s['id']==a.get('story')),None)
            require(demo or (story and a.get('codex') is True),'请先选题并同意 Codex 文字策划')
            n=1 if demo else db.number(a,'n',40,50)
            d=30 if demo else db.number(a,'d',30,40)
            cap=0 if demo else db.number(a,'cap',2500,3000)
            require(demo or 2*n*d<=cap,'按当前单价预计超预算，请减集数或缩短片长')
            pilot=not demo and a.get("pilot") is True
            p=dict(id=db.uid(),rev=0,subtitlePolicy=dict(language='ms-MY',tracks=['ms-MY'],font='Classic',includeChinese=False,punctuation=False,speakerLabels=False,burnInGeneration=False),framing=pilot_lock.FRAMING,n=3 if pilot else n,planned=n,pilot=pilot,d=d,cap=cap,story=None if demo else story,
                title='离线校准 · 1 集' if demo else story['title']+(' · 前 3 集样片' if pilot else ''),gate='A',demo=demo,events=[],
                progress='',error='',episodes=[],running=False,refs=[])
        else:
            p=load(c,a['id'])
            require(p['rev']==a['rev'],'项目已更新，请刷新')
            if op=='stop':
                require(p['running'],'当前没有待暂停任务')
                p['stop']=True
                put(db,c,p)
                return p
            require(not p['running'],'该季正在处理')
            if op=='quotePilot':
                pilot_lock.authorize(p,a)
            elif op=='extend':
                require(p['gate']=='done' and p['pilot'] and p['n']==3 and not p['demo']
                        and a.get('codex') is True,'仅限已验收的样片续作')
                work.guard(p)
                p.update(prior=p['total'],pilot=False,n=p['planned'],title=p['story']['title'],
                         gate='B',pilotConsent=p.pop('consent'),pilotMemory=p['memory'])
                if 'localLock' in p:p['pilotLock']=p.pop('localLock')
                casting.extend(p,a)
                for key in ['total','stamp','balance','quotedAt']:p.pop(key,None)
            elif op=='retry':
                require(p['error'] and p['gate'] in ['A','B'],'只能重试未下单的任务')
            elif op=='resume':
                require(p['gate']=='C' and p['error'] and not p['demo'],'没有可恢复的生产任务')
                require(all(s['status']!='submitting' and ('job' not in s or
                    (s.get('payment') or {}).get('credits')==s['fee'] and not s.get('adjusted')) for s in work.jobs(p)),
                    '存在不明回执或扣费不符，禁止自动恢复')
                work.guard(p)
                require(a.get('confirm')==p['stamp'],'请确认原预算和原任务')
            elif op=='back':
                require(p['gate'] in ('B','C') and not p.get('consent') and not p.get('pilotConsent') and
                        all(s['status']=='planned' or p.get('localLock') and s['status']=='review' for s in work.jobs(p)),'已下单或阶段不允许修改')
                if p.get('localLock'):
                    pilot_lock.reset(p)
                    event(db,p,'返回本机锁定稿，未启动任何远程任务')
                    put(db,c,p)
                    return p
                p.update(gate='B',episodes=[],error='',progress='请重新锁定')
                for key in ['total','stamp','balance','quotedAt']:p.pop(key,None)
                event(db,p,'旧报价已失效')
                put(db,c,p)
                return p
            else:
                require(p['gate']==op and not p['error'],'审批阶段不符')
                if op=='B':
                    require(not p.get('localLock'),'已锁定的试拍稿不能从旧页面覆盖')
                    if not p['demo']:
                        direction={k:db.val(a['direction'],k,900 if k=='look' else 14000) for k in ['bible','arc','look']}
                        if a.get('edition'):
                            casting.bind(p,a,direction)
                            event(db,p,'本批已授权的图片范围 · '+', '.join(p['casting']['keys']))
                        else:
                            refs=[str(uuid.UUID(x)) for x in a.get('refs','').replace(',',' ').split()]
                            require(0<len(refs)<=9 and len(set(refs))==len(refs),'请绑定 1 至 9 个不同的已授权 Higgsfield 图片 ID')
                            require(a.get('rights') is True,'须确认参考图权限与询价范围')
                            p.pop('casting',None)
                            p.update(direction=direction,refs=refs)
                elif op=='C':
                    if p.get('localLock'):
                        require(p['localLock']['state']=='quoted' and p.get('stamp'),'本机审阅稿没有报价，禁止提交')
                        pilot_lock.verify(p)
                    work.ready(p)
                    require(a.get('stamp')==p['stamp'],'请核对这版提示词及报价')
                    if not p['demo']:
                        require(a.get('pay') is True and a.get('upload') is True and a.get('vision') is True and
                                str(a.get('credits','')).strip() and float(a['credits'])==p['total'],'需明确确认费用和审片、传输范围')
                        require(p['balance']>=p['total'],'报价时余额不足，请重新询价')
                        p['consent']=dict(hash=p['stamp'],credits=p['total'],upload=True,vision=True)
                elif op=='D':
                    require(a.get('accept') is True and all(e.get('verified') or p['demo'] for e in p['episodes'])
                            and all(s['status']=='screened' for s in work.jobs(p)),'请先完成审片')
                    p.update(gate='done',progress='已归档',memory=db.val(a,'memory',3000))
                    event(db,p,'D · 通过工程验收，已存复盘，未发布')
                    put(db,c,p)
                    return p
                else:raise ValueError('动作无效')
        event(db,p,dict(A='A · 立项',B='B · 锁定并询价',quotePilot='已同意仅传送三张定妆图并询价，未授权扣费',C='C · 离线审片' if p['demo'] else
             'C · 确认本季 '+str(p.get('total'))+' 积分，允许传送本季回片及抽帧',retry='重试策划',resume='按原授权恢复',extend='保留前 3 集及费用，准备剩余剧本和报价')[op])
        p.update(stop=False,running=True,progress='等待空闲工位',error='')
        put(db,c,p)
        reply=json.loads(db.js(p))
    threading.Thread(target=run,args=(db,p),daemon=True).start()
    return reply
def run(db,p):
    def save(note):
        with db.txn() as c:
            current=load(c,p['id'])
            require(not current.get('stop'),'已暂停，已提交的订单仍可能执行')
            require(p['rev']==current['rev'],'版本已变更')
            p.update(progress=note)
            put(db,c,p)
    with SLOTS:
        try:
            gate=p['gate']
            if gate=='A':
                save('总导演 · 角色和分集规划')
                p['direction']=work.direct(p)
            elif gate=='B':
                if p.get('wardrobe'):
                    work.wardrobe.validate(p['wardrobe'],p['planned'],p.get('casting'))
                if p.get('localLock'):pilot_lock.verify(p)
                casting.prepare(p,save)
                if p.get('localLock'):pilot_lock.attach(p)
                while len(p['episodes'])<p['n']:
                    save('剧本和分镜 · 已完成 %d / %d 集'%(len(p['episodes']),p['n']))
                    work.stage(p,work.write_batch(p))
                    save('预剪辑单 · 已完成 %d / %d 集'%(len(p['episodes']),p['n']))
                work.quote(p,save)
                if p.get('localLock'):p['localLock']['state']='quoted'
            elif gate=='C':
                save('原片审片' if p['demo'] else '开始本季生产')
                work.produce(p,db.DATA/'seasons'/p['id'],save)
            p.update(gate={'A':'B','B':'C','C':'D'}[gate],progress='等待确认')
            event(db,p,'到达 '+p['gate'])
        except Exception as e:
            p['error']=safe_message(e) if isinstance(e,(ValueError,work.cc.LinkError)) else '任务中断 · '+type(e).__name__
            event(db,p,p['error'])
        finally:
            with db.txn() as c:
                current=load(c,p['id'])
                if current['running'] and (current['rev']==p['rev'] or current.get('stop')):
                    p.update(rev=current['rev'],running=False,stop=False)
                    put(db,c,p)
