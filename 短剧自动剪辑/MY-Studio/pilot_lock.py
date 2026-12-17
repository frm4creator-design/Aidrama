"""Freeze an approved cast and a local screenplay without starting external jobs."""
import json, hashlib, re
from pathlib import Path
import casting, wardrobe
from pipeline import require

TARGET="aaaaaaaaaaaaaaaaaaaa"
ROOT=Path(__file__).resolve().parent
D=ROOT/'制片审阅'/TARGET/'群像版-v4'
FRAMING='常规人物镜头用七分身，从头顶拍到膝盖上方，从画面上沿到头顶或头巾最高点留画面高度的 20%，推近时也保持这一留白，双手和动作完整入画。人物沿画面横向走位，机位保持距离。仅在明确标注的情绪转折缓慢推近至腰上，随后回到七分身。道具线索可单独切入，避免贴脸。'
PDF=D/'output/pdf/示范故事-前三集审阅册.pdf'
BOOK=D/'前三集审阅.html'
COSTUMES=D/'跨周版-全季造型与剧情.html'
ZIP=D/'示范故事-前三集制作包.zip'
def fingerprint(d):
    return hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def read(f):return json.loads(f.read_text(encoding='utf8'))
def line(start,end):
    return f'{start:g}-{end:g}s'
def prompt(e,refs,shots):
    head=('30s 9:16 KL drama, 24fps. Fixed wardrobe and faces. '+', '.join(str(i+1)+' '+key.title() for i,key in enumerate(refs))+'. '+e['start']+'\nPeople: 35-40mm, head to just above knees (70% of body), hands visible. Keep the crown or top of hijab 20% of frame height below the top edge, even during a zoom. Keep camera back, no face close-ups. '
           +('No zoom or push-in.' if not any('zoom' in s for s in shots) else 'Zoom only as timed below.')
           +' Cut to details only as scripted.\nHard cuts. Klang Valley Malay. Only named speaker lip-syncs quoted words. Otherwise breath and foley only. No text, music, collage or extras.\n')
    timeline=[]
    for s in shots:
        note=s['video']
        if 'say' in s and s['say']['track']=='现场':
            a=s['say']
            note+=f' {a["who"]} at {line(a["a"],a["b"])} “{a["bm"]}”.'
        timeline.append(line(s['start'],s['end'])+' '+note)
    return head+'\n'.join(timeline)
def project_data(p):
    require(p['id']==TARGET and p['planned']==40 and p['d']==30 and p['n']==3 and p['pilot'] and not p['demo'],'非指定样片项目')
    k=casting.kit(p)
    require(k and len(k['actors'])==21 and len(k['episodes'])==40 and len(k['hashes'])==9,'角色资料不完整')
    require(p['direction']==k['direction'],'群像版已有新编辑，停止覆盖')
    for key,sha in k['hashes'].items():
        require(casting.digest(casting.sheet(TARGET,key))==sha,'定妆图发生变化')
    plan=read(D/'场次.json')
    require([x['ep'] for x in plan]==[1,2,3],'样片顺序有误')
    episodes=[]
    for e in plan:
        num=e['ep']
        refs=k['episodes'][num-1]['faces']
        require(refs==(['amal','rafi','imran'] if num==1 else ['amal','rafi']),'出镜表不符')
        end=0
        for s in e['shots']:
            require(s['start']==end<s['end'] and s['end']*24%1==0,'分镜缺口或错帧')
            end=s['end']
            actor=bool(re.fullmatch('[air][123]',s['art']))
            require(s.get('framing')==('thigh' if actor else 'insert'),'分镜缺少七分身或道具标注')
            require(('zoom' in s)==(s['id']=='3.7'),'未指定的推近镜头')
            if 'zoom' in s:
                z=s['zoom']
                require(s['start']<=z['start']<z['end']<=s['end'] and z['to']=='waist','推近范围无效')
            if 'say' in s:
                a=s['say']
                require(s['start']<=a['a']<a['b']<=end,'对白超出相应镜头')
                require(not re.search(r'[.?,!。？！，：:；;]',a['bm']+a['zh']),'字幕含标点')
                require((a['track']=='现场' and a['who'].lower() in refs) or
                    (a['track'],a['who'],num) in [('耳返','Imran',2),('对讲','Nora',3)],'发言角色错配')
        require(end==30 and len(e['shots'])==9,'单集须为 30 秒九镜')
        full=prompt(e,refs,e['shots'])
        for s in e['shots']:
            if s.get('say',{}).get('track') in ['耳返','对讲']:
                require(s['say']['bm'] not in full,'设备声音不得在视频中生成')
        e.update(refKeys=refs,prompt=full)
        episodes.append(dict(ep=num,hook=e['hook'],continuity=e['continuity'],endExclusive=720,clips=[
            dict(params=dict(model='seedance_2_5_flash',mode='omni_reference',duration=30,
                 resolution='480p',aspect_ratio='9:16',generate_audio=True,count=1,prompt=full),
                 fromFrame=0,sourceStart=0,durationInFrames=720,status='review')]))
    dress=wardrobe.validate(k['wardrobe'],40,dict(names={a['key']:a['name'] for a in k['actors']},faces=[e['faces'] for e in k['episodes']]))
    edition=dict(version=4,wardrobe=dress,chapters=k['chapters'],art=k['art'],framing=FRAMING,project=TARGET,plan='ensemble',direction=k['direction'],roles=k['actors'],
                 allEpisodes=k['episodes'],hashes=k['hashes'],pilot=plan)
    return edition,episodes
