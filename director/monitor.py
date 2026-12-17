"""Read-only local dashboard. Only the public repository slug is sent to GitHub."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlsplit
import argparse,json,time,threading,re,mimetypes,os
HERE=Path(__file__).resolve().parent
SITE=HERE/'site'
REPO='frm4creator-design/Aidrama'
API='https://api.github.com/repos/'+REPO
LOCK=threading.Lock()
CACHE={}
def get(path):
    req=Request(API+path,headers={'User-Agent':'LayarLocal','Accept':'application/vnd.github+json'})
    with urlopen(req,timeout=9) as r:
        return json.load(r)
def public_runs():
    runs=[]
    for row in get('/actions/runs?per_page=8')['workflow_runs']:
        info={k:row.get(k) for k in ('id','name','run_number','head_branch','head_sha','created_at','updated_at','event','status','conclusion','run_started_at')}
        info['url']='https://github.com/'+REPO+'/actions/runs/'+str(int(row['id']))
        runs.append(info)
    jobs=[]
    if runs:
        for j in get('/actions/runs/'+str(int(runs[0]['id']))+'/jobs?per_page=10')['jobs']:
            steps=[{k:s.get(k) for k in ('name','status','conclusion','started_at','completed_at')} for s in j.get('steps',[])]
            jobs.append(dict(name=j['name'],status=j['status'],conclusion=j.get('conclusion'),steps=steps))
    return dict(repo=REPO,runs=runs,jobs=jobs,at=int(time.time()),live=True)
def actions(cache):
    with LOCK:
        if CACHE.get('until',0)>time.time():return CACHE['data']
        try:
            data=public_runs()
            try:
                cache.parent.mkdir(parents=True,exist_ok=True)
                cache.write_text(json.dumps(data))
            except OSError:pass
        except (OSError,KeyError,TypeError,ValueError,TimeoutError):
            try:data=json.loads(cache.read_text())
            except (OSError,ValueError):data={'repo':REPO,'runs':[],'jobs':[],'at':None}
            data['live']=False
        CACHE.update(data=data,until=time.time()+125)
        return data
def studio(path):
    if path is None:return {'episodes':[],'title':'尚未指定本机项目','tasks':[]}
    try:data=json.loads((path/'dashboard.json').read_text())
    except (OSError,ValueError):return {'episodes':[],'title':'等待本机制作报告','tasks':[]}
    return {k:data[k] for k in ('episodes','title','tasks','orders','cap','target','summary','updated','notes','gates') if k in data}
def media_file(root,path):
    if not root or not re.fullmatch(r'/media/EP[0-9]{2}\.(jpg|mp4)',path):return
    p=root/Path(path).name
    if p.is_file() and not p.is_symlink() and p.resolve().parent==root:return p
class Monitor(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def headers_for(self,typ,size,code=200):
        self.send_response(code)
        for k,v in {'Content-Type':typ,'Content-Length':str(size),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Cross-Origin-Resource-Policy':'same-origin','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'","Accept-Ranges":"bytes"}.items():self.send_header(k,v)
    def do_GET(self):
        if self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):return self.send_error(403)
        key=urlsplit(self.path).path
        if key in ['/','/monitor.css','/monitor.js']:
            p=SITE/('monitor.html' if key=='/' else key[1:])
            b=p.read_bytes();typ=mimetypes.guess_type(p.name)[0]+'; charset=utf-8'
        elif key in ['/actions','/studio']:
            data=actions(self.server.cache) if key=='/actions' else studio(self.server.root)
            b=json.dumps(data,ensure_ascii=False).encode();typ='application/json; charset=utf-8'
        elif (p:=media_file(self.server.root,key)):
            size=p.stat().st_size
            start,end=0,size-1
            segment=self.headers.get('Range')
            if segment:
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',segment)
                if not m:return self.send_error(416)
                start=int(m[1]);end=min(end,int(m[2])) if m[2] else end
                if start>end:return self.send_error(416)
            self.headers_for(mimetypes.guess_type(p.name)[0],end-start+1,206 if segment else 200)
            if segment:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            self.end_headers()
            with p.open('rb') as f:
                f.seek(start)
                while f.tell()<=end:
                    try:self.wfile.write(f.read(min(256*1024,end-f.tell()+1)))
                    except (BrokenPipeError,ConnectionResetError):break
            return
        else:return self.send_error(404)
        self.headers_for(typ,len(b));self.end_headers();self.wfile.write(b)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--studio',type=Path)
    parser.add_argument('--port',type=int,default=8773)
    args=parser.parse_args()
    srv=ThreadingHTTPServer(('127.0.0.1',args.port),Monitor)
    srv.root=args.studio.resolve(strict=True) if args.studio else None
    srv.cache=(srv.root or HERE/'private')/'actions-snapshot.json'
    print(f'LAYAR · http://127.0.0.1:{args.port}/',flush=True)
    srv.serve_forever()
