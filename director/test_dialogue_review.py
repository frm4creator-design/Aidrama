import unittest
import tempfile
from pathlib import Path
import dialogue_review as dr
from scene_grade import grade, write_cube, LOOKS

class DialogueTest(unittest.TestCase):
    def setUp(self):
        self.row=dict(id='A',start=1,voice='现场',line='Salah taip',action='接听手机')
        self.plan=dict(shots=[self.row])

    def test_audition(self):
        self.assertIn('taip',next(dr.script_notes(self.row))[0])
        self.assertEqual(len(list(dr.pending_checks(self.plan,'rev'))),3)
        self.row.update(line='',action='把手机放桌上')
        self.assertIn('手机',next(dr.pending_checks(self.plan,'r'))[1])
        self.row.update(voice='OS',action='',line='Mak')
        self.assertEqual([x[0] for x in dr.requirements(self.row)],['pronunciation','source'])

    def test_rev(self):
        data={name:dict(passed=True,note='盲听复核') for name,_,_ in dr.requirements(self.row)}
        self.plan['speechReview']=dict(sha256='abc',shots={'A':data})
        self.assertFalse(list(dr.pending_checks(self.plan,'abc')))
        self.assertEqual(len(list(dr.pending_checks(self.plan,'other'))),3)
        data['sync']={'passed':True,'note':' '}
        data['handset']={'passed':'true','note':'ok'}
        self.assertEqual(len(list(dr.pending_checks(self.plan,'abc'))),2)

    def test_color(self):
        for name in LOOKS:
            self.assertEqual(grade(name,.3,.6,.1,0),(.3,.6,.1))
            self.assertTrue(all(0<=v<=1 for v in grade(name,1,.3,0)))
        r,_,b=grade('ward',.35,.35,.35)
        self.assertLess(r,b)
        r,_,b=grade('memory',.65,.65,.65)
        self.assertGreater(r,b)
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'test.cube'
            write_cube(target,'daylight',3,0)
            lines=target.read_text().splitlines()
            self.assertEqual(len(lines),29)
            self.assertEqual(list(map(float,lines[3].split())),[.5,0.,0.])
            with self.assertRaises(ValueError):
                write_cube(target,'daylight',1)
