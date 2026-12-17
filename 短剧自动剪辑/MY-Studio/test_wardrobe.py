"""No remote requests. Check season coverage, changes, and project separation."""
import copy, unittest
import wardrobe, production, pilot_lock as l, gates
from costume_book import COSTUME_DIR

class CostumeTests(unittest.TestCase):
    def setUp(self):
        self.data=l.read(COSTUME_DIR/'全季换装.json')
        self.plan=self.data['wardrobe']
        self.rows=self.plan['schedule']

    def test_days_and_continuity(self):
        wardrobe.validate(self.plan,40)
        self.assertEqual(len(self.rows),40)
        self.assertEqual(len(wardrobe.index(self.plan)),33)
        self.assertEqual([r['ep'] for r in self.rows if r['change']],[1,6,11,15,18,22,25,30,33,40])
        self.assertTrue(all('A01' in s['wear'] and 'R01' in s['wear'] for s in self.rows[:3]))
        self.assertEqual(self.rows[-1]['wear'],['A03'])
        self.assertEqual(self.rows[29]['wear'],['S03','A04'])
        self.assertTrue(all('A02' not in r['wear'] and 'R02' not in r['wear'] for r in self.rows))

    def test_checks(self):
        for case in ('few','repeat','duplicate','unknown','broken','unscheduled','same_day'):
            with self.subTest(problem=case):
                p=copy.deepcopy(self.plan)
                styles=p['people'][0]['looks']
                s=p['schedule']
                if case=='few': del styles[2:]
                if case=='repeat':styles[2]['clothes']=styles[1]['clothes']
                if case=='duplicate':styles[1]['code']='R01'
                if case=='unknown':s[3]['wear'].append('X999')
                if case=='broken':s[5]['ep']=4
                if case=='unscheduled':
                    for a in s:a['wear']=[x for x in a['wear'] if not x.startswith('R')]
                if case=='same_day':s[1]['wear'][0]='A06'
                with self.assertRaises(ValueError):wardrobe.validate(p,40)

    def test_day_applied_to_all_clips(self):
        p=dict(refs=[],episodes=[],wardrobe=self.plan,direction=self.data['direction'])
        for n in (8,17,30,36,40):
            production.stage(p,[dict(ep=n,hook='剧情',segments=[
                dict(action='走位',sound='无',dialogue='无',seconds=d) for d in [30,5]])])
            for clip in p['episodes'][-1]['clips']:
                prompt=clip['params']['prompt']
                self.assertIn(wardrobe.cue(self.plan,n),prompt)
                if n==40:self.assertNotIn('鼠尾草绿',prompt)
        self.assertEqual(len(production.jobs(p)),10)

    def test_distinct_examples(self):
        ids=[x['id'] for x in gates.STORIES]
        self.assertEqual(len(ids),len(set(ids)))
