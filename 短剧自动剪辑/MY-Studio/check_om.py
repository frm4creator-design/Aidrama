"""Offline precision probe. Run with Python 3.10+, OpenMontage modules and ffmpeg on PATH. No production files."""
import os, sys, json, subprocess, wave, array
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from tools.video.video_compose import VideoCompose
from tools.audio.audio_mixer import AudioMixer
def call(cmd):
    return subprocess.check_output(list(map(str,cmd)))
def ff(*args):
    return call(['ffmpeg','-nostdin','-loglevel','error','-y',*args])
def run(tool, arg):
    result=tool.execute(arg)
    if not result.success:
        raise RuntimeError(result.error)
def main():
    out=Path(sys.argv[2]).resolve()
    out.mkdir(exist_ok=False,parents=True)
    if len(sys.argv)==4:
        font_path=Path(sys.argv[3]).resolve(strict=True)
    os.chdir(out)
    engine=VideoCompose()
    if len(sys.argv)==4:
        from om24 import Picture24
        engine=Picture24()
        Path('fonts').mkdir()
        Path('fonts/Heavy.otf').symlink_to(font_path)
    long_test=os.environ.get('TEST30')=='1'
    lengths=[44,39,52,57,45,37,36,70,54,60,52,47,61,66] if long_test else [29,41,26]
    cuts=[]
    markers=[sum(lengths[:i]) for i in range(1,len(lengths))]
    for i,(color,n) in enumerate(zip(['0x133452','0x773C27','0x245037']*5,lengths)):
        src=str(Path(f'clip{i}.mp4').resolve())
        ff('-f','lavfi','-i',f'color=c={color}:s=480x854:r=24:d=4','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t',4,'-c:v','libx264','-c:a','aac',src)
        cuts.append({'source':src,'in_seconds':4/24,'out_seconds':(4+n)/24,'speed':1})
    ff('-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t',sum(lengths)/24,'bed.wav')
    ff('-f','lavfi','-i','sine=frequency=660:sample_rate=48000:duration=0.035','-ac',2,'tap.wav')
    tracks=[dict(path='bed.wav',role='music',volume=0.2)]
    tracks.extend(dict(path='tap.wav',role='sfx',start_seconds=t/24,volume=0.6) for t in markers)
    mix=dict(operation='mix',tracks=tracks,output_path='mix.wav',normalize=False)
    run(AudioMixer(),mix)
    Path('lines.ass').write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 480
PlayResY: 854
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Source Han Sans CN Heavy,32,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,2,12,12,132,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.10,0:00:01.10,Default,,0,0,0,,等下先
Dialogue: 0,0:00:01.25,0:00:02.80,Default,,0,0,0,,别开门
Dialogue: 0,0:00:03.00,0:00:03.90,Default,,0,0,0,,你听
""",encoding='utf-8')
    cfg=dict(operation='compose',edit_decisions=dict(cuts=cuts,metadata={'compose_target':{'width':480,'height':854,'fit':'pad'}}),output_path=str(out/'test.mp4'),audio_path='mix.wav',subtitle_path='lines.ass',subtitle_style=dict(font='Source Han Sans CN Heavy',font_size=32,outline_width=2,margin_v=132))
    (out/'inputs.json').write_text(json.dumps([mix,cfg],indent=2))
    run(engine,cfg)
    info=json.loads(call(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,duration,r_frame_rate,avg_frame_rate,nb_frames:frame=best_effort_timestamp_time','-of','json','test.mp4']))
    ts=[float(a['best_effort_timestamp_time']) for a in info['frames']]
    rgb=ff('-i','test.mp4','-vf','crop=64:64:16:16,scale=1:1','-vsync',0,'-pix_fmt','rgb24','-f','rawvideo','-')
    colors=[max(range(3),key=rgb[i:i+3].__getitem__) for i in range(0,len(rgb),3)]
    assert len(colors)==len(ts) and set(colors)=={0,1,2}
    change=[i for i in range(1,len(colors)) if colors[i]!=colors[i-1]]
    samples=array.array('h',ff('-i','test.mp4','-vn','-ac',1,'-ar',48000,'-f','s16le','-'))
    taps=[i/48000 for i,v in enumerate(samples) if abs(v)>600 and i>=2400 and not any(abs(a)>600 for a in samples[i-2400:i])]
    assert len(change)==len(taps)==len(markers)
    result={'video':info['streams'][0],'cut_frames_0_based':change,'expected_seconds':[t/24 for t in markers],'actual_seconds':[ts[i] for i in change],'audio_seconds':taps,'sound_minus_cut_ms':[round(1000*(taps[j]-ts[i]),2) for j,i in enumerate(change)]}
    print(json.dumps(result,indent=2))
    if len(sys.argv)==4:
        assert result["cut_frames_0_based"]==markers
        assert int(info['streams'][0]['nb_frames'])==sum(lengths)
        assert max(map(abs,result['sound_minus_cut_ms']))<24
        assert 'SourceHanSansCN-Heavy' in Path('font-check.txt').read_text()
    Path('measured.json').write_text(json.dumps(result,indent=2))
    ff('-i','test.mp4','-vf','fps=3,crop=480:160:0:610,scale=300:100,tile=3x4','-frames:v',1,'proof.jpg')
if __name__=='__main__':
    main()
