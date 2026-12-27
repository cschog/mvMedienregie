import os
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import threading
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
from . import core, diagnostics as diag, audio_test, __version__

FLAGS = {"sleep":"Automatischen Ruhezustand verhindern", "screen":"Bildschirmabschaltung verhindern",
         "lock":"Automatische Bildschirmsperre deaktivieren", "lid":"Zuklappen ohne Ruhezustand",
         "notifications":"Benachrichtigungen unterdrücken", "onedrive":"OneDrive anhalten"}
class Window(Gtk.Window):
    def __init__(self):
        super().__init__(title="MV Medienregie")
        self.set_default_size(850, 700)
        self.set_border_width(18)
        self.connect("destroy", Gtk.main_quit)
        self.connect("delete-event", lambda *_: self.busy)
        self.busy = False
        self.journal = core.Journal()
        self.profiles = core.profiles()
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(self.root)
        header = Gtk.Box(spacing=12)
        self.root.pack_start(header, False, False, 0)
        title = Gtk.Label()
        title.set_markup("<span size='xx-large' weight='bold'>MV Medienregie</span>")
        header.pack_start(title, False, False, 0)
        header.pack_end(Gtk.Label(label=f"{os.uname().nodename} · {__version__}"), False, False, 0)
        self.status = Gtk.Label(xalign=0)
        self.root.pack_start(self.status, False, False, 0)
        self.tabs = Gtk.Notebook()
        self.root.pack_start(self.tabs, True, True, 0)
        self.dashboard()
        self.system()
        self.audio()
        self.media()
        self.maintenance()
        self.message = Gtk.Label(xalign=0, wrap=True)
        self.root.pack_start(self.message, False, False, 0)
        self.update_status()
        try:
            initial=self.journal.state()
            if initial:
                self.result.set_text(self.journal_text(initial))
                if initial["profile"] in self.profiles:
                    self.selector.set_active(list(self.profiles).index(initial["profile"]))
        except Exception as e:
            self.result.set_text(str(e))
        GLib.timeout_add_seconds(8, self.tick)
        GLib.idle_add(lambda: (self.refresh_audio(), False)[1])
    def button(self, label, fn, box, css=None):
        b = Gtk.Button(label=label)
        b.connect("clicked", lambda *_: fn())
        if css:
            b.get_style_context().add_class(css)
        box.pack_start(b, False, False, 0)
        return b
    def page(self, name):
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=18)
        scroll.add(box)
        self.tabs.append_page(scroll, Gtk.Label(label=name))
        return box
    def line(self, box, text, bold=False):
        label = Gtk.Label(xalign=0, wrap=True)
        if bold:
            label.set_markup("<b>"+GLib.markup_escape_text(text)+"</b>")
        else:
            label.set_text(text)
        box.pack_start(label, False, False, 0)
        return label
    def section(self, box, title):
        box.pack_start(Gtk.Separator(), False, False, 0)
        self.line(box, title, True)
    def row(self, box):
        r = Gtk.Box(spacing=8)
        box.pack_start(r, False, False, 0)
        return r
    def entry(self, box, label):
        r = self.row(box)
        l = Gtk.Label(label=label, xalign=0)
        l.set_size_request(155,-1)
        r.pack_start(l, False,False,0)
        e = Gtk.Entry()
        r.pack_start(e, True,True,0)
        return e
    def logbox(self, box):
        view = Gtk.TextView(editable=False, cursor_visible=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        sc = Gtk.ScrolledWindow(min_content_height=180)
        sc.add(view)
        box.pack_start(sc, True,True,0)
        return view.get_buffer()
    def combo(self, box, label):
        r = self.row(box)
        l = Gtk.Label(label=label, xalign=0)
        l.set_size_request(155,-1)
        r.pack_start(l,False,False,0)
        c = Gtk.ComboBoxText()
        r.pack_start(c,True,True,0)
        return c
    def dialog(self, title, text, confirm=False):
        d = Gtk.MessageDialog(transient_for=self, modal=True,
             message_type=Gtk.MessageType.QUESTION if confirm else Gtk.MessageType.INFO,
             buttons=Gtk.ButtonsType.OK_CANCEL if confirm else Gtk.ButtonsType.OK, text=title)
        d.format_secondary_text(str(text))
        result = d.run()
        d.destroy()
        return result == Gtk.ResponseType.OK
    def task(self, label, fn, done=None):
        if self.busy:
            return
        self.busy = True
        self.tabs.set_sensitive(False)
        self.message.set_text(label+" …")
        def worker():
            try:
                result, error = fn(), None
            except Exception as e:
                result, error = None, str(e)
            GLib.idle_add(finish, result, error)
        def finish(result, error):
            self.busy = False
            self.tabs.set_sensitive(True)
            self.message.set_text(error or label+" abgeschlossen.")
            if error:
                self.dialog("Vorgang fehlgeschlagen", error)
            elif done:
                done(result)
            self.update_status()
            return False
        threading.Thread(target=worker, daemon=True).start()
    def dashboard(self):
        box = self.page("Übersicht")
        self.line(box, "MV-Profil auswählen und Betrieb vorbereiten", True)
        r = self.row(box)
        self.selector = Gtk.ComboBoxText()
        for name in self.profiles:
            self.selector.append_text(name)
        self.selector.set_active(0)
        r.pack_start(self.selector, True,True,0)
        self.clone_btn=self.button("Profil duplizieren", self.clone, r)
        r = self.row(box)
        self.activate_btn = self.button("MV-Modus aktivieren", self.activate, r, "suggested-action")
        self.restore_btn = self.button("Normalbetrieb wiederherstellen", self.restore, r)
        self.preview_btn=self.button("Änderungen prüfen", self.preview, box)
        self.line(box, "Eine aktive Sitzung bleibt über App-Absturz und Neustart hinweg gespeichert. Nicht verfügbare Einstellungen werden gemeldet.")
        self.result = self.logbox(box)
        self.section(box, "Systemlast und Temperatur")
        self.health = self.line(box, "–")
        self.button("Temperatursensoren prüfen", self.temperature_details, box)
    def current(self):
        return self.selector.get_active_text()
    def profile(self):
        return {**core.DEFAULTS, **self.profiles[self.current()]}
    def clone(self):
        d = Gtk.Dialog(title="Neues Profil", transient_for=self, modal=True)
        d.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Erstellen", Gtk.ResponseType.OK)
        e = Gtk.Entry(placeholder_text="Profilname")
        d.get_content_area().pack_start(e,False,False,10)
        d.show_all()
        response = d.run()
        name = e.get_text().strip()
        d.destroy()
        if response == Gtk.ResponseType.OK:
            if not name or name in self.profiles:
                self.dialog("Ungültiger Profilname", "Bitte einen neuen, eindeutigen Namen eingeben.")
                return
            self.profiles[name] = self.profile()
            core.save_profiles(self.profiles)
            self.selector.append_text(name)
            self.selector.set_active(len(self.profiles)-1)
    def journal_text(self,data):
        if not data:
            return "Keine offene Wiederherstellung."
        status=diag.STATUSES.get(data["status"],data["status"])
        lines=[f"Profil: {data['profile']} · {status}",""]
        for op in data["ops"]:
            restored=op["status"]=="restored"
            label=diag.STATUSES.get(op["status"],op["status"])
            lines.append(f"{diag.op_text(op,restored)}  [{label}]")
            if op.get("error"):
                lines.append("    "+op["error"])
        lines.extend("Nicht verfügbar: "+s for s in data.get("skipped",[]))
        return "\n".join(lines)
    def activate(self):
        name,p = self.current(),self.profile()
        if self.dialog("MV-Modus aktivieren?", "Die gespeicherten Profileinstellungen werden jetzt angewendet. Für einen systemweiten OneDrive-Dienst kann eine Administratorfreigabe erforderlich sein.", True):
            self.task("MV-Modus aktivieren", lambda:self.journal.activate(name,p),
                      lambda d:self.result.set_text(self.journal_text(d)))
    def restore(self):
        if self.dialog("Normalbetrieb wiederherstellen?", "Die gesicherten Einstellungen werden wieder eingestellt. Für einen systemweiten OneDrive-Dienst kann eine Administratorfreigabe erforderlich sein.", True):
            self.task("Wiederherstellung", self.journal.restore,
                      lambda d:self.result.set_text(self.journal_text(d)))
    def preview(self):
        existing=self.journal.state()
        if existing:
            self.result.set_text(self.journal_text(existing))
            return
        p=self.profile()
        def render(data):
            ops,skipped=data
            changes=sum(op["old"]!=op["target"] for op in ops)
            self.result.set_text(f"{changes} geplante Änderungen · {len(ops)} gesicherte Einstellungen\n\n"+
                "\n".join([diag.op_text(op) for op in ops]+["Nicht verfügbar: "+item for item in skipped]))
        self.task("Prüfe Profil",lambda:core.plan(p),render)
    def system(self):
        box = self.page("System / OneDrive")
        self.line(box, "Einstellungen des ausgewählten MV-Profils", True)
        self.flags = {}
        for key,label in FLAGS.items():
            c = Gtk.CheckButton(label=label)
            box.pack_start(c,False,False,0)
            self.flags[key] = c
        self.button("Systemeinstellungen im Profil speichern", self.save_flags, box)
        self.selector.connect("changed", lambda *_:self.load_profile())
        self.section(box, "OneDrive · unabhängige Dienststeuerung")
        self.one_label = self.line(box,"–")
        self.one_unit_label = self.line(box,"Dienstvariante wird erkannt …")
        self.one_account = self.line(box,"Kontoinformationen werden gelesen …")
        self.line(box,"Ein Start kann eine Microsoft-Anmeldung öffnen. Ein Systemdienst kann eine Administratorfreigabe erfordern.")
        r = self.row(box)
        for label,action in (("Starten","start"),("Stoppen","stop"),("Neustarten","restart")):
            self.button(label, lambda a=action:self.one(a),r)
        r = self.row(box)
        self.button("Autostart aktivieren", lambda:self.one("enable"),r)
        self.button("Autostart deaktivieren", lambda:self.one("disable"),r)
        self.button("Status / Protokoll", self.one_log, box)
        self.one_buffer = self.logbox(box)
    def save_flags(self):
        p=self.profile()
        p.update({k:c.get_active() for k,c in self.flags.items()})
        self.profiles[self.current()]=p
        core.save_profiles(self.profiles)
        self.message.set_text("Systemeinstellungen gespeichert.")
    def one_selected(self):
        state=self.journal.state()
        if state:
            op=next((x for x in state["ops"] if x.get("kind")=="onedrive"),None)
            if op is not None:
                return core.one_status(core.one_op_service(op))
            raise RuntimeError("In der aktuellen MV-Sitzung wurde kein OneDrive-Dienst gesichert. Erst Normalbetrieb wiederherstellen.")
        return core.one_status()
    def one(self, action):
        try:
            info=self.one_selected()
            service=core.one_service(info)
            local=diag.onedrive_local(info)
        except Exception as e:
            self.dialog("OneDrive nicht verfügbar",str(e))
            return
        scope="Systemdienst" if service["scope"]=="system" else "Benutzerdienst"
        extra=f"\nDienst: {service['unit']} ({scope})"
        if service["scope"]=="system":
            extra+="\nLinux Mint kann eine Administratorfreigabe verlangen."
        if action in ("start","restart","enable"):
            if not local["known"]:
                text=local["status"]+"\nEin Start bzw. Autostart kann zur Microsoft-Anmeldung führen. Nur fortfahren, wenn du das erwartete Konto kennst."
            else:
                text="Konto: "+local["account"]+"\nDie Gültigkeit der Anmeldung wurde nicht geprüft."
            if not self.dialog("OneDrive "+{"start":"starten","restart":"neu starten","enable":"Autostart aktivieren"}[action]+"?",text+extra,True):
                return
        elif service["scope"]=="system":
            if not self.dialog("OneDrive "+{"stop":"stoppen","disable":"Autostart deaktivieren"}[action]+"?",extra,True):
                return
        self.task("OneDrive "+action,lambda:core.one_action(action,service))
    def one_log(self):
        def fetch():
            info=self.one_selected()
            p=core.run("journalctl",*core.one_journal_args(info),"-u",info["unit"],"-n","80","--no-pager",check=False)
            info.pop("ExecStart",None)
            # Avoid displaying authorization URLs and token-bearing lines.
            import re
            lines=[]
            for line in (p.stdout+p.stderr).splitlines():
                if re.search(r"(?i)(refresh_token|access_token|authorization.?code|client_secret|device.?code)",line):
                    lines.append("[Zeile mit potenziellen Anmeldedaten ausgeblendet]")
                else:
                    lines.append(re.sub(r"https?://[^\s]+","[URL ausgeblendet]",line))
            return str(info)+"\n\n"+"\n".join(lines)
        self.task("OneDrive-Protokoll",fetch,self.one_buffer.set_text)
    def audio(self):
        box=self.page("Audio / Bluetooth")
        self.line(box,"Aktuelle Standardgeräte",True)
        self.audio_current=self.line(box,"Geräte werden erkannt …")
        self.sink=self.combo(box,"Lautsprecher im Profil")
        self.source=self.combo(box,"Mikrofon im Profil")
        r=self.row(box)
        self.button("Geräte aktualisieren",self.refresh_audio,r)
        self.button("Jetzt anwenden",self.apply_audio,r)
        self.button("Im Profil speichern",self.save_audio,r)
        self.section(box,"Lautstärke der aktuellen Standardgeräte")
        self.sliders={}
        self.audio_state={}
        for kind,label in (("sink","Lautsprecher"),("source","Mikrofon")):
            r=self.row(box)
            l=Gtk.Label(label=label,xalign=0)
            l.set_size_request(155,-1)
            r.pack_start(l,False,False,0)
            scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
            scale.set_digits(0)
            scale.set_value_pos(Gtk.PositionType.RIGHT)
            scale.set_sensitive(False)
            scale.connect("format-value",lambda _,v:f"{v:.0f} %")
            self.sliders[kind]=scale
            r.pack_start(scale,True,True,0)
            self.button("Übernehmen",lambda k=kind:self.apply_volume(k),r)
        r=self.row(box)
        self.button("Lautsprecher testen",self.test_speaker,r)
        self.button("Mikrofonpegel messen",self.test_mic,r)
        self.mic_meter=Gtk.ProgressBar(show_text=True)
        self.mic_meter.set_text("Mikrofontest nicht gestartet")
        box.pack_start(self.mic_meter,False,False,0)
        self.line(box,"Mikrofonmessung läuft 4 Sekunden lokal; kein Mitschnitt wird gespeichert.")
        self.button("Tonauswahl von Linux Mint öffnen",lambda:self.launch(["cinnamon-settings","sound"]),box)
        self.section(box,"Bluetooth-Audiogeräte")
        self.bt=self.combo(box,"Gekoppelte Lautsprecher")
        self.bt_status=self.line(box,"–")
        r=self.row(box)
        self.button("Gekoppelte Geräte aktualisieren",self.refresh_audio,r)
        self.bt_connect=self.button("Verbinden",lambda:self.bluetooth("connect"),r)
        self.bt_disconnect=self.button("Trennen",lambda:self.bluetooth("disconnect"),r)
        self.bt_connect.set_sensitive(False)
        self.bt_disconnect.set_sensitive(False)
        self.bt.connect("changed",lambda *_:self.bluetooth_selection())
        self.bt_devices={}
        self.button("Neue Geräte koppeln (Linux Mint)",self.bt_settings,box)
        self.line(box,"Bluetooth-Lautsprecher zuerst verbinden, dann Audioausgabe auswählen. Andere Bluetooth-Geräte werden hier nicht gesteuert.")
    def fetch_audio(self):
        data={}
        for kind in ("sink","source"):
            try:
                data[kind]=diag.audio_info(kind)
            except Exception as e:
                data[kind]={"items":[],"default":"","description":"Nicht verfügbar: "+str(e),"volume":None}
        data["bt"]=diag.paired_audio()
        return data
    def fill_audio(self,data):
        p=self.profile()
        self.audio_state={k:data[k] for k in ("sink","source")}
        self.audio_current.set_text("Lautsprecher: "+data["sink"]["description"]+"\nMikrofon: "+data["source"]["description"])
        for kind,c in (("sink",self.sink),("source",self.source)):
            c.remove_all()
            c.append("","Nicht ändern")
            for n,label in data[kind]["items"]:
                c.append(n,label+(" · aktuell" if n==data[kind]["default"] else ""))
            saved=p.get(kind,"")
            if saved and saved not in [n for n,_ in data[kind]["items"]]:
                c.append(saved,saved+" (nicht verbunden)")
            c.set_active_id(saved)
            volume=data[kind]["volume"]
            self.sliders[kind].set_sensitive(volume is not None)
            if volume is not None:
                self.sliders[kind].set_value(min(100,volume))
        previously=self.bt.get_active_id()
        self.bt.remove_all()
        self.bt_devices={addr:connected for addr,name,connected in data["bt"]["audio"]}
        for addr,name,connected in data["bt"]["audio"]:
            self.bt.append(addr,name+" · "+("Verbunden" if connected else "Getrennt"))
        if self.bt_devices:
            if previously not in self.bt_devices:
                self.bt.set_active(0)
            else:
                self.bt.set_active_id(previously)
        self.bt_status.set_text(data["bt"]["error"] or f"{len(self.bt_devices)} Audio- / {data['bt']['other']} sonstige gekoppelte Geräte (ausgeblendet)")
        self.bluetooth_selection()
    def bluetooth_selection(self):
        if hasattr(self,"bt_devices"):
            addr=self.bt.get_active_id()
            connected=self.bt_devices.get(addr)
            self.bt_connect.set_sensitive(connected is False)
            self.bt_disconnect.set_sensitive(connected is True)
    def refresh_audio(self):
        self.task("Audiogeräte erkennen",self.fetch_audio,self.fill_audio)
    def apply_audio(self):
        choices=[(k,c.get_active_id()) for k,c in (("sink",self.sink),("source",self.source))]
        def apply():
            for kind,value in choices:
                if value:
                    core.set_value({"kind":"audio","device":kind},value)
            return self.fetch_audio()
        self.task("Standardgeräte einstellen",apply,self.fill_audio)
    def save_audio(self):
        p=self.profile()
        p.update({"sink":self.sink.get_active_id() or "", "source":self.source.get_active_id() or ""})
        self.profiles[self.current()]=p
        core.save_profiles(self.profiles)
        self.message.set_text("Audioprofil gespeichert.")
    def apply_volume(self,kind):
        info=self.audio_state.get(kind,{})
        name=info.get("default")
        if not name or info.get("volume") is None:
            self.dialog("Lautstärke nicht verfügbar","Bitte Audiogeräte aktualisieren.")
            return
        percent=round(self.sliders[kind].get_value())
        def apply():
            if core.get({"kind":"audio","device":kind})!=name:
                raise RuntimeError("Das Standardgerät hat sich geändert. Bitte aktualisieren.")
            self.journal.change_volume(kind,name,percent)
            return self.fetch_audio()
        self.task("Lautstärke einstellen",apply,self.fill_audio)
    def test_speaker(self):
        if self.dialog("Lautsprechertest","Ein kurzer, leiser Testton wird auf dem aktuellen Standardlautsprecher abgespielt.",True):
            self.task("Lautsprechertest",lambda:audio_test.speaker_test(core.get({"kind":"audio","device":"sink"})))
    def test_mic(self):
        self.mic_meter.set_fraction(0)
        self.mic_meter.set_text("Bitte sprechen …")
        def update(peak):
            self.mic_meter.set_fraction(min(1,peak))
            self.mic_meter.set_text(f"Momentan: {peak*100:.0f} %")
            return False
        def do():
            return audio_test.mic_test(core.get({"kind":"audio","device":"source"}),lambda peak:GLib.idle_add(update,peak))
        def done(peak):
            self.mic_meter.set_fraction(min(1,peak))
            self.mic_meter.set_text(f"Maximalpegel: {peak*100:.0f} %")
        self.task("Mikrofon messen",do,done)
    def bluetooth(self,action):
        addr=self.bt.get_active_id()
        if not addr or addr not in self.bt_devices:
            self.dialog("Kein Audiogerät ausgewählt","Bitte gekoppelte Audiogeräte laden.")
            return
        def do():
            if not diag.bt_info(addr)["audio"]:
                raise RuntimeError("Kein bestätigtes Audio-Bluetooth-Gerät")
            core.run("bluetoothctl",action,addr,timeout=35)
            return self.fetch_audio()
        self.task("Bluetooth "+action,do,self.fill_audio)
    def bt_settings(self):
        if shutil.which("blueman-manager"):
            self.launch(["blueman-manager"])
        else:
            self.launch(["cinnamon-settings","bluetooth"])
    def media(self):
        box=self.page("Medienregie")
        self.line(box,"Lokale Medienregie-Konfiguration",True)
        self.entries={}
        for key,label in (("atem","ATEM-Adresse"),("companion_port","Companion-Port"),("companion","Companion-Startbefehl"),("teams","Teams-Startbefehl"),("saal","Saalton-Skript")):
            self.entries[key]=self.entry(box,label)
        self.button("Konfiguration im Profil speichern",self.save_media,box)
        r=self.row(box)
        self.button("Companion öffnen", lambda:self.launch_profile("companion"),r)
        self.button("Teams öffnen", lambda:self.launch_profile("teams"),r)
        r=self.row(box)
        self.button("Saalton an",lambda:self.saal("an"),r)
        self.button("Saalton aus",lambda:self.saal("aus"),r)
        r=self.row(box)
        self.button("Beamer / Anzeige konfigurieren",lambda:self.launch(["cinnamon-settings","display"]),r)
        self.button("Netzwerkverbindungen prüfen",self.media_check,box)
        self.media_buffer=self.logbox(box)
        self.load_profile()
    def load_profile(self):
        p=self.profile()
        for k,c in self.flags.items():
            c.set_active(bool(p[k]))
        if hasattr(self,"entries"):
            for k,e in self.entries.items():
                e.set_text(str(p[k]))
        if hasattr(self,"sink"):
            for k,c in (("sink",self.sink),("source",self.source)):
                val=p[k]
                if not c.set_active_id(val):
                    c.append(val,val or "Nicht ändern")
                    c.set_active_id(val)
    def save_media(self):
        p=self.profile()
        try:
            values={k:e.get_text().strip() for k,e in self.entries.items()}
            values["companion_port"]=int(values["companion_port"])
            if not 1<=values["companion_port"]<=65535:
                raise ValueError("Port muss zwischen 1 und 65535 liegen.")
            for k in ("teams","companion"):
                shlex.split(values[k])
            p.update(values)
            self.profiles[self.current()]=p
            core.save_profiles(self.profiles)
            self.message.set_text("Medienregie-Profil gespeichert.")
        except Exception as e:
            self.dialog("Ungültige Konfiguration",str(e))
    def launch(self,args):
        try:
            subprocess.Popen(args,start_new_session=True)
            self.message.set_text("Start angefordert: "+args[0])
        except Exception as e:
            self.dialog("Start fehlgeschlagen",str(e))
    def launch_profile(self,key):
        args=shlex.split(self.profile()[key])
        if args:
            self.launch(args)
        elif key=="companion":
            self.launch(["xdg-open","http://localhost:"+str(self.profile()["companion_port"])])
    def saal(self,action):
        path=self.profile()["saal"]
        self.task("Saalton "+action,lambda:core.run(path,action).stdout,
                  lambda s:self.media_buffer.set_text(s))
    def media_check(self):
        p=self.profile()
        def check():
            host=p["atem"]
            if not host or host.startswith("-"):
                raise ValueError("Ungültige ATEM-Adresse")
            ping=core.run("ping","-c","1","-W","2",host,check=False) if shutil.which("ping") else None
            return ("ATEM "+host+": "+("Ping erfolgreich" if ping and ping.returncode==0 else "Ping nicht erfolgreich / nicht verfügbar")
                    +" (kein Protokolltest)\nCompanion localhost: "+core.tcp_check("127.0.0.1",p["companion_port"]))
        self.task("Medienregie prüfen",check,self.media_buffer.set_text)
    def maintenance(self):
        box=self.page("Wartung")
        self.line(box,"Systemaktualisierungen",True)
        self.line(box,diag.os_label()+" · Kernel "+os.uname().release)
        grid=Gtk.Grid(column_spacing=12,row_spacing=8,column_homogeneous=True)
        box.pack_start(grid,False,False,0)
        self.maintenance_values={}
        for i,(key,title) in enumerate((("updates","Paketupdates"),("security","Sicherheitsupdates (Näherung)"),("reboot","Neustartmarker"),("last","Letzte bestätigte Aktualisierung"),("removable","Nicht mehr benötigte Pakete"))):
            cell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4,margin=8)
            grid.attach(cell,i%2,i//2,1,1)
            self.line(cell,title)
            self.maintenance_values[key]=self.line(cell,"Nicht geprüft",True)
        self.line(box,"Die Prüfung verwendet den lokalen APT-Paketindex. Online aktualisieren, anschließend prüfen.")
        self.button("Verfügbare Updates prüfen",lambda:self.task("APT-Simulation",diag.apt_summary,self.render_apt),box)
        self.button("Paketlisten online aktualisieren (Terminal)",lambda:self.apt("update"),box)
        self.button("Paketupdates installieren (Terminal)",lambda:self.apt("upgrade"),box)
        self.button("Nicht mehr benötigte Pakete entfernen (Terminal)",lambda:self.apt("autoremove"),box)
        self.button("OS-Upgrades / Update-Verwaltung öffnen",self.open_updates,box)
        self.button("Automatische Update-Dienste prüfen",self.timers,box)
        self.maint_expander=Gtk.Expander(label="Technische Details anzeigen")
        box.pack_start(self.maint_expander,True,True,0)
        details=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        self.maint_expander.add(details)
        self.maint_buffer=self.logbox(details)
        self.line(box,"Installationen sind im MV-Modus gesperrt. Systemweite Update-Dienste werden nur geprüft, nicht deaktiviert.")
    def colored(self,label,text,color):
        label.set_markup(f"<span weight='bold' foreground='{color}'>"+GLib.markup_escape_text(text)+"</span>")
    def render_apt(self,data):
        for key in ("updates","security","removable"):
            count=data[key]
            self.colored(self.maintenance_values[key],str(count) if count is not None else "Nicht ermittelbar",
                         "#238348" if count==0 else "#BD7210")
        self.colored(self.maintenance_values["reboot"],"Vorhanden" if data["reboot"] else "Nicht vorhanden",
                     "#BD7210" if data["reboot"] else "#238348")
        self.maintenance_values["last"].set_text(data["last"] or "Nicht nachweisbar")
        self.maint_buffer.set_text(data["details"])
    def open_updates(self):
        if self.journal.state():
            self.dialog("MV-Modus aktiv","Bitte zuerst Normalbetrieb wiederherstellen.")
        else:
            self.launch(["mintupdate"])
    def apt(self,action):
        if self.journal.state():
            self.dialog("MV-Modus aktiv","Bitte zuerst Normalbetrieb wiederherstellen.")
            return
        desc={"update":"Paketlisten aktualisieren","upgrade":"Paketupdates installieren",
              "autoremove":"Nicht mehr benötigte Pakete entfernen"}[action]
        if self.dialog(desc, "Ein Terminal öffnet sich. Administratorrechte sind gegebenenfalls erforderlich. Bei Installationen oder Entfernungen bitte die APT-Vorschau prüfen.",True):
            core.STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
            commands={"update":'sudo apt-get -o APT::Update::Error-Mode=any update; r=$?; if [ "$r" -eq 0 ]; then touch -- "$1"; fi',
                      "upgrade":"sudo apt-get upgrade; r=$?",
                      "autoremove":"sudo apt-get autoremove; r=$?"}
            script=commands[action]+'; echo "Exit-Code: $r"; read -r -p "Enter zum Schließen"'
            self.launch(["x-terminal-emulator","-e","bash","-c",script,"mv-medienregie",str(core.STATE/"apt-refresh-success")])
            self.message.set_text("Nach Abschluss bitte erneut „Verfügbare Updates prüfen“ anklicken.")
    def timers(self):
        def render(s):
            self.maint_buffer.set_text(s)
            self.maint_expander.set_expanded(True)
        self.task("Update-Dienste prüfen",lambda:core.run("systemctl","list-timers","--all","--no-pager",check=False).stdout,render)
    def tick(self):
        if not self.busy:
            self.update_status()
        return True
    def temperature_details(self):
        readings=diag.temperatures()
        self.dialog("CPU-Temperatursensoren","\n".join(f"{n}: {t:.1f} °C" for n,t in readings)
                    if readings else "Keine lesbaren CPU-Sensoren gefunden. Bitte auf dem Rechner das Kernelmodul coretemp und ggf. sensors prüfen.")
    def update_status(self):
        try:
            data=self.journal.state()
            if data:
                status=diag.STATUSES.get(data["status"],data["status"])
                self.colored(self.status,"MV-Sitzung: "+data["profile"]+" · "+status,
                             "#238348" if data["status"]=="active" else "#BD7210")
            else:
                self.colored(self.status,"Normalbetrieb","#238348")
            self.activate_btn.set_sensitive(not data)
            self.restore_btn.set_sensitive(bool(data))
            self.selector.set_sensitive(not data)
            self.clone_btn.set_sensitive(not data)
            self.preview_btn.set_label("Gesicherte Einstellungen anzeigen" if data else "Änderungen prüfen")
        except Exception as e:
            self.colored(self.status,"Sicherung nicht lesbar: "+str(e),"#BA3030")
            self.activate_btn.set_sensitive(False)
            self.restore_btn.set_sensitive(False)
        try:
            sample=diag.cpu_sample()
            percent=diag.cpu_percent(getattr(self,"cpu_sample",None),sample)
            self.cpu_sample=sample
            cpu_text=f"{percent:.0f} %" if percent is not None else "Messung läuft"
        except Exception:
            cpu_text="Nicht verfügbar"
        try:
            readings=diag.temperatures()
            temp=f"{max(t for _,t in readings):.0f} °C (höchster CPU-Sensor)" if readings else "Kein lesbarer CPU-Sensor"
        except Exception:
            temp="Nicht verfügbar"
        self.health.set_text(f"CPU-Auslastung: {cpu_text} · Load (1/5/15 min): {' / '.join(f'{v:.2f}' for v in os.getloadavg())}\nCPU-Temperatur: {temp}")
        if getattr(self,"one_polling",False):
            return
        self.one_polling=True
        def fetch():
            try:
                info=self.one_selected()
                local=diag.onedrive_local(info)
                active=info.get("ActiveState","?")
                s=f"Dienst: {diag.STATUSES.get(active,active)} · Autostart: {diag.STATUSES.get(info.get('UnitFileState'), info.get('UnitFileState','?'))}"
                pid=info.get("MainPID","0")
                if pid.isdigit() and int(pid)>0:
                    p=core.run("ps","-p",pid,"-o","%cpu=,rss=",check=False).stdout.strip().split()
                    if len(p)==2:
                        s+=f" · CPU {p[0]} % · RAM {int(p[1])//1024} MiB"
                color="#238348" if active=="active" else "#BA3030" if active=="failed" else "#555555"
                account=local["status"]+"\nMicrosoft-Konto: "+local["account"]
                unit=("Benutzerdienst" if info["scope"]=="user" else "Systemdienst")+": "+info["unit"]
                if info.get("OtherUnitFileState") in ("masked","masked-runtime"):
                    unit+=" · Andere Dienstvariante maskiert (unverändert)"
            except Exception as e:
                s=str(e); color="#BD7210"; account="Einrichtung nicht prüfbar."; unit=""
            GLib.idle_add(finish,s,color,account,unit)
        def finish(s,color,account,unit):
            self.one_polling=False
            self.colored(self.one_label,s,color)
            self.one_account.set_text(account)
            self.one_unit_label.set_text(unit)
            return False
        threading.Thread(target=fetch,daemon=True).start()
def main():
    if os.getuid()==0:
        raise SystemExit("Bitte die Anwendung als normaler Desktop-Benutzer starten.")
    w=Window()
    w.show_all()
    Gtk.main()
