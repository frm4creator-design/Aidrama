"""Build the offline production booklet from locked prompts with Malay-only subtitles."""
import json, base64, sqlite3, html, re, zipfile,sys
from pilot_lock import ROOT,TARGET,D,BOOK,PDF,ZIP,project_data,read,fingerprint
import casting
SETS=ROOT/'场景参考'/TARGET/'v1'

def clock(s):
    ms=round(s*1000)
    return f'00:00:{ms//1000:02d},{ms%1000:03d}'
def time(s):
    return f'{s:g}'
def rng(s):
    return time(s['start'])+'–'+time(s['end'])+' s'
def txt(tag,body,cls=''):
    return f'<{tag} class="{cls}">{body}</{tag}>'
def write(p,t):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(t,encoding='utf-8')
def subtitles(e,lang):
    cues=[]
    for s in e['shots']:
        if not (a:=s.get('say')):continue
        text=a[lang]
        cuts=[]
        cuts=a.get('subtitleCues',[(a['a'],a['b'],text)])
        for start,end,t in cuts:
            if len(t)>28 and '  ' in t:t=t.replace('  ','\n',1)
            cues.append(f'{len(cues)+1}\n{clock(start)} --> {clock(end)}\n{t}')
    return '\n\n'.join(cues)+'\n'
def source_uri(k):
    return 'data:image/png;base64,'+base64.b64encode(casting.sheet(TARGET,k).read_bytes()).decode()
def portrait(art,view='front',zoom=False):
    actor={'a':'amal','i':'imran','r':'rafi'}[art[0]]
    cover=art[1]=='0'
    # Use the front or profile panel of the original sheet. Each crop ends just above the knee.
    front,side,height={'amal':(744,1043,407),'rafi':(754,1046,420),'imran':(756,1040,438)}[actor]
    centre=side if view=='side' else front
    # Project the existing plate at true aspect ratio. Headroom is measured from
    # the upper edge of the frame to the crown (including the top of the hijab).
    crown={'amal':16,'rafi':10,'imran':18}[actor]
    def size(h):
        frame=(h-crown)/0.8
        width=frame*(2/3 if cover else 9/16)
        scale=1024/frame
        pad=0.2-crown/frame
        return (f'--pos:{100*(centre-width/2)/(1536-width):.4f}%;--scale:{100*scale:.4f}%;'
                f'--offset:{100*pad/(1-scale):.4f}%;--pad:{100*pad:.4f}%;--width:{153600/width:.4f}%')
    cls='coverface '+actor+' ' if cover else ''
    style=size(height)
    if zoom:
        style+=';'+size(round(height*2/3)).replace('--','--end-')
    shot=('七分身起，缓推到腰上' if zoom else '七分身')+' · 头顶留白 20%'
    return f'<div class="still {cls}photo-{actor}" style="{style}" role="img" aria-label="{actor.title()} {shot}"></div>'
