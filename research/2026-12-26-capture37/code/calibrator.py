"""Export only incident directions and fitted intensities, without ground truth."""
import numpy as np
import sys
d=np.load(sys.argv[1])
assert len(d['recovered_intensity'])==20
np.savez_compressed(sys.argv[2],wi=d['wi'],recovered_intensity=d['recovered_intensity'])
