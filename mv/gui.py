import os
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import threading
import tempfile
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk
from . import core, diagnostics as diag, audio_test, network_info, __version__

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
        self.network_page()
        self.maintenance()
        self.message = Gtk.Label(xalign=0, wrap=True)
        self.root.pack_start(self.message, False, False, 0)
        self.update_status()
        try:
            initial=self.journal.state()
            if initial:
                self.render_journal(initial)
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
    def task(self, label, fn, done=None, failed=None):
        if self.busy:
            return
        self.busy = True
        self.audio_revision = getattr(self,"audio_revision",0)+1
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
                if failed: failed()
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
        self.result.create_tag("changed",foreground="#238348",weight=700)
        self.result.create_tag("unchanged",foreground="#888888")
        self.result.create_tag("problem",foreground="#BD7210",weight=700)
        self.result.create_tag("heading",weight=700)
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
    def render_journal(self,data):
        self.result.set_text("")
        def line(text,tag):
            self.result.insert_with_tags_by_name(self.result.get_end_iter(),text+"\n",tag)
        if not data:
            line("Keine offene Wiederherstellung.","heading")
            return
        if data.get("activation_error"):
            line("Aktivierung abgebrochen: "+data["activation_error"],"problem")
        ops=data["ops"]
        changes=sum(o["old"]!=o["target"] for o in ops)
        status=diag.STATUSES.get(data.get("status"),data.get("status"))
        heading=f"Profil: {data['profile']} · {status}\n" if status else ""
        line(heading+f"{changes} {'geplante Änderungen' if not status else 'Änderungen vorgesehen'} · {len(ops)} gesicherte Einstellungen","heading")
        for changed in (True,False):
            group=[op for op in ops if (op["old"]!=op["target"])==changed]
            if not group: continue
            line("\n"+("Änderungen" if changed else "Unveränderte Einstellungen"),"heading")
            for op in group:
                label=diag.STATUSES.get(op["status"],op["status"]) if status else ""
                tag="problem" if op.get("error") else "changed" if changed else "unchanged"
                line(diag.op_text(op,op["status"]=="restored")+("  ["+label+"]" if label else ""),tag)
                if op.get("error"): line("    "+op["error"],"problem")
        for item in data.get("skipped",[]): line("Nicht verfügbar: "+item,"problem")
    def activate(self):
        name,p = self.current(),self.profile()
        if self.dialog("MV-Modus aktivieren?", "Die gespeicherten Profileinstellungen werden jetzt angewendet. Für einen systemweiten OneDrive-Dienst kann eine Administratorfreigabe erforderlich sein.", True):
            self.task("MV-Modus aktivieren", lambda:self.journal.activate(name,p),
                      self.activation_finished)
    def activation_finished(self,data):
        self.render_journal(data)
        if data["status"] == "activation_aborted":
            text = "MV-Modus nicht aktiviert. Der Normalbetrieb wurde wiederhergestellt."
        elif data["status"] == "restore_failed":
            text = "MV-Modus nicht aktiviert. Wiederherstellung erforderlich – bitte erneut versuchen."
        elif data["status"] == "partial":
            text = "MV-Modus nur teilweise aktiviert. Bitte Hinweise prüfen."
        else:
            text = "MV-Modus aktiviert."
        self.message.set_text(text)
    def restore(self):
        if self.dialog("Normalbetrieb wiederherstellen?", "Die gesicherten Einstellungen werden wieder eingestellt. Für einen systemweiten OneDrive-Dienst kann eine Administratorfreigabe erforderlich sein.", True):
            self.task("Wiederherstellung", self.journal.restore,
                      self.render_journal)
    def preview(self):
        existing=self.journal.state()
        if existing:
            self.render_journal(existing)
            return
        p=self.profile()
        def render(data):
            ops,skipped=data
            self.render_journal({"profile":self.current(),"ops":ops,"skipped":skipped})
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
        self.section(box,"OneDrive · CPU-Begrenzung")
        self.quota_label=self.line(box,"Wirksames CPU-Limit wird gelesen …")
        r=self.row(box)
        self.quota=Gtk.SpinButton.new_with_range(25,400,25)
        self.quota.set_value(100)
        r.pack_start(self.quota,False,False,0)
        r.pack_start(Gtk.Label(label="% (100 % = ein logischer CPU-Kern)"),False,False,0)
        self.quota_persistent=Gtk.CheckButton(label="Dauerhaft (auch nach Neustart)")
        box.pack_start(self.quota_persistent,False,False,0)
        r=self.row(box)
        self.quota_apply=self.button("CPU-Limit einstellen",lambda:self.one_quota(False),r)
        self.quota_remove=self.button("CPU-Limit aufheben",lambda:self.one_quota(True),r)
        self.line(box,"Ohne Häkchen gilt die Änderung bis zum Neustart. Das Limit ist unabhängig vom MV-Profil.")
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
    def one_quota(self,remove):
        if self.journal.state():
            self.dialog("MV-Modus aktiv","Bitte zuerst zum Normalbetrieb zurückkehren.")
            return
        try:
            service=core.one_service(self.one_selected())
        except Exception as e:
            self.dialog("OneDrive nicht verfügbar",str(e))
            return
        percent=None if remove else self.quota.get_value_as_int()
        persistent=self.quota_persistent.get_active()
        scope="dauerhaft" if persistent else "bis zum Neustart"
        action="aufheben" if remove else f"auf {percent} % setzen"
        if self.dialog("OneDrive-CPU-Limit "+action+"?",
                       f"Dienst: {service['unit']} · {scope}.\nEine Administratorfreigabe kann erforderlich sein.",True):
            self.task("CPU-Limit ändern",lambda:core.one_set_quota(service,percent,persistent),
                      lambda actual:self.quota_label.set_text("Wirksames CPU-Limit: "+("Unbegrenzt" if actual is None else f"{actual:g} %")))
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
        self.mute_buttons={}
        self.audio_state={}
        self.audio_revision=0
        self.bt_names={}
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
            self.mute_buttons[kind]=self.button("Stumm",lambda k=kind:self.apply_mute(k),r)
            self.mute_buttons[kind].set_sensitive(False)
        r=self.row(box)
        self.button("Lautsprecher testen",self.test_speaker,r)
        self.button("Mikrofonpegel messen",self.test_mic,r)
        self.mic_meter=Gtk.ProgressBar(show_text=True)
        self.mic_meter.set_text("Mikrofontest nicht gestartet")
        box.pack_start(self.mic_meter,False,False,0)
        self.mic_result=self.line(box,"Letzter Maximalpegel: –")
        self.line(box,"Mikrofonmessung läuft 4 Sekunden lokal; kein Mitschnitt wird gespeichert.")
        self.button("Tonauswahl von Linux Mint öffnen",lambda:self.launch(["cinnamon-settings","sound"]),box)
        self.section(box,"Bluetooth-Audiogeräte")
        self.bt=self.combo(box,"Gekoppelte Lautsprecher")
        self.bt_status=self.line(box,"–")
        r=self.row(box)
        self.button("Gekoppelte Geräte aktualisieren",self.refresh_audio,r)
        self.bt_connect=self.button("Verbinden",lambda:self.bluetooth("connect"),r)
        self.bt_disconnect=self.button("Trennen",lambda:self.bluetooth("disconnect"),r)
        self.bt_use=self.button("Verbinden und als Ausgabe wählen",lambda:self.bluetooth("connect",True),box)
        self.bt_use.set_sensitive(False)
        self.bt_connect.set_sensitive(False)
        self.bt_disconnect.set_sensitive(False)
        self.bt.connect("changed",lambda *_:self.bluetooth_selection())
        self.bt_devices={}
        self.button("Neue Geräte koppeln (Linux Mint)",self.bt_settings,box)
        self.line(box,"Verbinden allein ändert nicht gezielt den Standardlautsprecher. Mit „Verbinden und als Ausgabe wählen“ wird er auch als Standard gesetzt. Das Profil wird erst durch Speichern geändert.")
    def fetch_audio(self):
        data={}
        for kind in ("sink","source"):
            try:
                data[kind]=diag.audio_info(kind)
            except Exception as e:
                data[kind]={"items":[],"default":"","description":"Nicht verfügbar: "+str(e),"volume":None,"muted":None,"port":""}
        data["bt"]=diag.paired_audio()
        return data
    def fill_audio(self,data,passive=False,profile_selection=False):
        p=self.profile()
        previous=self.audio_state
        self.audio_state={k:data[k] for k in ("sink","source")}
        self.bt_names={addr:name for addr,name,connected in data["bt"]["audio"]}
        labels=[]
        for kind,c,title in (("sink",self.sink,"Lautsprecher"),("source",self.source,"Mikrofon")):
            info=data[kind]
            selected=c.get_active_id() if previous and not profile_selection else p.get(kind,"")
            selected=selected if selected is not None else p.get(kind,"")
            desc=info["description"]
            if info.get("port"): desc+=" · "+info["port"]
            if info.get("muted") is True: desc+=" · STUMM"
            elif info.get("muted") is False: desc+=" · Ton aktiv"
            labels.append(title+": "+desc)
            items=info["items"]
            c.remove_all()
            c.append("","Nicht ändern")
            for n,label in items:
                c.append(n,label+(" · aktuell" if n==info["default"] else ""))
            if selected:
                try: selected=core.resolve_audio_device(kind,selected,[n for n,_ in items])
                except RuntimeError:
                    friendly=self.bt_names.get(core.bluetooth_mac(selected)) or (p.get(kind+"_label") if selected==p.get(kind) else None) or selected
                    c.append(selected,friendly+" (nicht verfügbar)")
            c.set_active_id(selected)
            volume=info["volume"]
            old=previous.get(kind,{})
            edited=(passive and old.get("default")==info["default"] and old.get("volume") is not None
                    and round(self.sliders[kind].get_value())!=min(100,old["volume"]))
            self.sliders[kind].set_sensitive(volume is not None)
            if volume is not None and not edited:
                self.sliders[kind].set_value(min(100,volume))
            mute=info.get("muted")
            self.mute_buttons[kind].set_sensitive(mute is not None)
            self.mute_buttons[kind].set_label("Ton einschalten" if mute else "Stumm")
        self.audio_current.set_text("\n".join(labels))
        previously=self.bt.get_active_id()
        self.bt.remove_all()
        self.bt_devices={addr:connected for addr,name,connected in data["bt"]["audio"]}
        for addr,name,connected in data["bt"]["audio"]:
            self.bt.append(addr,name+" · "+("Verbunden" if connected else "Getrennt"))
        if self.bt_devices:
            self.bt.set_active_id(previously) if previously in self.bt_devices else self.bt.set_active(0)
        self.bt_status.set_text(data["bt"]["error"] or f"{len(self.bt_devices)} Audio- / {data['bt']['other']} sonstige gekoppelte Geräte (ausgeblendet)")
        self.bluetooth_selection()
    def bluetooth_selection(self):
        if hasattr(self,"bt_devices"):
            addr=self.bt.get_active_id()
            connected=self.bt_devices.get(addr)
            self.bt_connect.set_sensitive(connected is False)
            self.bt_disconnect.set_sensitive(connected is True)
            self.bt_use.set_sensitive(connected is not None)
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
        for kind,c in (("sink",self.sink),("source",self.source)):
            value=c.get_active_id() or ""
            label=dict(self.audio_state.get(kind,{}).get("items",[])).get(value) or self.bt_names.get(core.bluetooth_mac(value))
            p[kind+"_label"]=label or (p.get(kind+"_label","") if value and value==p.get(kind) else "")
            p[kind]=value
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
    def apply_mute(self,kind):
        info=self.audio_state.get(kind,{})
        name=info.get("default")
        muted=info.get("muted")
        if not name or muted is None: return
        def apply():
            if core.get({"kind":"audio","device":kind})!=name:
                raise RuntimeError("Das Standardgerät hat sich geändert. Bitte aktualisieren.")
            self.journal.change_mute(kind,name,not muted)
            return self.fetch_audio()
        self.task("Stummschaltung ändern",apply,self.fill_audio)
    def test_speaker(self):
        if self.audio_state.get("sink",{}).get("muted") is True:
            self.dialog("Lautsprecher ist stumm","Bitte zuerst „Ton einschalten“ wählen.")
            return
        if self.dialog("Lautsprechertest","Ein kurzer Testton wird auf dem aktuellen Standardlautsprecher abgespielt. Zuvor eine angenehme Lautstärke einstellen.",True):
            self.task("Lautsprechertest",lambda:audio_test.speaker_test(core.get({"kind":"audio","device":"sink"})))
    def test_mic(self):
        self.mic_meter.set_fraction(0)
        self.mic_meter.set_text("Bitte sprechen …")
        self.mic_result.set_text("Letzter Maximalpegel: Messung läuft")
        def update(peak):
            self.mic_meter.set_fraction(min(1,peak))
            self.mic_meter.set_text(f"Momentan: {peak*100:.0f} %")
            return False
        def do():
            return audio_test.mic_test(core.get({"kind":"audio","device":"source"}),lambda peak:GLib.idle_add(update,peak))
        def done(peak):
            self.mic_meter.set_fraction(0)
            self.mic_meter.set_text("Messung beendet")
            self.mic_result.set_text(f"Maximalpegel: {peak*100:.0f} %"+(" · Übersteuerung möglich: Mikrofonpegel reduzieren" if peak>=.99 else ""))
        def failed():
            self.mic_meter.set_fraction(0)
            self.mic_meter.set_text("Messung fehlgeschlagen")
            self.mic_result.set_text("Letzter Maximalpegel: –")
        self.task("Mikrofon messen",do,done,failed)
    def bluetooth(self,action,make_default=False):
        addr=self.bt.get_active_id()
        if not addr or addr not in self.bt_devices:
            self.dialog("Kein Audiogerät ausgewählt","Bitte gekoppelte Audiogeräte laden.")
            return
        def do():
            info=diag.bt_info(addr)
            if not info["audio"]:
                raise RuntimeError("Kein bestätigtes Audio-Bluetooth-Gerät")
            if action!="connect" or not info["connected"]:
                core.run("bluetoothctl",action,addr,timeout=35)
            if action=="connect":
                device=core.wait_for_bt_sink(addr)
                if make_default:
                    core.set_value({"kind":"audio","device":"sink"},device)
            return self.fetch_audio()
        def done(data):
            self.fill_audio(data)
            if make_default:
                self.sink.set_active_id(data["sink"]["default"])
        self.task("Bluetooth "+action,do,done)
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
    def network_page(self):
        box = self.page("Netzwerk & Companion")
        self.line(box, "iPad-Steuerung über die lokale Companion-Weboberfläche", True)
        self.line(box, "KJNRW und das iPad müssen im gleichen erreichbaren Netzwerk sein. "
                 "Manche Gäste-WLANs blockieren die Kommunikation zwischen Geräten.")
        self.network_summary = self.line(box, "Noch nicht geprüft.")
        self.network_details = self.line(box, "")
        self.network_url = self.line(box, "")
        self.network_qr = Gtk.Image()
        box.pack_start(self.network_qr, False, False, 0)
        row = self.row(box)
        self.button("Netzwerk aktualisieren", self.refresh_network, row)
        self.button("Adresse kopieren", self.copy_network_url, row)
        self.button("Companion im Browser öffnen", self.open_network_url, row)
        self.line(box, "Der QR-Code öffnet direkt die Companion-Tablet-Tasten (/tablet). "
                 "Es werden keine WLAN-Passwörter gelesen oder Netzwerkeinstellungen geändert.")
        GLib.idle_add(lambda: (self.refresh_network(), False)[1])

    def refresh_network(self):
        try:
            port = int(self.entries["companion_port"].get_text().strip())
        except (ValueError, AttributeError):
            self.network_summary.set_text("Ungültiger Companion-Port in Medienregie.")
            return
        def render(data):
            self.network_data = data
            status = ("Vom Netzwerk erreichbar" if data["remote"] else
                      "Nur lokal erreichbar" if data["local"] else "Companion nicht erreichbar")
            self.network_summary.set_text("Companion (Port %d): %s" % (port, status))
            if not data["connections"]:
                self.network_details.set_text("Keine aktive IPv4-Verbindung erkannt. "
                                              "Bitte KJNRW mit LAN oder WLAN verbinden.")
                self.network_url.set_text("")
                self.network_qr.clear()
                return
            rows = []
            for item in data["connections"]:
                label = "%s (%s)" % (item["device"], item["type"])
                if item["ssid"]:
                    label += " · WLAN: " + item["ssid"]
                label += "\nIP: " + item["ip"]
                if item["gateway"]:
                    label += " · Gateway: " + item["gateway"]
                label += "\nCompanion: " + ("erreichbar" if item["reachable"] else "nicht erreichbar")
                rows.append(label)
            self.network_details.set_text("\n\n".join(rows))
            chosen = next((c for c in data["connections"] if c["reachable"]), data["connections"][0])
            self.network_url.set_text("iPad-Adresse: " + chosen["url"])
            self.network_selected_url = chosen["url"]
            self.render_network_qr(chosen["url"])
        self.task("Netzwerk prüfen", lambda: network_info.inspect(port), render)

    def render_network_qr(self, url):
        self.network_qr.clear()
        if not shutil.which("qrencode"):
            self.message.set_text("QR-Code nicht verfügbar (Paket qrencode fehlt).")
            return
        filename = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                filename = tmp.name
            subprocess.run(["qrencode", "-t", "PNG", "-s", "5", "-m", "2",
                            "-o", filename, url], check=True, timeout=5,
                           capture_output=True)
            self.network_qr.set_from_file(filename)
        except (OSError, subprocess.SubprocessError) as error:
            self.message.set_text("QR-Code konnte nicht erstellt werden: " + str(error))
        finally:
            if filename:
                try: os.unlink(filename)
                except OSError: pass

    def copy_network_url(self):
        url = getattr(self, "network_selected_url", "")
        if url:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(url, -1)
            self.message.set_text("Companion-Adresse kopiert.")
        else:
            self.message.set_text("Bitte zuerst Netzwerk aktualisieren.")

    def open_network_url(self):
        url = getattr(self, "network_selected_url", "")
        if url:
            self.launch(["xdg-open", url])
        else:
            self.message.set_text("Bitte zuerst Netzwerk aktualisieren.")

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
                if val:
                    try: val=core.resolve_audio_device(k,val,[n for n,_ in self.audio_state.get(k,{}).get("items",[])])
                    except RuntimeError: pass
                if not c.set_active_id(val):
                    c.append(val,(p.get(k+"_label") or val)+" (nicht verfügbar)" if val else "Nicht ändern")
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
            if self.tabs.get_current_page()==2 and not getattr(self,"audio_polling",False) and not any(c.get_property("popup-shown") for c in (self.sink,self.source,self.bt)):
                self.audio_polling=True
                revision=self.audio_revision
                def fetch():
                    try: data=self.fetch_audio()
                    except Exception: data=None
                    GLib.idle_add(finish,data)
                def finish(data):
                    self.audio_polling=False
                    if data is not None and not self.busy and self.audio_revision==revision and self.tabs.get_current_page()==2 and not any(c.get_property("popup-shown") for c in (self.sink,self.source,self.bt)):
                        self.fill_audio(data,passive=True)
                    return False
                threading.Thread(target=fetch,daemon=True).start()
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
                if data.get("activation_error"):
                    status_text = "MV-Modus nicht aktiviert · "+status
                else:
                    status_text = "MV-Sitzung: "+data["profile"]+" · "+status
                self.colored(self.status,status_text,
                             "#238348" if data["status"]=="active" else "#BD7210")
            else:
                self.colored(self.status,"Normalbetrieb","#238348")
            self.activate_btn.set_sensitive(not data)
            self.restore_btn.set_sensitive(bool(data))
            self.selector.set_sensitive(not data)
            self.clone_btn.set_sensitive(not data)
            self.preview_btn.set_label("Gesicherte Einstellungen anzeigen" if data else "Änderungen prüfen")
            for button in (self.quota_apply,self.quota_remove):
                button.set_sensitive(not data)
        except Exception as e:
            self.colored(self.status,"Sicherung nicht lesbar: "+str(e),"#BA3030")
            self.activate_btn.set_sensitive(False)
            self.restore_btn.set_sensitive(False)
            for button in (self.quota_apply,self.quota_remove):
                button.set_sensitive(False)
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
                    try:
                        sample=diag.process_sample(pid)
                        cpu=diag.process_cpu_percent(getattr(self,"one_cpu_sample",None),sample)
                        self.one_cpu_sample=sample
                        rss=core.run("ps","-p",pid,"-o","rss=",check=False).stdout.strip()
                        s+=" · CPU "+(f"{cpu:.0f} %" if cpu is not None else "Messung läuft")
                        if rss.isdigit(): s+=f" · RAM {int(rss)//1024} MiB"
                    except (OSError,ValueError):
                        self.one_cpu_sample=None
                else:
                    self.one_cpu_sample=None
                try:
                    quota=core.parse_cpu_quota(info.get("CPUQuotaPerSecUSec",""))
                    quota_text="Unbegrenzt" if quota is None else f"{quota:g} %"
                except ValueError:
                    quota_text="Nicht ermittelbar"
                color="#238348" if active=="active" else "#BA3030" if active=="failed" else "#555555"
                account=local["status"]+"\nMicrosoft-Konto: "+local["account"]
                unit=("Benutzerdienst" if info["scope"]=="user" else "Systemdienst")+": "+info["unit"]
                if info.get("OtherUnitFileState") in ("masked","masked-runtime"):
                    unit+=" · Andere Dienstvariante maskiert (unverändert)"
            except Exception as e:
                s=str(e); color="#BD7210"; account="Einrichtung nicht prüfbar."; unit=""; quota_text="Nicht ermittelbar"; self.one_cpu_sample=None
            GLib.idle_add(finish,s,color,account,unit,quota_text)
        def finish(s,color,account,unit,quota_text):
            self.one_polling=False
            self.colored(self.one_label,s,color)
            self.one_account.set_text(account)
            self.one_unit_label.set_text(unit)
            self.quota_label.set_text("Wirksames CPU-Limit: "+quota_text)
            return False
        threading.Thread(target=fetch,daemon=True).start()
def main():
    if os.getuid()==0:
        raise SystemExit("Bitte die Anwendung als normaler Desktop-Benutzer starten.")
    w=Window()
    w.show_all()
    Gtk.main()
