import time
from pynput import keyboard
t0=time.time(); ev=[]
def p(k): ev.append((round(time.time()-t0,2),"press",str(k)))
def r(k): ev.append((round(time.time()-t0,2),"release",str(k)))
l=keyboard.Listener(on_press=p,on_release=r); l.start()
import subprocess
time.sleep(0.5)
subprocess.run(["xdotool","keydown","ctrl","keydown","alt","keydown","space"]); time.sleep(1.5)
subprocess.run(["xdotool","keyup","space","keyup","alt","keyup","ctrl"]); time.sleep(0.5)
l.stop()
for e in ev: print(e)