def freeze(db,expected):
    with db.txn() as c:
        import gates
        p=gates.load(c,TARGET)
        require(p['rev']==expected and p['gate']=='B' and not p['running'] and not p['episodes'] and not p['error']
                and not p.get('consent') and not p.get('pilotConsent') and not p.get('refs') and not p.get('casting',{}).get('ids'),
                '项目或订单状态已更新，不能覆盖')
        edition,episodes=project_data(p)
        digest=fingerprint(edition)
        require(fingerprint(read(D/'角色与剧本锁定清单.json'))==digest and all(f.is_file() for f in [BOOK,PDF,ZIP]),'审阅文件不完整')
        keys={a for e in edition['pilot'] for a in e['refKeys']}
        cast=casting.proposal(p,'ensemble',{key:edition['hashes'][key] for key in keys})
        cast['ids']={}
        p['story']=dict(p['story'],scope='21 人 · 9 出镜 / 6 声音 / 6 文字 · 直播间与后台')
        p.update(casting=cast,wardrobe=edition['wardrobe'],episodes=episodes,gate='C',progress='已锁群像版 · 三集待审 · 未询价',stop=False,
                 framing=FRAMING,localLock=dict(version=4,digest=digest,created=db.now(),hashes=edition['hashes'],state='review',
                                reviewFiles={f.name:casting.digest(f) for f in [BOOK,PDF,ZIP,COSTUMES]}))
        gates.event(db,p,'B · 本机锁定群像版 v4，21 人和 9 张定妆图，未授权新传输')
        gates.event(db,p,'C · 前三集审稿，27 镜，未询价、未授权生成')
        gates.put(db,c,p)
        return p
def verify(p):
    lock=p.get('localLock',{})
    edition,expected=project_data(p)
    require(p.get('wardrobe')==edition['wardrobe'],'人物换装计划已改变')
    require(p.get('framing')==edition['framing'],'人物构图设定已改变')
    require(lock.get('digest')==fingerprint(edition)==fingerprint(read(D/'角色与剧本锁定清单.json')),'锁定内容发生变化')
    require([e['clips'][0]['params']['prompt'] for e in p['episodes']]==[ep['prompt'] for ep in edition['pilot']],'提示词版本不符')
    return expected
def authorize(p,a):
    require(p['gate']=='C' and p.get('localLock',{}).get('state')=='review' and a.get('hash')==p['localLock']['digest']
            and not p.get('consent') and not p.get('stamp') and a.get('quoteOnly') is True,'请核对样片审阅版本')
    expected=verify(p)
    require(p['episodes']==expected,'样片单已修改')
    casting.bind(p,dict(edition='ensemble',hashes=p['casting']['hashes'],rights=a.get('rights'),
                        transferPictures=a.get('transferPictures')),p['direction'])
    p['localLock']['state']='quoting'
    p['gate']='B'
def attach(p):
    planned=verify(p)
    for ep,original in zip(p['episodes'],planned):
        refs,_=casting.for_episode(p,ep['ep'])
        s=ep['clips'][0]
        require(s['status'] in ('review','planned') and len(refs)==(3 if ep['ep']==1 else 2),'样片参考或状态异常')
        s.update(status='planned',params=dict(original['clips'][0]['params'],medias=[dict(role='image',value=r) for r in refs]))
def reset(p):
    _,episodes=project_data(p)
    verify(p)
    p.update(episodes=episodes,gate='C',progress='本机锁定 · 已撤回询价',error='',refs=[])
    for key in ['total','balance','stamp','quotedAt']:p.pop(key,None)
    p['casting'].pop('permittedHash',None)
    p['localLock']['state']='review'
