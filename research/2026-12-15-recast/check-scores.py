"""Fail closed if the scored track, picture, script or cut has been replaced since review."""
from pathlib import Path
import json,hashlib,csv
b=Path(__file__).resolve().parent
def read(p):return json.loads((b/p).read_text())
def sha(p):
 with (b/p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
a=read('voice-bench/v5.json');v=read('film-bench/v.json')
last=read('logs/release.json');lock=read('logs/finish.json')
screen=sha('outputs/recast-screen.mp4')
assert screen==a['mix']['sha256']==v['sha256']==last['screen']['sha256']==lock['screen']['sha256']
assert sha('outputs/dialogue.wav')==a['stem']['sha256']
assert sha('captions.tsv')==a['tsv']['sha256']==lock['dialogue']['sha256']
assert sha('edit.json')==v['edit_sha256']==lock['edit']['sha256']
assert sha('voice-bench/calibration.json')==a['calibration_sha256']==read('voice-bench/v4.json')['calibration_sha256']
assert sha('film-bench/protocol.md')==v['protocol_sha256']==read('film-bench/iv.json')['protocol_sha256']
assert v['samples']==600 and v['sampled_shots']==len(read('edit.json'))==last['shots']
with (b/'film-bench/v.csv').open() as src:assert [int(r['frame']) for r in csv.DictReader(src)]==list(range(6,7200,12))
print('Verified identical release, score inputs and calibration.',screen)
paired=read('logs/picture-ab.json')
assert paired['upper']==last['previous_sha256'] and paired['lower_audio']==screen
assert sha('outputs/picture-ab.mp4')==paired['sha256']
assert sha('outputs/performance-ab.mp4')==last['ab']['sha256']
assert sha('outputs/impact-1x-05x.mp4')==last['slow']['sha256']
print('Verified both comparisons and the slow-motion extract.')
