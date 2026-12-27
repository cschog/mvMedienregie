"""Local speaker and mic tests. No recording is written or transmitted."""
import array
import math
import os
import selectors
import subprocess
import tempfile
import time
import wave
from . import core

def speaker_test(device):
    if device not in core.audio_devices("sink"):
        raise RuntimeError("Lautsprecher nicht verfügbar")
    if core.audio_mute("sink",device):
        raise RuntimeError("Lautsprecher ist stummgeschaltet. Ton zuerst einschalten.")
    fd,path=tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        # A low-amplitude test tone with short fades (not music).
        rate=44100
        samples=array.array("h",(int(32767*.18*min(1,i/(rate*.025),(rate*1.2-i)/(rate*.025)) *
                                 math.sin(2*math.pi*660*i/rate)) for i in range(int(rate*1.2))))
        if os.sys.byteorder!="little":
            samples.byteswap()
        with wave.open(path,"wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(samples.tobytes())
        core.run("paplay","--device="+device,path,timeout=12)
    finally:
        os.unlink(path)

def mic_test(device, report, seconds=4):
    if device not in core.audio_devices("source") or device.endswith(".monitor"):
        raise RuntimeError("Mikrofon nicht verfügbar")
    if core.audio_mute("source",device):
        raise RuntimeError("Mikrofon ist stummgeschaltet.")
    p=subprocess.Popen(["parec","--device="+device,"--raw","--format=s16le","--rate=16000","--channels=1"],
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    peak=0
    received=0
    carry=b""
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ)
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                if not sel.select(timeout=min(.2,max(0,end-time.monotonic()))):
                    if p.poll() is not None:
                        break
                    continue
                chunk=os.read(p.stdout.fileno(),6400)
                if not chunk:
                    break
                data=carry+chunk
                carry=data[len(data)//2*2:]
                a=array.array("h")
                a.frombytes(data[:len(data)//2*2])
                if os.sys.byteorder!="little":
                    a.byteswap()
                if not a:
                    continue
                received+=len(a)
                current=max(abs(v) for v in a)/32768
                peak=max(peak,current)
                report(current)
        if not received:
            raise RuntimeError("Kein Mikrofonsignal empfangen")
        return peak
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        if p.stdout:
            p.stdout.close()
