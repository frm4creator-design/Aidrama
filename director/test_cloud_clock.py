"""Synthetic review cases. No production assets or network."""
import unittest


class ReviewCases(unittest.TestCase):
    def test_clock(self):
        cases = [('00:00:01,002', False), ('00:00:60,000', True), ('00:60:00,000', True), ('00:59:59,999', False), ('10:01:01,000', False), ('00:99:01,002', True), ('00:20:71,100', True), ('00:01:00,000', False)]
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        import review_cut
        with tempfile.TemporaryDirectory() as folder:
            edits = Path(folder) / 'cuts.csv'
            edits.write_text('in,out,source\n0,40000,test\n', encoding='utf-8')
            srt = Path(folder) / 'demo.srt'
            for value, expected in cases:
                with self.subTest(cue=value), patch.object(review_cut, 'scan',
                        return_value={'errors': [], 'notes': []}):
                    number, end = '1', value
                    srt.write_text(f'{number}\n00:00:00,000 --> {end}\nAmal', encoding='utf-8')
                    result = review_cut.review('fixture', 40000, edits, srt)
                    self.assertEqual(bool(result['errors']), expected)