def art(code,view='front',zoom=False):
    if re.fullmatch('[air][123]',code):return portrait(code,view,zoom)
    svg='<svg class="still" viewBox="0 0 144 256" xmlns="http://www.w3.org/2000/svg">'
    body='<rect width="144" height="256" fill="#18242a"/>'
    if code in ('lapel','mute'):
        body+='<path d="M0 0H144L0 170Z" fill="#eee3c8"/><path d="M144 0L119 55 131 64 0 229V151Z" fill="#434348"/><path d="M144 73L0 242" stroke="#706d67"/><g transform="rotate(32 82 123)"><rect x="60" y="94" width="49" height="64" rx="10" fill="#0a0e11" stroke="#898680"/><rect x="67" y="109" width="34" height="25" rx="5" fill="#242b2e"/><path d="M74 114h20m-20 5h20m-20 5h20m-20 5h20" stroke="#10171b" stroke-width="2"/>'
        col='#fe554e' if code=='lapel' else '#495757'
        body+=f'<circle cx="85" cy="145" r="11" fill="{col}" opacity=".2"/><circle cx="85" cy="145" r="4" fill="{col}"/></g>'
        if code=='mute':body+='<path d="M144 206Q69 170 66 152Q66 133 87 134L144 153Z" fill="#b37554"/><rect y="229" width="144" height="27" fill="#000"/>'
    if code=='box':
        body+='<rect x="24" y="25" width="8" height="94" rx="4" fill="#080e10"/><rect x="19" y="88" width="105" height="129" rx="13" fill="#060c0e" stroke="#778289"/><rect x="30" y="99" width="83" height="20" rx="3" fill="#26373a"/><circle cx="101" cy="109" r="5" fill="#58e89f"/><circle cx="101" cy="109" r="12" fill="#58e89f" opacity=".15"/><circle cx="126" cy="36" r="7" fill="#da5547" opacity=".55"/>'
        body+=''.join(f'<path d="M35 {y}h73" stroke="#213236" stroke-width="4"/>' for y in range(134,199,9))
    if code in ['comment','hand','schedule']:
        body+='<rect x="6" y="22" width="132" height="213" rx="10" fill="#080f14" stroke="#839496"/><rect x="11" y="30" width="122" height="197" rx="5" fill="#142c35"/><g font-family="Arial" fill="#edf0df">'
        if code=='schedule':
            body+='<text x="20" y="52" font-size="8">SIARAN BERMULA</text><text x="20" y="79" font-size="23">21:00</text><path d="M20 91h104" stroke="#65777a"/><text x="20" y="111" font-size="10">PENJELASAN</text><text x="20" y="125" font-size="10">PERKAHWINAN</text><text x="20" y="150" font-size="9" fill="#80d1cd">Ken Tan</text><text x="20" y="178" font-size="9">Dicipta</text><text x="20" y="202" fill="#ffbb89" font-size="23">19:00</text>'
        else:
            body+='<circle cx="26" cy="45" r="3" fill="#f77c6b"/><text x="34" y="48" font-size="8">LIVE</text><rect x="16" y="76" width="112" height="50" rx="6" fill="#315361"/><text x="22" y="91" font-size="9" fill="#a5dfd0">@Exampleve</text><text x="22" y="112" font-size="10">Siapa isteri abang</text><path d="M102 84h13l-2 4 2 4h-13l2-4zM108 92v5" stroke="#dcd2ad" fill="none"/>'
            body+='<path d="M-5 227L77 137Q91 121 99 129Q107 137 94 153L67 192 127 238 119 260H0Z" fill="#b47d5b"/><path d="M1 206L79 256H0Z" fill="#fff1df"/>'
            if code=='hand':
                body+='<path d="M145 154L103 165 44 187Q24 196 35 207L76 202Q61 216 83 224L143 215Z" fill="#d69c7a"/><path d="M117 148L145 142V232L122 229Z" fill="#9ca98a"/>'
        body+='</g>'
    if code=='ring':
        body+='<path d="M0 57Q80 60 86 95V151L75 228Q69 247 59 225L58 164 49 225Q38 239 33 219L31 160 19 203Q8 219 2 200L0 161Z" fill="#c8916d"/><path d="M31 175Q44 184 56 177" fill="none" stroke="#f5efdf" stroke-width="6"/><path d="M145 140Q129 147 70 161L58 166Q46 177 68 185L145 176Z" fill="#ab7254"/><path d="M145 239L56 207Q25 196 42 183Q48 176 75 186L145 189Z" fill="#dfab85"/><path d="M0 86L89 87 98 0H0Z" fill="#a0aa8d"/>'
    if code=='pocket':
        body+='<path d="M0 118L144 146V255H0Z" fill="#111a1c"/><path d="M0 0H144V137L0 121Z" fill="#63735f"/><path d="M55 135L110 208" stroke="#49545b" stroke-width="4"/><path d="M112 64Q48 104 35 156L79 180 99 151 119 155 140 98Z" fill="#cd9671"/><path d="M0 261V166L55 133 118 219 144 222V261Z" fill="#151d22"/><path d="M144 0L68 63 144 130Z" fill="#98aa8f"/>'
    return svg+body+'</svg>'
