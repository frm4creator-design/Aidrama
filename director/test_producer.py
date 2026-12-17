import json, unittest
from unittest.mock import patch
from pathlib import Path
import editor,producer,desk

class TestProducer(unittest.TestCase):
    def setUp(self):self.p=json.loads((producer.HERE/'example.json').read_bytes())
    def test_price(self):
        self.assertEqual(producer.audit(self.p)['cost']['total'],2112)
        self.p['budget'].update(episodes=50)
        report=producer.audit(self.p)
        self.assertEqual(report['cost']['total'],2640)
        self.assertFalse(report['canSpend'])
    def test_refusal(self):
        self.p['budget'].update(pending=1200,spent=200)
        self.p['hook']=5
        self.p['cliff']=''
        self.p['shots'][0].update(line="不行!",voice='OS',sync=45)
        result=producer.audit(self.p)
        bad={x['stage'] for x in result['issues'] if x['level']=='修订'}
        self.assertEqual(bad,{'剧本','成本','剪辑与声音'})
        self.assertFalse(result['canSpend'])
    def test_local(self):
        self.p['jobs'][1]['mode']='local'
        result=producer.audit(self.p)
        self.assertEqual(result['cost']['episode'],32)
        self.assertIn('本地模型未实测',producer.markdown(self.p,result))
    def test_prompt(self):
        self.p['shots'][0].update(voice='设备',line='SECRET',sync=0)
        s=producer.prompts(self.p)[0]['video']
        self.assertIn('Never freeze',s)
        self.assertIn('physical phone',s)
        self.assertIn('Lips still',s)
        self.assertNotIn('SECRET',s)
        self.assertIn('7.75s',producer.prompts(self.p)[1]['video'])
    def test_repeated_frames_block_screening(self):
        import tempfile, subprocess
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'hold.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                            'color=c=blue:s=480x854:r=24:d=1','-f','lavfi','-i',
                            'sine=frequency=400:duration=1','-c:v','mpeg4','-c:a','aac',str(path)],check=True)
            report=producer.scan(path,1)
            self.assertEqual(report['adjacentIdentical'],23)
            self.assertTrue(any('相邻重复' in e for e in report['errors']))

    def test_invalid(self):
        for n in [float('nan'),float('inf'),-3,True]:
            self.p['budget']['spent']=n
            with self.assertRaises(ValueError):producer.audit(self.p)
    def test_two_pass(self):
        self.p['ending']='UNSEEN'
        self.p['editorDraft']='REVIEWED'
        calls=[]
        def stub(task):
            calls.append(task['text'])
            return {'hook3':'FIRST'} if len(calls)==1 else {'notes':[{'at':'S01'}]}
        editor.review(self.p,stub)
        self.assertNotIn('UNSEEN',calls[0]);self.assertNotIn('REVIEWED',calls[0])
        self.assertIn('FIRST',calls[1]);self.assertIn('UNSEEN',calls[1])
    def test_unknown_shot(self):
        with self.assertRaises(ValueError):editor.review(self.p,lambda task:{'notes':[{'at':'X'}]})
    def test_version(self):
        self.p.update(editorStale=True)
        with patch.object(producer,'scan',return_value={'errors':[],'notes':[],'sha256':'new'}):
            summary=producer.markdown(self.p,producer.audit(self.p,'cut.mp4'))
        self.assertIn('旧稿',summary)
        self.assertIn('此文件未绑定',summary)
    def test_no_inference(self):
        with patch('pipeline.invoke',side_effect=AssertionError('network')):
            self.assertEqual(desk.pack(self.p)['report']['status'],'待核')

    def test_only_witnesses_know(self):
        a,b,c=self.p['shots'][:3]
        fact=dict(who='主角',fact='钥匙藏在花盆下')
        a['learns']=[dict(fact,who='观众',evidence='空镜中钥匙露出')]
        b['needsFacts']=[fact]
        c['learns']=[dict(fact,evidence='主角搬开花盆')]
        result=desk.pack(self.p)['report']
        self.assertTrue(any(x['ref']==b['id'] and '钥匙' in x['reason'] for x in result['issues']))
        self.p['knownBefore']=[dict(fact,evidence='前集主角亲手放入')]
        self.assertFalse(any('钥匙' in x['reason'] for x in producer.audit(self.p)['issues']))
        a['forgetFacts']=[fact]
        self.assertTrue(any('钥匙' in x['reason'] for x in producer.audit(self.p)['issues']))

    def test_missing_evidence_and_framing(self):
        first=self.p['shots'][0]
        first.update(learns=[dict(who='主人',fact='访客的身份')],framing='Medium two-shot')
        self.assertTrue(any('缺少可见' in x['reason'] for x in producer.audit(self.p)['issues']))
        self.assertIn('Medium two-shot',producer.prompts(self.p)[0]['video'])
