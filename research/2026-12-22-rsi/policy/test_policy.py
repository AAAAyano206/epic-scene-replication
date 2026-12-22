"""Offline fixtures only. These do not score a real take."""
import tempfile,json,unittest
from pathlib import Path
from unittest.mock import patch
import evolve
class TestPolicy(unittest.TestCase):
 def test_missing_data_does_not_improve_a_score(self):
  rows=[dict(mode='rear',features=[2.,2.,2.]),dict(mode='load',features=[.03,.05,.05])]
  r=evolve.score(rows,[1.,1.,1.]);self.assertGreater(r['rear'],r['load'])
 def test_fresh_archive_and_inheritance(self):
  with tempfile.TemporaryDirectory() as folder:
   d=Path(folder)
   def read(r,k):
    mode={'ref':'held','a':'rear','b':'load','c':'damage'}.get(k,'held' if k.startswith('p') else 'rear')
    val=dict(rear=.1,load=.3,damage=.4,held=.5)[mode]
    return dict(run=r+'/'+k,mode=mode,features=[val]*3,hash='fixture')
   with patch.object(evolve,'D',d),patch.object(evolve,'rsi_features',read):
    for r in ['g2','g3']:
     for i in range(2):
      p=d/r/'inputs'/(r+str(i));p.mkdir(parents=True)
      (p/'task.json').write_text(json.dumps(dict(seed=i+1)))
     evolve.propose(r)
     jobs=json.loads((d/r/'choices.json').read_text())
     self.assertEqual(len(jobs),4)
     self.assertEqual(jobs[r+'0p']['seed'],jobs[r+'0s']['seed'])
     self.assertEqual(jobs[r+'0s']['mode'],'rear')
     self.assertNotEqual(jobs[r+'0p']['gpu'],jobs[r+'0s']['gpu'])
     self.assertEqual(jobs[r+'0p']['gpu'],jobs[r+'1s']['gpu'])
     self.assertTrue(all(not x['run'].startswith(r+'/') for x in json.loads((d/r/'search.json').read_text())['rows']))
    self.assertEqual((d/'g3/parent.py').read_bytes(),(d/'g2/child.py').read_bytes())
    (d/'g2/child.py').write_text('raise SystemExit()')
    with self.assertRaises(AssertionError):evolve.propose('g3')
if __name__=='__main__':unittest.main()
