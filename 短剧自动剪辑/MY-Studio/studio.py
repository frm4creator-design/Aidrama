"""Layar MY · producer console. Season orders require explicit approval at C."""
import gates, casting, pilot_lock
import pipeline
import os,sys,secrets,sqlite3,hashlib,shutil,subprocess,json,re,time,threading,webbrowser,urllib.parse,traceback
from pathlib import Path
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from datetime import datetime
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('LAYAR_HOME',ROOT/'local')).resolve()
TEAMS={'script':'编剧组','art':'视觉美术组','acting':'摄影与表演组','sound':'剪辑与声音组'}
NEED={'script':'写出各段剧情、对白原文、角色已知事实、前后集因果与揭晓时间。','art':'角色、服装、道具、场景、光线与已授权参考图编号，列出不可改变的细节。','acting':'每个时间段的景别、机位、走位、视线、表情变化与开口人，核对空间方向。','sound':'按时间段写预剪点、声源、OS、现场、设备声、音效、字幕与音乐空白。'}
FLOW={'brief':'制片立项','director':'AI 总导演','teams':'四组交付','gate':'导演审查','reserved':'生成交接','submitted':'等待回片','score':'素材审片与评分','edit':'后期剪辑','blind':'独立观众审片','verdict':'判断是否通过','fix':'定位问题与修复','final':'最终成片','memory':'经验回写','done':'已归档'}
MODELS={'flash':('seedance_2_5_flash',2),'standard':('seedance_2_5',3)}
def uid():return secrets.token_hex(10)
def now():return datetime.now().astimezone().isoformat(timespec='seconds')
def js(x):return json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)
def check(ok,msg):
    if not ok:raise ValueError(msg)
def val(a,k,limit=14000):
    v=a.get(k,'')
    check(isinstance(v,str) and v.strip() and len(v)<=limit,'请完整填写 '+k)
    return v.strip()
def number(a,k,lo,hi,integer=True):
    v=float(a[k])
    check(lo<=v<=hi and (not integer or v.is_integer()),f'{k} 须在 {lo} 至 {hi} 内')
    return int(v) if integer else round(v,2)
@contextmanager
def txn():
    DATA.mkdir(exist_ok=True,parents=True)
    c=sqlite3.connect(DATA/'studio.db',timeout=8)
    try:
        c.execute('BEGIN IMMEDIATE')
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:c.close()
def load(c,i):
    r=c.execute('select data from shows where id=?',(i,)).fetchone()
    check(r,'找不到此项目')
    return json.loads(r[0])
def event(p,msg):
    p['events'].append([now(),p['ep'],msg])
def save(c,p):
    p['rev']+=1
    c.execute('insert or replace into shows values(?,?,?)',(p['id'],time.time(),js(p)))
def episode():
    return dict(stage='brief',batch={},audit='',draft='',outline={},brief='',direction='',teams={},notes=[],round=1,media=[],feedback=[],question='',review=None,plan='',reuse='',order=None,watch='',needed=[],score=None,editnote='',final='',token='')
def create(a,demo=False):
    n=number(a,'n',40,50)
    d=number(a,'duration',30,40)
    gen=number(a,'gen',4,min(30,d))
    model=a.get('model','flash')
    check(model in MODELS,'不支持此模型')
    p=dict(id=uid(),title=val(a,'title',80),n=n,duration=d,gen=gen,model=model,bible='',goal=2500,cap=3000,rev=0,ep=1,episodes=[],events=[],memory=[],paused=False,demo=demo,ledger=[],**episode())
    event(p,'新建独立演练，不联网' if demo else '立项草稿，未授权扣费')
    return p
def init():
    with txn() as c:
        c.execute('create table if not exists shows(id text primary key,updated real,data text)')
        if not c.execute('select count(*) from shows').fetchone()[0]:
            save(c,demo_project())
def demo_project():
    p=create(dict(title='制作流程演练',n=45,duration=30,gen=30),True)
    p.update(stage='teams',brief='使用校准色块验证交付流程。禁止下单或发布。',direction='验证 30 秒的画面切点与测试音。三色素材仅作系统校准。')
    event(p,'演示已完成立项和导演分工，等待四组交付')
    return p
