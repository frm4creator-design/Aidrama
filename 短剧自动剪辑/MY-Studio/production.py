"""One season is a sequential queue. Every paid call is fenced by a persisted approval."""
import hashlib, json, math, re, time, urllib.request, urllib.parse, uuid
from pathlib import Path
import pipeline as ai, chatcut_link as cc, video_link as hf, screening, casting, wardrobe
from msmy import dialogue_guide
from pipeline import STR, NUM, obj, require
ROOT=Path(__file__).resolve().parent
GUIDE=dialogue_guide({"brief":"巴生谷 马来语"})
INFO=obj(bible=STR,arc=STR,look=STR,wardrobe=wardrobe.SCHEMA)
EP=obj(ep=NUM,hook=STR,continuity=STR,segments={"type":"array","items":obj(
    seconds=NUM,action=STR,dialogue=STR,sound=STR)})
def task(rule,data,schema):
    return dict(text=ai.HEADER+'\n'+rule+'\n'+GUIDE+'\n'+json.dumps(data,ensure_ascii=False),schema=schema)
def direct(p):
    if p['demo']:
        return dict(bible='无演员、无对白，仅验证校准片。',arc='从首帧到 30 秒核对提示音和色块。',look='480 × 854 · 24 fps · 色块')
    result=ai.invoke(task(
        '为给定马来西亚短剧写全季导演手册。bible 锁定成年角色、关系、外貌、说话习惯及不能提前知道的秘密。'
        'arc 按指定集数规划每集一句戏剧冲突和因果，保留指定收尾，写明首个付费悬念。'
        'look 写人物名、稳定脸部锚点、道具、空间和灯光，不超过 350 字。服装按日期和场景单列。'+wardrobe.RULE,
        dict(story=p['story'],episodes=p['planned'],seconds=p['d']),INFO))
    p['wardrobe']=wardrobe.validate(result.pop('wardrobe',None),p['planned'])
    return result
def split(d):
    return [d] if d<=30 else [d- max(d-30,4),max(d-30,4)]
def write_batch(p):
    start=len(p['episodes'])+1
    expected=list(range(start,min(p['n']+1,start+4)))
    times=split(p['d'])
    if p['demo']:
        return [dict(ep=1,hook='色块和提示音',continuity='离线演练结束',segments=[
            dict(seconds=30,action='全片校准',dialogue='无人说话',sound='提示音')])]
    data=dict(story=p['story'],director=p['direction'],episodes=expected,seasonLength=p['planned'],
              secondsPerClip=times,previous=[e['continuity'] for e in p['episodes']])
    if p.get('framing'):data['framing']=p['framing']
    if p.get('wardrobe'):
        data['costumeByEpisode']={ep:wardrobe.cue(p['wardrobe'],ep) for ep in expected}
    if p.get('casting'):
        cast=p['casting']
        data['onlyVisible']={ep:[cast['names'][k] for k in cast['faces'][ep-1]] for ep in expected}
    rows=ai.invoke(task(
        '对白基准1.10倍且保留音高。写明目光、嘴角和手势的顺序。转场标注视线、动作接点或声音先入。总导演整合编剧、美术、摄影表演、剪辑声音四组。按 episodes 逐集，给出首 3 秒钩子 hook 和事后连续性记录 continuity。'
        '按 costumeByEpisode 中的剧情日和场景设计转场，服装由系统按表加入，动作不得重复描述或擅自改服装。'
        '若提供 onlyVisible，每集仅这些演员露脸，电话和文字角色不得上镜。'
        '每集 segments 严格按 secondsPerClip 一项一个视频段，seconds 等于对应时长。每段单独从 0 秒写到结尾。'
        '若有 framing，遵守人物取景要求。仅在关键情绪转折标明变焦的起止秒数及景别，普通对白保持距离。'
        'action 用时间码写真实机位、走位、演员动作、微表情、衣着、道具位置、因果和切点。'
        'dialogue 写带时间码的原语对白，标说话人，区分现场、OS 与电话声，未说话者闭嘴。sound 写音效与留白。'
        '每段合计不超过 1100 字。结局前留悬念，最后一集收束。自检人物信息边界和轴线再交付。',data,
        obj(rows={"type":"array","items":EP})))['rows']
    require([e['ep'] for e in rows]==expected,'剧本集序缺漏，请重试本批')
    for e in rows:
        require([s['seconds'] for s in e['segments']]==times,'分段与目标片长不一致')
        for val in [e['hook'],e['continuity']]+[x[k] for x in e['segments'] for k in ('action','dialogue','sound')]:
            ai.valid_text(val)
    return rows
