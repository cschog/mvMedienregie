"""Local, unprivileged operations; persistent rollback journal."""
import contextlib
import fcntl
import json
import os
import pwd
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import time

ROOT = Path(os.environ.get("XDG_CONFIG_HOME", Path.home()/".config"))/"mv-medienregie"
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home()/".local/state"))/"mv-medienregie"
UNIT = "onedrive.service"
DEFAULTS = {
    "sleep": True, "screen": True, "lock": True, "lid": True,
    "notifications": True, "onedrive": True, "sink": "", "source": "",
    "atem": "192.168.10.20", "companion_port": 8000,
    "companion": "", "teams": "xdg-open https://teams.microsoft.com/",
    "saal": str(Path.home()/"Medienregie/Skripte/saal-ton.sh"),
}
GROUPS = {
    "sleep": [("org.cinnamon.settings-daemon.plugins.power", "sleep-inactive-ac-timeout", "0"),
              ("org.cinnamon.settings-daemon.plugins.power", "sleep-inactive-battery-timeout", "0"),
              ("org.cinnamon.settings-daemon.plugins.power", "sleep-inactive-ac-type", "'nothing'"),
              ("org.cinnamon.settings-daemon.plugins.power", "sleep-inactive-battery-type", "'nothing'")],
    "screen": [("org.cinnamon.desktop.session", "idle-delay", "uint32 0"),
               ("org.cinnamon.settings-daemon.plugins.power", "sleep-display-ac", "0"),
               ("org.cinnamon.settings-daemon.plugins.power", "sleep-display-battery", "0")],
    "lock": [("org.cinnamon.desktop.screensaver", "lock-enabled", "false")],
    "lid": [("org.cinnamon.settings-daemon.plugins.power", "lid-close-ac-action", "'nothing'"),
            ("org.cinnamon.settings-daemon.plugins.power", "lid-close-battery-action", "'nothing'")],
    "notifications": [("org.cinnamon.desktop.notifications", "display-notifications", "false")],
}

def run(*args, check=True, timeout=15):
    p = subprocess.run(args, text=True, capture_output=True, timeout=timeout,
                       env={**os.environ, "LC_ALL": "C"})
    if check and p.returncode:
        raise RuntimeError(f"{args[0]}: {(p.stderr or p.stdout).strip() or p.returncode}")
    return p