def stats(p):
    active=[o for o in p['ledger'] if o['state']!='cancelled']
    used=sum(o['cost'] for o in active if o['state']=='settled')
    pending=sum(o['cost'] for o in active if o['state']!='settled')
    base=MODELS[p['model']][1]*p['gen']
    left=p['n']-p['ep']
    needs=not p['order'] and p['stage'] in ('brief','director','teams','gate','fix')
    return dict(used=round(used,2),pending=round(pending,2),base=base,available=round(p['cap']-pending-used,2),forecast=round(used+pending+(left+int(needs))*base,2))
def view(p):
    q=dict(p)
    q['codex']=bool(pipeline.executable())
    q['stats']=stats(p)
    q['episodes']=[{k:e[k] for k in ('ep','final','note')} for e in p['episodes']]
    q['events']=q['events'][-45:]
    return q
def current_source(p,kind):
    return next((m for m in reversed(p['media']) if m['kind']==kind),None)
def prompt(p):
    axes=[f"MY 竖屏真人短剧，9:16，480p，生成 {p['gen']} 秒，成片 {p['duration']} 秒。单次生成上限 30 秒。",
          '使用下面注明的原语对白。除现场说话人外其余人闭口，画外音不得让镜内人物对嘴。无内嵌字幕或配乐。保留环境声。',
          p['direction']]+[TEAMS[t]+' · '+p['teams'].get(t,'待交付') for t in TEAMS]
    return '\n\n'.join(axes)
def packet(p):
    check(not p['paused'],'项目已暂停')
    s=p['stage']
    a=dict(id=p['id'],version=p['rev'],episode=p['ep'],round=p['round'],step=FLOW[s],demo=p['demo'])
    if s=='blind':
        return dict(video=current_source(p,'cut')['file'],task='仅看此片。独立复述人物关系、发生了什么、最困惑的时间点、是否愿意付费及原因。不要查看导演资料。')
    if s in ('reserved','submitted'):
        o=p['ledger'][p['order']]
        return dict(**a,provider='Higgsfield',order=o,model=MODELS[p['model']][0],mode='omni_reference' if p.get('refs') else 't2v',refs=p.get('refs',''),duration=p['gen'],aspect_ratio='9:16',generate_audio=True,resolution='480p',prompt=p['plan'],notice='仅供交接。演练永不发送。已有任务号时只查状态，实际重报价不一致须停。')
    if s=='edit':
        return dict(**a,source=current_source(p,'raw'),timeline=p['teams'],existing_material=p['reuse'],goal_frames=p['duration']*24,edit=p['editnote'],repairs=p['notes'],spec='ChatCut 新时间线或 OpenMontage 独立输出。480×854 / 24 fps。按原片实测重定时，马来语 Classic，中文思源黑体 Heavy 白字黑描边，无标点无声源标签。现场、OS、设备、拟音、音乐分别处理，音乐约两成。')
    return dict(**a,language_guide=pipeline.dialogue_guide(p),series=p.get('bible',''),total=p['n'],prior_departments=p['episodes'][-1]['teams'] if p['episodes'] else {},producer=p['brief'],duration=p['duration'],generated_seconds=p['gen'],director=p['direction'],previous=p['memory'],departments=p['teams'],requirements=NEED,repairs=p['notes'],output='只返回 JSON 对象，字段 direction、script、art、acting、sound，值均为中文字符串。不要生成视频。',proposal=prompt(p) if s=='gate' else '')
def findprobe():
    return shutil.which('ffprobe') or str(ROOT.parent/'.bin'/'ffprobe')
def probe(f):
    out=subprocess.check_output([findprobe(),'-v','error','-protocol_whitelist','file,pipe','-f','mov','-show_entries','stream=codec_type,width,height,duration,avg_frame_rate,codec_name:format=duration','-of','json',str(f)],timeout=18)
    o=json.loads(out)
    v=next((s for s in o['streams'] if s['codec_type']=='video'),None)
    check(v,'需上传 MP4 视频')
    return dict(width=v['width'],height=v['height'],seconds=round(float(v.get('duration') or o['format']['duration']),4),fps=v.get('avg_frame_rate','?'),audio=any(s['codec_type']=='audio' for s in o['streams']))
def file_path(p,name):
    if p['demo'] and name=='calibration.mp4':return ROOT/name
    check(bool(re.fullmatch('[0-9a-f]{20}.mp4',name)),'非法文件名')
    return DATA/p['id']/name
