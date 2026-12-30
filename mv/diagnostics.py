"""Read-only hardware and service diagnostics; no authentication or token access."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import time
from . import core

LABELS = {
    "sleep-inactive-ac-timeout": "Ruhezustand nach Leerlauf (Netz)",
    "sleep-inactive-battery-timeout": "Ruhezustand nach Leerlauf (Akku)",
    "sleep-inactive-ac-type": "Leerlaufaktion (Netz)",
    "sleep-inactive-battery-type": "Leerlaufaktion (Akku)",
    "idle-delay": "Leerlaufzeit",
    "sleep-display-ac": "Bildschirmabschaltung (Netz)",
    "sleep-display-battery": "Bildschirmabschaltung (Akku)",
    "lock-enabled": "Automatische Bildschirmsperre",
    "lid-close-ac-action": "Zuklappen (Netz)",
    "lid-close-battery-action": "Zuklappen (Akku)",
    "display-notifications": "Benachrichtigungen",
    "Audio sink": "Standardlautsprecher",
    "Audio source": "Standardmikrofon",
    "OneDrive": "OneDrive",
}
STATUSES = {
    "activation_aborted": "Aktivierung abgebrochen – Normalbetrieb",
    "applying": "Wird aktiviert", "active": "Aktiv", "partial": "Teilweise aktiviert",
    "pending": "Offen", "applied": "Angewendet", "error": "Fehler",
    "restoring": "Wiederherstellung läuft", "restored": "Wiederhergestellt",
    "restore_error": "Wiederherstellung fehlgeschlagen", "restore_failed": "Wiederherstellung fehlgeschlagen",
    "inactive": "Inaktiv", "failed": "Fehler", "activating": "Wird gestartet",
    "deactivating": "Wird beendet", "enabled": "Ein", "disabled": "Aus",
}
TIME_KEYS = {"idle-delay", "sleep-inactive-ac-timeout", "sleep-inactive-battery-timeout", "sleep-display-ac", "sleep-display-battery"}

def value_text(op, value):
    if op.get("key") in TIME_KEYS:
        try:
            n=int(str(value).split()[-1])
            return "Nie" if n==0 else f"{n//60} min" if n%60==0 else f"{n} s"
        except (ValueError, IndexError):
            pass
    if op.get("kind") == "audio_mute":
        return "Stumm" if value else "Ton aktiv"
    if op.get("kind") == "audio_volume":
        return " / ".join(f"{round(int(v)*100/65536)} %" for v in value)
    return {"true":"Ein","false":"Aus","'nothing'":"Keine Aktion","'suspend'":"Ruhezustand",
            "'hibernate'":"Tiefschlaf", "'shutdown'":"Ausschalten", **STATUSES}.get(str(value), str(value))

def op_text(op, restore=False):
    key = op.get("key", op["label"])
    label = LABELS.get(key, op["label"])
    if op.get("kind")=="onedrive" and op.get("service"):
        label += " ("+op["service"]["unit"]+", "+("System" if op["service"]["scope"]=="system" else "Benutzer")+")"
    a,b = op["old"],op["target"]
    # Restoration intentionally does not recreate a failed OneDrive service.
    if restore:
        a,b = b,a
        if op["kind"]=="onedrive" and b=="failed":
            b="inactive"
    old_text=value_text(op,a)
    new_text=value_text(op,b)
    if op.get("kind")=="audio" and op.get("target_label") and op["old"]!=op["target"]:
        if restore:
            old_text=op["target_label"]
        else:
            new_text=op["target_label"]
    return f"{label}: {old_text} → {new_text}"

def cpu_sample(path=Path("/proc/stat")):
    row=path.read_text().splitlines()[0].split()
    if row[0]!="cpu":
        raise ValueError("CPU-Daten fehlen")
    v=list(map(int,row[1:9]))
    return sum(v),v[3]+v[4]

def cpu_percent(previous,current):
    if previous is None or current[0]<=previous[0]:
        return None
    return max(0,min(100,100*(1-(current[1]-previous[1])/(current[0]-previous[0]))))

def process_sample(pid,proc=Path("/proc")):
    pid=int(pid)
    raw=(proc/str(pid)/"stat").read_text()
    fields=raw.rsplit(")",1)[1].split()
    ticks=int(fields[11])+int(fields[12])
    start=int(fields[19])
    return pid,start,ticks,time.monotonic()

def process_cpu_percent(previous,current,ticks_per_second=None):
    if previous is None or previous[:2]!=current[:2] or current[3]<=previous[3] or current[2]<previous[2]:
        return None
    hz=ticks_per_second or os.sysconf("SC_CLK_TCK")
    return 100*(current[2]-previous[2])/hz/(current[3]-previous[3])

def temperatures(hwmon=Path("/sys/class/hwmon"), thermal=Path("/sys/class/thermal")):
    readings=[]
    def add(file, label):
        try:
            n=float(file.read_text().strip())/1000
            if -20<=n<=150:
                readings.append((label,n))
        except (OSError,ValueError):
            pass
    for folder in hwmon.glob("hwmon*"):
        try:
            name=(folder/"name").read_text().strip().lower()
        except OSError:
            continue
        if name not in ("coretemp","k10temp","zenpower","cpu_thermal","cpu-thermal"):
            continue
        for p in folder.glob("temp*_input"):
            try:
                label=p.with_name(p.name.replace("_input","_label")).read_text().strip()
            except OSError:
                label=p.stem.replace("_input","")
            add(p,name+" "+label)
    if not readings:
        for folder in thermal.glob("thermal_zone*"):
            try:
                kind=(folder/"type").read_text().strip().lower()
            except OSError:
                continue
            if kind in ("x86_pkg_temp","cpu-thermal","cpu_thermal","cpu","soc_thermal"):
                add(folder/"temp",kind)
    return readings

def onedrive_local(info, base=None):
    """Only inspect metadata of credentials. Never open or display token files."""
    if base is None:
        raw = info.get("ExecStart","")
        # Custom paths cannot be inferred safely from arbitrary wrappers.
        if "--confdir" in raw or "--auth-files-dir" in raw or "onedrive@" in raw:
            return {"status":"Einrichtung nicht zuverlässig prüfbar (abweichender Dienst)", "known":False, "account":"Nicht lokal verifiziert"}
        base=(Path.home()/".config" if info.get("scope")=="system" else Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config")))/"onedrive"
    else:
        base=Path(base)
    try:
        present=(base/"refresh_token").stat().st_size>0
    except OSError:
        present=False
    account="Nicht lokal verifiziert"
    try:
        # Only explicitly identified account fields, not arbitrary e-mail addresses or secrets.
        for line in (base/"config").read_text(errors="replace").splitlines():
            m=re.fullmatch(r'\s*(?:user_email|account_email|user_name)\s*=\s*["\']?([^\s"\']+@[^\s"\']+)["\']?\s*',line)
            if m:
                account=m.group(1)+" (lokaler Hinweis, nicht verifiziert)"
                break
    except OSError:
        pass
    status=("Lokale Anmeldedaten vorhanden; Gültigkeit ungeprüft" if present else
            "Keine lokalen Anmeldedaten im Standardpfad gefunden")
    return {"status":status,"known":present,"account":account}

def audio_info(kind):
    names=core.audio_devices(kind)
    descriptions={}
    details={}
    try:
        detail=json.loads(core.run("pactl","-f","json","list",kind+"s").stdout)
        descriptions={d["name"]:d.get("description",d["name"]) for d in detail}
        details={d["name"]:d for d in detail}
    except Exception:
        pass
    # Monitor sources are not microphones.
    items=[(n,descriptions.get(n,n)) for n in names if kind!="source" or not n.endswith(".monitor")]
    default=core.get({"kind":"audio","device":kind})
    try:
        volume=round(max(core.audio_volume(kind,default))*100/65536)
    except Exception:
        volume=None
    try:
        muted=core.audio_mute(kind,default)
    except Exception:
        muted=None
    device=details.get(default,{})
    port=device.get("active_port","")
    if isinstance(port,dict):
        port=port.get("name","")
    port_label=""
    ports=device.get("ports",[])
    if isinstance(ports,list):
        port_label=next((p.get("description","") for p in ports if p.get("name")==port),"")
    elif isinstance(ports,dict):
        port_label=ports.get(port,{}).get("description","")
    if not port_label:
        port_label={"analog-output-lineout":"Line-Out","analog-output-speaker":"Interner Lautsprecher",
                    "analog-output-headphones":"Kopfhörer","analog-input-internal-mic":"Internes Mikrofon"}.get(port,"")
    return {"items":items, "default":default, "description":descriptions.get(default,default),
            "volume":volume,"muted":muted,"port":port_label}

def parse_bt_info(text):
    icon=re.search(r"^\s*Icon:\s*(.+)$",text,re.M)
    icon=icon.group(1).strip().lower() if icon else ""
    uuids=re.findall(r"\(([0-9a-fA-F-]{36})\)",text)
    # Audio Sink, Headset, Handsfree, A/V Remote Control is NOT sufficient alone.
    services={u.lower()[:8] for u in uuids}
    audio=icon.startswith("audio-") or bool(services & {"0000110b","00001108","0000111e","00001112","0000111f"})
    return {"audio":audio,"connected":bool(re.search(r"^\s*Connected:\s*yes\s*$",text,re.M))}

def bt_info(address):
    if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}",address):
        raise ValueError("Ungültige Bluetooth-Adresse")
    return parse_bt_info(core.run("bluetoothctl","info",address,timeout=4).stdout)

def paired_audio():
    result={"audio":[],"other":0,"error":""}
    if not shutil.which("bluetoothctl"):
        result["error"]="Bluetooth-Werkzeug nicht installiert"
        return result
    try:
        lines=core.run("bluetoothctl","devices","Paired",timeout=6).stdout.splitlines()
        for line in lines:
            p=line.split(maxsplit=2)
            if len(p)!=3 or p[0]!="Device":
                continue
            try:
                info=bt_info(p[1])
            except Exception:
                result["other"]+=1
                continue
            if info["audio"]:
                result["audio"].append((p[1],p[2],info["connected"]))
            else:
                result["other"]+=1
    except Exception as e:
        result["error"]=str(e)
    return result

def os_label(path=Path("/etc/os-release")):
    try:
        for line in path.read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.partition("=")[2].strip('"')
    except OSError:
        pass
    return "Linux"

def timestamp(path):
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime).astimezone().strftime("%d.%m.%Y %H:%M")
    except OSError:
        return None

def apt_summary():
    p=core.run("apt-get","-s","upgrade",timeout=120)
    lines=p.stdout.splitlines()
    packages=[l for l in lines if l.startswith("Inst ")]
    security=[l for l in packages if "security" in l.lower()]
    removals=core.run("apt-get","-s","autoremove",timeout=120,check=False)
    removable=[l.split()[1] for l in removals.stdout.splitlines() if l.startswith("Remv ") and len(l.split())>1]
    # Compare epoch values rather than formatted dates.
    stamps=[]
    for f in (Path("/var/lib/apt/periodic/update-success-stamp"),core.STATE/"apt-refresh-success"):
        try: stamps.append((f.stat().st_mtime,f))
        except OSError: pass
    last=timestamp(max(stamps,key=lambda x:x[0])[1]) if stamps else None
    return {"os":os_label(),"kernel":os.uname().release,"updates":len(packages),"security":len(security),
            "reboot":Path("/run/reboot-required").exists(),"last":last,
            "removable":len(removable) if removals.returncode==0 else None,
            "details":p.stdout+"\n\n--- Vorschau: nicht mehr benötigte Pakete ---\n"+removals.stdout+removals.stderr}