def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(value, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        dfd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def read(path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default

def _without_retired_profile_options(value):
    # 0.1.3 stored an optional Companion deletion-button location.
    # Preserve all other profile settings, including unknown future keys.
    return {name:{k:v for k,v in profile.items() if k!="companion_media_button"}
            for name,profile in value.items()}

def profiles():
    return _without_retired_profile_options(read(ROOT/"profiles.json", {
        "Hybrid": DEFAULTS.copy(),
        "Präsenz": {**DEFAULTS, "source": "", "sink": ""},
        "Online-Schulung": {**DEFAULTS, "lid": False},
        "Techniktest": {**DEFAULTS, **dict.fromkeys(GROUPS, False), "onedrive": False},
    }))

def save_profiles(value):
    atomic(ROOT/"profiles.json", _without_retired_profile_options(value))

def current_username():
    return pwd.getpwuid(os.getuid()).pw_name

def one_system_unit():
    user=current_username()
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*",user):
        raise RuntimeError("Systemdienst für diesen Benutzernamen nicht unterstützt")
    return "onedrive@"+user+".service"

def one_service(info):
    return {"scope":info["scope"],"unit":info["unit"]}

def one_op_service(op):
    # Journals from 0.1.1 targeted exactly the user service, never a system instance.
    return op.get("service",{"scope":"user","unit":UNIT})

def one_args(service):
    scope,unit=service["scope"],service["unit"]
    if scope=="user" and unit==UNIT:
        return ["--user"]
    if scope=="system" and unit==one_system_unit():
        return ["--system"]
    raise RuntimeError("Nicht unterstützter oder fremder OneDrive-Dienst")

def one_probe(service):
    args=one_args(service)
    try:
        p=run("systemctl",*args,"show",service["unit"],
              "--property=LoadState,ActiveState,SubState,UnitFileState,MainPID,ExecStart,User,CPUQuotaPerSecUSec",
              check=False,timeout=4)
        info=dict(l.split("=",1) for l in p.stdout.splitlines() if "=" in l)
        info.update(service)
        if p.returncode:
            info["error"]=p.stderr.strip() or "systemctl-Abfrage fehlgeschlagen"
        if service["scope"]=="system" and info.get("LoadState")=="loaded" and info.get("User")!=current_username():
            info["error"]="Dienst läuft nicht unter dem angemeldeten Benutzer"
        return info
    except Exception as e:
        return {**service,"error":str(e)}

def one_usable(info):
    return info.get("LoadState")=="loaded" and info.get("UnitFileState") not in ("masked","masked-runtime") and not info.get("error")

def one_status(service=None):
    if service is not None:
        info=one_probe(service)
        if not one_usable(info):
            raise RuntimeError(f"OneDrive-Dienst {service['unit']} ({service['scope']}) nicht verfügbar: "+
                               (info.get("error") or info.get("LoadState") or "unbekannt"))
        return info
    user=one_probe({"scope":"user","unit":UNIT})
    system=one_probe({"scope":"system","unit":one_system_unit()})
    available=[i for i in (user,system) if one_usable(i)]
    running_states=("active","activating","reloading","deactivating")
    if any(i.get("ActiveState") in running_states and not one_usable(i) for i in (user,system)):
        raise RuntimeError("Ein nicht sicher steuerbarer OneDrive-Dienst läuft. Bitte Dienstkonfiguration prüfen.")
    running=[i for i in available if i.get("ActiveState") in ("active","activating","reloading","deactivating")]
    if len(running)>1:
        raise RuntimeError("Zwei OneDrive-Dienste laufen gleichzeitig. Bitte zuerst die Dienstkonfiguration prüfen.")
    if running:
        selected=running[0]
    elif available:
        enabled=[i for i in available if i.get("UnitFileState") in ("enabled","enabled-runtime")]
        if len(enabled)>1:
            raise RuntimeError("Zwei OneDrive-Autostarts erkannt. Bitte zuerst die Dienstkonfiguration prüfen.")
        selected=(enabled or available)[0]
    else:
        raise RuntimeError("Kein steuerbarer OneDrive-Dienst: Benutzer "+
                           user.get("LoadState",user.get("error","unbekannt"))+
                           "; System "+system.get("LoadState",system.get("error","unbekannt")))
    other=system if selected["scope"]=="user" else user
    return {**selected,"OtherScope":other["scope"],"OtherLoadState":other.get("LoadState","unbekannt"),
            "OtherUnitFileState":other.get("UnitFileState","unbekannt")}

def one_action(action,service=None):
    if action not in ("start","stop","restart","enable","disable"):
        raise ValueError("Unzulässige Dienstaktion")
    info=one_status(service)
    service=one_service(info)
    # Never run two instances or enable a competing automatic start. Never unmask.
    if action in ("start","restart","enable"):
        other={"scope":"system","unit":one_system_unit()} if service["scope"]=="user" else {"scope":"user","unit":UNIT}
        other_info=one_probe(other)
        if (other_info.get("ActiveState") in ("active","activating","reloading","deactivating")
             or other_info.get("UnitFileState") in ("enabled","enabled-runtime")):
            raise RuntimeError("Ein anderer OneDrive-Dienst läuft oder startet automatisch. Bitte zuerst Konflikt beheben.")
    try:
        run("systemctl",*one_args(service),action,service["unit"],timeout=120)
    except Exception as e:
        if service["scope"]=="system":
            raise RuntimeError(f"Systemdienst-Aktion fehlgeschlagen (Administratorfreigabe ggf. erforderlich): {e}") from e
        raise

def parse_cpu_quota(value):
    """Parse systemctl's formatted CPUQuotaPerSecUSec as percent of one CPU."""
    text=str(value).strip()
    if text in ("infinity","∞"):
        return None
    scale={"min":60,"s":1,"ms":.001,"us":.000001,"µs":.000001,"μs":.000001}
    tokens=re.findall(r"(\d+(?:\.\d+)?)\s*(min|ms|us|µs|μs|s)",text)
    remainder=re.sub(r"(\d+(?:\.\d+)?)\s*(min|ms|us|µs|μs|s)","",text).strip()
    if not tokens or remainder:
        raise ValueError("CPU-Limit nicht lesbar: "+text)
    return round(sum(float(n)*scale[u]*100 for n,u in tokens),3)

def one_set_quota(service,percent,persistent=False):
    if percent is not None and (type(percent) is not int or percent<25 or percent>400):
        raise ValueError("CPU-Limit muss zwischen 25 und 400 % liegen")
    one_status(service)
    args=["systemctl",*one_args(service),"set-property"]
    if not persistent:
        args.append("--runtime")
    args.extend([service["unit"],"CPUQuota="+("" if percent is None else str(percent)+"%")])
    try:
        run(*args,timeout=120)
    except Exception as e:
        if service["scope"]=="system":
            raise RuntimeError("CPU-Limit konnte nicht geändert werden (ggf. Administratorfreigabe erforderlich): "+str(e)) from e
        raise
    actual=parse_cpu_quota(one_status(service).get("CPUQuotaPerSecUSec",""))
    if actual!=percent:
        raise RuntimeError(f"Wirksames CPU-Limit stimmt nicht überein: {actual} (erwartet {percent})")
    return actual

def one_journal_args(info):
    service=one_service(info)
    one_args(service)
    return ["--user"] if service["scope"]=="user" else ["--system"]

def audio_devices(kind):
    if kind not in ("sink", "source"):
        raise ValueError(kind)
    p = run("pactl", "list", "short", kind+"s")
    return [l.split("\t")[1] for l in p.stdout.splitlines() if len(l.split("\t")) > 1]

def bluetooth_mac(name):
    m=re.match(r"^bluez_(?:output|input)\.((?:[0-9A-Fa-f]{2}_){5}[0-9A-Fa-f]{2})(?:\.|$)",str(name))
    return m.group(1).replace("_",":").upper() if m else None

def audio_identity(name):
    return bluetooth_mac(name) or name

def resolve_audio_device(kind,name,devices=None):
    if kind not in ("sink","source"):
        raise ValueError(kind)
    names=audio_devices(kind) if devices is None else devices
    if name in names:
        return name
    mac=bluetooth_mac(name)
    matches=[n for n in names if mac and bluetooth_mac(n)==mac]
    if len(matches)==1:
        return matches[0]
    if len(matches)>1:
        raise RuntimeError("Mehrere Audioprofile für dasselbe Bluetooth-Gerät; bitte konkretes Gerät wählen")
    raise RuntimeError("Audiogerät nicht verfügbar: "+name)

def wait_for_bt_sink(addr,timeout=12):
    if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}",addr):
        raise ValueError("Ungültige Bluetooth-Adresse")
    deadline=time.monotonic()+timeout
    while True:
        matches=[n for n in audio_devices("sink") if bluetooth_mac(n)==addr.upper()]
        if len(matches)==1:
            return matches[0]
        if len(matches)>1:
            current=get({"kind":"audio","device":"sink"})
            if current in matches:
                return current
            raise RuntimeError("Mehrere Audioprofile verfügbar; bitte Lautsprecher oben auswählen")
        if time.monotonic()>=deadline:
            raise RuntimeError("Bluetooth verbunden, aber noch kein Audioausgang bereit. Geräteliste aktualisieren.")
        time.sleep(.5)

def audio_mute(kind,name):
    name=resolve_audio_device(kind,name)
    output=run("pactl","get-"+kind+"-mute",name).stdout.strip()
    m=re.fullmatch(r"Mute:\s*(yes|no)",output)
    if not m:
        raise RuntimeError("Stummschaltung nicht lesbar")
    return m.group(1)=="yes"

def set_audio_mute(kind,name,muted):
    if type(muted) is not bool:
        raise ValueError("Ungültige Stummschaltung")
    name=resolve_audio_device(kind,name)
    run("pactl","set-"+kind+"-mute",name,"1" if muted else "0")

def audio_volume(kind, name):
    if kind not in ("sink","source"):
        raise ValueError(kind)
    name=resolve_audio_device(kind,name)
    out=run("pactl","get-"+kind+"-volume",name).stdout
    # PulseAudio raw values are channel-specific; preserve them, not rounded percentages.
    values=[int(v) for v in re.findall(r"(?<![\d.])(\d+)\s*/\s*\d+%",out)]
    if not values:
        raise RuntimeError("Keine Lautstärkewerte lesbar")
    return values

def set_audio_volume(kind, name, values):
    name=resolve_audio_device(kind,name)
    current=audio_volume(kind,name)
    if len(current)!=len(values) or any(type(v) is not int or v<0 or v>2**31-1 for v in values):
        raise RuntimeError("Ungültige Lautstärkewerte oder geänderte Kanalzahl")
    run("pactl","set-"+kind+"-volume",name,*map(str,values))

def get(op):
    kind = op["kind"]
    if kind == "gsettings":
        return run("gsettings", "get", op["schema"], op["key"]).stdout.strip()
    if kind == "onedrive":
        status = one_status(one_op_service(op))["ActiveState"]
        if status not in ("active", "inactive", "failed"):
            raise RuntimeError("OneDrive im Übergangszustand: "+status)
        return status
    if kind == "audio":
        return run("pactl", "get-default-"+op["device"]).stdout.strip()
    if kind == "audio_volume":
        return audio_volume(op["device"],op["name"])
    if kind == "audio_mute":
        return audio_mute(op["device"],op["name"])
    raise ValueError(kind)

def set_value(op, value):
    kind = op["kind"]
    if kind == "gsettings":
        run("gsettings", "set", op["schema"], op["key"], value)
    elif kind == "onedrive":
        one_action("start" if value == "active" else "stop",one_op_service(op))
    elif kind == "audio":
        value=resolve_audio_device(op["device"],value)
        run("pactl", "set-default-"+op["device"], value)
    elif kind == "audio_volume":
        set_audio_volume(op["device"],op["name"],value)
    elif kind == "audio_mute":
        set_audio_mute(op["device"],op["name"],value)
    else:
        raise ValueError(kind)
    actual = get(op)
    # A previous failed service must not be restarted just to reproduce failure.
    expected = "inactive" if kind == "onedrive" and value == "failed" else value
    if actual != expected and not (kind == "onedrive" and expected == "inactive" and actual == "failed"):
        raise RuntimeError(f"Überprüfung fehlgeschlagen: {actual} (erwartet {expected})")

def plan(profile):
    ops, skipped = [], []
    def add(op, target):
        try:
            old = get(op)
            if target is None:
                target = old
            if op["kind"] == "gsettings":
                ok = run("gsettings", "writable", op["schema"], op["key"]).stdout.strip()
                if ok != "true":
                    raise RuntimeError("nicht beschreibbar")
                # Normalize integer GVariant text using the type of the current value.
                if re.fullmatch(r"u?int\d+ -?\d+", old) and target == "0":
                    target = old.split()[0]+" 0"
                if old == "0" and target == "uint32 0":
                    target = "0"
            if op["kind"] == "audio":
                try:
                    target=resolve_audio_device(op["device"],target)
                except RuntimeError as e:
                    skipped.append(op["label"]+": "+str(e)+"; ursprüngliches Gerät wird gesichert")
                    target=old
            ops.append({**op, "old": old, "target": target, "status": "pending"})
        except Exception as e:
            skipped.append(op["label"]+": "+str(e))
    for group, settings in GROUPS.items():
        if profile.get(group):
            for schema, key, target in settings:
                add({"kind": "gsettings", "schema": schema, "key": key, "label": key}, target)
    try:
        selected=one_service(one_status())
        add({"kind":"onedrive","label":"OneDrive","service":selected}, "inactive" if profile.get("onedrive") else None)
    except Exception as e:
        skipped.append("OneDrive: "+str(e))
    for kind in ("sink", "source"):
        add({"kind": "audio", "device": kind, "label": "Audio "+kind,"target_label":profile.get(kind+"_label","")}, profile.get(kind) or None)
    return ops, skipped

class Journal:
    def __init__(self, path=None):
        self.path = path or STATE/"active.json"
    @contextlib.contextmanager
    def lock(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with open(self.path.parent/"operation.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
    def state(self):
        return read(self.path, None)
    def activate(self, profile_name, profile):
        with self.lock():
            if self.state() is not None:
                raise RuntimeError("Erst die vorhandene Sitzung wiederherstellen.")
            ops, skipped = plan(profile)
            data = {"version": 1, "profile": profile_name, "status": "applying",
                    "ops": ops, "skipped": skipped}
            # Apply privileged OneDrive changes before the desktop settings.
            # A denied administrator authorization must not leave the MV active.
            ops.sort(key=lambda op: not (
                op["kind"] == "onedrive" and one_op_service(op)["scope"] == "system"
            ))
            atomic(self.path, data)
            for op in ops:
                op["status"] = "applying"
                atomic(self.path, data)  # Write ahead of external mutation.
                try:
                    if op["old"] != op["target"]:
                        set_value(op, op["target"])
                    op["status"] = "applied"
                except Exception as e:
                    op["status"] = "error"
                    op["error"] = str(e)
                    if op["kind"] == "onedrive" and one_op_service(op)["scope"] == "system":
                        data["activation_error"] = f'{op["label"]}: {e}'
                        atomic(self.path, data)
                        data = self._restore_locked(data)
                        if data["status"] == "restored":
                            data["status"] = "activation_aborted"
                        return data
                atomic(self.path, data)
            data["status"] = "partial" if skipped or any(o["status"]=="error" for o in ops) else "active"
            atomic(self.path, data)
            return data
    def _change_audio_property(self,kind,name,property_name,make_target):
        if kind not in ("sink","source"):
            raise ValueError(kind)
        with self.lock():
            data=self.state()
            label=("Lautsprecher" if kind=="sink" else "Mikrofon")
            op={"kind":property_name,"device":kind,"name":name,
                "label":label+("pegel" if property_name=="audio_volume" else " stumm")+" ("+name+")"}
            old=get(op)
            target=make_target(old)
            if data is None:
                set_value(op,target)
                return
            if data["status"] not in ("active","partial"):
                raise RuntimeError("Zuerst offene Wiederherstellung abschließen")
            existing=next((x for x in data["ops"] if x.get("kind")==property_name and x.get("device")==kind
                           and audio_identity(x.get("name"))==audio_identity(name)),None)
            if existing is None:
                existing={**op,"old":old}
                data["ops"].append(existing)
            existing.update(name=name,target=target,status="applying")
            atomic(self.path,data)
            try:
                set_value(existing,target)
                existing["status"]="applied"
                existing.pop("error",None)
            except Exception as e:
                existing.update(status="error",error=str(e))
                data["status"]="partial"
                atomic(self.path,data)
                raise
            atomic(self.path,data)
    def change_volume(self,kind,name,percent):
        if not 0<=percent<=100:
            raise ValueError("Lautstärke muss zwischen 0 und 100 % liegen")
        self._change_audio_property(kind,name,"audio_volume",lambda old:[round(percent*65536/100)]*len(old))
    def change_mute(self,kind,name,muted):
        if type(muted) is not bool:
            raise ValueError("Ungültige Stummschaltung")
        self._change_audio_property(kind,name,"audio_mute",lambda old:muted)

    def restore(self):
        with self.lock():
            data = self.state()
            if data is None:
                raise RuntimeError("Keine aktive MV-Sitzung.")
            return self._restore_locked(data)

    def _restore_locked(self, data):
        """Restore an existing journal while the operation lock is held."""
        data["status"] = "restoring"
        atomic(self.path, data)
        for op in reversed(data["ops"]):
            if op["status"] in ("pending", "restored"):
                continue
            try:
                if get(op) != op["old"]:
                    set_value(op, op["old"])
                op["status"] = "restored"
                op.pop("error", None)
            except Exception as e:
                op["status"] = "restore_error"
                op["error"] = str(e)
            atomic(self.path, data)
        errors = [o for o in data["ops"] if o["status"] == "restore_error"]
        data["status"] = "restore_failed" if errors else "restored"
        atomic(self.path, data)
        if not errors:
            self.path.unlink()
        return data

def update_report():
    # Simulate, never start an upgrade here. Data reflects local APT cache.
    p = run("apt-get", "-s", "upgrade", timeout=120)
    lines = p.stdout.splitlines()
    packages = [l for l in lines if l.startswith("Inst ")]
    security = [l for l in packages if "security" in l.lower()]
    reboot = Path("/run/reboot-required").exists()
    return (f"{len(packages)} aktualisierbare Pakete (APT-Simulation)\n"
            f"Davon {len(security)} als Security-Quelle erkennbar (Näherung)\n"
            f"Neustartmarker: {'vorhanden' if reboot else 'nicht vorhanden'}\n"
            "Nur lokaler Paketindex; zunächst Paketlisten aktualisieren.\n\n"
            + "\n".join(lines))

def tcp_check(host, port):
    try:
        with socket.create_connection((host, int(port)), timeout=1.5):
            return "TCP erreichbar"
    except (OSError, ValueError):
        return "TCP nicht erreichbar"
