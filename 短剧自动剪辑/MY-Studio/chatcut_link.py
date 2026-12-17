"""LAYAR's own Web editor integration. The host chat has a separate tool manifest.

Use Codex as the application SDK with the user's existing 'chatcut' registration.
No model turns, no login changes, no transcription, no export or AI service calls.
"""
import json, os, sys, subprocess, threading, queue, time, shutil, re
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from contextlib import contextmanager
from pipeline import executable
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get("LAYAR_HOME",ROOT/"local")).resolve()
NAME="LAYAR 6s 24fps QA"
SAFE={"list_projects","create_project","read_project","preview_timeline","browse_assets",
      "inspect_item","import_media","edit_item"}
class LinkError(RuntimeError):pass

def save(path,d):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".part")
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2))
    tmp.replace(path)

def clean_url(url):
    u=urlsplit(url)
    if u.scheme!="https" or not (u.hostname or "").endswith(".chatcut.io") or "/editor/" not in u.path:
        raise LinkError("编辑器没有返回有效地址")
    path=u.path if u.path.startswith('/zh/') else '/zh/'+u.path.lstrip('/')
    return urlunsplit((u.scheme,u.netloc,path,"",""))

def safe_message(s):
    s=re.sub(r'https?://\S+','[URL]',str(s))
    return re.sub(r'[a-zA-Z0-9_=.-]{50,}', '[redacted]',s)[:230]