def register(p,meta):
    raw=p['stage']=='submitted'
    check(raw or p['stage']=='edit','不是回片步骤')
    check(meta['height']>meta['width'] and meta['audio'],'须为竖屏且包含音轨')
    if not raw:
        check(abs(meta['seconds']-p['duration'])<.26,'成片须符合目标时长，允许误差 0.25 秒')
    p['media'].append(dict(meta,kind='raw' if raw else 'cut',round=p['round']))
    if raw:
        o=p['ledger'][p['order']]
        o['state']='settled'
        p['stage']='score'
    else:
        p.update(stage='blind',token=secrets.token_urlsafe(26),review=None)
    return '回片入库并检测音轨、画幅与时长' if raw else '剪辑版入库，开启独立盲审'
def action(p,a):
    s=p['stage']
    k=a['op']
    if k=='pause':
        pipeline.stop(p)
        p['paused']=not p['paused']
        return '已暂停，外部运行中的任务须另查' if p['paused'] else '继续项目'
    check(not p['paused'],'已暂停，不能继续')
    if k=='extra':
        check(not p['demo'],'演练不登记真实费用')
        cost=number(a,'cost',.01,3000,False)
        check(cost<=stats(p)['available'],'余额不足')
        ref=val(a,'ref',140)
        check(not any(x.get('job')==ref for x in p['ledger']),'该费用已登记')
        p['ledger'].append(dict(id=uid(),ep=p['ep'],state='settled',cost=cost,job=ref,reason=val(a,'reason',240)))
        return '登记其他已发生费用 '+str(cost)
    if k=='upload':
        return register(p,a['meta'])
    if k=='bundle' and s in ('director','teams'):
        if s=='director':p['direction']=val(a,'direction')
        p.update(teams={key:val(a,key) for key in TEAMS},stage='gate')
        return '导演及四组交付已汇总'
    if k=='back' and s=='gate':
        p.update(stage='teams',audit='',batch={})
        check(a.get('team') in TEAMS,'请选择需要修改的部门')
        p['teams'].pop(val(a,'team'),None)
        p['notes'].append(val(a,'reason'))
        return '导演退回指定部门'
    if k=='submit_review':
        check(s=='blind' and p['token']==a.get('token'),'盲审已完成或链接失效')
        p['review']={x:val(a,x,2000) for x in ['story','issue','pay']}
        p.update(stage='verdict',token='')
        return '独立意见已锁定'
    if k=='cancel' and s=='reserved':
        check(a.get('confirm')==True,'仅确定没有提交外部订单才可释放')
        p['ledger'][p['order']]['state']='cancelled'
        p.update(stage='gate',order=None)
        return '取消未发出的交接单'
    if k=='failure' and s=='submitted':
        o=p['ledger'][p['order']]
        o.update(cost=number(a,'cost',0,o['cost'],False),state='settled',failure=val(a,'reason'))
        p.update(stage='fix',order=None)
        p['notes'].append(o['failure'])
        return '外部失败已核账，不自动重试'
    check(k=='next','当前节点不允许该动作')
    if s=='brief':
        if not p.get('bible'):p['bible']=str(a.get('bible','')).strip()[:14000] or val(a,'brief')
        p.update(brief=val(a,'brief'),stage='director')
    elif s=='director':
        p.update(direction=val(a,'direction'),stage='teams')
        if p.get('draft')!=p['direction']:p['outline']={}
        p['batch']={}
    elif s=='teams':
        for key in TEAMS:
            if a.get(key):p['teams'][key]=val(a,key)
        check(any(a.get(t) for t in TEAMS),'请交付至少一组')
        if len(p['teams'])==4:p.update(stage='gate',audit='',batch={})
        return '收到 '+str(len(p['teams']))+' / 4 组交付'
    elif s=='gate':
        if a.get('recut'):
            check(current_source(p,'raw'),'没有现成原片')
            p.update(stage='edit',editnote=val(a,'editnote'))
            return '导演批准用现有原片重剪，不预留积分'
        check(a.get('confirm') is True,'请先核对授权和报价')
        cost=number(a,'cost',.01,3000,False)
        m=stats(p)
        total=round(m['used']+m['pending']+cost+(p['n']-p['ep'])*m['base'],2)
        check(total<=p['cap'],'预计全剧超出 3000 上限。请减少新生成秒数或调整计划')
        check(total<=p['goal'] or a.get('flex') is True,'超出 2500 目标，请确认弹性额度')
        if p['model']=='standard':check(a.get('draft') is True,'标准版 480p 为草稿，另行定稿可能再收费')
        p['plan']=val(a,'plan',35000)
        p['reuse']=val(a,'reuse') if p['duration']>p['gen'] else ''
        p['refs']=str(a.get('refs','')).strip()[:2500]
        p['order']=len(p['ledger'])
        p['ledger'].append(dict(id=uid(),state='reserved',cost=cost,quote=cost,at=now(),ep=p['ep'],round=p['round'],plan=p['plan'],refs=p['refs'],generated_seconds=p['gen'],model=p['model']))
        p['stage']='reserved'
        return '本地预留 '+str(cost)+'，尚未发送'
    elif s=='reserved':
        job=val(a,'job',140)
        check(not any(x.get('job')==job for x in p['ledger']),'任务号已登记，禁止重复')
        o=p['ledger'][p['order']]
        o.update(job=job,state='submitted',cost=number(a,'cost',0,o['quote'],False))
        p['stage']='submitted'
    elif s in ('submitted','edit'):
        check(p['demo'],'请上传真实 MP4')
        return register(p,dict(file='calibration.mp4',**probe(ROOT/'calibration.mp4')))
    elif s=='score':
        parts=[number(a,k,0,maxv) for k,maxv in [('story',25),('performance',20),('sync',15),('picture',15),('continuity',15),('cut',10)]]
        p['score']=dict(parts=parts,total=sum(parts),note=val(a,'note'))
        p['editnote']=p['score']['note']
        if a.get('reject') or sum(parts)<80:
            p['notes'].append(p['editnote'])
            p['stage']='fix'
        else:p['stage']='edit'
    elif s=='verdict':
        check(p['review'],'缺少盲审')
        p['feedback'].append(dict(review=p['review'],round=p['round'],pass_qc=bool(a.get('accept')),reason=val(a,'reason')))
        if a.get('accept'):
            check(a.get('checked')==True,'须完成三遍验片')
            p['stage']='final'
        else:
            p['notes'].append(val(a,'reason'))
            p['stage']='fix'
    elif s=='fix':
        p['notes'].append(val(a,'repair'))
        p['round']+=1
        p.update(audit='',batch={})
        p['review']=None
        team=a.get('team','')
        if team in TEAMS:
            p['teams'].pop(team,None)
            p['stage']='teams'
        else:p['stage']='gate'
        p['order']=None
    elif s=='final':
        check(a.get('confirm') is True,'需制片人确认交付，未发布')
        p.update(final=current_source(p,'cut')['file'],stage='memory')
    elif s=='memory':
        note=val(a,'note')
        p['memory'].append(note)
        p['episodes'].append({**{x:p[x] for x in episode()},'note':note,'ep':p['ep']})
        if p['ep']==p['n']:p['stage']='done'
        else:p.update(ep=p['ep']+1,**episode())
        return '已归档，下一集导演继承经验'
    else:raise ValueError('当前步骤需独立盲审或已经完成')
    return FLOW[s]+' → '+FLOW[p['stage']]