STYLE="""
*{box-sizing:border-box}html{background:#1c2830;color:#1c2c35;font:15px/1.52 -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;--ink:#142b33;--mint:#00796a;--red:#b44437;--line:#d9dfdb}
body{margin:auto;width:min(100%,860px);padding-bottom:16px}
nav{position:sticky;z-index:5;top:0;display:flex;align-items:center;justify-content:center;gap:18px;padding:14px;background:#172831;color:white}
a{color:#aad8c7;text-decoration:none}a:hover{text-decoration:underline}
section{margin:16px 0;padding:38px;background:#fafaf6;scroll-margin-top:62px;display:flex;flex-direction:column;min-height:1000px}
header,footer,.spread{display:flex;align-items:center;justify-content:space-between;gap:12px}
header,footer,small{font:600 12px/1.45 'SFMono-Regular',Menlo,monospace;letter-spacing:.45px;color:var(--mint)}
header{padding-bottom:14px;border-bottom:1px solid var(--line)}footer{margin-top:auto;padding-top:12px;color:#627378;border-top:1px solid var(--line)}
h1,h2,h3,p{margin:0}h1{font-size:48px;line-height:1.2;letter-spacing:1px;margin:26px 0 5px}h2{font-weight:720;font-size:29px;margin:17px 0 5px}h3{font-size:17px;margin:15px 0 3px}
p{line-height:1.65;color:#3a4b51}em{font-style:normal;color:var(--red)}.marquee{letter-spacing:3px;font-size:13px;font-weight:600;color:var(--mint)}
.faces{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:22px 0 8px}.faces strong{display:block;margin-top:8px}
.still{display:block;aspect-ratio:9/16;width:100%;background-repeat:no-repeat;overflow:hidden;border-radius:4px;background-color:#1e3035}
.still[role=img]{align-self:start;position:relative;--x:var(--pos);--s:var(--scale);--y:var(--offset);--p:var(--pad);--w:var(--width);background-position:var(--x) var(--y);background-size:auto var(--s);background-color:#c5b5b0}
.still[role=img]::before{content:"";position:absolute;inset:0 0 auto;height:calc(var(--p) + 1px);background-image:inherit;background-repeat:no-repeat;background-size:var(--w) 18000%;background-position:var(--x) top}
@media screen{.guides .still[role=img]::after{content:"";position:absolute;top:20%;left:0;right:0;border-top:1px dashed #006450;box-shadow:0 1px 0 #fff9}}
.location{margin:16px auto 7px;width:100%}.location h3{margin:0 0 3px}.location p{font-size:13px;margin-bottom:8px}.location img{width:100%;height:auto;display:block;border-radius:4px}
@media print{.location{margin:9px auto 4px}.location img{width:610px;max-width:100%;margin:auto}.location p{font-size:12px;line-height:1.35;margin-bottom:5px}.location h3{font-size:15px}}
@media screen and (max-width:720px){nav{flex-wrap:wrap;padding:8px 6px;gap:7px 12px}nav .boardlink{display:none}section{scroll-margin-top:86px}}
.coverface{aspect-ratio:2/3}
.faces{max-width:630px;margin-inline:auto}
.card.at-end .still{--x:var(--end-pos);--s:var(--end-scale);--y:var(--end-offset);--p:var(--end-pad);--w:var(--end-width)}
.card .zoom{margin-top:6px;padding:4px 6px;font-size:11px}
nav .boardlink{margin-left:5px;font-size:12px}
@media screen and (max-width:550px){nav{flex-wrap:wrap;row-gap:5px}nav .boardlink{display:none}}
.standfirst{margin:16px 0;padding:14px 18px;background:#e7f0eb;border-left:3px solid #188776;color:var(--ink);font-size:16px}
small.soft{color:#63757a;letter-spacing:0;font-weight:500}.rules{display:grid;grid-template-columns:1fr 1fr;gap:12px 27px}
.ln{display:grid;grid-template-columns:91px 1fr;gap:10px;padding:10px 0;border-bottom:1px solid var(--line);break-inside:avoid}
.ln p{font-size:14px}.ln p+div{margin-top:3px}.tm{font:600 12px Menlo,monospace;color:var(--mint)}
.timeplace{font-size:13px;padding:0 0 10px;color:#647579}
.actor{font-size:12px;font-weight:650;color:var(--mint);margin-right:8px}.act{font-size:15px;font-weight:670}
.trans{color:#72533c;font-size:13px;margin-left:12px}.device{color:var(--red)}
.board{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px 13px;margin:17px 0}
.card{border-top:2px solid #496861;break-inside:avoid;padding-top:7px}
.panel{display:grid;grid-template-columns:41% 1fr;gap:10px;padding-top:6px}.panel p,.card>p{font-size:13px;line-height:1.46}
.card>p{padding:7px 0 0;color:#42605a}.panel small{font-size:11.4px;color:#914435;font-weight:590;line-height:1.32;display:block;margin-bottom:4px}
.deck{margin-top:14px;padding:13px 15px;border:1px solid var(--line);background:white}.deck p{font-size:13px}
pre{font:14px/1.45 -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0;padding:17px;color:#173338;background:#eaf0ed;border-radius:5px}
button{font:inherit;font-size:12px;color:white;background:#097968;border:0;border-radius:5px;padding:6px 10px;cursor:pointer}
.cue{margin:5px 0;font-size:13px;line-height:1.45}.soundnotes{margin:9px 0 12px}.soundnotes p{font-size:13px}.end{font-size:14px;color:#325950;margin:12px 0}
@media screen and (max-width:750px){section{padding:18px;min-height:auto}h1{font-size:32px}h2{font-size:23px}.board,.rules{grid-template-columns:1fr}.ln{grid-template-columns:67px 1fr;gap:8px}.tm{font-size:10px}.act,.trans{display:block;margin:4px 0}.faces{gap:5px}.faces strong{font-size:12px}.panel{grid-template-columns:90px 1fr}.card>p{font-size:14px}.panel p{font-size:15px}.faces small{font-size:10px}.spread{flex-wrap:wrap}pre{font-size:14px}nav{font-size:13px;gap:10px}footer,header{font-size:10px}}
@page{size:210mm 297mm;margin:0}
@media print{html,body{background:white;width:210mm;margin:0;padding:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}nav,button{display:none}section{padding:9mm 11mm 8mm;margin:0;width:210mm;height:296.5mm;min-height:0;break-after:page}section:last-of-type{break-after:auto}.ln{padding:12px 0}.ln p{font-size:15px}.ln p+div{margin-top:6px}.act{white-space:pre-wrap}.trans{white-space:pre-wrap}pre{font-size:13.2px;line-height:1.42;padding:13px}.board{gap:13px}.card>p,.panel p{font-size:12.4px}.panel{gap:7px}footer{padding-top:10px}}
"""
def who(a):
    return a['who']+' · '+a['track']
