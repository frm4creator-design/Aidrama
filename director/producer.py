"""Offline executive producer. Reads plans, emits advice. No provider calls or spending."""
import argparse, json, math, re, sys, subprocess, os, shutil
from pathlib import Path
from collections import defaultdict
from story_logic import check_story
from dialogue_review import script_notes, pending_checks

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent / '短剧自动剪辑' / 'MY-Studio'
sys.path.insert(0, str(STUDIO))
from screening import scan

STAGES=['导演','剧本','美术与表演','成本','剪辑与声音','成片验收']
def seconds(n):
    if type(n) not in (float,int) or not math.isfinite(n) or n<0:
        raise ValueError('数值须非负且有限')
    return n

def prompts(p):
    out=[]
    for job in p['jobs']:
        t=0; steps=[]; refs=[]
        for r in p['shots']:
            if r['job']!=job['id']:continue
            length=(r['end']-r['start'])+(p['speed']-1)*r.get('sync',0)
            talk='Lips still. No voice. Add offscreen sound in post.'
            if r['voice']=='现场' and r['line']:
                talk=f"Only {r['speaker']} says “{r['line']}” in natural Malaysian Malay at normal speed, exact lip sync."
            framing = str(r.get('framing') or '').strip()
            camera = f" Camera: {framing}." if framing else ""
            steps.append(f"{t:.2f}–{t+length:.2f}s {r['action']} {r['expression']} {talk}{camera}")
            refs.append(r['asset'])
            t+=length
        out.append(dict(id=job['id'],seconds=job['seconds'],images=list(dict.fromkeys(refs)),
            setup=job['setup'],still=job['setup']+' '+p['visual']+' Natural skin and hands. Single portrait film still, no grid or text.',
            video='\n'.join([p['visual'],job['setup'],*steps,
                'Establish positions before changing angle. Cut on movement, gaze or a new decision. Keep the listener breathing and reacting after the reveal. Continuous live action through the first and last frames. Never freeze or loop frames. If a call comes in, show the physical phone lighting up and the recipient reacting, with a clear view of the screen for compositing. Keep screen direction and hand continuity. Keep the receiver upright at the ear, or screen up for speakerphone. Match grip, screen angle and eyeline across cuts. No subtitles, text, music or watermarks.'])))
    return out