def step(c,a,upload=None):
    if a.get('op')=='trial':
        p=demo_project()
        p.update(title='Codex 流程演练',stage='director',direction='',events=[],bible='仅校准用测试信号，不提交任何外部任务。')
        event(p,'等待离线导演演练')
    elif a.get('op') in ('create','demo'):
        p=demo_project() if a['op']=='demo' else create(a)
    else:
        p=load(c,a['id'])
        if a.get('op')!='submit_review':
            check(p['rev']==int(a['rev']),'项目状态更新过，请刷新再操作')
        check(not pipeline.running(p) or a.get('op')=='pause','文字任务执行中，请等待或暂停')
        if upload:
            a={'op':'upload','meta':upload}
        else:check(a.get('op')!='upload','请从文件入口上传')
        if a.get('op')=='change':
            check(not p['paused'] and not p['demo'] and p['stage'] in ('brief','director','teams','gate','fix'),'请在前期阶段调整')
            n=number(a,'n',max(40,p['ep']),50)
            d=number(a,'duration',30,40)
            model=val(a,'model')
            check(model in MODELS,'错误型号')
            gen=number(a,'gen',4,30)
            if (d,gen,n)!=(p['duration'],p['gen'],p['n']) and p['stage']!='brief':
                p.update(stage='director',teams={},direction='',draft='',outline={},audit='',batch={})
                p['notes'].append('计划已变更，请重审导演时间线并重新交付')
            p.update(n=n,duration=d,gen=gen,model=model)
            event(p,'更新剩余集数规划与预算')
        else:event(p,action(p,a))
    save(c,p)
    return view(p)
