'use strict'
const $=id=>document.getElementById(id)
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const fmt=n=>Number(n.toFixed(2)).toLocaleString('en-US')
const link=(url,title)=>/^https:\/\//.test(url)?`<a href="${esc(url)}" target="_blank" rel="noopener">${esc(title)} ↗</a>`:''
let current=null,stories=[],choice='',busy=false,timer,version=0
function forecast(){
  const fields=['day','n','d','cap','hours','time','extra']
  const [day,n,d,cap,h,m,x]=fields.map(k=>Number($(k).value))
  let valid=fields.every(k=>$(k).value&&$(k).checkValidity())
  const count=day*n,base=n*d*2,budget=base*(1+x/100),interval=Math.round(h*3600/count)
  const workers=Math.ceil(count*m*(1+x/100)/(60*h)-1e-9)
  $('stats').innerHTML=valid?[[fmt(count)+' 集',fmt(count*d/60)+' 分钟成片 / 天'],[fmt(base)+' 积分','每部首轮 · 余 '+fmt(cap-base)],[fmt(day*budget)+' 积分','每日含返工 · 首轮 '+fmt(base*day)], [Math.floor(interval/60)+' 分 '+String(interval%60).padStart(2,'0')+' 秒','平均交一集 · 至少并发 '+workers+' 条']].map(([a,b])=>`<div><b>${a}</b><span>${b}</span></div>`).join(''):''
  $('forecast').className=!valid||budget>cap||workers>3?'warn':''
  $('forecast').textContent=!valid?'请按输入框的范围填写整数。':(budget>cap?'每部含返工超出 '+fmt(budget-cap)+' 积分。':'预计每部含返工 '+fmt(budget)+' 积分，还剩 '+fmt(cap-budget)+'。')+(workers>3?'所需并发超过当前 3 个工位。':'仅测算生成环节，实测队列速度待验证。')
  if($('approveA')){
    $('approveA').disabled=!valid||base>cap||!$('codex').checked
    $('scope').textContent=valid?`${n} 集 × ${d} 秒　每部上限 ${cap} 积分　${base>cap?'首轮已超预算':''}`:'参数有误'
  }
}
function checkbox(id,text){return `<label class="check"><input type="checkbox" id="${id}">${esc(text)}</label>`}
function button(op,text,id='',cls='primary'){return `<button class="${cls}" data-op="${op}" id="${id}">${esc(text)}</button>`}
function library(){
 const s=stories.find(x=>x.id===choice)
 return `<div class="bar"><h2>马来语原创选题</h2><span>点选查看结局和对白 · 风险指制作难度 · 未验证付费意愿</span></div>
 <div id="cards">${stories.map(t=>`<button class="card ${t.id===choice?'selected':''}" aria-pressed="${t.id===choice}" data-id="${esc(t.id)}">
 <div class="bar"><small>${esc(t.id)}　${esc(t.genre)}</small><span>${esc(t.risk)}风险</span></div>
 <h3>${esc(t.title)}</h3><p>${esc(t.hook)}</p><span>${esc(t.scope)}</span></button>`).join('')}</div>
 ${s?`<section id="chosen"><small>${esc(s.ms)}${s.decision?' · '+esc(s.decision)+' · '+esc(s.confirmedOn):s.draft?' · 用户构想，片名、开场与试读暂拟':''}</small><h2>${esc(s.title)}</h2><p>${esc(s.arc)}</p><strong>结局</strong><p>${esc(s.end)}</p><strong>马来语试读</strong><p>${esc(s.line)}</p>${s.url?link(s.url,s.label):''}
 ${checkbox('pilot','只制作前 3 集样片，保留全季故事规划。样片费用另行确认，结束后不会自动续拍。')}
 ${checkbox('codex','同意把本选题发送给 Codex 生成全季文字方案，使用 Codex 额度。此步不生成媒体。')}
 <div class="bar"><span id="scope"></span>${button('A','A　确认选题和规格','approveA')}</div></section>`:'<span>选题由你决定，浏览和测算不会创建订单。</span>'}`
}
let castKit=null, edition='original', variations={}, draftTag=''
const keysFor=(mode,n)=>mode==='ensemble'?[...new Set(castKit.episodes.slice(0,n).flatMap(r=>r.faces))]:castKit.originalFaces
function selection(mode,n){
 const keys=keysFor(mode,n)
 return Object.fromEntries(keys.map(k=>[k,castKit.hashes[k]]))
}
function castInit(p,kit){
 castKit=kit
 if(!kit)return
 draftTag='layar.cast.'+p.id+'.'+p.rev
 const active=p.casting?.plan||'original'
 variations={original:structuredClone(kit.originalDirection||p.direction),ensemble:structuredClone(kit.direction)}
 variations[active]=structuredClone(p.direction)
 edition=active
 try{
   const saved=JSON.parse(localStorage.getItem(draftTag))
   if(saved&&Object.hasOwn(variations,saved.edition)){edition=saved.edition;variations=saved.variations}
 }catch{}
}
function castMarkup(p){
 const pics=castKit.actors.filter(a=>a.type==='出镜')
 const off=castKit.actors.filter(a=>a.type!=='出镜')
 const assignment=keysFor(edition,p.n)
 const group=edition==='ensemble'
 const src=key=>'/character.png?id='+p.id+'&actor='+encodeURIComponent(key)
 return `<div class="castbar"><div><small>CASTING　/　01</small><h2>角色定妆与表演</h2></div><span>ChatGPT 制图 · 本机文件 · 0 Higgsfield 积分</span></div>
 <div class="bar editions"><button data-version="original" aria-pressed="${!group}">原版 · 2 人出镜</button><button data-version="ensemble" aria-pressed="${group}">群像版 · 21 人</button><button id="saveCast">保存本机草稿</button></div>
 <p id="localStatus">${group?'群像候选稿 · 9 人出镜，6 人只有声音，6 人通过文字参与。':'原版 · 保留两位主角。下方同时展示群像候选人。'} 切换预览或保存草稿都不会上传、询价或下单。</p>
 <div class="castGrid">${pics.map(a=>`<article class="actor ${assignment.includes(a.key)?'picked':''}"><a href="${src(a.key)}" target="_blank" rel="noopener"><img src="${src(a.key)}" alt="${esc(a.name)} 正侧背和三种表情" width="1536" height="1024"></a>
 <div class="castCopy"><div class="bar"><strong>${esc(a.name)}</strong><small>${assignment.includes(a.key)?'本批参考':'候选'}</small></div>
 <span>${esc(a.role)}　·　${a.age} 岁</span><p>${esc(a.beat)}</p><div class="bar"><span>重点集　${esc(a.appear)}</span><a href="${src(a.key)}" download="${esc(a.key)}.png">原图 ↓</a></div></div></article>`).join('')}</div>
 <details><summary>看另外 12 人的身份、声音和行动</summary>${off.map(a=>`<p><strong>${esc(a.type+'　'+a.name+' · '+a.role)}</strong>　${esc(a.appear)}<br>${esc(a.beat+' '+a.look)}</p>`).join('')}</details>
 <details><summary>群像版 · 40 集出场安排和结局</summary>${castKit.episodes.map(x=>`<p><strong>EP ${x.ep}　${x.faces.map(k=>esc(pics.find(a=>a.key===k).name)).join(' · ')}</strong><br>${esc(x.text)}</p>`).join('')}</details>
 <div class="bar"><h3>${group?'群像版':'原版'} · 待确认</h3><span>可分别编辑两个版本</span></div>`
}
function captureDraft(){
 for(const k of ['bible','look','arc'])variations[edition][k]=$(k).value
}
function castConsent(p){
 const names=keysFor(edition,p.n).map(k=>castKit.actors.find(a=>a.key===k).name)
 return `<p>本批共 ${names.length} 张　${names.map(esc).join('、')}</p>
 ${checkbox('transferPictures','同意将以上本批 PNG 作为参考文件传至 Higgsfield 素材库，自动取得图片 ID。不会在 Higgsfield 生成图片。')}
 ${checkbox('rights','确认参考图权限和剧本版本，允许 Codex 编写分镜、Higgsfield 询价。视频扣费在 C 关另行确认。')}`
}
function extendNote(p){
 if(!p.casting||!castKit)return ''
 const add=keysFor(p.casting.plan,p.planned).filter(k=>!p.casting.ids[k])
 return add.length?checkbox('transferPictures','允许续集额外上传这些定妆图到 Higgsfield 素材库　'+add.map(k=>p.casting.names[k]).join('、')):''
}
function castLock(p,labels){
 return castMarkup(p)+Object.entries(labels).map(([k,v])=>`<label>${v}<textarea id="${k}">${esc(variations[edition][k])}</textarea></label>`).join('')+
 castConsent(p)+button('B','B　确认设定、传送参考并询价')
}

