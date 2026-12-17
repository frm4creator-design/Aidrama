/* Run with Node and Playwright. The child binds an ephemeral loopback port
   and a temporary database. Codex calls are disabled, including in manual mode. */
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const os = require("node:os")
const { spawn } = require("node:child_process")
const { once } = require("node:events")
const runtime = path.join(os.homedir(), ".cache/codex-runtimes/codex-primary-runtime/dependencies")
const { chromium } = require(require.resolve("playwright",{paths:[__dirname,path.join(runtime,"node")]}))
const temp = fs.mkdtempSync(path.join(os.tmpdir(),"layar-qa-"))
const proof = process.env.LAYAR_PROOF || path.join(temp, "proof")
fs.mkdirSync(proof,{recursive:true})
const py = path.join(runtime,"python/bin/python3")
const fallback = fs.existsSync(py)?py:"python3"
const start = [
  "import pipeline, studio, chatcut_link",
  "pipeline.executable=lambda: 'mock-only'",
  "def no_inference(*args): raise RuntimeError('Test forbids online inference')",
  "pipeline.invoke=no_inference",
  "chatcut_link.editor=no_inference",
  "import test_cast",
  "test_cast.install(studio)",
  "studio.serve()"
].join("\n")
const server = spawn(process.env.LAYAR_PYTHON || fallback,["-B","-c",start],{
  cwd:__dirname, env:{...process.env, LAYAR_HOME:temp, LAYAR_PORT:"0"}, stdio:["ignore","pipe","inherit"]
})
const report=[]
function ok(label){report.push(label); console.log("PASS "+label)}
const file=name=>path.join(__dirname,name)
async function checkWidth(page,label){
  const bounds=await page.evaluate(()=>[document.documentElement.clientWidth,document.documentElement.scrollWidth])
  assert.ok(bounds[1]<=bounds[0]+1,label+" has horizontal overflow "+bounds)
}
async function main(){
  let browser,page
  try{
    const [line]=await Promise.race([once(server.stdout,"data"), once(server,"exit").then(()=>{throw Error("test server quit")})])
    const url=line.toString().match(/http:\/\/127.0.0.1:\d+/)[0]
    const mac="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    const exe=process.env.LAYAR_CHROME || (fs.existsSync(mac)?mac:undefined)
    browser=await chromium.launch({executablePath:exe,headless:true})
    const context=await browser.newContext({viewport:{width:1430,height:958},acceptDownloads:true})
    const errors=[],external=[]
    context.on("page",win=>win.on("pageerror",e=>errors.push(e.message)))
    await context.route("**/*",route=>{
      const target=route.request().url()
      if(target.startsWith(url+"/")||target.startsWith("blob:"))return route.continue()
      external.push(target);return route.abort()
    })
    const p=page=await context.newPage()
    p.setDefaultTimeout(6500)
    const stage=async expected=>{
      await p.waitForFunction(s=>typeof p!=="undefined" && p?.stage===s && !p.batch?.running && !working,expected)
      await p.waitForSelector("aside h2")
    }
    const click=sel=>p.locator(sel).first().click()
    const act=a=>click('[data-act="'+a+'"]')
    const nav=v=>click('[data-view="'+v+'"]')
    const submit=()=>click('aside form button[type=submit]')
    const fill=(k,v)=>p.fill('[name="'+k+'"]',v)
    const tick=k=>p.check('[name="'+k+'"]')
    const expectText=async(sel,txt)=>p.locator(sel).filter({hasText:txt}).first().waitFor()
    const problem=txt=>expectText("#toast",txt)
    const preview=async()=>{await act("preview");await act("launch")}
    const download=async actName=>{
      const [d]=await Promise.all([p.waitForEvent('download'),act(actName)])
      return JSON.parse(fs.readFileSync(await d.path(),"utf8"))
    }
    const shot=async(name,target=p)=>{
      await target.evaluate(async()=>{
        await document.fonts.ready
        window.scrollTo(0,0)
        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
      })
      await target.screenshot({path:path.join(proof,name+".png"),animations:"disabled",fullPage:true})
    }
    const blind=async()=>{
      const [v]=await Promise.all([p.waitForEvent("popup"),click("aside a")])
      await v.waitForFunction(()=>document.querySelector("video")?.readyState>=1)
      assert.equal(await v.locator("textarea").count(),3)
      assert.equal(await v.locator("#stats,.board").count(),0)
      const movie=await v.locator("video").evaluate(v=>v.src)
      const part=await v.request.get(movie,{headers:{Range:'bytes=0-127'}})
      assert.equal(part.status(),206)
      assert.equal((await part.body()).length,128)
      await v.locator("video").evaluate(async el=>{el.muted=true;await el.play()})
      await v.waitForFunction(()=>document.querySelector("video").currentTime>0)
      for(const k of ["story","issue","pay"])await v.fill('[name="'+k+'"]',"离线盲审测试")
      await v.click("button");await v.waitForSelector("text=意见已保存")
      assert.equal((await v.request.get(movie)).status(),400)
      await v.close();await act("reload");await stage("verdict")
    }
    await p.goto(url);await stage("teams")
    await checkWidth(p,"Desktop")
    await shot("desktop")
    await p.locator('[data-node="director"]').press('Enter')
    await expectText("dialog","AI 总导演");await p.keyboard.press("Escape")
    await act("pause");await expectText("#tag","已暂停");await p.reload()
    await expectText("aside","项目已暂停");await act("pause");await stage("teams")
    ok("Desktop navigation, keyboard, pause, reload and resume")
    await act("trial");await stage("director")
    await preview()
    await p.waitForFunction(()=>document.querySelector('textarea[name=direction]')?.value.includes('20–30'))
    await submit();await stage("teams");await preview();await stage("gate")
    await preview();await expectText("aside","校准片只测试")
    await p.locator("aside details").filter({hasText:"剪辑与声音组"}).last().locator("summary").click()
    await act("return-sound");await p.fill("dialog textarea","请分离 OS");await click("dialog form button")
    await stage("teams");await expectText("aside","3 / 4");await preview();await stage("gate")
    ok("Director, four teams, audit, one-team return and retry")
    await submit();await problem("授权和报价")
    await tick("confirm");await submit();await problem("弹性额度")
    await tick("flex");await fill("cost","361");await submit();await problem("3000 上限")
    await fill("cost","60");await submit();await stage("reserved")
    p.once("dialog",d=>d.accept())
    await act("release");await stage("gate")
    await tick("confirm");await tick("flex");await submit();await stage("reserved")
    await submit();await stage("submitted");await act("mock");await stage("score")
    await submit();await stage("edit")
    ok("Approval, 2500 target, 3000 cap, release and reserve again")
    for(const pass of [false,true]){
      await act("mock");await stage("blind")
      await blind()
      if(!pass){
        await click('[value=fix]');await stage("fix")
        await submit();await stage("gate")
        await act("recut");await click("dialog form button");await stage("edit")
      }else{
        await click('[value=pass]');await problem("三遍验片")
        await tick("checked");await click('[value=pass]');await stage("final")
      }
    }
    await tick("confirm");await submit();await stage("memory");await submit();await stage("brief")
    const first=await download("archive")
    assert.equal(first.ep,2);assert.equal(first.episodes.length,1)
    assert.deepEqual(first.ledger.map(x=>x.state),["cancelled","settled"])
    assert.equal(first.ledger[1].cost,60)
    assert.equal(first.episodes[0].feedback.length,2)
    await nav("log");await expectText("aside","EP 01")
    await nav("budget");assert.equal(await p.locator("table tr").count(),10)
    await shot("budget")
    ok("Blind review playback and expiry, recut, second review, archive and EP02")
    await click("#create")
    await fill("title","校准演练 · 手工交接流程验证与手机端超长剧名排版检查")
    await fill("n","50");await expectText("#calc","全季 3000")
    await fill("n","45");await click("#setup button.primary");await stage("brief")
    await fill("bible","全剧校准");await fill("brief","测试");await submit();await stage("director")
    await act("preview");await expectText("dialog","确认发送这些文字");await act("close")
    await p.locator("aside summary").filter({hasText:"手工交接"}).click()
    const pack=await download("pack")
    assert.equal(pack.series,"全剧校准")
    await act("paste")
    const paste=async obj=>{await fill("payload",obj);await click("dialog button.primary")}
    await paste("{");await expectText("#bad","JSON 格式有误")
    await paste("{}");await expectText("#bad","四组完整")
    const data={script:"编剧",art:"美术",acting:"表演",sound:"声音"}
    await paste(JSON.stringify(data));await expectText("#bad","导演计划")
    await paste(JSON.stringify({direction:"测试",...data}));await stage("gate")
    await fill("refs","C01");await tick("confirm");await tick("flex");await submit();await stage("reserved")
    const order=await download("pack")
    assert.equal(order.refs,"C01");assert.equal(order.order.cost,60)
    await fill("job","local-test");await submit();await stage("submitted")
    ok("New project, preview without sending, handoff JSON validation, locked reference export")
    await p.setInputFiles("#upload",file("calibration.mp4"));await stage("score")
    await p.waitForFunction(()=>document.querySelector("video")?.readyState>=1)
    assert.equal(await p.locator('video').evaluate(el=>el.duration),30)
    for(const width of [320,390,768,1024,1430]){
      await p.setViewportSize({width,height:835});await checkWidth(p,"score "+width)
      if(width===390){
        await p.waitForSelector("#toast",{state:"hidden"})
        await p.locator("video").evaluate(async v=>{v.muted=true;await v.play()})
        await p.waitForFunction(()=>document.querySelector("video").currentTime>0.1)
        await p.locator("video").evaluate(v=>v.pause())
        await shot("mobile")
        const pan=await p.locator(".canvas").evaluate(e=>{e.scrollLeft=e.scrollWidth;return e.scrollLeft})
        assert.ok(pan>0)
        await p.locator('[data-node="blind"]').click()
        await expectText("dialog","独立观众审片");await act("close")
      }
      for(const v of ["budget","log","research","flow"]){
        await nav(v);await checkWidth(p,v+" "+width)
      }
    }
    ok("MP4 import and four main views at 320, 390, 768, 1024 and 1430 px")
    await p.setViewportSize({width:390,height:835})
    for(const [field,val] of Object.entries({story:25,performance:20,sync:15,picture:15,continuity:15,cut:10,note:"校准通过"})){
      await fill(field,String(val))
    }
    await submit();await stage("edit")
    const edit=await download("pack")
    assert.equal(edit.goal_frames,720);assert.equal(edit.source.sha256.length,64)
    await p.setInputFiles("#upload",{name:"invalid.mp4", mimeType:"video/mp4", buffer:Buffer.from("bad")})
    await problem("视频无法解码")
    await p.setInputFiles("#upload",file("calibration.mp4"))
    await stage("blind");await blind()
    await fill("reason","确认回片");await tick("checked");await click('[value=pass]');await stage("final")
    await tick("confirm");await submit();await stage("memory")
    await fill("note","测试完成");await submit();await stage("brief")
    assert.equal((await download("archive")).episodes[0].media.length,2)
    ok("Phone-size scoring, reject broken media, import cut, blind review and finish")
    await nav("research")
    const refs=["manual","tech","market","language","cinema","integration","ms-stories","ms-dialogue"]
    for(const id of refs){
      let [doc]=await Promise.all([p.waitForEvent("popup"),click('a[href="/'+id+'"]')])
      await doc.waitForSelector("article h1")
      assert.ok((await doc.locator("article").innerText()).length>100)
      assert.ok(await doc.locator("article h1").count())
      await doc.setViewportSize({width:390,height:835});await checkWidth(doc,id)
      if(id==="cinema"){
        await doc.setViewportSize({width:1280,height:1480})
        await doc.reload()
        assert.equal(await doc.locator('h1').count(),1)
        await shot("cinema",doc)
      }
      const response=await doc.reload()
      assert.equal(response.status(),200)
      await doc.close()
    }
    ok("Eight library pages open, display content, link sources and reload")
    await p.setViewportSize({width:1430,height:958})
    await nav("budget");await act("extra")
    await fill("ref","other-01");await fill("cost","4");await fill("reason","记录测试")
    await click("dialog form button");await stage("brief")
    await nav("budget");await expectText("aside","记录测试")
    await act("change");await fill("duration","35");await fill("gen","27")
    await expectText("#calc","8 秒");await click("#setup button.primary");await stage("brief")
    await expectText("#stats","35s");await expectText("#stats","27s")
    await p.selectOption("#picker",first.id);await expectText("#tag","演练")
    await expectText("#stats","2700")
    await nav("research");await act("demo");await stage("teams")
    await click('[data-node="script"]');await click('dialog form button');await expectText("aside","1 / 4")
    await act("simulate");await stage("gate")
    await tick("confirm");await tick("flex");await submit();await stage("reserved")
    await submit();await stage("submitted");await act("failed")
    await p.fill("dialog [name=reason]","模拟退款");await p.fill("dialog [name=cost]","12")
    await click("dialog form button");await stage("fix")
    assert.ok((await p.locator("#stats").innerText()).includes("2712"))
    await p.selectOption('aside [name=team]',"acting");await submit();await stage("teams")
    await expectText("aside","3 / 4")
    ok("Other expenses, remaining plan adjustment and project isolation")
    const q=page=await context.newPage()
    q.setDefaultTimeout(8000)
    await q.goto(url+"/producer")
    await q.waitForSelector("#cards button")
    assert.equal(await q.locator("#cards button").count(),2)
    await q.click('[data-id="08"]')
    assert.match(await q.innerText('#chosen'),/示范/)
    await checkWidth(q,"Season desktop")
    await q.screenshot({path:path.join(proof,"season.png"),fullPage:true})
    assert.match(await q.innerText("#stats"),/7,200/)
    await q.fill("#n","45")
    assert.match(await q.innerText("#stats"),/8,100/)
    await q.fill("#hours","8")
    assert.match(await q.innerText("#forecast"),/超过当前/)
    await q.click('[data-id="04"]')
    await q.check("#codex")
    await q.fill("#d","40")
    assert.equal(await q.isDisabled("#approveA"),true)
    await q.fill("#d","30")
    assert.equal(await q.isDisabled("#approveA"),false)
    await q.setViewportSize({width:360,height:780})
    await checkWidth(q,"Season mobile")
    ok("Example pitches, daily capacity and cap lock on mobile and desktop")
    await q.click("#demo")
    const next=async gate=>{await q.click('[data-op="'+gate+'"]')}
    await next("B");await next("C");await q.waitForSelector("#accept")
    await next("D")
    await q.waitForSelector("#error:not([hidden])")
    await q.check("#accept");await next("D")
    await q.getByText("已归档 · 未发布",{exact:true}).waitFor()
    await q.reload()
    await q.getByText("已归档 · 未发布",{exact:true}).waitFor()
    await checkWidth(q,"Season mobile archive")
    ok("Four approvals, technical screening, blocked unsigned acceptance and durable archive")
    await q.goto(url+"/producer?id=aaaaaaaaaaaaaaaaaaaa")
    await q.waitForSelector("#saveCast")
    assert.equal(await q.locator(".actor").count(),9)
    await q.waitForFunction(()=>[...document.querySelectorAll(".actor img")].every(pic=>pic.naturalWidth>1000))
    assert.equal(await q.locator(".actor.picked").count(),2)
    await q.click('[data-version=ensemble]')
    assert.equal(await q.locator(".actor.picked").count(),3)
    assert.match(await q.inputValue("#arc"),/排练/)
    await checkWidth(q,"Cast 360")
    await q.click('#saveCast')
    await q.reload()
    await q.waitForSelector(".actor")
    assert.equal(await q.locator(".actor.picked").count(),3)
    assert.equal(await q.isChecked("#transferPictures"),false)
    await q.click('[data-op="B"]')
    assert.match(await q.innerText("#error"),/未传送/)
    await q.click('[data-version=original]')
    assert.equal(await q.locator(".actor.picked").count(),2)
    await q.setViewportSize({width:1430,height:1000})
    await q.click('[data-version=ensemble]')
    await q.waitForFunction(()=>[...document.querySelectorAll(".actor img")].every(pic=>pic.naturalWidth>1000))
    await q.locator(".castbar").scrollIntoViewIfNeeded()
    await q.evaluate(()=>document.querySelector(".castbar").scrollIntoView({block:"start"}))
    await q.screenshot({path:path.join(proof,"cast.png")})
    await q.locator(".castGrid").screenshot({path:path.join(proof,"cast9.png")})
    await checkWidth(q,"Cast 1430")
    ok("Local casting, private previews, edition switch, consent reset and draft persistence")
    assert.deepEqual(errors,[]);assert.deepEqual(external,[])
    ok("No page exceptions or external browser requests")
    fs.writeFileSync(path.join(proof,"check.json"),JSON.stringify({browser:browser.version(),passed:report},null,2))
    console.log("Screenshots and checks saved in "+proof)
  }catch(e){
    if(page&&!page.isClosed()){
      console.error((await page.locator("body").innerText()).slice(-340))
      await page.screenshot({path:path.join(proof,"failure.png")})
    }
    throw e
  }finally{
    if(browser)await browser.close()
    server.kill()
  }
}
main().catch(e=>{console.error(e);process.exitCode=1})
