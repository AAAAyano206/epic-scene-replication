"""Compile a private single-take worker command and record all visual inputs."""
from pathlib import Path
import json,hashlib
base=Path(__file__).resolve().parent
old=base.parent/'2026-12-15-redline'
# Each extra input has its own role. A reference can move freely. A key frame is fixed in time.
refs={'engineer':['06-watch'],'dock':['55-backlight'],'pursuer':['14-yellow'],'express':['90-choice'],'hunter':['14-yellow'],'sprint':['19-block'],'pier':['90-choice'],'memory':['father','04-courier'],'bowls':['73-key']}
def inputs(name):
    if name=='table':return [(k,base/'outputs/frames/bowls.png') for k in ('first-frame','reference','last-frame')]
    if name=='crossrail':return [('first-frame',base/'outputs/frames/sprint.png')]
    files=[('first-frame',base/'outputs/frames'/f'{name}.png')]
    for ident in refs.get(name,[]):
        files.append(('reference',(old if ident[:2].isdigit() else base)/'outputs/frames'/f'{ident}.png'))
    if name=='rail':files.append(('last-frame',base/'outputs/frames/blackout.png'))
    return files
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def params(name):
    files=inputs(name)
    return dict(mode='ref2va' if name in refs or name=='table' else 'fl2va',conditions=[dict(role=role,path=str(path.relative_to(base.parents[1])),sha256=sha(path)) for role,path in files])
if __name__=='__main__':
    import shlex
    catalog=json.loads((base/'camera.json').read_text())
    source=(old/'story/motion.sh').read_text()
    case='case "$n" in\n'
    for n in catalog:
        flag='ref2va' if n in refs or n=='table' else 'fl2va'
        line='--task '+flag+' '+' '.join('--'+role+' '+shlex.quote(path.name) for role,path in inputs(n))
        case+=f'        {n}) flags=({line}) ;;\n'
    case+='        *) exit 3 ;;\n    esac\n    '
    s=source.replace('python "client-$port.py"',case+'python "client-$port.py"').replace('--task fl2va --first-frame "$n.png"','"${flags[@]}"')
    (base/'shoot.sh').write_text(s)
