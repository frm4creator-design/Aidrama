"""Offline screening. Report signal and edit evidence separately from human judgement."""
import hashlib, math, re, subprocess, json, os, shutil
from pathlib import Path
from fractions import Fraction
from datetime import datetime
ROOT=Path(__file__).resolve().parent

def binary(n):
    f=ROOT.parent/".bin"/n
    return str(f) if f.exists() else shutil.which(n)
def digest(f):
    h=hashlib.sha256()
    with Path(f).open('rb') as src:
        for chunk in iter(lambda:src.read(524288),b''):h.update(chunk)
    return h.hexdigest()
def run(name,args):
    r=subprocess.run([binary(name),*args],capture_output=True,timeout=95)
    if r.returncode:raise ValueError('媒体无法完整解码或文件已损坏')
    return r.stdout,r.stderr.decode(errors="replace")
def scan(source,seconds,marks=None):
    f=Path(source).resolve(strict=True)
    if not 1<=seconds<=45 or f.stat().st_size>400*1024**2:raise ValueError('审片文件或目标时长超出范围')
    src=['-protocol_whitelist','file,pipe','-f','mov','-i',str(f)]
    raw,_=run('ffprobe',['-v','error','-show_streams','-show_format','-of','json',*src])
    data=json.loads(raw);streams=data["streams"]
    v=next((s for s in streams if s['codec_type']=='video'),None)
    a=next((s for s in streams if s['codec_type']=='audio'),None)
    if not v:raise ValueError('缺少视频流')
    ratio=v['width']/v['height'];length=float(v.get("duration") or data['format']['duration'])
    rate=float(Fraction(v['avg_frame_rate']))
    if length>60 or not 0<rate<=120 or v["width"]*v["height"]>12000000:raise ValueError('视频规格不在单集检查范围')
    errors=[];notes=[]
    if abs(ratio-9/16)>.012:errors.append("不是 9:16 竖屏")
    if v["width"]<480 or v["height"]<850:errors.append("画面低于 480p 目标")
    if abs(length-seconds)>.26:errors.append("片长偏离目标超过 0.25 秒")
    if abs(rate-24)>.03:notes.append("帧率非 24 fps，按原片时间核对")
    raw,diag=run('ffmpeg',['-nostdin','-loglevel','info','-xerror',*src,'-an','-t','48','-vf',
        'blackdetect=d=0.24:pix_th=0.08,freezedetect=n=-60dB:d=0.20,scale=27:48:flags=area',
        '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'])
    size=27*48*3;count=len(raw)//size
    if not count or abs(count-length*rate)>1.1:errors.append("解码帧数与时长不一致")
    blacks=re.findall(r'black_start:([\d.]+) black_end:([\d.]+)',diag)
    freezes=re.findall(r'freeze_start:\s*([\d.]+)',diag)
    for x,y in blacks:
        (errors if float(x)<.1 or float(y)>length-.12 else notes).append("黑场 "+x+"–"+y+" 秒")
    for t in freezes:notes.append("低运动 "+t+" 秒起，复看手势、呼吸与屏幕变化")
    hashes,_=run('ffmpeg',['-nostdin','-v','error','-xerror',*src,'-map','0:v:0','-t','48',
                         '-fps_mode','passthrough','-f','framemd5','-'])
    ids=[line.rsplit(b',',1)[-1].strip() for line in hashes.splitlines() if line and not line.startswith(b'#')]
    if len(ids)!=count:errors.append('原画逐帧校验数量不符')
    repeated=[i for i in range(1,len(ids)) if ids[i]==ids[i-1]]
    if repeated:errors.append(f'相邻重复画面 {len(repeated)} 对，首次在第 {repeated[0]+1} 帧')
    changes=[]
    for i in range(1,count):
        pos=size*i
        left=raw[pos-size:pos:9];right=raw[pos:pos+size:9]
        changes.append(sum(abs(x-y) for x,y in zip(left,right))/len(left))
    cuts=[i+1 for i,z in enumerate(changes) if z>=17 and z==max(changes[max(0,i-2):i+3])]
    if changes and max(changes)<.1:errors.append("全片无画面变化")
    if marks is not None:
        for m in marks:
            if not any(abs(i-m)<=1 for i in cuts):notes.append(f"第 {m} 帧未检测到明显切换")
    if sum(y-x<.7*rate for x,y in zip([0]+cuts,cuts+[count]))>=3:notes.append("多处疑似碎切，核对动作连贯")
    if changes and max(changes[:int(3*rate)])<.9:notes.append("开头 3 秒画面变化较小，请检查钩子")
    levels={}
    if not a:errors.append("没有音轨")
    else:
        al=float(a.get('duration',0));delay=float(a.get('start_time',0))-float(v.get('start_time',0))
        levels.update(seconds=round(al,4),offsetMs=round(delay*1000,1),endDiffMs=round((delay+al-length)*1000,1))
        if abs(al-length+delay)>.08 or abs(delay)>.08:errors.append("音画时间边界偏差超过 80 毫秒")
        _,ad=run("ffmpeg",['-nostdin','-hide_banner','-xerror',*src,'-t','48','-vn','-af',
            'silencedetect=n=-50dB:d=1.5,ebur128=peak=true','-f','null','-'])
        for k,pat in [('lufs',r'I:\s*(-?[\d.]+) LUFS'),('peak',r'Peak:\s*(-?[\d.]+) dBFS')]:
            vals=re.findall(pat,ad)
            if vals:levels[k]=float(vals[-1])
        if levels.get('lufs',-100)<-55:errors.append('没有可辨识的音频信号')
        elif abs(levels['lufs']+15.5)>4:notes.append("响度偏离参考值 -15.5 LUFS，请试听")
        if levels.get('peak',-100)>-1:notes.append("真峰值高于 -1 dBTP")
        for t in re.findall(r'silence_start:\s*([\d.]+)',ad)[:6]:notes.append("长静音 "+t+" 秒起")
    return dict(file=f.name,sha256=digest(f),at=datetime.now().astimezone().isoformat(timespec='seconds'),
            width=v['width'],height=v['height'],seconds=round(length,4),frames=count,fps=round(rate,4),cuts=cuts[:80],
            adjacentIdentical=len(repeated),audio=levels,errors=errors,notes=notes,verdict="拦截" if errors else "需关注" if notes else "技术项通过",
            unverified=["演员身份与微表情","嘴型和画外音归属","对白语义与当地口音","观众付费意愿"])
def contact(f,out):
    run("ffmpeg",["-v","error","-nostdin","-y","-protocol_whitelist","file,pipe","-f","mov","-i",str(f),"-an",
        "-vf","fps=1,scale=180:-2,tile=6x8:padding=1:margin=0","-frames:v","1",str(out)])