def stage(p,rows):
    for e in rows:
        e['clips']=[]
        refs,legend=casting.for_episode(p,e['ep'])
        offset=0
        dress=''
        if p.get('wardrobe'):
            e['costume']=p['wardrobe']['schedule'][e['ep']-1]
            dress='\n参考图锁脸，服装按本场。'+wardrobe.cue(p['wardrobe'],e['ep'])
        for i,s in enumerate(e.pop('segments')):
            prompt=('马来西亚真人竖屏短剧。锁定造型与空间 '+p['direction']['look']+
                    (legend or ('。按参考图编号保持角色外貌和服装。' if refs else ''))+
                    dress+('\n'+p['framing'] if p.get('framing') else '')+
                    (' 开场 '+e['hook'] if not i else ' 承接上段。')+
                    '\n'+s['action']+'\n'+s['dialogue']+'\n'+s['sound']+
                    '\n口型只跟现场开口人，画外音时无人对嘴。保留同期声，不烧录字幕或标记。')
            params=dict(model='seedance_2_5_flash',mode='t2v',resolution='480p',aspect_ratio='9:16',
                        duration=s['seconds'],generate_audio=True,count=1,prompt=prompt)
            if refs:
                params.update(mode='omni_reference',medias=[dict(role='image',value=r) for r in refs])
            e['clips'].append(dict(params=params,fromFrame=offset,durationInFrames=s['seconds']*24,
                                   sourceStart=0,status='planned'))
            offset+=s['seconds']*24
        e['endExclusive']=offset
        p['episodes'].append(e)
def jobs(p):
    return [s for e in p['episodes'] for s in e['clips']]
def stamp(p):
    data=[p['id'],p['refs'],p['cap'],p['n'],p['d'],p['direction'],
          [[s['params'],s['fee'],s['fromFrame'],s['durationInFrames'],s['sourceStart']] for s in jobs(p)]]
    if p.get('wardrobe'):data.append(p['wardrobe'])
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
def quote(p,save):
    if p['demo']:
        jobs(p)[0].update(fee=0)
        p.update(balance=None)
    else:
        with cc.editor() as c:
            for i,s in enumerate(jobs(p)):
                if 'fee' not in s:
                    s['fee'],ref=hf.estimate(c,s['params'])
                    if not ref:
                        del s['fee']
                        raise ValueError('报价缺少绑定引用')
                    save('询价 %s / %s'%(i+1,len(jobs(p))))
            p['balance']=hf.request(c,'balance',{})['credits']
    total=round(sum(s['fee'] for s in jobs(p)),4)
    require(0<=total<=p['cap'],'整季报价超上限，需回到方案调整')
    p.update(total=round(total-p.get('prior',0),4),stamp=stamp(p),quotedAt=time.time())
def ready(p):
    require(p['n']==len(p['episodes']) and len(jobs(p))==p['n']*len(split(p['d'])),'季计划不完整')
    prior=p.get('prior',0)
    require(not prior or (all(e.get('verified') for e in p['episodes'][:3]) and
            round(sum(s['fee'] for e in p['episodes'][:3] for s in e['clips']),4)==prior),'样片账单不一致')
    require(p['stamp']==stamp(p) and p['total']==round(round(sum(s['fee'] for s in jobs(p)),4)-prior,4)
            and 0<=p['total']<=p['cap']-prior,'报价内容变化，需重审')
def guard(p):
    ready(p)
    require(not p['demo'] and p['consent']==dict(hash=p['stamp'],credits=p['total'],upload=True,vision=True),
            '未确认本季费用、传输和审片范围')
def order(p,c,s,save):
    guard(p)
    require(s['status']=='planned' and any(x is s for x in jobs(p)),'禁止重复或计划外提交')
    fee,ref=hf.estimate(c,s['params'])
    require(ref and fee==s['fee'],'最新报价变化，未提交这条')
    require(hf.request(c,'balance',{})['credits']>=fee,'剩余积分不足')
    s.update(status='submitting',started=time.time())
    save('正在提交已授权订单')
    result=hf.request(c,'generate_video',dict(params={'ref':ref}))
    items=result.get('results',[])
    require(len(items)==1 and items[0].get('id'),'回执不完整，先核对账户记录，禁止自动重发')
    job=items[0]
    s.update(job=str(uuid.UUID(job['id'])),status='pending',payment=job.get('payment'),adjusted=bool(result.get('adjustments')))
    save('已登记任务号')
    require(not result.get('adjustments') and (job.get('payment') or {}).get('credits')==fee,
            '实际账单或参数需核对，已暂停后续订单')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def fetch(url,dest):
    u=urllib.parse.urlsplit(url)
    require(u.scheme=='https' and u.hostname in ('d8j0ntlcm91z4.cloudfront.net','cdn.higgsfield.ai')
            and not u.username and not u.password and u.port in (None,443),'回片地址待核实，已保留任务号')
    tmp=dest.with_suffix('.part')
    with urllib.request.build_opener(NoRedirect).open(url,timeout=100) as response,tmp.open('wb') as f:
        while block:=response.read(262144):
            f.write(block)
            require(f.tell()<=400*1024**2,'回片过大')
    tmp.replace(dest)
