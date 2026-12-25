"""Assemble the exact legacy scripts in an empty workspace without changing the originals."""
from pathlib import Path
import shutil,hashlib,json,sys
home=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve()
if out.exists():raise SystemExit('Choose a new private staging directory.')
def digest(src):return hashlib.sha256(src.read_bytes()).hexdigest()
sources=[]
for path,want in json.loads((home/'config/dependencies.json').read_text()).items():
    src=home.parent/path
    if digest(src)!=want:raise SystemExit('Check revision of '+path)
    sources.append(src)
(out/'code').mkdir(parents=True)
(out/'log').mkdir()
for src in sources+list((home/'code').glob('*.py'))+[home/'code/run.sh']:
    shutil.copyfile(src,out/'code'/src.name)
for name in ('dimensions','field-fit','glass-fit','section','inverse','cameras'):
    shutil.copyfile(home/'config'/(name+'.json'),out/(name+'.json'))
shutil.copyfile(home/'log/turntable.json',out/'log/turntable.json')
print('staged',len(sources),'verified scripts')
