"""Conta os buracos no som do leitor: toca um tom contínuo, grava a saída e mede (desenvolvimento).

Precisa de PipeWire com uma placa virtual chamada "placa" (support.null-audio-sink).
    python contar_buracos.py ../linux/voz.py "nome do teste"
"""
import sys,time,subprocess,re,types,numpy as np,importlib
src=open(sys.argv[1]).read(); rot=sys.argv[2]
m=types.ModuleType('voz'); exec(compile(src,'voz','exec'),m.__dict__)
m.comando_de_som.__globals__['shutil']=types.SimpleNamespace(which=lambda p:p=='pw-cat')
class S: 
    def __init__(s,b): s.audio_int16_bytes=b
class M:
    config=types.SimpleNamespace(sample_rate=22050)
    def synthesize(s,t,a=None):
        x=np.arange(22050*8)/22050; return [S((np.sin(2*np.pi*300*x)*12000).astype('<i2').tobytes())]
m.Voz._carregar=lambda s:M()
rec=subprocess.Popen(['pw-cat','--record','--target','placa','-P','{ stream.capture.sink = true }','--raw','--format=s16','--rate=48000','--channels=1','-'],stdout=open('/tmp/rec.raw','wb'),stderr=subprocess.DEVNULL)
time.sleep(1); e=[]; v=m.Voz(ao_errar=lambda x:e.append(repr(x))); v.falar('tom'); t=time.time()
while v.lendo and time.time()-t<25: time.sleep(.05)
dur=time.time()-t; time.sleep(.5); rec.terminate(); rec.wait()
a=np.fromfile('/tmp/rec.raw','<i2').astype(float); q=np.abs(a)>300
i=np.flatnonzero(q)
if not len(i): print(rot,'sem som',e); sys.exit()
d=np.diff(i); b=d[d>200]/48
print(f'{rot:34s} buracos={len(b):3d} total={b.sum():6.0f} ms maior={b.max() if len(b) else 0:5.0f} ms  duracao={dur:.1f}s {e}')
