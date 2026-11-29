import wave, time, numpy as np
from listner.transcriber import Transcriber
with wave.open("spike/out/mic_tts.wav") as w: a=np.frombuffer(w.readframes(w.getnframes()),"<i2").astype("float32")/32768
for prompt in (None, "Привет! Это диктовка на русском языке, с запятыми и точками."):
    t=Transcriber("small","ru",5,4,prompt); t.load()
    s=time.time(); print(repr(prompt)[:20], "%.1fs"%0, repr(t.transcribe(a)), "%.2fs"%(time.time()-s))
