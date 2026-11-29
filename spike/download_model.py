import time
from faster_whisper import WhisperModel
t=time.time()
m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=8)
print("small loaded in %.1fs" % (time.time()-t))
