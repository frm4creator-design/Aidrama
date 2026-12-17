"""Create synthetic only, local-only test fixtures without a provider or a network."""
import json, subprocess, zlib, struct, binascii, shutil
from pathlib import Path
import pilot_lock as lock, casting
from pilot_lock import ROOT, TARGET, D
def dump(f,obj):
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def png(file,i):
    def chunk(k,d):
        return struct.pack('>I',len(d))+k+d+struct.pack('>I',binascii.crc32(k+d))
    file.parent.mkdir(exist_ok=True,parents=True)
    rows=b''.join(b'\0'+bytes([30+i,60+i,92])*1536 for _ in range(1024))
    file.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',1536,1024,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))
    return casting.digest(file)
def build():
    import pilot_book as pb
    from costume_book import COSTUME_DIR as closet
    if TARGET!='a'*20:raise RuntimeError('Only the synthetic project can be prepared')
    base=casting.folder(TARGET)
    keys=['amal','rafi','imran','su','dan','min','wai','hui','lim']
    cast=[dict(key=k,name=k.title(),type=t,role='测试演员',age=30,beat='停顿后再回应',appear='示例') for t,group in [('出镜',keys),('声音',['voice'+chr(97+j) for j in range(6)]),('文字',['text'+chr(97+j) for j in range(6)])] for k in group]
    hashes={k:png(base/(k+'.png'),i) for i,k in enumerate(keys)}
    people=[dict(name=a['name'],lead=i<2,looks=[dict(code=key[0].upper()+f'{j:02d}',clothes='试装 '+str(j)) for j in range(1,7 if i<2 else 4)]) for i,(key,a) in enumerate(zip(keys,cast))]
    days=[1,6,11,15,18,22,25,30,33,40]
    chapters=[dict(first=n,title=f'第 {j+1} 场',day=f'D{j+1}') for j,n in enumerate(days)]
    rows=[]; episodes=[]
    for ep in range(1,41):
        faces={1:keys[:3],2:keys[:2],3:keys[:2],4:keys[2:0:-1],30:['su','amal'],40:['amal']}.get(ep,['amal','rafi',keys[2+(ep%7)]])
        day=sum(x<=ep for x in days)
        style=1 if day<3 else 3 if day<6 or ep==40 else 4
        wear=[k[0].upper()+f'{style if k in keys[:2] else (3 if ep==30 else 1):02d}' for k in faces]
        rows.append(dict(ep=ep,day=f'D{day}',wear=wear,scene='排练室',change='换日' if ep in days else '',detail='固定位置'))
        episodes.append(dict(ep=ep,faces=faces,text=f'排练 {ep}'))
    direction=dict(look='走廊',bible='测试用角色',arc='第 1 次排练')
    dump(base/'cast.json',cast);dump(base/'episodes.json',episodes)
    dump(base/'kit.json',dict(planned=40,seconds=30,story='08',hashes=hashes,originalFaces=keys[:2],originalDirection=dict(direction,arc='试音'),direction=direction))
    art={name:png(closet/name,20+i) for i,name in enumerate(['A01-A03.png','A04-A06.png','R01-R03.png','R04-R06.png'])}
    dump(closet/'全季换装.json',dict(actors=cast,episodes=episodes,direction=direction,wardrobe=dict(people=people,schedule=rows),art=art,chapters=chapters))
    dump(closet/'试装图提示词.json',[])
    sets=[dict(file=f'set{i}.png',name='排练室',note='色卡',sha256=png(pb.SETS/f'set{i}.png',30+i)) for i in range(4)]
    dump(pb.SETS/'场景索引.json',dict(sets=sets))
    (pb.SETS/'场景说明与生成提示词.md').write_text('Synthetic colors only.')
    plan=[]
    for n in (1,2,3):
        shots=[]
        times=[0,3,6,9,12,15,19.5,25,27,30]
        for j in range(1,10):
            insert=j in ([1,4,9] if n!=3 else [1,9])
            s=dict(id=f'{n}.{j}',start=times[j-1],end=times[j],art='lapel' if insert else ('a1' if j%2 else 'r1'),framing='insert' if insert else 'thigh',cam='固定',picture='看指示灯',sound='环境声',video='Hold the frame.')
            if n==3 and j==7:s.update(zoom=dict(start=22,end=24.25,to='waist'),video='22–24.25s slowly to waist-up.')
            if j==3:s['say']=dict(a=6,b=7,track='现场',who='Amal',bm='Dah siap',zh='准备好了')
            shots.append(s)
        plan.append(dict(ep=n,shots=shots,title='示范',ms='Uji',start='Rehearsal.',scene='试音',hook='谁在说话',continuity='同一位置',score='环境声',graphics=[]))
    dump(D/'场次.json',plan)
    p=dict(id=TARGET,story=dict(id='08'),planned=40,d=30,n=3,demo=False,pilot=True,direction=direction,subtitlePolicy=dict(tracks=['ms-MY'],font='Classic',includeChinese=False))
    pb.build(p)
    # A short synthetic sheet for automated packaging tests. print_pilot.cjs prints the full book.
    if not lock.PDF.exists():
        from PIL import Image,ImageDraw
        lock.PDF.parent.mkdir(exist_ok=True,parents=True)
        im=Image.new('RGB',(600,800),'white')
        ImageDraw.Draw(im).text((40,40),'LAYAR | OFFLINE TEST FIXTURE | See HTML for full review.',fill='black')
        im.save(lock.PDF)
    pb.package()
def calibration():
    out=ROOT/'calibration.mp4'
    if out.exists():return
    binary=shutil.which('ffmpeg') or str(ROOT.parent/'.bin'/'ffmpeg')
    subprocess.run([binary,'-nostdin','-loglevel','error','-n','-f','lavfi','-i','testsrc2=size=480x854:rate=24:duration=30','-f','lavfi','-i','sine=frequency=500:sample_rate=48000:duration=30','-c:v','libx264','-preset','veryfast','-crf','31','-c:a','aac','-pix_fmt','yuv420p',str(out)],check=True)
if __name__=='__main__':
    calibration()
    build()
