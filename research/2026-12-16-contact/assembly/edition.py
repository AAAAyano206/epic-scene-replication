"""The three prints retain separate decisions, footage, checksums and programme sound."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parents[1]
prior=here.parent/'2026-12-16-structure'
guarded='--guard' in sys.argv
timed='--timed' in sys.argv or guarded
programme=here/'sync/program.m4a' if timed else prior/'foley/program.m4a'
captions=here/'sync/captions.tsv' if timed else prior/'sound/captions.tsv'
def file(name):
 if not timed:return name
 if guarded and name not in ('action.mp4','half.mp4','compare.mp4'):
  if name.startswith('contact'):return name.replace('contact','guard',1)
  return 'guard-'+name
 if name.startswith('contact'):return name.replace('contact','final',1)
 return 'final-'+name
