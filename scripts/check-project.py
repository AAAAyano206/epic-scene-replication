"""Read-only repository check. Works on Git objects, without an LFS checkout."""
import argparse
import csv
import json
import posixpath
import re
import subprocess as sp
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
REBAR = 'research/2026-12-23-rebar/'
STATES = 'research/2026-12-23-spindle/free/evidence/states.csv'
INLINE = re.compile(r'\]\(([^()\n]+)\)|^\s{0,3}\[[^\]\n]+\]:\s+(\S+)', re.M)
HOST = re.compile(r'https?://(?:media\.githubusercontent\.com/media|github\.com|raw\.githubusercontent\.com)/AAAAyano206/epic-scene-replication/(?:tree/|blob/|raw/)?main/')

def git(*args, data=None):
    return sp.check_output(['git', *args], cwd=ROOT, input=data)

def snapshot(ref):
    commit = git('rev-parse', '--verify', '--end-of-options', ref+'^{tree}').strip().decode()
    items = {}
    for row in git('ls-tree', '-rz', commit).split(b'\0'):
        if not row:
            continue
        spec, name = row.decode().split('\t', 1)
        _, kind, digest = spec.split()
        if kind == 'blob':
            items[name] = digest
    keys = [key for key in items if key.endswith('.md') or
            key == STATES or (key.startswith(REBAR) and
            key.endswith(('.json', '.mp4')))]
    buf = git('cat-file', '--batch', data=''.join(items[k]+'\n' for k in keys).encode())
    offset, files = 0, {}
    for key in keys:
        header = buf.index(b'\n', offset)
        size = int(buf[offset:header].split()[-1])
        files[key] = buf[header+1:header+1+size].decode()
        offset = header+size+2
    return set(items), files

def destination(path, url):
    url = unquote(url.strip('<>').split('#', 1)[0].split('?', 1)[0])
    if HOST.match(url):
        return posixpath.normpath(HOST.sub('', url))
    if not url or re.match(r'^[a-zA-Z][\w+.-]*:', url):
        return None
    return posixpath.normpath(posixpath.join(posixpath.dirname(path), url))

def verify(paths, files):
    issues = []
    known = paths | {str(p) for f in paths for p in PurePosixPath(f).parents}
    for path, text in files.items():
        if not path.endswith('.md'):
            continue
        for m in INLINE.finditer(text):
            dest = destination(path, m[1] or m[2])
            if dest is not None and dest not in known:
                issues.append(f'{path} line {1+text.count(chr(10),0,m.start())} → {dest}')
    index = files['research/README.md']
    experiments = sorted(k for k in paths if re.fullmatch('research/[0-9][^/]*/README.md', k))
    for name in experiments:
        if '('+name[9:]+')' not in index:
            issues.append('Missing from research index: '+name)
    for f in paths:
        if f.endswith(('.blend1', '.blend2', '.pyc')) or f.startswith('.runtime/tracking/rejected-partial/'):
            issues.append('Temporary output: '+f)
    media = json.loads(files[REBAR+'evidence/videos.json'])
    actual = {k for k in paths if k.startswith(REBAR) and k.endswith('.mp4')}
    if {REBAR+r['name'] for r in media} != actual or len(media) != len(actual):
        issues.append('Rebar video manifest and tree differ')
    for row in media:
        path = REBAR + row['name']
        if 'oid sha256:'+row['sha256'] not in files.get(path, '').splitlines():
            issues.append('Incorrect LFS pointer: '+path)
    states = list(csv.DictReader(files[STATES].splitlines()))
    hist = json.loads(files[REBAR+'evidence/nested-local.json'])['rows']
    frozen = hist[84:]
    if (len(states) != 480 or [r[0] for r in hist] != list(range(480)) or
        len({(r[1], r[2]) for r in frozen}) != 1 or not frozen or frozen[0][1] != 3839):
        issues.append('Rebar door history or sample count changed')
    else:
        slide = float(states[475]['y'])-float(states[240]['y'])
        if abs(slide-18.23) > .005:
            issues.append('Spindle slide differs from 18.23 m')
        print(f'F48–95 slide {slide:.3f} m, frozen samples {len(frozen)}')
    print(f'{len(experiments)} experiments, {len(media)} Rebar pointers, {len(issues)} errors')
    return issues

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref', default='HEAD', help='Git revision or tree to examine')
    errors = verify(*snapshot(parser.parse_args().ref))
    if errors:
        raise SystemExit('\n'.join(sorted(errors)))
