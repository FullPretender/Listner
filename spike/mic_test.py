import sys, numpy as np, sounddevice as sd, wave
dev = None if len(sys.argv) < 2 or sys.argv[1] == "default" else sys.argv[1]
dur = float(sys.argv[2]) if len(sys.argv) > 2 else 4
out = sys.argv[3] if len(sys.argv) > 3 else "spike/out/mic.wav"
a = sd.rec(int(dur*16000), samplerate=16000, channels=1, dtype="float32", device=dev); sd.wait()
a = a[:,0]
print("device=%s peak=%.4f rms=%.5f" % (dev, np.abs(a).max(), np.sqrt((a**2).mean())))
with wave.open(out, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes((np.clip(a,-1,1)*32767).astype("<i2").tobytes())
