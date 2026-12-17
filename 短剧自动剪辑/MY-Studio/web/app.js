const $=s=>document.querySelector(s), esc=x=>String(x??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),pad=n=>String(n).padStart(2,'0')
const team={script:'编剧组',art:'视觉美术组',acting:'摄影与表演组',sound:'剪辑与声音组'},out={script:'剧本与剧情连续性',art:'角色 服装 道具 场景',acting:'分镜与动作设计',sound:'预剪辑与声音设计'}
const stages={brief:'制片立项',director:'AI 总导演',teams:'四组并行交付',gate:'导演审查',reserved:'Higgsfield 交接',submitted:'等待原片',score:'素材审片与评分',edit:'后期剪辑',blind:'独立观众审片',verdict:'判断是否通过',fix:'定位问题与修复',final:'最终成片',memory:'制作经验与审美记录',done:'全剧已完成'}
const sample={script:'0–10 秒核对画面信号，10–20 秒核对声画，20–30 秒检查尾帧。无剧情。',art:'蓝 棕 绿三色测试板，无演员。',acting:'14 段固定画面，13 个切点。',sound:'每个剪点一次提示音，前四秒三句测试字幕。'}
let p,tab='flow',selected='',timer,poller,working=false
const idx=s=>Object.keys(stages).indexOf(s),F=(name,text,value='',rows=3)=>'<label>'+text+'<textarea name="'+name+'" rows="'+rows+'" required>'+esc(value)+'</textarea></label>',I=(name,text,value='',type='text',more='')=>'<label>'+text+'<input type="'+type+'" name="'+name+'" value="'+esc(value)+'" '+more+' required></label>',C=(name,text)=>'<label><input type="checkbox" name="'+name+'"> '+text+'</label>',B=(label,act='',cls='')=>'<button type="button" class="'+cls+'" data-act="'+act+'">'+label+'</button>',go=t=>'<button type="submit" class="primary fit">'+t+'</button>',box=t=>'<div class="box">'+esc(t)+'</div>',note=t=>'<div class="note">'+t+'</div>',tip=t=>'<p>'+t+'</p>',fields=f=>'<form id="task">'+f+'</form>'
function toast(t){const el=$('#toast');el.textContent=t;el.hidden=false;clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,4800)}
async function req(path,body){let r=await fetch(path,body?{method:'POST',headers:{'X-Layar':'1'},body:body instanceof File?body:JSON.stringify(body)}:{});let d=await r.json();if(!r.ok)throw Error(d.error||'请求失败');return d}
function vals(f){let a=Object.fromEntries(new FormData(f));for(let c of f.querySelectorAll('input[type=checkbox]'))a[c.name]=c.checked;return a}
async function load(id){let ls=await req('/list');$('#picker').innerHTML=ls.map(q=>'<option value="'+q.id+'">'+esc((q.demo?'[演练] ':'')+q.title)+'</option>').join('');$('#picker').value=ls.some(q=>q.id===id)?id:ls[0].id;p=await req('/project?id='+$('#picker').value);selected='';draw()}
async function previewRun(){
 const locked=p.id,rev=p.rev
 try{
  const tasks=await req('/prompts?id='+p.id)
  if(p.id!==locked||p.rev!==rev)return toast('任务已更新，请重新预览')
  const details=tasks.map(t=>'<details><summary>'+esc(t.name)+' · 查看完整任务</summary>'+box(t.text)+'</details>').join('')
  const consent=p.demo?'本次用预设文字和校准片，不调用模型，不扣费。':'下列文字将通过本机 Codex CLI 提交，使用你的 Codex 额度。每项独立调用，最多并行 4 项。不会提交 Higgsfield 订单或自动发布。'
  modal(p.demo?'演练 · '+tasks.length+' 项':'授权 Codex · '+tasks.length+' 项',note(consent)+details+'<br>'+B(p.demo?'开始离线演练':'确认发送这些文字','launch','primary fit'))
  const b=$('[data-act=launch]')
  b.onclick=()=>{if(locked===p.id&&rev===p.rev)move('run',{consent:!p.demo});else toast('任务已更新，请重新预览')}
 }catch(e){toast(e.message)}
}
function agentPanel(){
 let b=p.batch||{},run=b.running,txt=''
 if(b.jobs)txt=Object.entries(b.jobs).map(([k,j])=>'<div class="job"><span>'+({director:'总导演',audit:'导演复核',...team})[k]+'</span><span class="'+(j.status==='done'?'green':'amber')+'">'+({running:'执行中',done:'已交付',error:'需重试',interrupted:'已中断'})[j.status]+'</span></div>'+(j.error?tip(esc(j.error)):'')).join('')
 if(run)return '<div class="runner">'+txt+tip('可关闭网页，保留本机服务。暂停后未返回的结果将被丢弃，已发出的调用仍可能消耗额度。')+'</div>'
 let left=4-Object.keys(p.teams).length
 let label={director:p.draft?'重拟导演计划':'拟定导演计划',teams:'并行处理剩余 '+left+' 组',gate:'复核四组方案'}[p.stage]
 let button=p.demo||p.codex?B((p.demo?'离线演练':'Codex')+' · '+label,'preview','fit'):tip('未找到 Codex CLI，可用交接单。')
 return '<div class="runner">'+txt+button+(p.stage==='gate'&&p.audit?box(p.audit):'')+'</div>'
}
async function move(op='next',data={},file){if(working)return;working=true;try{let a=file?await req('/upload?id='+p.id+'&rev='+p.rev,file):await req('/api',{...data,id:p.id,rev:p.rev,op});$('#dialog').close();tab='flow';await load(a.id);toast(a.events.at(-1)[2])}catch(e){if($('#dialog').open)$('#bad').textContent=e.message;else toast(e.message)}finally{working=false}}
function modal(title,html){let d=$('#dialog');d.innerHTML='<div class="split"><h2>'+title+'</h2>'+B('✕','close')+'</div><div id="bad" role="alert"></div>'+html;const nested=d.querySelector('#task');if(nested)nested.id='dialog-task';d.showModal()}
function download(name,txt){let url=URL.createObjectURL(new Blob([txt],{type:'application/json'}));let a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function setup(edit=false){let u=edit?p:{n:45,duration:30,gen:30,model:'flash'};modal(edit?'调整剩余制作计划':'新建一部短剧','<form id="setup">'+(!edit?I('title','项目名称','','text','maxlength="80"'):'')+'<div class="cols">'+I('n','整部集数 · 40–50',u.n,'number','min=40 max=50')+I('duration','每集成片秒数 · 30–40',u.duration,'number','min=30 max=40')+I('gen','每集新生成秒数 · 最多 30',u.gen,'number','min=4 max=30')+'<label>模型 · 480p<select name="model"><option value="flash">2.5 Flash</option><option value="standard">2.5 标准版草稿</option></select></label></div><div id="calc"></div>'+tip('仅在本机规划。调整集数或秒数会要求重新审查本集时间线。已完成的集数保留。')+go(edit?'更新计划':'建立空项目')+'</form>');let f=$('#setup');f.elements.model.value=u.model;f.oninput=()=>{let a=vals(f),cost=Number(a.gen)*(a.model=='flash'?2:3),v=(edit?p.stats.used+p.stats.pending:0)+(a.n-(edit?p.ep-1:0))*cost;$('#calc').innerHTML=note('估计 '+cost+' / 集　全季 '+v+' 积分<br>'+(v>3000?'超上限 '+(v-3000)+'，只能存为规划':v>2500?'动用弹性额度 '+(v-2500)+' · 还可用 '+(3000-v):'目标内 · 距上限 '+(3000-v))+'<br>每集需已有画面或另计素材 '+Math.max(0,a.duration-a.gen)+' 秒')};f.oninput();f.onsubmit=e=>{e.preventDefault();move(edit?'change':'create',vals(f))}}
function graph(){
 let s=p.stage,ord=idx(s),lines='',nodes=''
 const edge=(d,back=false)=>{lines+='<path fill="none" d="'+d+'" stroke="'+(back?'#526a64':'#49535b')+'" stroke-width="1.35" '+(back?'stroke-dasharray="4 4"':'')+' marker-end="url(#arr)"/>'}
 function n(k,x,y,w,t,code,status){
  let state=status||(k===s?'live':k==='fix'?(p.round>1?'done':'future'):s==='fix'&&['edit','blind','verdict'].includes(k)&&!p.feedback.length?'future':idx(k)<ord?'done':'future')
  if(k==='reserved'&&s==='submitted')state='live'
  let num=state==='done'?'✓':code
  nodes+='<g tabindex="0" role="button" aria-label="'+t+'" class="node '+state+'" data-node="'+k+'" transform="translate('+(x-w/2)+' '+(y-23)+')"><rect width="'+w+'" height="46" rx="10"/><text class="sym" x="12" y="28" font-size="11" font-family="monospace">'+num+'</text><text x="'+(w/2+8)+'" y="28" font-size="13.6" font-weight="550" text-anchor="middle">'+t+'</text></g>'
 }
 edge('M380 69V92');n('brief',380,46,158,'你 · 总制片人','01');n('director',380,116,158,'AI 总导演','02')
 Object.keys(team).forEach((k,i)=>{let x=90+i*163,h=152+6*i,v=p.teams[k]?'done':s==='teams'?'live':'future';edge('M'+(350+20*i)+' 139 V'+h+' H'+x+' V198');edge('M'+x+' 245V278');edge('M'+x+' 325V'+(343+i*5)+'H'+(350+i*20)+'V378');n(k,x,222,147,team[k],'0'+(i+3),v);n(k,x,302,158,out[k],'↳',v)})
 edge('M380 425V454');edge('M380 501V530');edge('M380 577V609H825V578')
 n('gate',380,402,156,'导演审查','07');n('reserved',380,478,188,'Higgsfield 生成','08');n('score',380,554,184,'素材审片与评分','09');n('edit',825,554,191,'ChatCut 剪辑','10')
 edge('M921 554H967V46H915');n('blind',825,46,178,'独立观众审片','11');edge('M825 69V92');n('verdict',825,116,150,'是否通过','12')
 edge('M800 139V168H742V278');edge('M850 139V168H903V278')
 lines+='<text x="729" y="229" text-anchor="middle" fill="#e9ad88" font-size="13">不通过</text><text x="902" y="229" text-anchor="middle" fill="#8ed9ba" font-size="13">通过</text>'
 n('fix',742,302,145,'定位与修复','↺');n('final',903,302,111,'最终成片','13');edge('M742 325V402H459',true);edge('M903 325V454');n('memory',846,478,202,'制作经验与审美记录','14');edge('M846 455V377H662V141H478V116H460',true)
 return '<svg viewBox="0 0 1000 640" role="img" aria-label="制作工作流"><defs><marker id="arr" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0L6 3L0 6" fill="none" stroke="#79858e"/></marker></defs>'+lines+nodes+'</svg>'
}
function media(kind){let m=p.media.filter(x=>x.kind===kind).at(-1);return m?'<video controls preload="metadata" playsinline src="/video?id='+p.id+'&file='+m.file+'"></video>'+tip(m.width+' × '+m.height+' · '+m.seconds+' 秒 · '+m.fps+' fps'):''}
function task(){
 let s=p.stage,v=p.stats,extra=p.duration-p.gen,order=p.ledger[p.order]
 if(p.paused)return note('项目已暂停。外部已提交的任务不会随之取消。')+B('继续工作','pause','primary fit')
 const lab='<div class="over">EP '+pad(p.ep)+'　/　REV '+pad(p.round)+'</div><h2>'+stages[s]+'</h2>'
 const pack=B('下载交接单','pack')+B('复制给 Codex','copy')
 const sync='<div class="row">'+pack+'</div>'
 let a=p.notes.length?note('最近反馈 · '+esc(p.notes.at(-1))):''
 if(p.batch?.running)return lab+agentPanel()
 if(p.bible&&['brief','director','teams','gate'].includes(s))a+='<details><summary>全剧设定</summary>'+box(p.bible)+'</details>'
 if(['director','teams','gate'].includes(s))a+=agentPanel()
 if(s==='brief')a+=tip('写清目标观众、主语言、前三秒要传达什么，以及本集结尾。')+fields((p.bible?'':F('bible','全剧设定 · 主线 结局 角色语言 参考编号', '',5))+F('brief','第 '+p.ep+' 集制作要求','',7)+go('送交总导演'))
 if(s==='director')a+=box(p.brief)+tip('审阅计划后批准。进入下一步再确认四组任务。手动改写后将按新文本分工。')+fields(F('direction','导演意图与时间线',p.draft||'',8)+go('批准计划并分发'))+'<details><summary>手工交接 · 导入 JSON</summary>'+sync+B('导入导演和四组 JSON','paste','fit')+'</details>'
 if(s==='teams'){
   let cnt=Object.keys(p.teams).length
   a+=tip('各组可以独立提交。四组完成后自动进入导演审查。')+'<div class="split"><small>交付进度</small><b>'+cnt+' / 4</b></div><div class="meter"><i style="width:'+cnt*25+'%"></i></div><br>'
   for(let k of Object.keys(team)){a+='<button type="button" class="card" data-act="dept-'+k+'"><span class="split">'+team[k]+'<small class="'+(p.teams[k]?'green':'amber')+'">'+(p.teams[k]?'已提交 ✓':'待交付 ↗')+'</small></span><span>'+out[k]+'</span></button>'}
   a+=p.demo?B('填入示例数据','simulate','fit'):B('导入四组 JSON','paste','fit')
   a+=sync
 }
 if(s==='gate'){
  a+=tip('先复核人物、走位、语言和声源。只有总导演确认后才可预留。')
  for(let k in team)a+='<details><summary>'+team[k]+'</summary>'+box(p.teams[k])+B('退回修改','return-'+k)+'</details>'
  if(p.media.some(x=>x.kind==='raw'))a+=B('沿用原片重剪 · 0 积分','recut','primary fit')+'<hr>'
  let plan=[p.direction,...Object.keys(team).map(k=>p.teams[k])].join('\n')+'\n竖屏 9:16 480p '+p.gen+' 秒 仅现场说话人开口 画外音与现场分开 不加配乐和字幕'
  a+=fields(F('plan','生成提示词 · 交接前可改',plan,6)+'<label>锁定参考图编号或文件名<input name="refs" placeholder="留空为纯文字"></label>'+(extra?F('reuse','剩余 '+extra+' 秒素材来源'):'')+I('cost','核对本次 '+(p.demo?'模拟':'实际')+' 报价 · 积分',v.base,'number','min=0.01 step=0.01')+C('confirm','已核对提示词 参考图和报价')+C('flex','若预计超过 2500 同意使用弹性额度')+(p.model==='standard'?C('draft','已知标准版 480p 是草稿'):'')+go('批准并预留 · 不会自动扣费'))
 }
 if(s==='reserved')a+=note('预留 '+order.cost+' 积分 · 尚未发送。'+(p.demo?'以下全部为演练数据。':'把生成交接单交给现有 Higgsfield 连接。若不确定是否成功，先查任务，禁止重复提交。'))+sync+fields(I('job','Higgsfield 任务号',p.demo?'SIM-'+order.id:'')+I('cost','确认费用',order.cost,'number','step=0.01 min=0')+go('登记已提交的任务'))+'<br>'+B('撤销未发送预留','release')
 if(s==='submitted'||s==='edit'){
  a+=s==='edit'?media('raw')+box(p.editnote)+tip('新建时间线，按实测声画剪辑。导入已导出的成片供盲审。')+sync:box('任务号 '+order.job)
  a+=p.demo?B('模拟回片 · 校准视频','mock','primary fit'):'<label>导入本机 MP4 · 最大 400 MB<input type="file" accept="video/mp4" id="upload"></label>'
  if(s==='submitted')a+='<hr>'+B('任务失败 · 核账','failed')
 }
 if(s==='score')a+=media('raw')+tip('低于 80 分自动进入修复。关键错误可直接退回。')+fields('<div class="cols">'+[['story','剧情',25],['performance','表演',20],['sync','音画同步',15],['picture','画质',15],['continuity','连戏',15],['cut','可剪性',10]].map(([k,t,m])=>I(k,t+' / '+m,p.demo?m:'','number','min=0 max='+m)).join('')+'</div>'+F('note','剪辑意见与时间点',p.demo?'演练校准信号，非真实评分':'')+C('reject','发现严重问题 退回修复')+go('提交评分'))
 if(s==='blind')a+=note('新窗口只展示本次视频和三个问题。请让没看过脚本的人独立填写。')+'<a class="card" target="_blank" rel="noopener" href="/review?token='+p.token+'">打开本机盲审页 ↗</a>'+B('读取盲审结果','reload','fit')
 if(s==='verdict')a+=media('cut')+['剧情复述','疑惑与时间点','付费意愿'].map((t,i)=>'<small>'+t+'</small>'+box(Object.values(p.review)[i])).join('')+fields(F('reason','结论与依据',p.demo?'校准演练完成':'')+C('checked','完成正常 静音 纯听三遍复核')+'<div class="row"><button type="submit" value="fix">退回修复</button><button class="primary" type="submit" value="pass">通过</button></div>')
 if(s==='fix')a+=fields('<label>修复负责人<select name="team"><option value="">直接回导演审查</option>'+Object.entries(team).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('')+'</select></label>'+F('repair','问题 时间点 修复方案',p.demo?'验证重剪路径':'')+go('发起新修订'))
 if(s==='final')a+=media('cut')+fields(C('confirm','确认交付这个版本 不对外发布')+go('确认最终成片'))
 if(s==='memory')a+=fields(F('note','确认要沿用的经验',p.demo?'保留音效单独调节':'',5)+go('归档并回写导演手册'))
 if(s==='done')a+=note('全季记录已归档。')+B('导出全部记录','archive')
 if(p.memory.length)a+='<details><summary>继承的导演经验</summary>'+p.memory.map(box).join('')+'</details>'
 return lab+a
}function inspect(k){
 if(team[k]&&p.stage==='teams'&&!p.paused&&!p.batch?.running)return dept(k)
 let t=team[k]||stages[k], x=p.teams[k]||({brief:p.brief,director:p.direction,gate:p.plan,reserved:p.ledger[p.order]?.job,fix:p.notes.join('\n'),memory:p.memory.join('\n'),score:p.score&&JSON.stringify(p.score),edit:p.editnote,verdict:p.review&&Object.values(p.review).join('\n')})[k]
 modal(t,(x?box(x):tip((out[k]||t)+' · '+(k===p.stage?'请在当前任务区操作':'暂无交付记录')))+(k==='final'&&p.final?media('cut'):'')+B('返回制作台','close','fit'))
}
function dept(k){modal(team[k],tip(esc(p.direction))+fields(F(k,out[k],p.teams[k]|| (p.demo?sample[k]:''),7)+go('提交部门成果')))}
function draw(){
 clearTimeout(poller)
 if(p.batch?.running)poller=setTimeout(()=>load(p.id).catch(()=>toast('未连接本地服务，请刷新')),900)
 $('#tag').textContent=p.paused?'已暂停':p.demo?'演练 · 0 消耗':stages[p.stage]
 $('#actions').innerHTML=(p.demo?B('从导演开始演练','trial'):'')+B('↓  导出记录','archive')+B(p.paused?'▷  恢复':'Ⅱ  暂停','pause')+B('↻','reload')
 let v=p.stats
 $('#stats').innerHTML=[['当前集数','EP '+pad(p.ep)+' <em>/ '+p.n+'</em>'],['成片 / 新生成',p.duration+'s <em>/ '+p.gen+'s</em>'],['本地记账 / 预留',v.used+' <em>/ '+v.pending+'</em>'],['预计整部 · credits','<span class="'+(v.forecast>2500?'amber':'green')+'">'+v.forecast+'</span> <em>/ 3000</em>']].map(([t,x])=>'<div><small>'+t+'</small><b>'+x+'</b></div>').join('')+'<div><div class="split"><small>目标 2500</small><small>上限 3000</small></div><div class="meter '+(v.forecast>2500?'overage':'')+'"><i style="width:'+Math.min(100,v.forecast/30)+'%"></i></div><small>'+(v.forecast>3000?'超出 '+(v.forecast-3000):'预计余量 '+(3000-v.forecast).toFixed(1))+'</small></div>'
 document.querySelectorAll('.nav').forEach(e=>e.classList.toggle('sel',e.dataset.view===tab))
 let h=''
 if(tab==='flow')h='<div class="layout"><div class="board"><div class="bar"><b>工作流全景</b><div class="legend"><span class="green">已交付</span><span class="amber">当前</span><span>待执行</span></div></div><div class="canvas">'+graph()+'</div><div class="strip">'+(p.demo?'演练模式 · 使用色块和提示音验证流程，不发送订单。':'本地版 · 生成和剪辑通过任务单与文件交接。')+' 虚线表示反馈路径。</div></div><aside>'+task()+'</aside></div>'
 if(tab==='budget')h='<div class="layout"><div class="sheet"><div class="split"><h2>整部预算规划</h2>'+(!p.demo?B('调整计划','change'):'')+'</div>'+tip('2026-12-16 Higgsfield 询价 · Flash 480p · 参考图和声音。表内只计首轮生成，余量可用于视觉设定、重试与补拍。')+'<table><tr><th>集数</th><th>每集新生成</th><th>首轮</th><th>余量</th></tr>'+[40,45,50].flatMap(n=>[25,27,30].map(d=>'<tr><td>'+n+'</td><td>'+d+' 秒</td><td>'+n*d*2+'</td><td class="'+(n*d*2>2500?'amber':'green')+'">'+(3000-n*d*2)+'</td></tr>')).join('')+'</table><hr>'+tip('若成片长于新生成部分，应列明已有画面、道具屏幕或另购镜头。每条最长 30 秒。标准版 480p 为草稿，按 3 积分 / 秒估算，升级另计。')+'</div><aside><h2>预算账本</h2>'+box((p.model==='flash'?'Flash':'标准版草稿')+' · '+v.base+' 积分 / 集')+tip('总账为已登记费用、已预留订单与剩余集数估算的合计。预估不会自动扣款。')+(p.demo||p.paused?'':B('登记其他已发生费用','extra','fit'))+'<hr>'+p.ledger.slice().reverse().map(o=>box('EP '+pad(o.ep)+' · '+o.cost+' · '+({reserved:'预留',submitted:'外部已提交',settled:'已记账',cancelled:'已释放'})[o.state]+' '+(o.reason||o.job||o.id))).join('')+'</aside></div>'
 if(tab==='log')h='<div class="layout"><div class="sheet"><h2>操作记录</h2>'+p.events.slice().reverse().map(([d,e,t])=>'<div class="line"><small>'+d.slice(0,19).replace('T',' ')+'　 EP '+pad(e)+'</small>　'+esc(t)+'</div>').join('')+'</div><aside><h2>已交付版本</h2>'+p.episodes.map(o=>'<a class="card" target="_blank" href="/video?id='+p.id+'&file='+o.final+'">EP '+pad(o.ep)+'　'+esc(o.note)+'</a>').join('')+tip('下载项目 JSON 记录可查看历史意见、各次回片、实际任务号与费用。')+B('下载 JSON','archive','fit')+'</aside></div>'
 if(tab==='research')h='<section class="sheet"><h2>工作室资料室</h2><div class="matrix">'+[['manual','01　使用说明','推荐模型、接入边界和运行方法'],['language','02　三语对白','本地语料、角色关系和 16 组试读'],['market','03　题材调研','流量证据、付费指标及测试方式'],['tech','04　后期实测','OpenMontage 24 fps 与声音校准'],['cinema','05　Cinema Studio','镜头控制与跨集一致性'],['integration','06　联动与审批','播放 6 秒实测片，查看 14 个环节分工'],['ms-stories','07　马来剧选题','本地市场证据与六个原创故事'],['ms-dialogue','08　马来口语表演','熟人俚语、家庭称谓与直播间试读']].map(([u,t,d])=>'<a class="card" target="_blank" href="/'+u+'"><h3>'+t+' ↗</h3><span>'+d+'</span></a>').join('')+'</div>'+B('新建独立演练','demo')+'</section>'
 $('#page').innerHTML=h
}
document.addEventListener('submit',async e=>{
 if(!['task','dialog-task'].includes(e.target.id))return
 e.preventDefault();let f=e.target,a=vals(f)
 if(f.dataset.kind==='bundle'){
  try{let data=JSON.parse(a.payload)
    if(!data||typeof data!=='object'||Object.keys(team).some(k=>typeof data[k]!=='string'||!data[k].trim()))throw Error('请提供四组完整字符串')
    if(p.stage==='director'&&(typeof data.direction!=='string'||!data.direction.trim()))throw Error('请补充导演计划 direction')
    return move('bundle',Object.fromEntries(['direction',...Object.keys(team)].map(k=>[k,data[k]])))
  }catch(err){$('#bad').textContent=err instanceof SyntaxError?'JSON 格式有误，请检查引号和逗号':err.message;return}
 }
 if(p.stage==='verdict')a.accept=e.submitter?.value==='pass'
 if(f.dataset.kind==='recut')a.recut=true
 if(f.dataset.team)a.team=f.dataset.team
 return move(f.dataset.op||'next',a)
})
document.addEventListener('change',e=>{if(e.target.id==='upload'&&e.target.files.length){const selectedFile=e.target.files[0];e.target.value='';move('upload',{},selectedFile)}})
document.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)&&e.target.dataset.node){e.preventDefault();inspect(e.target.dataset.node)}})
document.addEventListener('click',async e=>{
 let n=e.target.closest('[data-node]');if(n)return inspect(n.dataset.node)
 let b=e.target.closest('button');if(!b)return
 if(b.dataset.view){tab=b.dataset.view;draw();return}
 let k=b.dataset.act||''
 if(b.id==='create')setup()
 if(k==='preview')return previewRun()
 if(k==='trial')return move('trial')
 if(k==='change')setup(true)
 if(k==='close')$('#dialog').close()
 if(k==='pause'||k==='demo')await move(k)
 if(k==='reload')await load(p.id)
 if(k.startsWith('dept-'))dept(k.slice(5))
 if(k==='simulate'&&p.demo)await move('next',Object.fromEntries(Object.entries(sample).filter(([key])=>!p.teams[key])))
 if(k==='mock'&&p.demo)await move('next')
 if(k==='archive'||k==='pack'||k==='copy'){
  try{let packet=await req('/'+(k==='copy'?'pack':k)+'?id='+p.id);if(k==='copy'){await navigator.clipboard.writeText(JSON.stringify(packet,null,2));toast('已复制任务包')}else download(p.id+'-'+pad(p.ep)+'-'+k+'-v'+p.rev+'.json',JSON.stringify(packet,null,2))}catch(err){toast(err.message)}
 }
 if(k==='paste'){modal('导入前期方案',tip('JSON 字段 direction、script、art、acting、sound 均为字符串。')+fields(F('payload','粘贴 JSON','',8)+go('导入并送交导演审查')));$('#dialog form').dataset.kind='bundle'}
 if(k.startsWith('return-')){modal('导演退回',fields(F('reason','指出问题及修改要求')+go('退回部门')));$('#dialog form').dataset.op='back';$('#dialog form').dataset.team=k.slice(7)}
 if(k==='recut'){modal('沿用已有素材',fields(F('editnote','重剪要求',p.notes.at(-1)||'')+go('交给剪辑')));$('#dialog form').dataset.kind='recut'}
 if(k==='release'&&confirm('仅当外部订单确定未提交才可释放。确认没有发送？'))move('cancel',{confirm:true})
 if(k==='failed'){modal('外部失败',fields(F('reason','失败依据')+I('cost','实际保留扣费，已退回填 0','','number','min=0 step=0.01')+go('确认核账')));$('#dialog form').dataset.op='failure'}
 if(k==='extra'){modal('登记其他费用',fields(I('ref','凭证编号')+I('cost','积分','','number','min=0.01 step=0.01')+F('reason','用途')+go('登记')));$('#dialog form').dataset.op='extra'}
})
$('#picker').onchange=e=>load(e.target.value)
window.addEventListener('focus',()=>{if(p?.stage==='blind')load(p.id)})
load().catch(e=>toast(e.message))
