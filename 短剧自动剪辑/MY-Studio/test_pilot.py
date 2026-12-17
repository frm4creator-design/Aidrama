"""Use an isolated copy of the approved story. All transfer, AI and billing calls are blocked."""
import json,contextlib,tempfile,unittest,uuid,zipfile,time
from pathlib import Path
from unittest.mock import patch
import casting,studio as db,gates,test_cast,pilot_lock as lock,production
def stage_local(db):
    assert db.DATA.is_relative_to(Path(tempfile.gettempdir()).resolve()) and db.DATA.name.startswith('layar-qa-')
    with db.txn() as c:
        p=test_cast.fixture()
        p['direction']=casting.kit(p)['direction']
        gates.table(c)
        gates.put(db,c,p)
    return lock.freeze(db,1)
class LocalTests(unittest.TestCase):
    def setUp(self):
        st=contextlib.ExitStack()
        self.addCleanup(st.close)
        folder=Path(st.enter_context(tempfile.TemporaryDirectory(prefix='layar-qa-'))).resolve()
        st.enter_context(patch.object(db,'DATA',folder))
        for target in [casting.cc.editor,casting.hf.request,production.ai.invoke]:
            st.enter_context(patch.object(__import__(target.__module__),target.__name__,side_effect=AssertionError('No providers')))
        self.p=stage_local(db)
    def test_local_lock(self):
        p=self.p
        self.assertEqual(p['gate'],'C')
        self.assertEqual(p['localLock']['state'],'review')
        self.assertEqual(len(p['localLock']['hashes']),9)
        self.assertEqual(p['casting']['ids'],{})
        for name in ('stamp','balance','total','consent'):self.assertNotIn(name,p)
        for i,e in enumerate(p['episodes']):
            self.assertEqual(e['clips'][0]['params']['prompt'],(lock.D/'提示词'/f'EP0{i+1}.txt').read_text().strip())
        with zipfile.ZipFile(lock.ZIP) as z:self.assertIsNone(z.testzip())
        with self.assertRaises(ValueError):lock.freeze(db,p['rev'])
        with self.assertRaises(ValueError):gates.operate(db,dict(id=p['id'],rev=p['rev'],op='C',pay=True,credits=180))
        with self.assertRaises(ValueError):gates.operate(db,dict(id=p['id'],rev=p['rev'],op='quotePilot',hash=p['localLock']['digest'],quoteOnly=True))
        with self.assertRaises(ValueError):gates.operate(db,dict(id=p['id'],rev=1,op='B'))
    def test_review_allows_embedded_photos_only_in_locked_html(self):
        from io import BytesIO
        from types import SimpleNamespace
        def get(path):
            site=object.__new__(db.Site)
            site.server=SimpleNamespace(server_port=8768)
            site.headers={'Host':'127.0.0.1:8768'}
            site.path=path
            site.requestline='GET '+path+' HTTP/1.1'
            site.request_version='HTTP/1.1'
            site.wfile=BytesIO()
            site.dispatch(False)
            header,body=site.wfile.getvalue().split(b'\r\n\r\n',1)
            policy=next(line for line in header.decode().splitlines() if line.startswith('Content-Security-Policy:'))
            return policy,body
        policy,html=get('/pilot-review?id='+lock.TARGET)
        self.assertEqual(html.count(b'data:image/png;base64,'),7)
        self.assertEqual(html.count(b'class="location"'),4)
        self.assertIn(b'id="guide"',html)
        self.assertEqual(html.count(b'class="still coverface '),3)
        self.assertEqual(html.count(b'class="still photo-'),19)
        self.assertIn('img-src data:',policy)
        self.assertEqual(policy.count('data:'),1)
        self.assertNotIn('data:',get('/producer')[0])
    def test_coverage(self):
        plan=lock.read(lock.D/'场次.json')
        shots=[s for e in plan for s in e['shots']]
        self.assertEqual(sum(s['framing']=='thigh' for s in shots),19)
        self.assertEqual(sum(s['framing']=='insert' for s in shots),8)
        self.assertEqual([(s['id'],s['zoom']) for s in shots if 'zoom' in s],
                         [('3.7',dict(start=22,end=24.25,to='waist'))])
        for n,s in enumerate(production.jobs(self.p)):
            prompt=s['params']['prompt']
            self.assertIn('head to just above knees (70% of body)',prompt)
            self.assertIn('20% of frame height below the top edge',prompt)
            self.assertIn('No zoom or push-in.' if n<2 else '22–24.25s slowly to waist-up',prompt)
            self.assertLessEqual(len(prompt),2000)
        self.assertEqual(lock.BOOK.read_text().count('class="zoom"'),1)
        self.p['framing']='drift'
        with self.assertRaises(ValueError):lock.verify(self.p)
    def test_reference_integrity(self):
        p=self.p
        p['episodes'][2]['clips'][0]['params']['prompt']+=' drift'
        with self.assertRaises(ValueError):lock.verify(p)
    def test_mock_quotation_preserves_lines(self):
        p=self.p
        def fake_client(c,tool,args):
            if tool=='balance':return dict(credits=1000)
            raise AssertionError('No generation')
        with patch.object(casting.cc,'editor',side_effect=lambda:contextlib.nullcontext(None)),patch.object(casting,'transfer',side_effect=lambda *a:str(uuid.uuid4())),patch.object(casting.hf,'estimate',return_value=(60,'fixture')),patch.object(casting.hf,'request',side_effect=fake_client):
            out=gates.operate(db,dict(id=p['id'],rev=p['rev'],op='quotePilot',hash=p['localLock']['digest'],quoteOnly=True,transferPictures=True,rights=True))
            for _ in range(200):
                with db.txn() as c:out=gates.load(c,p['id'])
                if not out['running']:break
                time.sleep(.02)
            self.assertFalse(out['error'],out['error'])
            self.assertEqual(out['localLock']['state'],'quoted')
            self.assertEqual(out['total'],180)
            self.assertNotIn('consent',out)
            self.assertEqual([len(s['params']['medias']) for s in production.jobs(out)],[3,2,2])
            self.assertEqual([s['params']['prompt'] for s in production.jobs(out)],[s['params']['prompt'] for s in production.jobs(p)])
            restored=gates.operate(db,dict(id=p['id'],rev=out['rev'],op='back'))
            self.assertEqual(restored['episodes'],p['episodes'])
            self.assertNotIn('stamp',restored)
if __name__=='__main__':unittest.main()
