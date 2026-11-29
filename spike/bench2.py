import sys, time, wave, numpy as np
from faster_whisper import WhisperModel
with wave.open(sys.argv[1]) as w: audio=np.frombuffer(w.readframes(w.getnframes()),"<i2").astype("float32")/32768
name=sys.argv[2]; threads=int(sys.argv[3])
m=WhisperModel(name,device="cpu",compute_type="int8",cpu_threads=threads)
m.transcribe(audio,language="ru",beam_size=1,vad_filter=True); 
for beam in (1,5,1,5):
    t=time.time(); segs,_=m.transcribe(audio,language="ru",beam_size=beam,vad_filter=True,condition_on_previous_text=False); txt=" ".join(s.text.strip() for s in segs)
    print(f"{name} thr={threads} beam={beam} {time.time()-t:.2f}s audio={len(audio)/16000:.1f}s {txt!r}")
