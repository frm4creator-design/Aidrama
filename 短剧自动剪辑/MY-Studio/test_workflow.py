"""Offline regression tests. Each test uses a private database."""
import json, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
import pipeline as worker
import studio as db


class Workflow(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        old=db.DATA
        db.DATA=Path(root.name)
        self.addCleanup(setattr,db,"DATA",old)
        db.init()
        self.p=self.do("trial")

    def do(self,op="next",**kw):
        base={} if not hasattr(self,"p") else dict(id=self.p["id"],rev=self.p["rev"])
        with db.txn() as c:
            self.p=db.step(c,dict(**base,op=op,**kw))
        return self.p

    def current(self):
        with db.txn() as c:self.p=db.load(c,self.p["id"])
        return self.p

    def begin(self,consent=False):
        with db.txn() as c:
            p=db.load(c,self.p["id"])
            work=worker.begin(db,p,dict(consent=consent))
            db.save(c,p)
            self.p=p
        return work

    def batch(self):
        worker.run(db,self.begin())
        return self.current()

    def to_gate(self):
        self.batch()
        self.assertEqual(self.p["stage"],"director")
        self.do(direction=self.p["draft"])
        self.batch()
        self.assertEqual(len(self.p["teams"]),4)
        self.assertEqual(self.p["stage"],"gate")

    def reserve(self,**kw):
        self.do(**dict(dict(cost=60,confirm=True,plan="测试提示",flex=True),**kw))

    def to_review(self):
        self.reserve()
        self.do(job="SIM-001",cost=60)
        self.do()
        self.do(story=25,performance=20,sync=15,picture=15,continuity=15,cut=10,note="正常")
        self.do()
        self.review()

    def review(self):
        token=self.p["token"]
        self.assertTrue(token)
        self.do("submit_review",token=token,story="复述",issue="时间点",pay="未付费")
        with self.assertRaises(ValueError):self.do("submit_review",token=token,story="重复")
        with db.txn() as c:
            with self.assertRaises(ValueError):db.watch(c,token)

    def test_end_to_end_recut(self):
        self.to_gate()
        self.batch()
        self.assertTrue(self.p["audit"])
        self.to_review()
        self.do(accept=False,reason="声音重叠")
        self.do(repair="修复 3 秒声音")
        self.do(recut=True,editnote="调低环境声")
        self.do()
        self.review()
        with self.assertRaises(ValueError):self.do(accept=True,reason="通过")
        self.do(accept=True,reason="通过",checked=True)
        self.do(confirm=True)
        self.do(note="环境声和画外音独立")
        self.assertEqual(self.p["ep"],2)
        self.assertEqual(self.p["stats"]["used"],60)
        self.assertEqual(self.p["stats"]["forecast"],2700)
        self.assertEqual(len(self.p["ledger"]),1)
        self.do(brief="新一集")
        text=worker.preview(self.current())[0]["text"]
        self.assertIn("环境声和画外音独立",text)
        self.assertIn("测试信号",text)

    def test_budget_stale_failure(self):
        self.to_gate()
        with self.assertRaises(ValueError):self.reserve(flex=False)
        with self.assertRaises(ValueError):self.reserve(cost=361)
        old=self.p.copy()
        self.reserve()
        with self.assertRaises(ValueError),db.txn() as c:
            db.step(c,dict(id=old["id"],rev=old["rev"],op="next",cost=60,job="unknown"))
        self.assertEqual(len(self.current()["ledger"]),1)
        self.do("cancel",confirm=True)
        self.assertEqual(self.p["stats"]["pending"],0)
        self.reserve()
        self.do(job="sim2",cost=60)
        self.do("failure",cost=20,reason="退还 40")
        self.assertEqual(self.p["stats"]["forecast"],2720)
        self.do(repair="重试")
        self.reserve()
        with self.assertRaises(ValueError):self.do(job="sim2",cost=60)
        self.assertEqual(self.current()["stage"],"reserved")

    def test_retakes_preserve_others(self):
        self.to_gate()
        self.do("back",team="sound",reason="画外音")
        self.assertEqual([x["role"] for x in worker.preview(self.p)],["sound"])
        self.batch()
        self.assertEqual(self.p["stage"],"gate")
        self.reserve()
        self.do(job="sim3",cost=60)
        self.do()
        self.do(story=3,performance=20,sync=15,picture=15,continuity=15,cut=10,note="剧情")
        self.assertEqual(self.p["stage"],"fix")

    def test_stale_workers_and_recovery(self):
        work=self.begin()
        with self.assertRaises(ValueError):self.do(direction="修改")
        with self.assertRaises(ValueError):self.begin()
        self.do("pause")
        worker.run(db,work)
        self.assertFalse(self.current().get("draft"))
        with self.assertRaises(ValueError):self.begin()
        self.do("pause")
        old=self.begin()
        worker.recover(db)
        new=self.begin()
        worker.run(db,old)
        self.assertTrue(worker.running(self.current()))
        worker.run(db,new)
        self.assertFalse(worker.running(self.current()))

    def test_fail_one_parallel_retry(self):
        self.batch()
        self.do(direction=self.p["draft"])
        barrier=threading.Barrier(4,timeout=5)
        source=worker.offline
        def stub(task):
            barrier.wait()
            if task["role"]=="acting":return {"rows":[{"id":9,"detail":"错位"}]}
            return source(task)
        with patch.object(worker,"offline",stub):self.batch()
        self.assertEqual(len(self.p["teams"]),3)
        self.assertEqual(self.p["batch"]["jobs"]["acting"]["status"],"error")
        self.assertEqual([t["role"] for t in worker.preview(self.p)],["acting"])
        self.batch()
        self.assertEqual(self.p["stage"],"gate")

    def test_invalid_plan(self):
        task=worker.preview(self.p)[0]
        for mutate in ("gap","hook","end","split"):
            p=self.p.copy()
            plan=worker.offline(task)
            if mutate=="gap":plan["beats"][1]["start"]=4
            if mutate=="hook":plan["beats"][0]["end"]=4
            if mutate=="end":plan["beats"][-1]["end"]=29
            if mutate=="split":p["gen"]=27
            with self.assertRaises(ValueError):worker.apply_result(p,"director",plan)
        with self.assertRaises(ValueError):db.register(dict(self.p,stage="edit"),dict(height=854,width=480,seconds=29,audio=True))

    def test_real_mode_with_stub_only(self):
        self.do("create",title="测试",n=50,duration=35,gen=30)
        self.assertEqual(self.p["stats"]["forecast"],3000)
        self.do(brief="测试1",bible="角色 A")
        with self.assertRaises(ValueError):self.begin()
        self.do("bundle",direction="意图",**{k:k for k in db.TEAMS})
        with self.assertRaises(ValueError):self.reserve(cost=61,reuse="已有特写")
        with self.assertRaises(ValueError):self.reserve()
        self.reserve(reuse="已有特写",refs="角色 A")
        self.assertEqual(db.packet(self.p)["mode"],"omni_reference")
        self.do(job="模拟单号",cost=60)
        with self.assertRaises(ValueError):self.do()
        self.assertEqual(self.current()["stage"],"submitted")

    def test_cli_contract(self):
        task=worker.preview(self.p)[0]
        def stub(cmd,**kw):
            self.assertIn("read-only",cmd)
            self.assertEqual(kw["input"].decode(),task["text"])
            self.assertFalse(kw.get("shell"))
            self.assertTrue(Path(cmd[cmd.index("--output-schema")+1]).is_file())
            Path(cmd[cmd.index("--output-last-message")+1]).write_text(json.dumps(worker.offline(task)))
            return type("Answer",(),dict(returncode=0))
        with patch.object(worker,"executable",lambda:"codex"),patch.object(worker.subprocess,"run",stub):
            worker.apply_result(self.p,"director",worker.invoke(task))
        self.assertTrue(self.p["draft"])

    def test_malay_guidance(self):
        self.do("create",title="测试",n=45,duration=30,gen=30)
        self.do(brief="全员马来语",bible="家庭")
        self.assertIn("kantoi",worker.preview(self.p)[0]["text"])
        self.assertIn("sidai",db.packet(self.p)["language_guide"])
        self.assertEqual(worker.dialogue_guide({"brief":"全员华语","bible":"马来西亚"}),"")
        self.assertEqual(worker.dialogue_guide({"brief":"Malay","demo":True}),"")

    def test_full_season_45(self):
        clip=dict(file="calibration.mp4",**db.probe(db.ROOT/"calibration.mp4"))
        p=self.p
        for i in range(1,46):
            if i>1:db.action(p,dict(op="next",brief="模拟"))
            db.action(p,dict(op="bundle",direction="测试",**{k:k for k in db.TEAMS}))
            db.action(p,dict(op="next",confirm=True,flex=True,cost=60,plan="模拟"))
            db.action(p,dict(op="next",job="sim"+str(i),cost=60))
            db.register(p,clip)
            db.action(p,dict(op="next",story=25,performance=20,sync=15,picture=15,continuity=15,cut=10,note="模拟"))
            db.register(p,clip)
            db.action(p,dict(op="submit_review",token=p["token"],story="测试",issue="测试",pay="未付款"))
            db.action(p,dict(op="next",accept=True,checked=True,reason="演练"))
            db.action(p,dict(op="next",confirm=True))
            db.action(p,dict(op="next",note="模拟经验"+str(i)))
            self.assertEqual(db.stats(p)["forecast"],2700)
        self.assertEqual(p["stage"],"done")
        self.assertEqual(len(p["episodes"]),45)
        self.assertEqual(db.stats(p)["used"],2700)

if __name__=="__main__":unittest.main(verbosity=2)
