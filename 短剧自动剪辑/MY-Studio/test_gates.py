"""Season-level tests. Never contact external providers."""
import time, uuid, json, tempfile, unittest, contextlib, threading
from pathlib import Path
from unittest.mock import patch
import studio as db, production as prod, gates, screening
root=Path(__file__).resolve().parent
class Approvals(unittest.TestCase):
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(db,'DATA',Path(stack.enter_context(tempfile.TemporaryDirectory()))))
        stack.enter_context(patch.object(prod.cc,'editor',side_effect=lambda:contextlib.nullcontext(None)))
        stack.enter_context(patch.object(prod.ai,'invoke',side_effect=self.writing))
        stack.enter_context(patch.object(prod.hf,'estimate',return_value=(60,'test-only')))
        stack.enter_context(patch.object(prod.hf,'request',side_effect=self.mcp))
        self.orders=[]
        self.p=None
        self.bill=60
        self.disconnect=False
    def writing(self,task,**kw):
        if task['schema']==prod.INFO:
            total=json.loads(task['text'].splitlines()[-1])['episodes']
            clothes=[dict(code=str(i),clothes=v) for i,v in enumerate(('绿衬衣','红套装','蓝礼服'))]
            rows=[dict(ep=n,day=str(n),scene='棚',wear=[str(n%3)],change='',detail='') for n in range(1,total+1)]
            return dict(arc='全季',look='固定身份',bible='固定人物',
                        wardrobe=dict(people=[dict(name='甲',lead=True,looks=clothes)],schedule=rows))
        data=json.loads(task['text'].splitlines()[-1])
        return dict(rows=[dict(ep=n,hook='开场',continuity='连续',segments=[dict(seconds=s,action='动作',dialogue='对白',sound='留白')
                       for s in data['secondsPerClip']]) for n in data['episodes']])
    def mcp(self,c,name,args):
        if name=='balance':return dict(credits=10000)
        if name=='generate_video':
            self.assertEqual(args,dict(params=dict(ref='test-only')))
            job=str(uuid.uuid4())
            self.orders.append(job)
            if self.disconnect:raise ConnectionError()
            return dict(results=[dict(id=job,payment=dict(credits=self.bill))])
        raise AssertionError('forbidden '+name)
    def action(self,op,**kwargs):
        req=dict(op=op,**kwargs)
        if self.p:req.update(id=self.p['id'],rev=self.p['rev'])
        self.p=gates.operate(db,req)
        return self.wait(self.p['id'])
    def wait(self,id):
        for i in range(1200):
            with db.txn() as c:self.p=gates.load(c,id)
            if not self.p['running']:return self.p
            time.sleep(.01)
        self.fail('Worker hung')
    def start(self,pilot=True):
        self.action('A',story='04',codex=True,n=40,d=30,cap=3000,pilot=pilot)
        self.assertEqual(self.p['gate'],'B')
        self.action('B',direction=self.p['direction'],refs=str(uuid.uuid4()),rights=True)
        self.assertEqual(self.p['gate'],'C',self.p['error'])
        self.assertEqual(self.orders,[])
        self.assertEqual(self.p['total'],180 if pilot else 2400)
    def approve(self,**kw):
        return self.action('C',**{**dict(stamp=self.p['stamp'],pay=True,upload=True,vision=True,credits=self.p['total']),**kw})
    def test_invalid_or_unconfirmed(self):
        for n,d in [(39,30),(50,40),(40,29)]:
            with self.assertRaises(ValueError):self.action('A',story='04',codex=True,n=n,d=d,cap=3000)
        self.start()
        for issue in [dict(stamp='old'),dict(credits='179'),dict(pay=False),dict(upload=False),dict(vision=False)]:
            with self.assertRaises(ValueError):self.approve(**issue)
        self.assertEqual(self.orders,[])
        self.action('back')
        self.assertNotIn('stamp',self.p)
        with self.assertRaises(ValueError):self.action('C')
    def test_new_price(self):
        self.start()
        with patch.object(prod.hf,'estimate',return_value=(61,'new')):self.approve()
        self.assertEqual(self.orders,[])
        self.assertIn('报价变化',self.p['error'])
    def test_disconnect_no_replay(self):
        self.start()
        old=self.p.copy()
        self.disconnect=True
        self.approve()
        with self.assertRaises(ValueError):self.action('resume',confirm=self.p['stamp'])
        with self.assertRaises(ValueError):gates.operate(db,dict(op='C',id=old['id'],rev=old['rev']))
        self.assertEqual(len(self.orders),1)
    def test_bill_change(self):
        self.start()
        self.bill=61
        self.approve()
        self.assertIn('账单',self.p['error'])
        with self.assertRaises(ValueError):self.action('resume',confirm=self.p['stamp'])
        self.assertEqual(len(self.orders),1)
    def test_offline_archive(self):
        self.action('A',demo=True)
        self.action('B')
        self.action('C',stamp=self.p['stamp'])
        self.assertEqual(self.p['gate'],'D')
        self.assertEqual(prod.jobs(self.p)[0]['qc']['frames'],720)
        self.action('D',accept=True,memory='演练')
        self.assertEqual(self.p['gate'],'done')
        self.assertEqual(self.orders,[])
    def test_saved_evidence(self):
        e=dict(endExclusive=144,clips=[dict(fromFrame=i,durationInFrames=j-i,sourceStart=0) for i,j in [(0,38),(38,77),(77,144)]])
        ids=['aa','bb','cc']
        output='| 144f '+''.join(f"[{s['fromFrame']},{s['fromFrame']+s['durationInFrames']}) video clip asset {k} src [0,1)\n" for s,k in zip(e['clips'],ids))
        prod.check_cut(output,e,ids)
        with self.assertRaises(ValueError):prod.check_cut(output,e,list(reversed(ids)))
    def test_split_and_stamp(self):
        for i in range(30,41):
            self.assertEqual(sum(prod.split(i)),i)
            self.assertTrue(all(4<=x<=30 for x in prod.split(i)))
        self.start()
        prod.jobs(self.p)[0]['params']['prompt']='changed'
        with self.assertRaises(ValueError):prod.ready(self.p)
    def test_mock_3_seasons(self):
        def accept(c,s,f,save):s['status']='received'
        def screen(s,f):s['status']='screened'
        def edit(p,c,e,files,save):e['verified']=True
        seasons=[]
        for i in range(3):
            self.start(False)
            seasons.append(self.p)
        barrier=threading.Barrier(3,timeout=8)
        def first(c,s,f,save):
            if f.name=='ep01-1.mp4':barrier.wait()
            accept(c,s,f,save)
        with patch.object(prod,'wait_job',first),patch.object(prod,'screen',screen),patch.object(prod,'edit',edit):
            for p in seasons:
                gates.operate(db,dict(op='C',id=p['id'],rev=p['rev'],stamp=p['stamp'],pay=True,upload=True,vision=True,credits=2400))
            for p in seasons:
                self.wait(p['id'])
                self.assertEqual(self.p['gate'],'D',self.p['error'])
                self.action('D',accept=True,memory='人工确认模拟')
            self.assertEqual(len(set(self.orders)),120)
    def test_pilot_carries_forward(self):
        def accept(c,s,f,save):s['status']='received'
        def screen(s,f):s['status']='screened'
        def edit(p,c,e,files,save):e['verified']=True
        with patch.object(prod,'wait_job',accept),patch.object(prod,'screen',screen),patch.object(prod,'edit',edit):
            self.start()
            self.approve()
            first=self.orders.copy()
            self.action('D',accept=True,memory='完成试拍')
            self.action('extend',codex=True)
            self.assertEqual(self.p['total'],2220)
            self.assertEqual(self.p['prior'],180)
            self.assertEqual(self.orders,first)
            self.approve()
            self.assertEqual(len(self.orders),40)
            self.assertEqual(self.p['gate'],'D')
            self.assertEqual([s['job'] for s in prod.jobs(self.p)[:3]],first)
    def test_stop_before_second(self):
        self.start()
        def pause(c,s,f,save):
            with db.txn() as conn:state=gates.load(conn,self.p['id'])
            gates.operate(db,dict(id=state['id'],rev=state['rev'],op='stop'))
            s.update(status='received')
            save('received')
        with patch.object(prod,'wait_job',pause):
            self.approve()
        self.assertEqual(len(self.orders),1)
        self.assertIn('暂停',self.p['error'])
if __name__=='__main__':unittest.main(verbosity=2)
