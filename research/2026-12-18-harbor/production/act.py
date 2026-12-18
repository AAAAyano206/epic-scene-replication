"""Review any complete act at the final cadence with its synchronised radio mix."""
import sys
from assemble import *
act=int(sys.argv[1])
names={r['shot'] for r in csv.DictReader((H/'editorial/feature.tsv').open(),delimiter='\t') if int(r['act'])==act}
cut=[r for r in shots('feature') if r['name'] in names or (r['name']=='h093b' and 'h094' in names)]
film('feature',sys.argv[2],cut,W/'editorial'/('premiere/feature.wav' if 'premiere' in sys.argv else 'conform/radio-300.wav'),json.loads((H/'production/trim.json').read_text()))
