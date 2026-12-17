import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import monitor, review_cut

class TestMonitor(unittest.TestCase):
    def test_public_only(self):
        data=[dict(workflow_runs=[dict(id=13,name='Example',head_sha='a'*40,token='private')]),dict(jobs=[dict(name='check',status='completed',steps=[])])]
        with patch.object(monitor,'get',side_effect=data):
            r=monitor.public_runs()
        self.assertNotIn('token',r['runs'][0])
        self.assertTrue(r['runs'][0]['url'].endswith('runs/13'))
    def test_files(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t).resolve()
            (p/'EP03.mp4').touch()
            (p/'secret.json').touch()
            (p/'EP04.mp4').symlink_to(p/'secret.json')
            self.assertEqual(monitor.media_file(p,'/media/EP03.mp4'),p/'EP03.mp4')
            for path in ['/media/../secret.json','/media/EP04.mp4','/media/secret.json']:
                self.assertIsNone(monitor.media_file(p,path))
    def test_gaps(self):
        r=[dict(source='x',**{'in':0,'out':1}),dict(source='y',**{'in':1,'out':30})]
        self.assertEqual(review_cut.check_edits(r,30),[])
        r[1]['in']=1.5
        self.assertTrue(review_cut.check_edits(r,30))
    def test_no_false_release(self):
        with tempfile.TemporaryDirectory() as t:
            e=Path(t)/'cuts.csv'
            e.write_text('in,out,source\n0,30,A\n')
            s=Path(t)/'sub.srt'
            s.write_text('1\n00:00:01,000 --> 00:00:31,000\nAda?\n')
            with patch.object(review_cut,'scan',return_value={'notes':[],'errors':[]}):
                r=review_cut.review('empty.mp4',30,e,s)
            self.assertFalse(r['canPublish'])
            self.assertFalse(r['readyForReview'])