class Client:
    def __init__(self):
        self.q=queue.Queue()
        self.seq=0
        self.project=None
        self.tools={}
        exe=executable()
        if not exe:raise LinkError("找不到 Codex")
        self.p=subprocess.Popen([exe,"app-server"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            env={k:v for k,v in os.environ.items() if k in ('HOME','PATH','LANG','LC_ALL','TMPDIR','USER','CODEX_HOME','SHELL')},
            cwd=ROOT,stderr=subprocess.DEVNULL,text=True,bufsize=1)
        def listen():
            try:
                for line in self.p.stdout:
                    try:obj=json.loads(line)
                    except ValueError:continue
                    if "id" in obj:self.q.put(obj)
            finally:self.q.put(None)
        threading.Thread(target=listen,daemon=True).start()

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try:self.p.wait(3)
            except subprocess.TimeoutExpired:self.p.terminate();self.p.wait(5)
    def send(self,d):
        self.p.stdin.write(json.dumps(d,ensure_ascii=False)+'\n');self.p.stdin.flush()
    def rpc(self,method,**params):
        self.seq+=1
        self.send(dict(method=method,id=self.seq,params=params))
        while True:
            try:res=self.q.get(timeout=75)
            except queue.Empty:raise LinkError(method+" 等待超时，写入状态未知，请先回读")
            if not res:raise LinkError(method+" 连接关闭")
            if 'method' in res:
                self.send(dict(id=res["id"],error=dict(code=-32603,message="Interactive approval required")))
                raise LinkError("工具要求另行授权，操作已停止")
            if res.get('id')==self.seq:
                if 'error' in res:raise LinkError(method+" "+safe_message(res['error'].get('message')))
                return res['result']

    def connect(self):
        self.rpc("initialize",clientInfo={"name":"layar_my","title":"LAYAR MY Studio","version":"2.0.0"},
                 capabilities=dict(experimentalApi=True))
        self.send({"method":"initialized"})
        # This ephemeral SDK context is only for typed MCP calls. Never start a model turn.
        self.tid=self.rpc("thread/start",ephemeral=True,cwd=str(ROOT),sandbox="read-only",approvalPolicy="never")["thread"]["id"]
        until=time.monotonic()+10
        while True:
            data=self.rpc("mcpServerStatus/list",serverName="chatcut",threadId=self.tid,detail="toolsAndAuthOnly")["data"]
            if not data:raise LinkError("当前工作台找不到已注册的 ChatCut Web")
            s=data[0]
            self.tools=s.get("tools") or {}
            if self.tools:break
            if time.monotonic()>until or "failed" in str(s.get("runtimeStatus","")).lower():
                raise LinkError("ChatCut "+safe_message(s.get("toolsError") or s.get("runtimeStatus") or s.get("authStatus")))
            time.sleep(1)
        if not "list_projects" in self.tools:raise LinkError("缺少读取项目权限")

    def call(self,name,/,**args):
        if name not in SAFE or name not in self.tools:raise LinkError("未授权的工具 "+name)
        if name not in ("create_project","list_projects"):
            if not self.project:raise LinkError("未选择专用项目")
            args["projectId"]=self.project
        if name=="import_media" and args.get("action")!="create_session":raise LinkError("仅允许官方上传会话")
        if name=="edit_item" and set(args)-{"adds","timelineId","projectId","idempotencyKey","validateOnly"}:
            raise LinkError("只允许添加镜头")
        result=self.rpc("mcpServer/tool/call",threadId=self.tid,server="chatcut",tool=name,arguments=args)
        self.last_content=result.get("content",[])
        text="\n".join(x.get("text","") for x in self.last_content if x.get("type")=="text")
        if result.get("isError"):raise LinkError(name+" "+safe_message(text))
        d=result.get("structuredContent")
        if not d:
            try:d=json.JSONDecoder().raw_decode(text.strip())[0]
            except ValueError:d={"text":text}
        if not isinstance(d,dict):d={"items":d}
        if d.get("error"):raise LinkError(name+" "+safe_message(d["error"]))
        return d

@contextmanager
def editor():
    c=Client()
    try:
        c.connect()
        yield c
    finally:c.close()

def check():
    with editor() as c:
        d=c.call("list_projects",limit=10,query=NAME)
        if "projects" not in d:raise LinkError("项目列表响应不可识别")
        print("matches",len(d["projects"]))
        schema={n:t for n,t in c.tools.items() if n in SAFE}
        save(DATA/'cc-schema.json',schema)
        state={"checked":time.strftime("%Y-%m-%d %H:%M:%S"),"read":True,"capabilities":sorted(schema)}
        save(DATA/'cc-connection.json',state)
        print(state,list(d.keys()))
if __name__=="__main__" and sys.argv[1:]==['check']:check()

def target(c,name=NAME,create=False):
    import hashlib
    key=hashlib.sha256(name.encode()).hexdigest()[:16]
    receipt=DATA/('cc-'+key+'.json')
    d=c.call("list_projects",limit=50,query=name)
    if "projects" not in d:raise LinkError("未能读取项目列表")
    same=[item for item in d["projects"] if item.get("name")==name]
    if len(same)>1 or d.get("hasMore"):raise LinkError("匹配项不唯一，暂停写入")
    previous=json.loads(receipt.read_text()) if receipt.exists() else None
    if not same:
        if previous:raise LinkError("已有创建记录，请先检查原工程")
        if not create:raise LinkError("未找到指定工程")
        save(receipt,dict(state="creating",name=name))
        d=c.call("create_project",name=name,compositionWidth=480,compositionHeight=854,fps=24)
    else:d=same[0]
    obj=d.get("project",d)
    pid=obj.get("projectId") or obj.get("id")
    url=d.get("editorUrl") or obj.get("editorUrl") or (d.get("liveProject") or {}).get("editorUrl")
    if not pid:
        raise LinkError("缺少项目标识 "+str(list(d.keys())[:12]))
    if previous and previous.get("id") and previous["id"]!=pid:raise LinkError("项目标识变化")
    c.project=pid
    state={"id":pid,"name":name,"url":clean_url(url) if url else (previous or {}).get("url",""),"state":"connected"}
    save(receipt,state)
    print("ChatCut",state,flush=True)
    project=c.call("read_project")
    return state,project

def checked_target(c,name,create=False):
    s,proj=target(c,name,create)
    a=proj["activeTimeline"]
    if (a["fps"],a["canvas"]["width"],a["canvas"]["height"])!=(24,480,854):
        raise LinkError("目标格式与剪辑单不匹配")
    return s,a["id"]
def upload(c,tl,files):
    if not files or len(files)>4:raise LinkError("单批素材须为 1–4 个")
    root=Path.home()/".codex/plugins/cache/chatcut-inc/chatcut"
    matches=sorted(root.glob("*/skills/asset-import/scripts/upload-media.mjs"))
    if not matches:raise LinkError("未发现 ChatCut 官方导入助手")
    helper=matches[-1]
    if '--no-transcribe' not in helper.read_text():raise LinkError("当前助手无法关闭转写")
    node=Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
    if not node.exists():node=shutil.which("node")
    d=c.call("import_media",action="create_session",timelineId=tl)
    data=d.get("session",d)
    if 'token' not in data or 'endpoint' not in data:
        raise LinkError("无法获得导入会话 "+str(list(d.keys()))[:180])
    u=urlsplit(data['endpoint'])
    if u.scheme!='https' or not (u.hostname or "").endswith(".chatcut.io"):
        raise LinkError("导入地址不属于 ChatCut")
    env=dict(os.environ)
    env["PATH"]=str(ROOT.parent/".bin")+os.pathsep+env["PATH"]
    cmd=[str(node),str(helper),"--token",data['token'],"--endpoint",data["endpoint"],"--no-transcribe","--ffprobe",str(ROOT/"ffprobe-compat"),*map(str,files)]
    try:res=subprocess.run(cmd,capture_output=True,env=env,timeout=240)
    except subprocess.TimeoutExpired:raise LinkError("导入超时，请回读素材库后再判断")
    if res.returncode:
        tail=res.stderr.decode(errors="replace").replace(data["token"],"[secret]").splitlines()
        print("assistant", [safe_message(x) for x in tail[-5:]])
    try:d=json.loads(res.stdout)
    except ValueError:raise LinkError("导入助手未返回 JSON，需核实是否写入成功 "+str(res.returncode))
    if res.returncode or len(d.get("imports",[]))!=len(files):raise LinkError("部分素材未导入成功，须先回读")
    return [x["result"]["assetId"] for x in d["imports"]]
def assemble(c,tid,edl,ids,key):
    if not ids or len(ids)!=len(edl["clips"]):raise LinkError("素材数量与剪辑单不一致")
    items=[];end=0
    for x,aid in zip(edl['clips'],ids):
        if x["fromFrame"]!=end or x["durationInFrames"]<=0:raise LinkError("剪辑单有空隙或重叠")
        items.append(dict(type="video",assetId=aid,fromFrame=end,
             durationInFrames=x["durationInFrames"],sourceStartFromInSeconds=x["sourceStart"]/24,
             trackId="V1",fit="contain"))
        end+=x["durationInFrames"]
    if end!=edl["endExclusive"]:raise LinkError("片长不一致")
    opts=dict(timelineId=tid,adds=items)
    pre=c.call("edit_item",**opts,validateOnly=True)
    if pre.get("ok")==False or pre.get('errors'):raise LinkError('预检失败')
    print("plan",list(pre),safe_message(pre),flush=True)
    return c.call("edit_item",**opts,idempotencyKey=key)
def providers(c):
    available=[]
    for server in ("codex_apps","higgsfield"):
        try:
            d=c.rpc("mcpServerStatus/list",serverName=server,detail="toolsAndAuthOnly",threadId=c.tid)
            for entry in d.get('data',[]):
                names=[x for x in (entry.get('tools') or {}) if (server=="higgsfield" or "higgsfield" in x) and x.endswith(("balance","estimate_video_cost","jobs_wait","generate_video","generate_video_batch","models_get"))]
                available.append((server,names))
        except LinkError:continue
    return available
if __name__=="__main__" and sys.argv[1:]==["providers"]:
    with editor() as c:print(providers(c))