def wait_job(c,s,f,save):
    for _ in range(220):
        row=hf.request(c,'jobs_wait',dict(timeout_seconds=15,jobs=[dict(index=1,job_id=s['job'])]))['jobs'][0]
        require(row.get('job_id',s['job'])==s['job'],'任务号不符')
        if row['status']=='completed':
            fetch(row['result_url'],f)
            s.update(status='received',received=time.time())
            save('已收到原片')
            return
        require(row['status'] not in ('failed','canceled','nsfw','ip_detected','submission_failed','error'),
                '上游任务终止，请核对该任务实际扣款')
        time.sleep(2)
    raise ValueError('等待超过一小时，已保留任务号')
def screen(s,f):
    s['qc']=screening.scan(f,s['params']['duration'])
    require(not s['qc']['errors'],'技术审片拦截，请核对原片')
    require(s['qc']['seconds']+1/48>=s['params']['duration'],'原片不足剪辑单时长')
    if f.name!='calibration.mp4':
        picture=f.with_suffix('.jpg')
        screening.contact(f,picture)
        s['review']=ai.invoke(task('独立审片员。图为原片每秒一帧，自左至右再换行，忽略尾部补齐的黑格。'
          '只按可见证据写 observed，核对行动顺序、脸和服装漂移、肢体错误、空间连续性、开场钩子。'
          '核对本场服装编号对应的颜色、款式、配饰和换装时机，不可误把旧照服装当成现场。'
          '若脚本要求七分身，核对常规镜头是否拍到膝上、双手是否可见。按脚本核查头顶至画面上沿的留白，含头巾最高点，记录未指定的贴脸与推近。道具插入和指定变焦除外。'
          'issues 标秒数给修复建议。不得推断声音、口型同步或与真实观众的反应。明确严重错误 blocking 才为真。',
          {'script':s['params']['prompt']},obj(observed=STR,issues=STR,blocking={'type':'boolean'})),evidence=picture)
        require(s['review']['blocking'] is False,'抽帧审片发现明显问题，已停止下单')
    s['status']='screened'
def check_cut(text,e,assets):
    rows=re.findall(r'\[(\d+),(\d+)\) video [^\n]*? asset ([a-f0-9-]+) src \[([\d.]+),',text)
    require('| %df '%e['endExclusive'] in text and len(rows)==len(e['clips'])==len(assets),'ChatCut 时长或条目数不一致')
    for (a,b,aid,src),clip,asset in zip(rows,e['clips'],assets):
        require((int(a),int(b)-int(a))==(clip['fromFrame'],clip['durationInFrames']) and
            asset.replace('-','').startswith(aid.replace('-','')) and abs(float(src)*24-clip['sourceStart'])<.02,
            'ChatCut 素材或切点不符')
def edit(p,c,e,files,save):
    guard(p)
    require(all(s['status']=='screened' and s['qc']['sha256']==screening.digest(f)
                for f,s in zip(files,e['clips'])),'未审片或原片变化')
    name='LAYAR '+p['id']+' EP%02d'%e['ep']
    info,t=cc.checked_target(c,name,create=True)
    e['editor']=info['url']
    def timeline():return c.call('preview_timeline',timelineId=t,views=['timeline'])['text']
    assets=e.get('assets')
    if not assets:
        require(c.call('browse_assets',limit=10).get('total')==0 and 'showing 0 of 0 entries' in timeline(),'非空工程，禁止重传')
        e['assets']=assets=cc.upload(c,t,files)
        save('已登记 ChatCut 素材')
    for _ in range(20):
        rows=c.call('browse_assets',limit=10)['assets']
        if all(any(a['status']=='ready' and full.replace('-','').startswith(a['id'].replace('-','')) for a in rows)
               for full in assets):break
        time.sleep(3)
    else:raise ValueError('ChatCut 素材仍在处理中')
    if 'showing 0 of 0 entries' in timeline():
        cc.assemble(c,t,e,assets,name.replace(' ','-')+'-v1')
    check_cut(timeline(),e,assets)
    require(e['editor'],'缺少可回看的编辑器链接')
    e.update(verified=True,verifiedAt=time.time())
def produce(p,root,save):
    if p['demo']:
        screen(jobs(p)[0],ROOT/'calibration.mp4')
        return
    guard(p)
    root.mkdir(exist_ok=True,parents=True)
    with cc.editor() as c:
        remaining=sum(s['fee'] for s in jobs(p) if s['status']=='planned')
        require(hf.request(c,'balance',{})['credits']>=remaining,'余额不足本批预算，未新增订单')
        for e in p['episodes']:
            if e.get('verified'):continue
            files=[]
            for ix,s in enumerate(e['clips']):
                f=root/('ep%02d-%d.mp4'%(e['ep'],ix+1))
                files.append(f)
                save('第 %s 集 · 第 %s 段'%(e['ep'],ix+1))
                if s['status']=='planned':order(p,c,s,save)
                if s['status']=='pending':wait_job(c,s,f,save)
                if s['status']=='received':
                    screen(s,f)
                    save('原片审片完成')
                require(s['status']=='screened','任务状态未知，先对账')
            edit(p,c,e,files,save)
            save('第 %s 集 · 已回读工程'%e['ep'])
