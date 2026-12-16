"""The two prints retain separate decisions, footage, checksums and programme sound."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parents[1]
prior=here.parent/'2026-12-16-structure'
timed='--timed' in sys.argv
programme=here/'sync/program.m4a' if timed else prior/'foley/program.m4a'
captions=here/'sync/captions.tsv' if timed else prior/'sound/captions.tsv'
def file(name):
 if not timed:return name
 if name.startswith('contact'):return name.replace('contact','final',1)
 return 'final-'+name