def audit(p,video=None):
    issues=[]
    def add(stage,ref,reason,fix,level='修订'):
        issues.append(dict(stage=STAGES[stage],ref=ref,reason=reason,fix=fix,level=level))
    def pending(stage,ref,reason,fix):add(stage,ref,reason,fix,'待核')
    shots=p['shots']; duration=seconds(p['duration']); speed=seconds(p['speed'])
    if not shots or not 30<=duration<=40 or not 0<speed<=2:raise ValueError('检查片长、镜头和语速')
    continuity_errors, _ = check_story(p)
    for ref, reason in continuity_errors:
        add(1,ref,reason,'补一个看见或听见证据的动作，或将人物决定后移')
    if not p.get('goal') or not p.get('turn'):add(0,'意图','缺少目标或决定','写出谁想要什么，最后采取什么行动')
    if not p.get('ending') or '待定' in p.get('ending',''):add(0,'全季','结局未确定','先写女主如何解决核心矛盾')
    if seconds(p['hook'])>3 or not p.get('hookText'):add(1,'开头','前三秒缺冲突','将因果最明确的动作或拒绝提前')
    if not p.get('cliff'):add(1,'尾钩','没有下一集的问题','用已出现过的证据改变观众理解')
    if abs(speed-1.1)>.0001:add(4,'语速','目标偏离 1.10×','按 1.10 ÷ 已有语速处理现场声画，保留反应停顿')
    if p.get('subtitle')!='Classic':add(4,'字幕','字体偏离设定','马来文 Classic，白字深边，无标签')
    used=defaultdict(float); elapsed=0; paid=0; seen=set(); ids=set()
    for j in p['jobs']:
        k=j['id']; n=seconds(j['seconds'])
        if not k or k in seen or not isinstance(n,int) or not 4<=n<=30:raise ValueError('生成任务编号重复或片长不在 4–30 整秒')
        seen.add(k)
        if j['mode']=='cloud':paid+=seconds(j['quote'])
        elif j['mode'] not in ('reuse','local'):raise ValueError('未识别的来源')
        if j['mode']=='reuse' and not j.get('verified'):pending(2,k,'复用素材未核对','核对使用权、机位、服装及剧情日')
        if j['mode']=='local' and not j.get('verified'):pending(2,k,'本地模型未实测','先用非关键镜头测试，不自动转云端')
    for i,r in enumerate(shots):
        k=r['id']; a=seconds(r['start']); b=seconds(r['end']); d=b-a
        if k in ids or not k:raise ValueError('镜头编号不唯一')
        ids.add(k)
        if abs(a-elapsed)>1e-4 or d<=0:add(4,k,'时间线重叠、空隙或倒序','让入点与上一镜出点一致')
        if d<.7:pending(4,k,'短于 0.7 秒','确定观众能读清信息')
        if not r.get('action') or not r.get('transition'):add(0,k,'缺少动作或转场依据','写清上一镜的目光、动作或声音如何接到本镜')
        if not r.get('expression') and r.get('job'):add(2,k,'缺少表演节拍','标注目光、呼吸、手势的先后')
        if r.get('asset') not in {a['id'] for a in p['assets']}:pending(2,k,'无画面参考','绑定演员或环境参考')
        if r.get('job') and r['job'] not in seen:add(3,k,'镜头没有对应订单','核对素材来源，避免漏算')
        sync=seconds(r.get('sync',0))
        if sync>d or (sync and (r['voice']!='现场' or not r['line'])):add(4,k,'声画变速区段不匹配','设备声、旁白和停顿不改变画面速度')
        if r['voice']=='现场' and (not r.get('speaker') or not sync or not r['line']):add(1,k,'现场对白缺少说话人或时长','指定唯一说话人及对嘴区段')
        if r['line'] and (r['voice'] not in ['现场','OS','设备'] or not r['speaker']):add(1,k,'声源未标注','指定画内、设备或画外声')
        if re.search(r'[\u4e00-\u9fff.,!?;:。！？，：]',r['line']):add(4,k,'字幕含标点、标签或中文','只保留马来语口语文本')
        if r['line'] and len(r['line'].split())>3.5*(sync or d):pending(1,k,'台词可能过密','按 1.10× 试读，先删冗词再调整镜长')
        for reason,fix in script_notes(r):pending(1,k,reason,fix)
        if r['job']:used[r['job']]+=d+(speed-1)*sync
        elif not r.get('insertVerified'):pending(2,k,'插镜尚未核实来源','确认可用时长和使用权，需新生成时补入预算')
        elapsed=b
    if abs(elapsed-duration)>1e-4:add(4,'片长','镜头总长偏离成片目标','补足叙事信息或去掉冗余，不做整片变速')
    for j in p['jobs']:
        if used[j['id']]<=0 or used[j['id']]>j['seconds']+0.001:
            add(3,j['id'],'镜头未用或变速后原片不足','调整源片分配并重新询价')
    budget=p['budget']; n=seconds(budget['episodes']); done=seconds(budget.get('done',0))
    if not 0<=done<n or int(n)!=n or int(done)!=done:raise ValueError('集数无效')
    billed=seconds(budget['spent']); reserved=seconds(budget.get('pending',0))
    projected=billed+reserved+(n-done)*paid
    total=projected*(1+seconds(budget['reserve']))
    cap=seconds(budget['cap'])
    if total>cap:add(3,'预算',f'含返工预计 {total:.2f} 超过上限 {cap}','复用环境和证据镜头，保住关键演员反应')
    if p.get('editorStale'):pending(1,'改稿','主编意见来自旧稿','请按当前版本重新盲读')
    if paid and not p.get('evidence',{}).get('cost'):pending(3,'下单','仅有规划价，脚本无付款权限','用实际参考及提示词复价，核对范围和金额，再由制片人决定')
    for stage,label,key,fix in [
      (0,'导演','director','确认设定、动机和结局'),(1,'剧本','script','真人试读，核对跨集知识、因果和台词'),
      (2,'参考','cast','核对脸、服装、空间轴线、授权及主角至少三套造型'),
      (2,'表演','performance','看片核对视线、七分身、20% 留白和微表情'),
      (4,'精剪','mix','校对音画口型、现场与 OS 分轨、字幕安全区以及音乐响度'),
      (5,'独立复核','audience','盲审者复述因果、选出最想继续看的地方，并表明是否愿意付费'),
      (5,'交付','signoff','完整观看、静音观看、只听声音后核对发行授权和最终文件')]:
        if not str(p.get('evidence',{}).get(key,'')).strip():pending(stage,label,'缺少验收记录',fix)
    qc=None
    if video:
        qc=scan(Path(video),duration)
        for note in qc['errors']:add(5,'文件',note,'核实导出规格和剪辑点')
        for note in qc['notes']:pending(5,'文件',note,'人工回看对应位置')
        for ref,reason,fix in pending_checks(p,qc['sha256']):pending(5,ref,reason,fix)
        if p.get('verifiedHash')!=qc['sha256']:pending(5,'版本','此文件未绑定签收记录','核对当前文件指纹，旧版签收不能沿用')
    else:pending(5,'文件','尚未提交成片','导出后检查片长、音画、黑场、定格、帧率与峰值')
    return dict(issues=issues,stages=STAGES,cost=dict(episode=paid,base=round(projected,2),reserve=round(total-projected,2),total=round(total,2),limit=cap),qc=qc,canSpend=False,
        status='修订' if any(x['level']=='修订' for x in issues) else ('待核' if issues else '已检查'))
