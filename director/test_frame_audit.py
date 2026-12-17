import csv
import subprocess
import tempfile
import unittest
from pathlib import Path

from frame_audit import analyze, check_holds, events


class TestReview(unittest.TestCase):
    def setUp(self):
        self.holds = [[24,48],[96,120]]
        self.rows = [dict(frame=i, diff_full=.01 if 24<i<48 or i>96 else 3) for i in range(120)]

    def test_default_continuous(self):
        self.assertEqual(len(check_holds(self.rows,24)),2)
        self.assertEqual(check_holds([dict(frame=i,diff_full=.2) for i in range(80)],24),[])

    def test_hold_is_inclusive_of_landing_frame(self):
        self.assertEqual(check_holds(self.rows,24,self.holds),[])

    def test_caption_fading_in_hold(self):
        self.rows[116]['diff_full'] = 1.1
        self.assertIn('visible change',check_holds(self.rows,24,self.holds)[0])

    def test_accidental_stall(self):
        for i in range(56,64):
            self.rows[i]['diff_full'] = 0
        self.assertIn('stall',check_holds(self.rows,24,self.holds)[0])

    def test_short_hold_and_gap(self):
        self.assertTrue(check_holds(self.rows,24,[[0,23],[94,118]]))
        with self.assertRaises(ValueError):
            check_holds(self.rows[1:],24,self.holds)

    def test_cut_and_last_still(self):
        self.assertEqual(events([0]+[1]*8+[41]+[0]*7,24),([0,9],[[9,17]]))

    def test_local_scan(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            movie = root/'generated.mkv'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                            'testsrc2=size=90x160:rate=24:duration=2','-c:v','ffv1',movie],check=True)
            summary = analyze(movie,root,True)
            self.assertEqual(summary['frames'],48)
            self.assertTrue((root/'review.jpg').is_file())
            with (root/'frames.csv').open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),48)
            self.assertEqual(rows[-1]['mono_dbfs'],'')
