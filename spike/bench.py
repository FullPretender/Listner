import sys, time, wave, numpy as np
from faster_whisper import WhisperModel
def load(p):
    with wave.open(p) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype("float32")/32768
audio = load(sys.argv[1]); name = sys.argv[2]
t=time.time(); m = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=8); print(name, "load %.1fs"%(time.time()-t))
m.transcribe(np.zeros(16000, "float32"), language="ru")  # warmup
print("audio %.1fs" % (len(audio)/16000))
for beam in (1,5):
    t=time.time()
    segs,_ = m.transcribe(audio, language="ru", beam_size=beam, vad_filter=True, condition_on_previous_text=False)
    txt = " ".join(s.text.strip() for s in segs)
    print("beam=%d %.2fs -> %r" % (beam, time.time()-t, txt))