function lock(p){
 const labels={bible:'角色和关系',arc:'全季剧情与结局',look:'反复使用的造型和空间说明 · 按编号对应参考图'}
 if(castKit&&!p.demo)return castLock(p,labels)
 return `<p>${p.demo?'离线演练只使用本机 30 秒校准片，不联网、不下单。':'锁定后，Codex 按集生成分镜、对白和提示词，Higgsfield 逐段询价。'}</p>
 ${Object.entries(labels).map(([k,v])=>`<label>${v}<textarea id="${k}" ${p.demo?'readonly':''}>${esc(p.direction[k])}</textarea></label>`).join('')}
 ${p.demo?'':`<label>已授权的 Higgsfield 图片 UUID · 1–9 个，空格分隔<input id="refs" value="${esc(p.refs.join(' '))}"></label>
 ${checkbox('rights','确认参考素材使用权、排列顺序，并允许 Codex 编写分镜及 Higgsfield 询价。不会扣取视频积分。')}`}
 ${button('B','B　锁定设定和参考') }`
}
function episodes(p){
 return p.episodes.map(e=>`<details><summary>EP ${String(e.ep).padStart(2,'0')}　${esc(e.hook)} ${e.verified?' · 已回读':''} ${e.clips.some(x=>x.qc?.notes.length)?' · 需关注':''}</summary>
 <p>${esc(e.continuity)}</p>${link(e.editor,'打开 ChatCut 工程')}${e.verifiedAt?`<span>　从下单到回读 ${fmt((e.verifiedAt-e.clips[0].started)/60)} 分钟</span>`:''}
 ${e.clips.map((s,i)=>`<p>第 ${i+1} 段　${s.params.duration} 秒　${s.fee==null?'未询价':esc(s.fee)+' 积分'}　${s.status==='review'?'待审稿':esc(s.status)}</p>
 <pre>${esc(s.params.prompt)}</pre>${s.job?`<p>任务号 ${esc(s.job)}</p>`:''}
 ${s.qc?`<strong>${esc(s.qc.verdict)} · ${s.qc.frames} 帧</strong><p>${esc([...s.qc.errors,...s.qc.notes].join('\n'))}</p>`:''}
 ${s.review?`<p>抽帧观察　${esc(s.review.observed)}\n需检查　${esc(s.review.issues)}</p>`:''}`).join('')}</details>`).join('')
}
function pilotSources(p){
 const id=encodeURIComponent(p.id), book='/pilot-review?id='+id
 const titles=['开场','示范故事','抉择']
 const msg={submitting:'正在提交',pending:'等待回片',in_progress:'生成中',completed:'等待入库',received:'原片已入库',failed:'生成失败',canceled:'生成取消'}
 return `<div class="pilot"><small>HIGGSFIELD　/　SEEDANCE 2.5 FLASH</small>
 <div class="bar"><h2>前三集原片</h2><a href="${book}" target="_blank" rel="noopener">剧本与分镜 ↗</a></div>
 <p>${esc(p.progress)}</p><div class="castGrid">${p.episodes.map(e=>{
  const s=e.clips[0], label='EP '+String(e.ep).padStart(2,'0')
  const src='/pilot-source.mp4?id='+id+'&amp;ep='+e.ep
  return `<div class="actor">
  ${s.status==='received'&&s.qc?.sha256?`<video style="width:100%;aspect-ratio:9/16;max-height:62vh;background:#080b0e" aria-label="${label}" playsinline controls preload="metadata" src="${src}"></video>`:''}
  <div class="castCopy"><strong>${label}　${esc(titles[e.ep-1])}</strong>
  <p>${esc(msg[s.status]||s.status)} · ${esc(s.qc?.seconds??s.params.duration)} 秒</p>
  <div class="bar"><a target="_blank" rel="noopener" href="${book}#b${e.ep}">核对九格分镜 ↗</a>${s.status==='received'&&s.qc?.sha256?`<a download="EP0${e.ep}.mp4" href="${src}">下载原片 ↓</a>`:''}</div></div></div>`
 }).join('')}</div>
 <p>原片含现场声。后期另加耳返、对讲声、屏幕文字及 ${esc(p.subtitlePolicy.font)} 马来文字幕。</p>
 <a href="/pilot.zip?id=${id}" download="LAYAR-EP01-03.zip">下载制作包 ↓</a></div>`
}
function approve(p){
 if(p.demo)return `<p>本地模拟，无远程写入，不使用积分。</p>${button('C','C　执行零积分演练')}`
 return `<h3>${p.pilot?'仅前 3 集样片报价':p.pilotConsent?'余集报价':'本季报价'} ${fmt(p.total)} 积分 · 余额快照 ${fmt(p.balance)}</h3>
 ${p.pilotConsent?'<p>已验收的前三集保留，已用 '+fmt(p.prior)+' 积分。合计 '+fmt(p.prior+p.total)+' 积分。</p>':''}<p>Seedance 2.5 Flash · 480p · 9∶16 · 原声　每集按计划拼接，不自动重拍或收费导出。\n已锁定图片 ID　${esc(p.refs.join('　'))}</p>
 ${p.framing?'<p>'+esc(p.framing)+'</p>':''}
 ${p.subtitlePolicy?.includeChinese===false && p.subtitlePolicy?.language==='ms-MY'?'<p>后期只上马来文字幕 · '+esc(p.subtitlePolicy.font)+' · 无标点和人物标签</p>':''}
 ${p.localLock?`<div class="bar"><a href="/pilot-review?id=${encodeURIComponent(p.id)}" target="_blank" rel="noopener">前三集剧本和分镜 ↗</a><a href="/pilot.zip?id=${encodeURIComponent(p.id)}" download="LAYAR-EP01-03.zip">制作包 ↓</a></div>`:''}
 ${checkbox('pay','我已核对下方全部提示词，授权本季按逐条报价生成并扣取上述总额。')}
 ${checkbox('vision','同意仅将本季新回片的每秒抽帧图和脚本给 Codex 做画面复核。')}
 ${checkbox('upload','同意仅将本季审核通过的新回片上传至 ChatCut 独立工程，关闭转写。')}
 <label>输入本季准确积分金额<input type="number" id="credits" min="0" step="any"></label>
 <div class="bar">${p.pilotConsent?'':button('back',p.localLock?'返回锁定稿':'返回 B 调整方案','','secondary')}${button('C','C　授权扣费并开始本季制作')}</div>`
}
function localReview(p){
 const tag='?id='+encodeURIComponent(p.id)
 const short=p.localLock.digest.slice(0,12)
 const clips=['开场','示范故事','抉择']
 return `<div class="pilot">
 <small>群像版 V${esc(p.localLock.version)}　·　已在本机锁定　/　${esc(short)}</small>
 <h2>前三集剧本与分镜</h2>
 <div class="bar"><a class="pilotMain" href="/wardrobe${tag}" target="_blank" rel="noopener">查看跨周剧情及换装表 ↗</a></div>
 <p>21 人角色表与 9 张定妆图已锁定。按出镜表使用参考图。</p>
 <div class="bar"><a class="pilotMain" href="/pilot-review${tag}" target="_blank" rel="noopener">打开图文审阅册 ↗</a>
 <a href="/pilot.pdf${tag}" target="_blank" rel="noopener">PDF · 12 页 ↗</a><a href="/pilot.zip${tag}" download="LAYAR-EP01-03.zip">制作包 ↓</a></div>
 ${clips.map((t,i)=>`<div class="pilotItem"><h3>EP 0${i+1}　${t}</h3><p>${esc(p.episodes[i].hook)}</p>
 ${['剧本','九格分镜','提示词'].map((s,k)=>`<a target="_blank" rel="noopener" href="/pilot-review${tag}#${'ebp'[k]}${i+1}">${s} ↗</a>`).join('　')}</div>`).join('')}
 <details><summary>查看已锁定的角色和场景</summary><pre>${esc(p.direction.bible+'\n\n'+p.direction.look)}</pre></details>
 <p>${esc(p.framing||'')}</p>
 <p class="valid">${p.localLock.creativeApproval?.digest===p.localLock.digest?'跨周剧情与服装已定稿':'当前仅供审阅'} · 新版未询价或下单</p>
 <details><summary>单独授权前三集询价</summary>
 ${checkbox('permitStill','确认以上三张定妆图的使用权。复用已有的 Higgsfield 图片，仅在缺失时传图，不上传场景图。')}
 ${checkbox('onlyQuote','同意对这三条已审提示词询价，不生成或扣费。')}
 ${button('quotePilot','仅用三张定妆图询价','','secondary')}</details></div>`
}
function costumeOverview(p){
 if(!p.wardrobe)return ''
 const {people,schedule}=p.wardrobe
 const table=people.map(person=>'<h3>'+esc(person.name)+(person.lead?' · 主角':'')+'</h3>'+person.looks.map(s=>'<p>'+esc(s.code+'　'+s.clothes)+'</p>').join('')).join('')
 const calendar=schedule.map(r=>'<p>'+esc('EP'+r.ep+' · '+r.day+' · '+r.scene+'　'+r.wear.join(' / ')+'　'+r.change+' '+r.detail)+'</p>').join('')
 return '<details><summary>全季服装表 · 每位主角至少三套 · '+schedule.length+' 集</summary>'+table+'<h3>剧情日与换装</h3>'+calendar+'</details>'
}
function project(p){
 const name=`<div class="bar"><h2>${esc(p.title)}</h2><span>${p.n} 集 × ${p.d} 秒 · 上限 ${p.cap} 积分 · ${p.demo?'本地演练':'正式项目'}</span></div>`
 let area=''
 if(p.running)area=`<p>${esc(p.progress)}　${p.stop?'已请求暂停':''}</p><progress></progress>${p.stop?'':button('stop','在下一安全点暂停','','secondary')}`
 else if(p.error)area=`<p class="warn">已暂停　${esc(p.error)}</p>${['A','B'].includes(p.gate)?button('retry','重试未完成的策划或询价')+(p.gate==='B'&&!p.pilotConsent?button('back','调整设定','','secondary'):''):p.consent?button('resume','我已核实原订单，按原预算恢复','','secondary'):''}`
 else if(p.gate==='B')area=lock(p)
 else if(p.gate==='C'&&p.localLock?.state==='generationOnly')area=pilotSources(p)
 else if(p.gate==='C')area=p.localLock?.state==='review'?localReview(p):approve(p)
 else if(p.gate==='D')area=`<p>${p.demo?'30 秒校准信号会触发定格与静音提示。仅验证流程。':'逐集打开下方 ChatCut 链接。核对脸、口型、对白与画外音、音量、字幕、剧情和观众反馈。抽帧结果无法代替完整观看。'}</p>
 <label>复盘记录<textarea id="memory">${p.demo?'本机校准演练，未生成新剧。':''}</textarea></label>${checkbox('accept','已核对审片结果并同意整季工程验收。')}${button('D','D　验收归档 · 不发布')}`
 else area=`<p>已归档 · 未发布</p><p>${esc(p.memory)}</p>${p.pilot?extendNote(p)+button('extend','保留 3 集和账单 · 用 Codex 规划余集并询价'):''}`
 const version=p.localLock||p.pilotLock
 const signed=version?.creativeApproval
 const confirmation=signed && signed.digest===version.digest?`<p class="valid">V${esc(version.version)} · ${esc(signed.scope)}已定稿　${esc(signed.at.slice(0,10))}</p>`:''
 return `<section>${name}${confirmation}${costumeOverview(p)}${area}</section>${p.episodes.length?`<h3 style="margin-top:22px">逐集提示词和审片　${p.episodes.length} / ${p.n}</h3>${episodes(p)}`:''}
 <details><summary>审批记录</summary><pre>${esc(p.events.map(r=>r.join('　')).join('\n'))}</pre><a href="/producer-data?id=${esc(p.id)}" download="LAYAR-${esc(p.id)}.json">下载项目记录</a></details>`
}
function draw(){
 const i=current?'ABCD'.indexOf(current.gate):0
 $('gates').innerHTML=['A　选题立项','B　锁定设定','C　提示词与费用','D　整季验收'].map((v,k)=>`<div class="${k===i?'now':k<i||i===-1?'past':''}">${v}</div>`).join('')
 $('work').innerHTML=current?project(current):library()
 forecast()
}
function showError(s=''){
 $('error').hidden=!s
 $('error').textContent=s
}
async function request(path,data){
 const res=await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json','X-Layar':'1'},body:JSON.stringify(data)}:{})
 const r=await res.json()
 if(!res.ok)throw Error(r.error||'服务不可用')
 return r
}
async function refresh(id='',poll=false){
 const v=++version
 clearTimeout(timer)
 try{
  const r=await request('/producer-data'+(id?'?id='+encodeURIComponent(id):''))
  if(v!==version)return
  current=r.current;stories=r.stories;castInit(current,r.kit)
  $('switch').innerHTML='<option value="">选题库 · 新剧</option>'+r.projects.map(x=>`<option value="${esc(x.id)}">${esc(x.gate)} · ${esc(x.title)} ${x.running?'运行中':x.error?'暂停':''}　${x.id.slice(-4)}</option>`).join('')
  $('switch').value=id
  $('evidence').textContent='本机演练使用合成色块，真实联动需要各平台单独授权。'
  if(!poll)history.replaceState({},'',id?'?id='+encodeURIComponent(id):'/producer')
  draw()
  if(current?.running)timer=setTimeout(()=>refresh(id,true),1800)
 }catch(e){showError(e.message)}
}
async function act(op,demo=false){
 if(busy)return
 const p=current
 let data={op,id:p?.id,rev:p?.rev}
 if(op==='A')Object.assign(data,{demo,story:choice,n:+$('n').value,d:+$('d').value,cap:+$('cap').value,codex:$('codex')?.checked,pilot:$('pilot')?.checked})
 if(op==='B')Object.assign(data,{direction:Object.fromEntries(['bible','arc','look'].map(k=>[k,$(k).value])),refs:$('refs')?.value,rights:$('rights')?.checked})
 if(op==='B'&&castKit){
   if(!$('transferPictures').checked||!$('rights').checked){showError('未传送任何图片。只想保留设定时，请点「保存本机草稿」。');return}
   Object.assign(data,{edition,hashes:selection(edition,p.n),transferPictures:true})
 }
 if(op==='quotePilot'){
   if(!$('permitStill').checked||!$('onlyQuote').checked){showError('尚未同时授权传图与询价，仍为本机审阅。');return}
   Object.assign(data,{rights:true,transferPictures:true,quoteOnly:true,hash:p.localLock.digest})
 }
 if(op==='C')Object.assign(data,{stamp:p.stamp,credits:$('credits')?.value,pay:$('pay')?.checked,vision:$('vision')?.checked,upload:$('upload')?.checked})
 if(op==='D')Object.assign(data,{accept:$('accept').checked,memory:$('memory').value})
 if(op==='extend'){
   data.codex=true
   if(p.casting&&castKit)Object.assign(data,{hashes:selection(p.casting.plan,p.planned),transferPictures:!$('transferPictures')||$('transferPictures').checked})
 }
 if(op==='resume')data.confirm=p.stamp
 busy=true;showError();clearTimeout(timer);++version
 try{
  const result=await request('/producer-api',data)
  await refresh(result.id)
  $('gates').scrollIntoView({block:'start'})
 }catch(e){showError(e.message);if(p?.running)await refresh(p.id)}
 finally{busy=false}
}
$('capacity').addEventListener('input',forecast)
$('switch').onchange=e=>{showError();choice='';refresh(e.target.value)}
$('work').addEventListener('change',forecast)
$('work').addEventListener('click',e=>{
 const t=e.target.closest('button')
 if(!t||busy)return
 if(t.dataset.version){
  if(edition===t.dataset.version)return
  captureDraft();edition=t.dataset.version;showError();draw();return
 }
 if(t.id==='saveCast'){
  captureDraft()
  try{localStorage.setItem(draftTag,JSON.stringify({edition,variations}));$('localStatus').textContent='草稿已保存在本机浏览器。未修改立项记录，未上传或调用生成。';showError()}catch{showError('浏览器未能保存草稿，请检查本机存储。')}
  return
 }
 if(t.dataset.id){choice=t.dataset.id;draw();$('chosen').scrollIntoView({block:'nearest'})}
 if(t.dataset.op)act(t.dataset.op)
})
$('demo').onclick=()=>act('A',true)
choice=new URLSearchParams(location.search).get('story')||''
refresh(new URLSearchParams(location.search).get('id')||'')
