"""Process a single local batch of unrelated clips, no listening socket."""
import array, hashlib, struct, sys
from pathlib import Path
import sherpa_onnx as so
assert so.__version__ == '2.0.4'
model = Path(__file__).resolve().parents[3]/'.runtime/recast-voice-bench/full.onnx'
assert hashlib.sha256(model.read_bytes()).hexdigest() == 'e6af4d4c444f3dab01d991bb9b7d5af98eb979e329f6c8880a19d5553561ed25'
net=so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(str(model),num_threads=1,provider='cpu'))
assert net.dim==192
while size:=sys.stdin.buffer.read(4):
    count=struct.unpack('<I',size)[0]
    data=array.array('f',sys.stdin.buffer.read(count*4))
    assert len(data)==count
    clip=net.create_stream()
    clip.accept_waveform(16000,data.tolist())
    clip.input_finished()
    assert net.is_ready(clip)
    sys.stdout.buffer.write(struct.pack('<192f',*net.compute(clip)))
    sys.stdout.buffer.flush()
