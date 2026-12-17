const fs=require('node:fs'), os=require('node:os'), path=require('node:path'), {pathToFileURL}=require('node:url')
const {chromium}=require(require.resolve("playwright",{paths:[__dirname,path.join(os.homedir(),".cache/codex-runtimes/codex-primary-runtime/dependencies/node")]}))
const root=path.join(__dirname,'制片审阅/aaaaaaaaaaaaaaaaaaaa/群像版-v4')
async function printBook(){
 const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'})
 try {
 const p=await browser.newPage()
 await p.route("**/*",r=>r.request().url().startsWith('file:')?r.continue():r.abort())
 await p.goto(pathToFileURL(path.join(root,'前三集审阅.html')).href)
 await p.evaluate(async()=>{
   await document.fonts.ready
   await Promise.all([...document.querySelectorAll('.location img')].map(pic=>pic.decode()))
   for(const n of ['amal','imran','rafi']){
      const pic=new Image();pic.src=getComputedStyle(document.querySelector('.photo-'+n)).backgroundImage.slice(5,-2)
      await pic.decode()
      if(!pic.naturalWidth)throw Error(n)
   }
 })
 for (const width of [360,768,1430]){
   await p.setViewportSize({width,height:960})
   console.log('width',width,await p.evaluate(()=>document.documentElement.scrollWidth))
 }
 await p.emulateMedia({media:"print"})
 console.log(await p.evaluate(()=>[...document.querySelectorAll('section')].map(s=>[s.id,Math.round(s.querySelector('footer').getBoundingClientRect().bottom-s.getBoundingClientRect().bottom), s.scrollHeight-s.clientHeight])))
 const pdf=path.join(root,'output/pdf/示范故事-前三集审阅册.pdf')
 fs.mkdirSync(path.dirname(pdf),{recursive:true})
 await p.pdf({path:pdf,preferCSSPageSize:true,printBackground:true,displayHeaderFooter:false})
 }finally{await browser.close()}
}
printBook().catch(e=>{console.error(e);process.exitCode=1})
