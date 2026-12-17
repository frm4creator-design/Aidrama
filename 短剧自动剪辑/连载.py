"""Episode compiler for illustrated Chinese fiction. Run with 连载.command."""
from pathlib import Path
import sys,os,subprocess as sp,hashlib,json,re,math,copy
from PIL import Image,ImageDraw,ImageFont
B=Path(__file__).resolve().parent
os.environ['PATH']=str(B/'.bin')+':'+os.environ['PATH']
def read(p):return json.loads(p.read_text())
def save(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
 if not ok:raise ValueError(msg)
def run(*args):return sp.check_output(list(map(str,args)),text=True)
def skill(name,file,*args):
 return run(sys.executable,B/'skills'/('short-drama'+name)/'scripts'/(file+'.py'),*args)
def chapters(root):
 src=root/'小说.txt'
 skill('-novel-analyze','novel_index','index',src,'--out',root/'索引.json')
 idx=read(root/'索引.json')
 require(not idx['problems'] and idx['chapters'],'原文章节无法识别')
 raw=src.read_text(encoding='utf-8-sig').splitlines()
 out=[]
 for ch in idx['chapters']:
  lines=[]
  for x in raw[ch['line_start']:ch['line_end']]:
   for t in [x.strip()]:
    while len(t)>28:
     n=max(t.rfind('，',8,28)+1,t.rfind('；',8,28)+1) or 26
     lines.append(t[:n]); t=t[n:]
    if t:lines.append(t)
  require(lines,'空章节');out.append((ch['title'] or ch['heading'],lines))
 return out
def plan(root):
 seq=chapters(root); data=root/'设定集';data.mkdir(exist_ok=True)
 if (data/'编排.json').exists():
  a=read(data/'编排.json');cards=read(data/'角色卡.json')
  require(a['原文指纹']==sha(root/'小说.txt'),'原文变更，需要重做镜头对应')
 else:
  require(not (data/'角色卡.json').exists(),'已有角色卡但缺编排，停止以免误配')
  cards={'VO':{'台词署名':'旁白','初始已知':[]}}
  a={'片名':root.name,'地点':'故事空间','网格':[1,1],'定妆':'深色文字剧场，暖色字幕','格子':['旁白'],'初态':{},'语音':{'VO':['Tingting',184]},'集':[[['VO',1,{},{},[],[]] for _ in ls] for _,ls in seq]}
  print('旁白模式：逐章朗读，无角色语义标注')
 lock={'角色':cards,'定妆':a['定妆'],'语音':a['语音'],'网格':a['网格'],'初态':a['初态']}
 for k in ['画面','参考']:
  if k in a:lock[k]=sha(data/a[k])
 if a.get('追加画面'):lock['追加画面']=[sha(data/f) for f in a['追加画面']]
 path=data/'连续性锁.json'
 if path.exists():require(lock==read(path),'定妆、角色、声音或参考图发生变化，请为改版建立独立项目')
 episodes=validate(seq,a,cards)
 if not path.exists() and '画面' in a:save(path,lock)
 return a,cards,episodes
def validate(seq,a,cards):
 known={k:set(v['初始已知']) for k,v in cards.items()};state=a['初态'].copy()
 episodes=[];dialog={}
 require(len(seq)==len(a['集']),'集数不符')
 for i,((title,lines),rows) in enumerate(zip(seq,a['集']),1):
  ep=f'EP{i:03}'; shots=[]
  require(len(lines)==len(rows),ep+' 原文与镜头未一一对应')
  for j,(line,(who,pic,pre,delta,needs,learn)) in enumerate(zip(lines,rows),1):
   key=f'{ep}-{j:03}'
   require(who in cards and who in a['语音'],key+' 未登记角色')
   require(1<=pic<=min(math.prod(a['网格'])*(1+len(a.get('追加画面',[]))),len(a['格子'])),key+' 画面越界')
   require(not set(needs)-known[who],key+' 提前知情 '+str(set(needs)-known[who]))
   require(pre.items()<=state.items() and delta.keys()<=pre.keys(),key+' 状态跳变 '+str(pre))
   state.update(delta);known[who].update(learn);dialog[key]=line
   shots.append(dict(key=key,who=who,pic=pic,line=line,after=state.copy(),learn=learn))
  episodes.append((ep,title,shots,dict(状态=state.copy(),已知={k:sorted(v) for k,v in known.items()})))
 for u,v in a.get('回扣',[]):require(dialog[u]==dialog[v],v+' 回扣台词改变')
 return episodes
def voice(root,a,s):
 v,r=a['语音'][s['who']]
 key=hashlib.sha256(repr([v,r,s['line']]).encode()).hexdigest()[:20]
 f=root/'配音缓存'/(key+'.aiff');f.parent.mkdir(exist_ok=True)
 if not f.exists() or f.stat().st_size<=4096:
  run('/usr/bin/say','-v',v,'-r',r,'-o',f,'--',s['line'])
 d=float(run('ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f))
 require(d>0,'配音为空')
 return f,math.ceil((d+.8)*2)/2
if __name__=='__main__' and '--配音' in sys.argv:
 root=Path(sys.argv[1]).resolve();a,c,eps=plan(root)
 for ep,_,shots,_ in eps:
  for s in shots:print(s['key'],voice(root,a,s)[1],flush=True)
 sys.exit()
def panel(root,a,ep,title,s,total,out):
 w,h=720,1280; pic=s['pic']-1; cols,rows=a['网格']
 im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im)
 for y in range(h):
  alpha=int(max(0,(y-735)/545,(250-y)/300)*225)
  d.line((0,y,w,y),fill=(5,11,18,alpha))
 def text(x,y,t,size,col,anchor='mm'):
  font=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',size)
  d.text((x,y),t,font=font,fill=col,anchor=anchor,stroke_width=1,stroke_fill='#151921')
 gold='#f6cf91'
 text(48,75,a['片名'][:12],35,gold,'lm');text(670,75,ep+'   '+title[:9],24,'white','rm')
 line=s['line'];n=len(line)
 if n>14:
  k=min(range(max(n-14,5),15),key=lambda j:abs(j-n/2)+(0 if line[j-1] in '，。：！？' else 4)+(10 if line[j] in '。，？！’”' else 0))
  lines=[line[:k],line[k:]]
 else:lines=[line]
 y=1035 if '画面' in a else 605
 for j,t in enumerate(lines):text(360,y+61*j,t,43,'#fffaf0')
 for j in range(total):
  dx=620/total;d.rectangle((50+j*dx,1184,50+(j+1)*dx-4,1187),gold if j<int(s['key'][-3:]) else '#61666a')
 mask=out.with_suffix('.png');im.save(mask)
 if '画面' in a:
  sheet,pic=divmod(pic,cols*rows)
  src=root/'设定集'/([a['画面']]+a.get('追加画面',[]))[sheet]
  with Image.open(src) as raw:cw,ch=raw.width//cols,raw.height//rows
  inp=['-loop','1','-framerate','24','-i',src]
  vf=f'crop={cw-10}:{ch-10}:{pic%cols*cw+5}:{pic//cols*ch+5},scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1'
 else:
  inp=['-f','lavfi','-i','color=c=0x142230:s=720x1280:r=24'];vf='null'
 echo={'VM':'highpass=f=340,lowpass=f=3200,aecho=0.9:0.8:84:0.26,','OUT':'lowpass=f=1850,aecho=0.9:0.8:115:0.24,'}.get(s['who'],'')
 graph=f'[0:v]{vf}[p];[p][1:v]overlay=0:0,format=yuv420p[v];[2:a]{echo}adelay=435:all=1,apad[vo];[3:a]volume=0.14[bed];[vo][bed]amix=inputs=2:duration=first[a]'
 run('ffmpeg','-v','error','-y',*inp,'-i',mask,'-i',s['voice'],'-f','lavfi','-i','sine=frequency=66:sample_rate=48000','-filter_complex',graph,'-map','[v]','-map','[a]','-t',s['d'],'-c:v','libx264','-preset','veryfast','-crf',17,'-c:a','aac',out)
def compile_ep(root,a,cards,ep,title,shots,end,check):
 e=root/'剧集'/ep;v=e/'制作成果/videos';v.mkdir(exist_ok=True,parents=True)
 for s in shots:
  f,s['d']=voice(root,a,s);s['voice']=str(f)
 loc=a.get('分集地点',{}).get(ep,a['地点']);base=a['定妆'];dur=sum(s['d'] for s in shots)
 def doc(name,body):(e/(name+'.md')).write_text(f'# {ep} {name}\n\n'+body)
 script=f'## {ep}-SC001 内 · {loc} · 深夜\n\n'
 board=motion=''
 cuts=f'- 成片目标时长：{dur} 秒\n- 画幅与帧率：9:16 · 720×1280 · 24fps\n- 交付响度：-16 LUFS\n- 字幕：已嵌入画面\n\n'
 doc('视觉设定',f'- 制作形态：竖屏图文短剧\n- 时代背景：当代\n\n## 地点 · {loc}\n\n{loc}，冷色背景。\n\n'+''.join(f'## 人物 · {name}\n\n- 提示词名称：{name}\n\n{base}\n\n' for name in sorted({x['台词署名'] for x in cards.values()})))
 doc('图片提示词',f'## IMG-MAIN · 定妆\n\n- 用途：固定主视图\n- 参考：无（纯文生图）\n\n### 可复制提示词\n> {base}\n')
 for s in shots:
  k=s['key'];t=s['d'];act=a['格子'][s['pic']-1];name=cards[s['who']]['台词署名']
  script+=f"△ {act}。\n\n{name}（画外音）：{s['line']}\n\n"
  prompt=f'{loc}，{base}{act}，冷蓝色调，琥珀色轮廓光。'
  board+=f'## SHOT-{k} · {act}\n\n- 来源：{ep}-SC001 · {act}\n- 时长：{t} 秒\n- 景别/机位：近景\n- 输入参考图：无（纯文生图）\n- 出场设定：《视觉设定.md》·地点「{loc}」（控制：背景）；人物「{name}」（控制：外貌）\n\n### 首帧提示词\n> {prompt}\n\n'
  motion+=f'## MOTION-{k} · {act}\n\n- 分镜：SHOT-{k}\n- 时长：{t} 秒\n- 生成方式：文生视频\n- 输入参考图：无\n- 开场画面：{prompt}\n\n### 可复制提示词\n> {prompt}固定机位，保持构图。\n\n'
  cuts+=f'## CUT-{k} · {act}\n\n- 来源：MOTION-{k} · 制作成果/videos/SHOT-{k}.mp4\n- 入点：0.00\n- 出点：{t:.2f}\n- 时长：{t:.2f}\n- 取舍：入点={act}；出点=保留整句与尾音\n- 声音：保留原声\n- 字幕：无\n\n'
 for n,x in [('剧本',script),('分镜',board),('视频提示词',motion),('剪辑单',cuts)]:doc(n,x)
 save(e/'状态.json',{'镜头':shots,'集末':end})
 print(skill('','creator_markdown_check',e,'--project-root',root),flush=True)
 def edit(stage,*args):return skill('-edit','edit_tool',stage,e,'--project-root',root,*args)
 edit('check','--plan-only')
 if check:return
 for s in shots:panel(root,a,ep,title,s,len(shots),v/('SHOT-'+s['key']+'.mp4'))
 edit('check');edit('render')
 report=json.loads(edit('verify'));save(e/'审查.json',report)
 require(abs(report['实测时长']-dur)<.2 and not report['疑似坏帧'],ep+' 需要复核')
 import shutil
 dst=root/'交付';dst.mkdir(exist_ok=True)
 shutil.copyfile(e/'制作成果/成片/成片.mp4',dst/(ep+'.mp4'))
 print(ep,report['实测时长'],report.get('提醒',[]),flush=True)
if __name__=='__main__':
 root=Path(sys.argv[1]).resolve();a,c,eps=plan(root)
 if not (root/'short-drama.json').exists():
  skill('','project_tool','init',root,'--title',a['片名'],'--episode-count',len(eps),'--aspect-ratio','9:16')
 for args in eps:compile_ep(root,a,c,*args,'--检查' in sys.argv)
