"""Loopback-only director's desk. No network proxy, credentials or generation endpoint."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse, json, hashlib, re, mimetypes, os, time, threading, secrets
from producer import HERE, audit, markdown, prompts

def pack(p):
    result=audit(p)
    return dict(plan=p,report=result,review=markdown(p,result),prompts=prompts(p))
def digest(b):return hashlib.sha256(b).hexdigest()
class Desk(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send_data(self,d,typ='application/json',code=200):
        if not isinstance(d,bytes):d=json.dumps(d,ensure_ascii=False).encode()
        self.send_response(code)
        for k,v in {'Content-Type':typ,'Content-Length':str(len(d)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Cross-Origin-Resource-Policy':'same-origin','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"}.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(d)
    def good(self):return self.headers.get('Host')=='127.0.0.1:'+str(self.server.server_port)
    def do_GET(self):
        if not self.good():return self.send_error(403)
        path=urlsplit(self.path).path
        if path in ['/','/desk.js','/desk.css']:
            f=HERE/'site'/('index.html' if path=='/' else path[1:])
            return self.send_data(f.read_bytes(),mimetypes.guess_type(f.name)[0]+'; charset=utf-8')
        raw=self.server.plan.read_bytes()
        p=json.loads(raw)
        if path=='/project':
            return self.send_data(dict(**pack(p),projectKey=digest(str(self.server.plan).encode()),revision=digest(raw),demo=self.server.demo,local=h3_status()))
        if path.startswith('/asset/'):
            folder=self.server.plan.parent/'assets'
            a=next((x for x in p['assets'] if x['id']==path[7:]),None)
            if a and re.fullmatch(r'[a-zA-Z0-9_.-]+\.(?:png|jpg|jpeg|webp)',a.get('file','')):
                f=folder/a['file']
                if f.is_file() and f.resolve()==f and f.stat().st_size<35_000_000:
                    return self.send_data(f.read_bytes(),mimetypes.guess_type(f.name)[0])
        self.send_error(404)
    def do_POST(self):
        if not self.good() or self.headers.get('Origin')!='http://'+self.headers.get('Host') or self.headers.get('X-Desk')!='1':
            return self.send_error(403)
        if self.path not in ['/audit','/save']:return self.send_error(404)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<1_000_000:raise ValueError('长度无效')
            data=json.loads(self.rfile.read(n));plan=self.server.plan
            with self.server.lock:
                raw=plan.read_bytes()
                if digest(raw)!=data['revision']:return self.send_data({'error':'另一个窗口已保存，请先下载当前草稿再刷新'},code=409)
                p=json.loads(raw)
                # Restrict UI edits to the script and planning settings.
                for r,v in zip(p['shots'],data['shots'],strict=True):
                    if v['id']!=r['id']:raise ValueError('镜号变化')
                    for key in ('action','expression','line','transition','asset','speaker','voice'):
                        if not isinstance(v[key],str) or len(v[key])>1500:raise ValueError('字段无效')
                        r[key]=v[key]
                    r['sync']=v['sync']
                for j,v in zip(p['jobs'],data['jobs'],strict=True):
                    if j['id']!=v['id']:raise ValueError('任务编号变化')
                    if j['mode']!=v['mode']:j['verified']=False
                    j['mode']=v['mode']
                p['budget']['episodes']=data['episodes']
                if not 40<=p['budget']['episodes']<=50:raise ValueError('集数须为 40 至 50')
                if p!=json.loads(raw):p.update(evidence={},verifiedHash='',editorStale=True)
                result=pack(p)
                if self.path=='/save' and not self.server.demo:
                    version=plan.parent/'versions';version.mkdir(exist_ok=True)
                    (version/(str(time.time_ns())+'.json')).write_bytes(raw)
                    raw=json.dumps(p,ensure_ascii=False,indent=2).encode()
                    tmp=plan.with_suffix('.'+secrets.token_hex(6)+'.tmp')
                    tmp.write_bytes(raw);tmp.replace(plan)
                result.update(revision=digest(raw),demo=self.server.demo,local=h3_status())
            return self.send_data(result)
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError,OSError) as ex:
            return self.send_data({'error':'请检查计划字段。'+str(ex)[:110]},code=400)
def h3_status():
    exe=Path(os.environ.get('LAYAR_H3',''))
    weights=Path(os.environ.get('LAYAR_H3_WEIGHTS',''))
    return bool(exe.is_file() and os.access(exe,os.X_OK) and (weights/'model_index.json').is_file() and (weights/'FL2VA').is_dir())
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('plan',type=Path,nargs='?',default=HERE/'example.json')
    a.add_argument('--port',type=int,default=8770)
    args=a.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Desk)
    server.plan=args.plan.resolve(strict=True);server.demo=server.plan==HERE/'example.json'
    pack(json.loads(server.plan.read_bytes()))
    server.lock=threading.Lock()
    print(f'LAYAR · http://127.0.0.1:{server.server_port}/',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
