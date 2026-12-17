"""Cast kit regression fixtures. No personal data, remote service calls or changes to live projects."""
import unittest, contextlib, uuid
from unittest.mock import patch
import casting, gates, production, studio
TARGET='aaaaaaaaaaaaaaaaaaaa'
def fixture():
    p=dict(id=TARGET,story=next(x for x in gates.STORIES if x['id']=='08'),demo=False,gate='B',title='角色参考演练',n=3,planned=40,d=30,cap=3000,pilot=True,running=False,rev=0,episodes=[],events=[],progress='',refs=[],error='')
    p['direction']=casting.kit(p)['originalDirection']
    return p
def install(db):
    import tempfile
    from pathlib import Path
    assert not (db.DATA/"studio.db").exists() and db.DATA.is_relative_to(Path(tempfile.gettempdir()).resolve()) and db.DATA.name.startswith('layar-qa-')
    with db.txn() as c:
        gates.table(c)
        gates.put(db,c,fixture())
class CastTests(unittest.TestCase):
    def setUp(self):
        self.p=fixture()
        self.kit=casting.kit(self.p)
        self.pilot={k:self.kit['hashes'][k] for k in ['amal','imran','rafi']}
    def test_roster(self):
        k=self.kit
        self.assertEqual([sum(a['type']==t for a in k['actors']) for t in ['出镜','声音','文字']],[9,6,6])
        self.assertEqual(len(set(a['key'] for a in k['actors'])),21)
        self.assertEqual([e['ep'] for e in k['episodes']],list(range(1,41)))
        self.assertEqual(set(k['hashes']),set(key for e in k['episodes'] for key in e['faces']))
        self.assertTrue(all(1<=len(e['faces'])<=3 for e in k['episodes']))
        for key,h in k['hashes'].items():self.assertEqual(casting.digest(casting.sheet(TARGET,key)),h)
        self.assertFalse(casting.kit(dict(self.p,id='b'*20)))
    def test_signed_character_upload(self):
        media=str(uuid.uuid4())
        url='https://upload.higgsfield.ai/example.png?X-Amz-SignedHeaders=content-type%3Bhost%3Bif-none-match'
        slots=dict(uploads=[dict(upload_url=url,media_id=media,method='PUT',content_type='image/png')])
        ok=dict(results=[dict(media_id=media,status='uploaded')])
        content=b'png fixture'
        def simulate(args,**kwargs):
            from pathlib import Path
            self.assertEqual(Path(args[args.index('--upload-file')+1]).read_bytes(),content)
            self.assertIn('If-None-Match: *',args)
            self.assertIn('Content-Type: image/png',args)
            self.assertNotIn(url,args)
            self.assertIn(url,kwargs['input'].decode())
            return casting.subprocess.CompletedProcess(args,0,b'200')
        with patch.object(casting.hf,'request',side_effect=[slots,ok]) as calls,patch.object(casting.subprocess,'run',side_effect=simulate):
            self.assertEqual(casting.transfer(None,'amal.png',content),media)
            self.assertEqual([c.args[1] for c in calls.call_args_list],['media_upload','media_confirm'])
        with patch.object(casting.hf,'request',return_value=slots) as calls,patch.object(casting.subprocess,'run',return_value=casting.subprocess.CompletedProcess([],0,b'403')):
            with self.assertRaisesRegex(ValueError,'HTTP 403'):casting.transfer(None,'amal.png',content)
            self.assertEqual(calls.call_count,1)
    def test_protect(self):
        for bad in ['nora','../local/studio','foo','amal.png','/etc/passwd']:
            with self.assertRaises(ValueError):casting.sheet(TARGET,bad)
        with self.assertRaises(ValueError):casting.proposal(self.p,'ensemble',dict(self.pilot,amal='changed'))
        with self.assertRaises(ValueError):casting.proposal(self.p,'ensemble',self.kit['hashes'])
        with self.assertRaises(ValueError):casting.bind(self.p,dict(edition='ensemble',hashes=self.pilot,rights=True),{})
        self.assertNotIn('casting',self.p)
    def test_bind_and_limit(self):
        p=self.p
        casting.bind(p,dict(edition='ensemble',hashes=self.pilot,rights=True,transferPictures=True),self.kit['direction'])
        with patch.object(casting.cc,'editor',side_effect=lambda:contextlib.nullcontext(None)),patch.object(casting,'transfer',side_effect=lambda *args:str(uuid.uuid4())) as send:
            casting.prepare(p,lambda x:None)
            self.assertEqual(send.call_count,3)
            ids=p['casting']['ids'].copy()
            self.assertEqual([len(casting.for_episode(p,i)[0]) for i in (1,2,3)],[3,2,2])
            p['n']=40
            with self.assertRaises(ValueError):casting.extend(p,dict(hashes=self.kit['hashes']))
            casting.extend(p,dict(hashes=self.kit['hashes'],transferPictures=True))
            casting.prepare(p,lambda x:None)
            self.assertEqual(send.call_count,9)
            self.assertEqual(casting.for_episode(p,40)[0],[ids['amal']])
            self.assertEqual(casting.for_episode(p,4)[0],[ids['imran'],ids['rafi']])
            production.stage(p,[dict(ep=4,hook='准备开播',segments=[dict(seconds=30,action='查看导播屏',dialogue='现场',sound='耳返')])])
            params=p['episodes'][0]['clips'][0]['params']
            self.assertEqual([x['value'] for x in params['medias']],[ids['imran'],ids['rafi']])
            self.assertIn('图1 对应 Imran',params['prompt'])
if __name__=='__main__':unittest.main()