def advise(p):
    import pipeline as ai
    spec=ai.obj(summary=ai.STR,notes=dict(type='array',items=ai.obj(shot=ai.STR,evidence=ai.STR,change=ai.STR)))
    data={k:p[k] for k in ('goal','turn','ending','cliff','shots','visual')}
    return ai.invoke(dict(text=ai.HEADER+'\n你是执行制片人。按镜号说明观众何时能看懂开场、人物动机、前世今生区分、马来语和动作承接。给一处省钱替代及一处不能省的表演。仅审文本，别宣称看片。\n'+json.dumps(data,ensure_ascii=False),schema=spec))
def markdown(p,r):
    c=r['cost']
    lines=[f"# {p['title']} · 制片复核",f"**{r['status']}**　单集规划 {c['episode']} credits · 全季同配比 {c['base']} · 含预留 {c['total']} / {c['limit']}",
        '只做检查，不生成或授权扣费。','## 导演提示',p['goal'],p['turn'],p['cliff']]
    for stage in STAGES:
        lines+=['## '+stage]+[f"- **{x['level']}** {x['ref']}　{x['reason']}。{x['fix']}。" for x in r['issues'] if x['stage']==stage]
    if r.get('qc'):lines+=['文件 SHA-256　'+r['qc']['sha256']]
    return '\n\n'.join(lines)+'\n'
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('plan',type=Path)
    parser.add_argument('--video',type=Path)
    parser.add_argument('--ask-codex',action='store_true',help='send script text to signed-in Codex for optional editorial review')
    parser.add_argument('--strict',action='store_true')
    a=parser.parse_args()
    p=json.loads(a.plan.read_text());r=audit(p,a.video)
    print(markdown(p,r))
    if a.ask_codex:print(json.dumps(advise(p),ensure_ascii=False,indent=2))
    if a.strict and r['status']!='已检查':sys.exit(2)
