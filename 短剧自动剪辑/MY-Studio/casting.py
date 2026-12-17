"""Local cast library. Catalog access is always offline. Transfer only on explicit scoped consent."""
import hashlib,json,re,uuid,urllib.parse,subprocess,tempfile
from pathlib import Path
from pipeline import require
import video_link as hf
import chatcut_link as cc

ROOT=Path(__file__).resolve().parent/'角色参考'
def folder(ident):
    require(isinstance(ident,str) and re.fullmatch('[a-f0-9]{20}',ident),'无效项目')
    return ROOT/ident/'v1'
def read(path):
    return json.loads(path.read_text('utf-8'))
def sheet(ident,key):
    base=folder(ident)
    require(re.fullmatch('[a-z]{2,20}',key) and
            any(a['key']==key and a['type']=='出镜' for a in read(base/'cast.json')),'没有此角色图')
    f=base/(key+'.png')
    require(f.is_file() and f.resolve().parent==base and not f.is_symlink(),'请核对原图')
    return f
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def kit(p):
    if not p or p['demo']:return None
    d=folder(p['id'])
    if not (d/'kit.json').is_file():return None
    k=read(d/'kit.json')
    if k['planned']!=p['planned'] or k['seconds']!=p['d'] or p['story']['id']!=k['story']:return None
    k.update(actors=read(d/'cast.json'),episodes=read(d/'episodes.json'))
    costume=ROOT.parent/'服装参考'/p['id']/'v1'/'全季换装.json'
    if costume.is_file():
        version=read(costume)
        k.update({key:version[key] for key in ('direction','actors','episodes','wardrobe','chapters','art')})
    return k
def proposal(p,plan,hashes):
    k=kit(p)
    require(k and plan in ('original','ensemble'),'当前没有该套角色参考')
    faces=[r['faces'] if plan=='ensemble' else k['originalFaces'] for r in k['episodes']]
    names={a['key']:a['name'] for a in k['actors'] if a['type']=='出镜'}
    keys=[key for key in names if any(key in row for row in faces[:p['n']])]
    require(0<len(keys)<=9 and set(keys)==set(hashes),'角色图清单已改变，请刷新')
    require(all(k['hashes'][a]==hashes[a]==digest(sheet(p['id'],a)) for a in keys),'角色图版本已更改，需再次核对')
    return dict(plan=plan,faces=faces,names=names,hashes=hashes,keys=keys)
def bind(p,a,direction):
    cast=proposal(p,a['edition'],a['hashes'])
    require(a.get('transferPictures') is True and a.get('rights') is True,'请先确认选择的文件与传送范围')
    old=p.get('casting',{})
    known={k:v for k,v in old.get('ids',{}).items() if k in cast['keys'] and old['hashes'].get(k)==cast['hashes'][k]}
    cast.update(ids=known,permittedHash=hashlib.sha256(json.dumps(cast['hashes'],sort_keys=True).encode()).hexdigest())
    if cast['plan']=='ensemble' and kit(p).get('wardrobe'):
        p['wardrobe']=kit(p)['wardrobe']
    p.update(direction=direction,refs=[],casting=cast)
def extend(p,a):
    old=p.get('casting')
    if not old:return
    require(a.get('transferPictures') is True,'请核对续集新增角色和权限')
    require(all(a['hashes'].get(k)==v for k,v in old['hashes'].items()),'样片参考不能更换')
    bind(p,dict(a,edition=old['plan'],rights=True),p['direction'])
def transfer(c,name,b):
    data=hf.request(c,'media_upload',dict(filename=name,content_type='image/png',method='upload_url'))
    entry,=data['uploads']
    url=entry['upload_url']
    u=urllib.parse.urlsplit(url)
    require(u.scheme=='https' and not u.username and not u.password and u.port in (443,None)
            and (u.hostname or '').endswith(('.amazonaws.com','.r2.cloudflarestorage.com','.higgsfield.ai','.higgsfield.com','.googleapis.com'))
            and entry['method'].upper()=='PUT' and entry['content_type']=='image/png','未识别的素材库上传地址或格式')
    ident=str(uuid.UUID(entry['media_id']))
    # Include all signed PUT headers, preserving the storage service's write-once condition.
    signed={k.lower():v for k,v in urllib.parse.parse_qsl(u.query)}
    fields=set(filter(None,signed.get('x-amz-signedheaders',signed.get('x-goog-signedheaders','')).lower().split(';')))
    require(fields <= {'content-type','host','if-none-match'},'上传要求的签名头已变更，请先检查上传参数')
    # Send only the checked bytes. Keep the signed URL off the process list and out of logs.
    require(not any(c in url for c in '\r\n"\\') and not u.fragment,'上传地址异常')
    with tempfile.NamedTemporaryFile(suffix='.png') as img:
        img.write(b)
        img.flush()
        args=['/usr/bin/curl','-q','--config','-','--silent','--http1.1','--globoff','--proto','=https',
              '--max-time','90','-X','PUT','--header','Expect:','--header','Content-Type: image/png']
        if 'if-none-match' in fields:args+=['--header','If-None-Match: *']
        args+=['--upload-file',img.name,'--output','/dev/null','--write-out','%{http_code}']
        r=subprocess.run(args,input=('url = '+json.dumps(url)+'\n').encode(),capture_output=True,timeout=105)
        code=r.stdout.strip()
        require(r.returncode==0 and code==b'200','定妆图上传未确认 · HTTP '+(code.decode() if re.fullmatch(rb'\d{3}',code) else '未知'))
    result,=hf.request(c,'media_confirm',dict(media_id=ident,type='image'))['results']
    require(result.get('media_id')==ident and result.get('type','image')=='image' and
            result.get('status','').lower() in ('success','confirmed','completed','ready','ok','uploaded'),'图片未确认，不得使用')
    return ident
def prepare(p,save):
    cast=p.get('casting')
    if not cast:return
    hashes=cast['hashes']
    require(cast.get('permittedHash')==hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest(),'缺少图片授权')
    require(cast['keys']==proposal(p,cast['plan'],hashes)['keys'],'参考版本不符')
    todo=[k for k in cast['keys'] if k not in cast['ids']]
    if todo:
        with cc.editor() as c:
            for k in todo:
                source=sheet(p['id'],k)
                b=source.read_bytes()
                require(hashlib.sha256(b).hexdigest()==hashes[k] and b.startswith(b'\x89PNG\r\n\x1a\n'),'文件发生变化')
                save('传送角色参考图 · '+cast['names'][k])
                cast['ids'][k]=transfer(c,source.name,b)
                save('确认图片 · '+cast['names'][k])
    p['refs']=[cast['ids'][k] for k in cast['keys']]
def for_episode(p,ep):
    cast=p.get('casting')
    if not cast:return p['refs'],''
    keys=cast['faces'][ep-1]
    legend='，'.join('图%d 对应 %s'%(i+1,cast['names'][k]) for i,k in enumerate(keys))
    return [cast['ids'][k] for k in keys],('。'+legend+'。只复现对应演员。参考图中的三视图和多格排版绝不能拍入画面。')