def watch(c,t):
    for row in c.execute('select data from shows'):
        p=json.loads(row[0])
        if p['stage']=='blind' and p['token'] and secrets.compare_digest(p['token'],t) and not p['paused']:return p
    raise ValueError('盲审链接已失效或项目暂停')
def stream(handler,f):
    size=f.stat().st_size
    rng=handler.headers.get('Range','')
    m=re.fullmatch(r'bytes=(\d+)-(\d*)',rng)
    a,b=(int(m[1]),min(int(m[2] or size-1),size-1)) if m else (0,size-1)
    if not 0<=a<=b<size:return handler.send_error(416)
    handler.send_response(206 if m else 200)
    if m:handler.send_header('Content-Range',f'bytes {a}-{b}/{size}')
    handler.send_header('Accept-Ranges','bytes')
    handler.send_header('Content-Type','video/mp4')
    handler.send_header('Cache-Control','no-store')
    handler.send_header('Content-Length',str(b-a+1))
    handler.end_headers()
    with f.open('rb') as src:
        src.seek(a)
        while b>=a:
            block=src.read(min(65536,b-a+1))
            if not block:break
            handler.wfile.write(block)
            a+=len(block)
class Site(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send(self,x,kind='application/json',status=200,*,embedded_images=False):
        data=x if isinstance(x,bytes) else js(x).encode()
        self.send_response(status)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        policy="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
        # Only the verified, self-contained storyboard uses embedded PNG backgrounds.
        if embedded_images:policy+="; img-src data:"
        self.send_header('Content-Security-Policy',policy)
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def dispatch(self,post):
        address='127.0.0.1:'+str(self.server.server_port)
        check(self.headers.get('Host')==address,'请使用本机地址')
        path,_,query=self.path.partition('?')
        q=dict(urllib.parse.parse_qsl(query))
        if post:
            check(self.headers.get('Origin')=='http://'+address and self.headers.get('X-Layar')=='1','仅接受工作台请求')
            n=int(self.headers.get('Content-Length',0))
            if path=='/producer-api':
                check(0<n<250000,'无效请求')
                a=json.loads(self.rfile.read(n))
                check(type(a) is dict,'需要对象')
                return self.send(gates.operate(sys.modules[__name__],a))
            if path=='/upload':
                check(0<n<400*1024*1024,'MP4 须小于 400 MB')
                with txn() as c:
                    p=load(c,q['id'])
                    check(not p['demo'] and p['stage'] in ('edit','submitted') and p['rev']==int(q['rev']) and not p['paused'],'步骤不可上传')
                dest=file_path(p,uid()+'.mp4')
                dest.parent.mkdir(exist_ok=True)
                try:
                    h=hashlib.sha256()
                    with dest.open('xb') as f:
                        while n:
                            b=self.rfile.read(min(n,262144))
                            check(b,'上传中断')
                            n-=len(b)
                            h.update(b)
                            f.write(b)
                    meta=dict(file=dest.name,sha256=h.hexdigest(),**probe(dest))
                    with txn() as c:result=step(c,q,meta)
                except Exception:
                    dest.unlink(missing_ok=True)
                    raise
                return self.send(result)
            check(path=='/api' and 0<n<250000,'无效请求')
            a=json.loads(self.rfile.read(n))
            check(type(a) is dict,'需要对象')
            with txn() as c:
                blind=a.get('op')=='submit_review'
                if blind:a['id']=watch(c,a.get('token',''))['id']
                work=None
                if a.get('op')=='run':
                    p=load(c,a['id'])
                    check(int(a['rev'])==p['rev'],'项目状态已更新，请刷新')
                    work=pipeline.begin(sys.modules[__name__],p,a)
                    save(c,p)
                    result=view(p)
                else:result=step(c,a)
            if work:pipeline.dispatch(sys.modules[__name__],work)
            return self.send(dict(ok=True) if blind else result)
        if path in ('/pilot-review','/pilot.pdf','/pilot.zip','/wardrobe'):
            ident=q.get('id')
            check(ident==pilot_lock.TARGET,'项目不符')
            with txn() as c:
                p=gates.load(c,ident)
                lk=p.get('localLock') or p.get('pilotLock')
                check(lk,'没有本机锁定稿')
            f,kind={'/wardrobe':(pilot_lock.COSTUMES,'text/html'),'/pilot-review':(pilot_lock.BOOK,'text/html'),'/pilot.pdf':(pilot_lock.PDF,'application/pdf'),
                    '/pilot.zip':(pilot_lock.ZIP,'application/zip')}[path]
            contents=f.read_bytes()
            check(hashlib.sha256(contents).hexdigest()==lk['reviewFiles'][f.name],'锁定文件发生变化，请核对版本')
            return self.send(contents,kind,embedded_images=path in ('/pilot-review','/wardrobe'))
        if path=='/pilot-source.mp4':
            check(q.get('id')==pilot_lock.TARGET and q.get('ep') in ('1','2','3'),'未找到样片')
            ep=int(q['ep'])
            with txn() as c:
                p=gates.load(c,pilot_lock.TARGET)
                e=p['episodes'][ep-1]
                check(e['ep']==ep and len(e['clips'])==1 and ep in p.get('generationOnly',{}).get('scope',[]),'未登记原片')
                clip=e['clips'][0]
                check(clip.get('job') and clip['status'] in ('received','screened'),'原片尚未入库')
                sha=clip.get('qc',{}).get('sha256')
            media=DATA/'seasons'/pilot_lock.TARGET/f'ep{ep:02d}-1.mp4'
            check(sha and media.is_file() and media.resolve()==media and casting.digest(media)==sha,'原片校验失败')
            return stream(self,media)
        if path=='/producer-data':
            data=gates.state(sys.modules[__name__],q.get('id'))
            data['kit']=casting.kit(data['current'])
            return self.send(data)
        if path=='/character.png':
            return self.send(casting.sheet(q['id'],q['actor']).read_bytes(),'image/png')
        if path in ('/producer','/producer.js','/producer.css'):
            file,typ={'/producer':('web/producer.html','text/html'),'/producer.js':('web/producer.js','text/javascript'),
                      '/producer.css':('web/producer.css','text/css')}[path]
            return self.send((ROOT/file).read_bytes(),typ)
        if path in ('/','/app.js','/style.css','/review'):
            file,typ={'/':('index.html','text/html'),'/review':('review.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}[path]
            return self.send((ROOT/'web'/file).read_bytes(),typ)
        if path in ('/language','/tech','/market','/manual','/cinema','/integration','/ms-dialogue','/ms-stories'):
            from reading import document
            name={'/integration':'联动与审批','/ms-dialogue':'马来口语表演','/ms-stories':'马来剧选题','/cinema':'Cinema Studio 操作卡','/language':'三语对白研究','/tech':'技术实测','/market':'题材与付费验证','/manual':'使用说明'}[path]
            page=document(name,(ROOT/(name+'.md')).read_text(encoding='utf-8'))
            return self.send(page,'text/html')
        media=None
        with txn() as c:
            if path=='/list':
                fields=['id','title','stage','ep','demo','paused']
                return self.send([{k:p[k] for k in fields} for (data,) in c.execute('select data from shows order by updated desc') for p in [json.loads(data)]])
            if path=='/review.mp4':
                p=watch(c,q['token'])
                media=file_path(p,current_source(p,'cut')['file'])
            elif path in ('/project','/pack','/video','/archive','/prompts'):
                p=load(c,q['id'])
                if path=='/project':return self.send(view(p))
                if path=='/prompts':return self.send(pipeline.preview(p))
                if path=='/pack':return self.send(packet(p))
                if path=='/archive':return self.send(p)
                media=file_path(p,q['file'])
        if media:return stream(self,media)
        self.send_error(404)
    def handle_one(self,post):
        try:self.dispatch(post)
        except (BrokenPipeError,ConnectionResetError):pass
        except (ValueError,KeyError,TypeError,IndexError,AttributeError,FileNotFoundError) as e:self.send(dict(error=str(e)),status=400)
        except subprocess.SubprocessError:self.send(dict(error='视频无法解码，请核对 MP4 和 FFprobe'),status=400)
        except Exception:
            traceback.print_exc()
            self.send(dict(error='本地操作未完成，请查看运行窗口'),status=500)
    def do_GET(self):self.handle_one(False)
    def do_POST(self):self.handle_one(True)
def serve():
    init()
    port=int(os.environ.get('LAYAR_PORT','8768'))
    server=ThreadingHTTPServer(('127.0.0.1',port),Site)
    pipeline.recover(sys.modules[__name__])
    gates.recover(sys.modules[__name__])
    url='http://127.0.0.1:'+str(server.server_port)
    print('LAYAR MY • '+url+'  |  Ctrl+C 关闭',flush=True)
    if '--open' in sys.argv:threading.Timer(.5,webbrowser.open,args=[url]).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':serve()