def make_page(idx,tab,body,pid):
    return f'<section id="{pid}"><header><span>LAYAR　 /　 LAYAR DEMO</span><span>{tab}</span></header>{body}<footer><span>示范故事　 /　 跨周版　 V4</span><span>{idx:02d}　 /　 12</span></footer></section>'
def build(p=None):
    if p is None:
        conn=sqlite3.connect((ROOT/'local/studio.db').as_uri()+'?mode=ro',uri=True)
        p=json.loads(conn.execute('select data from seasons where id=?',(TARGET,)).fetchone()[0])
        conn.close()
    edition,eps=project_data(p)
    policy=p['subtitlePolicy']
    assert policy['tracks']==['ms-MY'] and policy['includeChinese'] is False and policy['font']
    write(D/'字幕'/'ms-MY.style.json',json.dumps(policy,ensure_ascii=False,indent=2)+'\n')
    captions=f"马来文字幕用 {policy['font']} 字体，白字深边，无标点、无人物标签。中文仅供审稿。"
    write(D/'角色与剧本锁定清单.json',json.dumps(edition,ensure_ascii=False,indent=2))
    checksum=fingerprint(edition)
    refs=edition['roles'][:3]
    sources=''.join('.photo-'+a["key"]+'{background-image:url("'+source_uri(a["key"])+'")}' for a in refs)
    head='<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>示范故事 · 前三集审阅</title><style>'+STYLE+sources+'</style><body><nav><a href="#title">锁定设定</a>'+''.join(f'<span><a href="#e{i}">EP0{i}</a><a class="boardlink" href="#b{i}">分镜</a></span>' for i in range(1,4))+'<a href="#p1">提示词</a><a href="#sets">场景</a><a id="outfits" href="跨周版-全季造型与剧情.html">服装</a><button id="guide" aria-pressed="false">显示 20% 线</button></nav>'
    intro='<h1>示范故事</h1><div class="marquee">LAYAR DEMO　 /　 EP 01–03</div>'
    intro+='<div class="faces">'+''.join('<div>'+portrait(a['key'][0]+'0')+f'<strong>{a["name"]}</strong><small class="soft">{a["role"]}　{a["age"]} 岁</small></div>' for a in refs)+'</div>'
    intro+='<p class="standfirst">'+html.escape(edition['direction']['arc'])[:100]+'</p>'
    intro+='<div class="rules">'
    for title,body in [('角色',edition['direction']['bible'][:100]),('取景',edition['framing']),('造型',edition['direction']['look'][:100]),('声音与字幕',captions)]:
        intro+=f'<div><h3>{title}</h3><p>{body}</p></div>'
    intro+='</div><div class="deck"><small>9∶16　/　480p　/　24 fps　/　3 × 30 s　/　27 镜</small><p>头顶或头巾上方保留画面高度的 20%，下沿至膝上，双手入画。仅第三集第 22 秒到 24.25 秒缓推到腰上。图中人物来自定妆表，仅示意取景范围。</p></div>'
    pages=[make_page(1,'角色与设定已锁定',intro,'title')]
    md=['# 群像版前三集','## 角色与空间',edition['direction']['look'],'## 取景',edition['framing'],'## 后期字幕',captions]
    for e in edition['pilot']:
        n=e['ep'];ep='EP%02d'%n
        title=f'<h2>{ep}　{e["title"]}　<small>{e["ms"]}</small></h2>'
        primary=title+f'<p class="timeplace">{e["scene"]}</p>'
        primary+=f'<div class="standfirst">{e["hook"]}</div>'
        lens='仅 3.7 在 22–24.25 秒推至腰上，下一镜回到七分身。' if n==3 else '本集人物镜头不推近。'
        board=f'<h2>{ep}　分镜与剪辑</h2><p class="timeplace">七分身 · 头顶留白 20%，下沿至膝上。{lens}定妆图仅示意取景，表演按右栏执行。</p><div class="board">'
        md+=['## '+ep+' '+e['title']+' / '+e['ms'],e['scene'],e['hook']]
        for j,s in enumerate(e['shots']):
            a=s.get('say');display=''
            marker=s['id']
            md+=['### '+marker+'　'+rng(s)+'　'+s['cam'],s['picture']]
            if a:
                kind='actor' if a['track']=='现场' else 'actor device'
                display=f'<div><span class="{kind}">{who(a)}</span><span class="act">{a["bm"]}</span><span class="trans">{a["zh"]}</span></div>'
                md+=['**'+who(a)+'**　'+a['bm']+'　/　'+a['zh']]
            md+=['声音　'+s['sound']]
            primary+=f'<div class="ln"><div class="tm">{rng(s)}</div><div><p>{s["picture"]}</p>{display}</div></div>'
            inset=art(s['art'],s.get('view','front'),'zoom' in s)
            toggle='<button class="zoom" type="button" aria-pressed="false">看推近落点</button>' if 'zoom' in s else ''
            board+=f'<article class="card"><div class="spread"><small>{marker}</small><span class="tm">{rng(s)}</span></div><div class="panel">{inset}<div><small>{s["cam"]}</small><p>{s["picture"]}</p>{toggle}</div></div><p>{s["sound"]}</p></article>'
        primary+='<div class="end"><b>接戏　</b>'+e['continuity']+'</div>'
        board+='</div><div class="soundnotes"><small>声音节奏</small><p>'+e['score']+'</p></div>'
        pages+=[make_page(3*n-1,'剧本　 /　 SKRIP',primary,'e'+str(n)),make_page(3*n,'分镜　 /　 STORYBOARD',board,'b'+str(n))]
        md+=['**声音节奏**　'+e['score'],'**接戏**　'+e['continuity']]
        r='　'.join('图'+str(i+1)+' '+a['name'] for i,a in enumerate(refs) if a['key'] in e['refKeys'])
        prompt=f'<div class="spread"><h2>{ep}　生成提示词</h2><button data-copy="prompt{n}">复制本集提示词</button></div><p class="timeplace">Seedance 2.5 Flash　·　9∶16　·　480p　·　30 秒　·　原声　·　1 条</p><b>{r}</b>'
        prompt+=f'<pre id="prompt{n}">{html.escape(e["prompt"])}</pre><h3>后期单独加入</h3>'
        md+=['**参考顺序**　'+r,'**完整生成提示词**','~~~text\n'+e['prompt']+'\n~~~','**后期单独加入**']
        post=[]
        for s in e['shots']:
            if (a:=s.get('say')) and a['track']!='现场':
                extra='耳返单独混音。' if n==2 else '按分镜处理设备声音。'.replace('；','，')
                post.append(f'{a["a"]:g}–{a["b"]:g} s　{who(a)}　{a["bm"]}。{extra}')
        post += ['　'.join(g) for g in e['graphics']]
        post+=e.get('post',[])
        prompt+=''.join('<p>'+html.escape(note)+'</p>' for note in post)
        prompt+='<div class="deck"><small>回片复核</small><p>核对眼神方向、动作接点、人物身份、声源和道具状态。</p></div>'
        md+=post
        pages+=[make_page(3*n+1,'提示词　 /　 PROMPT',prompt,'p'+str(n))]
        write(D/'提示词'/(ep+'.txt'),e['prompt']+'\n')
        write(D/'字幕'/(ep+'.ms-MY.srt'),subtitles(e,'bm'))
    for first,pid,title in [(0,'sets','场景一与二'),(2,'backstage','场景三与四')]:
        entries=read(SETS/'场景索引.json')['sets']
        parts=[]
        for item in entries[first:first+2]:
            file=SETS/item['file']
            assert file.parent==SETS and casting.digest(file)==item['sha256']
            source='data:image/png;base64,'+base64.b64encode(file.read_bytes()).decode()
            name=html.escape(item['name'].replace('-','　'))
            parts.append(f'<div class="location"><h3>{name}</h3><p>{html.escape(item["note"])}</p><img alt="{name} 视角参考" width="1536" height="1024" src="{source}"></div>')
        pages.append(make_page(11+first//2,'场景参考　 /　 '+title,''.join(parts),pid))
    script="""<script>if(location.protocol!=='file:')document.getElementById('outfits').href='/wardrobe'+location.search;const g=document.getElementById('guide');g.onclick=()=>{const on=document.body.classList.toggle('guides');g.setAttribute('aria-pressed',String(on));g.textContent=on?'隐藏 20% 线':'显示 20% 线'};for(const z of document.querySelectorAll('button.zoom'))z.addEventListener('click',()=>{const end=z.closest('article').classList.toggle('at-end');z.setAttribute('aria-pressed',String(end));z.textContent=end?'返回七分身':'看推近落点'});for(const b of document.querySelectorAll('button[data-copy]'))b.addEventListener('click',async()=>{const t=document.getElementById(b.dataset.copy);try{await navigator.clipboard.writeText(t.textContent);b.textContent='已复制'}catch{const r=document.createRange();r.selectNodeContents(t);getSelection().removeAllRanges();getSelection().addRange(r);b.textContent='已选中，请复制'}})</script>"""
    write(BOOK,head+''.join(pages)+script+'</body></html>')
    write(D/'前三集剧本与逐镜提示词.md','\n\n'.join(md)+'\n')
    from costume_book import build as build_wardrobe
    build_wardrobe()
    print('Locked proposal',checksum,[len(e['prompt']) for e in edition['pilot']],len(pages))
if __name__=='__main__':build()


def package():
    import csv
    ed=read(D/'角色与剧本锁定清单.json')
    with (D/'声轨与画面字.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(['集','镜号','入秒','出秒','轨道','人物或位置','马来语或画面原字','中文参考','处理'])
        for e in ed['pilot']:
            for s in e['shots']:
                if a:=s.get('say'):
                    w.writerow([e['ep'],s['id'],a['a'],a['b'],a['track'],a['who'],a['bm'],a['zh'],s['sound']])
                else:w.writerow([e['ep'],s['id'],s['start'],s['end'],'动作与环境','','','',s['sound']])
            for t,pos,b,z in e['graphics']:
                lo,hi=t.split('–')
                w.writerow([e['ep'],'',lo,hi,'画面字 · 无声',pos,b,z,'后期合成，避开眼睛和手'])
    import pilot_lock as lock
    files=[PDF,BOOK,lock.COSTUMES,D/'40集服装与连续性.csv',D/'角色与剧本锁定清单.json',D/'前三集剧本与逐镜提示词.md',D/'声轨与画面字.csv',D/'字幕'/'ms-MY.style.json',*sorted((D/'字幕').glob('*.ms-MY.srt')),*sorted((D/'提示词').glob('*.txt'))]
    assert len(files)==14 and all(p.exists() for p in files)
    with zipfile.ZipFile(ZIP,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in files:z.write(f,f.relative_to(D))
        for f in [*[item['file'] for item in read(SETS/'场景索引.json')['sets']],'场景索引.json','场景说明与生成提示词.md']:
            z.write(SETS/f,'场景参考/'+f)
        folder=ROOT/'服装参考'/TARGET/'v1'
        for filename in [*ed['art'],'试装图提示词.json','全季换装.json']:
            z.write(folder/filename,'服装参考/'+filename)
        for key,digest in ed['hashes'].items():
            sheet=casting.sheet(TARGET,key)
            assert digest==casting.digest(sheet)
            z.write(sheet,'定妆图/'+sheet.name)
    with zipfile.ZipFile(ZIP) as z:
        assert z.testzip() is None and len(z.namelist())==35
        print('Verified',len(z.namelist()),ZIP.stat().st_size)
