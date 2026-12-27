"""Local, unprivileged operations; persistent rollback journal."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile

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

def profiles():
    return read(ROOT/"profiles.json", {
        "Hybrid": DEFAULTS.copy(),
        "Präsenz": {**DEFAULTS, "source": "", "sink": ""},
        "Online-Schulung": {**DEFAULTS, "lid": False},
        "Techniktest": {**DEFAULTS, **dict.fromkeys(GROUPS, False), "onedrive": False},
    })

def save_profiles(value):
    atomic(ROOT/"profiles.json", value)

def one_status():
    p = run("systemctl", "--user", "show", UNIT,
            "--property=LoadState,ActiveState,SubState,UnitFileState,MainPID,ExecStart", check=False, timeout=3)
    info = dict(l.split("=", 1) for l in p.stdout.splitlines() if "=" in l)
    if p.returncode or info.get("LoadState") != "loaded":
        raise RuntimeError("OneDrive-Benutzerdienst nicht verfügbar. " + p.stderr.strip())
    return info

def one_action(action):
    if action not in ("start", "stop", "restart", "enable", "disable"):
        raise ValueError("Unzulässige Dienstaktion")
    one_status()
    run("systemctl", "--user", action, UNIT, timeout=60)

def audio_devices(kind):
    if kind not in ("sink", "source"):
        raise ValueError(kind)
    p = run("pactl", "list", "short", kind+"s")
    return [l.split("\t")[1] for l in p.stdout.splitlines() if len(l.split("\t")) > 1]

def audio_volume(kind, name):
    if kind not in ("sink","source"):
        raise ValueError(kind)
    if name not in audio_devices(kind):
        raise RuntimeError("Audiogerät nicht verfügbar: "+name)
    out=run("pactl","get-"+kind+"-volume",name).stdout
    # PulseAudio raw values are channel-specific; preserve them, not rounded percentages.
    values=[int(v) for v in re.findall(r"(?<![\d.])(\d+)\s*/\s*\d+%",out)]
    if not values:
        raise RuntimeError("Keine Lautstärkewerte lesbar")
    return values

def set_audio_volume(kind, name, values):
    current=audio_volume(kind,name)
    if len(current)!=len(values) or any(type(v) is not int or v<0 or v>2**31-1 for v in values):
        raise RuntimeError("Ungültige Lautstärkewerte oder geänderte Kanalzahl")
    run("pactl","set-"+kind+"-volume",name,*map(str,values))

def get(op):
    kind = op["kind"]
    if kind == "gsettings":
        return run("gsettings", "get", op["schema"], op["key"]).stdout.strip()
    if kind == "onedrive":
        status = one_status()["ActiveState"]
        if status not in ("active", "inactive", "failed"):
            raise RuntimeError("OneDrive im Übergangszustand: "+status)
        return status
    if kind == "audio":
        return run("pactl", "get-default-"+op["device"]).stdout.strip()
    if kind == "audio_volume":
        return audio_volume(op["device"],op["name"])
    raise ValueError(kind)

def set_value(op, value):
    kind = op["kind"]
    if kind == "gsettings":
        run("gsettings", "set", op["schema"], op["key"], value)
    elif kind == "onedrive":
        one_action("start" if value == "active" else "stop")
    elif kind == "audio":
        if value not in audio_devices(op["device"]):
            raise RuntimeError("Audiogerät nicht verfügbar: "+value)
        run("pactl", "set-default-"+op["device"], value)
    elif kind == "audio_volume":
        set_audio_volume(op["device"],op["name"],value)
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
            if op["kind"] == "audio" and target not in audio_devices(op["device"]):
                skipped.append(op["label"]+": ausgewähltes Gerät fehlt; ursprüngliches Gerät wird gesichert")
                target = old
            ops.append({**op, "old": old, "target": target, "status": "pending"})
        except Exception as e:
            skipped.append(op["label"]+": "+str(e))
    for group, settings in GROUPS.items():
        if profile.get(group):
            for schema, key, target in settings:
                add({"kind": "gsettings", "schema": schema, "key": key, "label": key}, target)
    add({"kind": "onedrive", "label": "OneDrive"}, "inactive" if profile.get("onedrive") else None)
    for kind in ("sink", "source"):
        add({"kind": "audio", "device": kind, "label": "Audio "+kind}, profile.get(kind) or None)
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
                atomic(self.path, data)
            data["status"] = "partial" if skipped or any(o["status"]=="error" for o in ops) else "active"
            atomic(self.path, data)
            return data
    def change_volume(self, kind, name, percent):
        if not 0<=percent<=100:
            raise ValueError("Lautstärke muss zwischen 0 und 100 % liegen")
        with self.lock():
            data=self.state()
            op={"kind":"audio_volume","device":kind,"name":name,
                "label":("Lautsprecherpegel" if kind=="sink" else "Mikrofonpegel")+" ("+name+")"}
            old=get(op)
            target=[round(percent*65536/100)]*len(old)
            if data is None:
                set_value(op,target)
                return
            if data["status"] not in ("active","partial"):
                raise RuntimeError("Zuerst offene Wiederherstellung abschließen")
            existing=next((x for x in data["ops"] if x.get("kind")=="audio_volume" and x.get("device")==kind and x.get("name")==name),None)
            if existing is None:
                existing={**op,"old":old}
                data["ops"].append(existing)
            existing.update(target=target,status="applying")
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

    def restore(self):
        with self.lock():
            data = self.state()
            if data is None:
                raise RuntimeError("Keine aktive MV-Sitzung.")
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
