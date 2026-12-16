"""No model submissions. Test the single-brief route and the edit guard."""
import json,runpy,unittest
from copy import deepcopy
from check import base,admit,approved,original,evidence,candidates
from faces import study
direct=runpy.run_path(str(base/'prompt-to-video.py'))['direct']

class DriverSeat(unittest.TestCase):
    def test_text_controls_side(self):
        for phrase,side,view in [('码头的跑车','left','RIGHT'),('右舵山路赛车','right','LEFT'),('LHD driver','left','RIGHT')]:
            record=direct(phrase)
            self.assertEqual(record['drive'],side)
            self.assertIn(phrase,record['image_request']['prompt'])
            self.assertIn(phrase,record['video_request']['prompt'])
            self.assertIn('on the '+view+' side',record['video_request']['prompt'])
        for invalid in ('','同一车既左舵又右舵'):
            with self.assertRaises(ValueError):direct(invalid)

    def test_source_face_screen(self):
        for i in (54,56,84,86):
            self.assertEqual(study(original[i-1])['flag'],'center-risk')
        self.assertEqual(study(original[35])['flag'],'inspect-seat-and-wheel')

    def test_old_cuts_not_approved(self):
        with self.assertRaises(AssertionError):
            evidence(original)

    @unittest.skipUnless((base/'review.json').is_file(),'no completed visual review')
    def test_review_locks_ranges_and_seat_map(self):
        rows=approved()
        decision=json.loads((base/'review.json').read_text())
        for key,value in [('wheel','center'),('passenger','right-empty'),('decision','hold')]:
            invalid=deepcopy(decision)
            invalid['results']['54'][key]=value
            with self.assertRaises(AssertionError):admit(rows,invalid)
        swapped=deepcopy(rows)
        swapped[53]['flip']=True
        with self.assertRaises(AssertionError):admit(swapped,decision)
        recycled=deepcopy(rows)
        recycled[55]['first']=recycled[53]['first']
        with self.assertRaises(AssertionError):admit(recycled,decision)
if __name__=='__main__':unittest.main()
