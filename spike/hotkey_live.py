import subprocess, time
from listner.hotkey import HotkeyListener
ev=[]
l=HotkeyListener("ctrl+alt+d","hold",lambda:ev.append("toggle"),lambda:ev.append("start"),lambda:ev.append("stop"))
l.start(); time.sleep(0.5)
subprocess.run(["xdotool","keydown","ctrl","keydown","alt","keydown","d"]); time.sleep(1.2)
subprocess.run(["xdotool","keyup","d","keyup","alt","keyup","ctrl"]); time.sleep(0.4)
print("hold:", ev); ev.clear()
l.configure("ctrl+alt+d","toggle")
subprocess.run(["xdotool","keydown","ctrl","keydown","alt","keydown","d"]); time.sleep(1.0)
subprocess.run(["xdotool","keyup","d","keyup","alt","keyup","ctrl"]); time.sleep(0.4)
print("toggle:", ev); ev.clear()
res=[]; l.begin_capture(res.append)
subprocess.run(["xdotool","keydown","ctrl","keydown","shift","key","F9","keyup","shift","keyup","ctrl"]); time.sleep(0.4)
print("capture:", res)
l.stop()
