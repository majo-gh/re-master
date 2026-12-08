"""Re-Master – záznam ze Spotify, remaster a vypalování audio CD (Windows)."""
import os
import sys
import threading
import traceback

from PySide6.QtCore import QObject, Qt, Signal, QSettings, QSize
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget, QAbstractItemView,
)

from core.audio_utils import fmt_time
from core.i18n import tr, set_lang, help_text

VERSION = "1.00"

AUDIO_EXT = (".flac", ".wav", ".mp3", ".ogg", ".m4a", ".aiff", ".aif")


class Bus(QObject):
    """Signály pro bezpečný přenos zpráv z pracovních vláken do GUI."""
    log = Signal(str, str)          # (cílová záložka, text)
    level = Signal(float)
    now = Signal(str)
    progress = Signal(str, int, int, str)
    done = Signal(str)
    busy = Signal(str, bool)
    status = Signal(str, str, object, str)  # (záložka, text, průběh 0..1 nebo None, stav normal/done/error)
    saved = Signal(str)                     # nově nahraná skladba
    alert = Signal(str, str)                # (nadpis, text) – dialog pro uživatele
    media = Signal(object)                  # stav disku v mechanice
    notify = Signal(str)                    # zvukové oznámení (rec/rm/cd/error)
    update = Signal(object)                 # výsledek kontroly nové verze
    remastered = Signal(list)               # hotové remasterované skladby


def run_bg(fn, bus, tab, busy=True):
    if busy:
        bus.busy.emit(tab, True)

    def wrapper():
        try:
            fn()
        except Exception as e:
            bus.log.emit(tab, tr("CHYBA: {e}", e=e) + "\n" + traceback.format_exc())
        finally:
            bus.busy.emit(tab, False)
            bus.done.emit(tab)
    threading.Thread(target=wrapper, daemon=True).start()


def last_dir(key, fallback=""):
    """Naposledy použitá složka pro daný dialog (pamatuje se mezi spuštěními)."""
    d = QSettings("Hudebnik", "Hudebnik").value(f"dirs/{key}", "")
    return d if d and os.path.isdir(d) else (fallback if fallback and os.path.isdir(fallback) else os.path.expanduser("~"))


def remember_dir(key, path):
    if path:
        d = path if os.path.isdir(path) else os.path.dirname(path)
        QSettings("Hudebnik", "Hudebnik").setValue(f"dirs/{key}", d)


def folder_row(edit, parent, title, setting=None):
    """Pole se složkou a tlačítkem …; zvolená složka se hned uloží do nastavení."""
    row = QHBoxLayout()
    row.addWidget(edit)
    b = QPushButton("…")
    b.setFixedWidth(32)
    s = QSettings("Hudebnik", "Hudebnik")

    def pick():
        start = edit.text() if os.path.isdir(edit.text()) else last_dir(setting or "folder")
        d = QFileDialog.getExistingDirectory(parent, title, start)
        if d:
            edit.setText(d)
            if setting:
                s.setValue(setting, d)
    b.clicked.connect(pick)
    if setting:
        edit.editingFinished.connect(lambda: s.setValue(setting, edit.text()))
    row.addWidget(b)
    return row


def bubble(text, width=300):
    """Text nápovědy v užší bublině (jeden odstavec, zalomený)."""
    import html
    return f"<table width='{width}' cellpadding='2'><tr><td>{html.escape(text)}</td></tr></table>"



class ProgressBar(QProgressBar):
    """Průběh s číslem, které je nad vyplněnou (zelenou) částí bílé a jinde v barvě textu."""

    def __init__(self, *a):
        super().__init__(*a)
        self._show = True
        super().setTextVisible(False)

    def setTextVisible(self, v):
        self._show = bool(v); self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self._show:
            return
        from PySide6.QtGui import QPainter
        from PySide6.QtCore import QRect
        txt = self.text()
        span = self.maximum() - self.minimum()
        frac = 0 if span <= 0 else (self.value() - self.minimum()) / span
        r = self.rect()
        split = r.left() + int(round(r.width() * max(0.0, min(1.0, frac))))
        p = QPainter(self)
        p.setClipRect(QRect(r.left(), r.top(), split - r.left(), r.height()))
        p.setPen(QColor("#FFFFFF")); p.drawText(r, Qt.AlignCenter, txt)
        p.setClipRect(QRect(split, r.top(), r.right() - split + 1, r.height()))
        p.setPen(self.palette().color(self.palette().ColorRole.Text)); p.drawText(r, Qt.AlignCenter, txt)
        p.end()

def bubble_html(text, width=300):
    """Jako bubble(), ale text už obsahuje HTML (např. tučné písmo)."""
    return f"<table width='{width}' cellpadding='2'><tr><td>{text}</td></tr></table>"


def help_button(key):
    """Kulatá ikonka s otazníkem; po najetí nebo kliknutí zobrazí doporučení."""
    from PySide6.QtWidgets import QToolButton, QToolTip
    from PySide6.QtGui import QCursor
    b = QToolButton()
    b.setText("?")
    b.setObjectName("helpBtn")
    b.setFixedSize(20, 20)
    b.setCursor(Qt.WhatsThisCursor)
    text = bubble(help_text(key))
    b.setToolTip(text)
    b.clicked.connect(lambda: QToolTip.showText(QCursor.pos(), text, b))
    return b


def with_help(widget, key):
    row = QHBoxLayout()
    row.setSpacing(6)
    row.addWidget(widget)
    row.addWidget(help_button(key))
    row.addStretch(1)
    return row


def hrow(*items):
    """Řádek formuláře: widgety a popisky vedle sebe. Položka (widget, stretch) nebo text popisku."""
    row = QHBoxLayout()
    row.setSpacing(8)
    for it in items:
        if isinstance(it, str):
            row.addSpacing(10)
            row.addWidget(QLabel(it))
        elif isinstance(it, tuple):
            w, st = it
            if isinstance(w, QHBoxLayout):
                row.addLayout(w, st)
            else:
                row.addWidget(w, st)
        elif isinstance(it, QHBoxLayout):
            row.addLayout(it)
        else:
            row.addWidget(it)
    return row


def group(title):
    from PySide6.QtWidgets import QGroupBox
    g = QGroupBox(title)
    return g, QFormLayout(g)


# =================================================================== Záznam
class RecordTab(QWidget):
    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s, self.rec = bus, settings, None
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.out = QLineEdit(self.s.value("rec/out", os.path.join(os.path.expanduser("~"), "Music", "Re-Master")))
        form.addRow(tr("Cílová složka:"), folder_row(self.out, self, tr("Cílová složka"), "rec/out"))
        self.bits = QComboBox(); self.bits.addItems(["16 bit (CD)", "24 bit"]); self.bits.setFixedWidth(130)
        self.minlen = QSpinBox(); self.minlen.setRange(0, 600); self.minlen.setValue(30); self.minlen.setSuffix(" s")
        self.minlen.setFixedWidth(90)
        form.addRow(tr("Formát FLAC:"), hrow(self.bits, tr("Nejkratší skladba:"), self.minlen, (QWidget(), 1)))
        self.partial = QCheckBox(tr("Ukládat i neúplné skladby"))
        form.addRow("", with_help(self.partial, "partial"))
        lay.addLayout(form)

        grp, g = group(tr("Tagy"))
        self.album = QLineEdit(); self.year = QLineEdit(); self.genre = QLineEdit()
        self.start_no = QSpinBox(); self.start_no.setRange(1, 999); self.start_no.setValue(1)
        self.year.setFixedWidth(80); self.start_no.setFixedWidth(80)
        g.addRow(tr("Album:"), hrow((self.album, 1), tr("Rok:"), self.year))
        g.addRow(tr("Žánr:"), hrow((self.genre, 1), tr("Číslovat od:"), self.start_no))
        lay.addWidget(grp)

        self.now = QLabel(tr("Nehraje"))
        self.now.setStyleSheet("font-size: 15px; font-weight: bold;")
        lay.addWidget(self.now)
        self.meter = ProgressBar(); self.meter.setRange(-60, 0); self.meter.setFormat("%v dBFS")
        self.meter.setValue(-60)
        lay.addWidget(self.meter)
        btns = QHBoxLayout()
        self.bstart = QPushButton(tr("● Začít nahrávat")); self.bstop = QPushButton(tr("■ Zastavit"))
        self.bstop.setEnabled(False)
        self.bstart.clicked.connect(self.start); self.bstop.clicked.connect(self.stop)
        btns.addWidget(self.bstart); btns.addWidget(self.bstop)
        lay.addLayout(btns)
        # návod je schovaný pod ikonkou Nápověda (vedle tlačítek)
        from PySide6.QtWidgets import QToolButton, QToolTip
        from PySide6.QtGui import QCursor
        guide = bubble_html(tr(
            "Doporučujeme placený tarif Spotify Premium – je bez reklam a jen v něm lze nastavit nejvyšší kvalitu zvuku. Ve Spotify vypněte <b>Prolínání skladeb</b>, <b>Automix</b> a <b>Normalizaci hlasitosti</b>, kvalitu nastavte na <b>Velmi vysoká</b>. Hlasitost Spotify nastavte na 100 %. Klikněte na <b>Začít nahrávat</b>, pak ve Spotify spusťte album od první skladby. S vybraným zdrojem <b>Jen aplikace Spotify</b> se nenahrají žádné jiné zvuky z jiných aplikací a operačního systému. Se zdrojem <b>Veškeré zvuky z počítače</b> během záznamu nepouštějte jiné zvuky, jinak budou součástí záznamu."), 380)
        self.bhelp = QToolButton(); self.bhelp.setText("?")
        self.bhelp.setObjectName("helpBtn"); self.bhelp.setFixedSize(20, 20)
        self.bhelp.setCursor(Qt.WhatsThisCursor)
        self.bhelp.setToolTip(guide)
        self.bhelp.clicked.connect(lambda: QToolTip.showText(QCursor.pos(), guide, self.bhelp))
        btns.addWidget(self.bhelp)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)
        bus.level.connect(lambda d: self.meter.setValue(int(max(-60, min(0, d)))))
        bus.now.connect(self.now.setText)

    def start(self):
        from core.recorder import Recorder
        self.s.setValue("rec/out", self.out.text())
        say = lambda t: self.bus.log.emit("rec", t)
        self.rec = Recorder(self.out.text(), self.album.text(), self.year.text(), self.genre.text(),
                            bits=16 if self.bits.currentIndex() == 0 else 24,
                            save_partial=self.partial.isChecked(), min_length=self.minlen.value(),
                            start_number=self.start_no.value(), log=say,
                            source=self.source(),
                            on_level=self.bus.level.emit,
                            on_now_playing=self._now_playing,
                            on_saved=self._saved,
                            on_progress=self._progress)
        self.saved = 0
        self.frac = None
        try:
            self.rec.start()
        except Exception as e:
            QMessageBox.critical(self, tr("Záznam"), tr("Záznam nelze spustit:\n{e}", e=e))
            self.rec = None
            return
        self.bstart.setEnabled(False); self.bstop.setEnabled(True)
        self.bus.busy.emit("rec", True)
        self._banner()

    def source(self):
        """Zdroj zvuku z Nastavení (ve Windows 10 vždy celý zvuk počítače)."""
        from core.process_loopback import supported
        src = self.s.value("rec/source", "spotify")
        return src if (src == "system" or supported()) else "system"

    def _now_playing(self, t):
        self.now_text = t
        self.bus.now.emit("▶ " + t)
        self._banner()

    def _saved(self, path):
        self.saved += 1
        self.bus.saved.emit(path)
        self._banner()

    def _progress(self, frac):
        if frac != getattr(self, "frac", None):
            self.frac = frac
            self._banner()

    def _banner(self):
        self.bus.status.emit("rec", tr("Nahrávám: {now}   ·   uloženo skladeb: {n}",
                                       now=getattr(self, 'now_text', ''), n=self.saved), getattr(self, "frac", None), "normal")

    def stop(self):
        self.bstop.setEnabled(False)
        rec, self.rec = self.rec, None
        if rec:
            self.start_no.setValue(rec.number)
            self.bus.status.emit("rec", tr("Ukládám poslední skladbu…"), None, "normal")
            run_bg(rec.stop, self.bus, "rec", busy=False)

    def finished(self):
        self.bstart.setEnabled(True)
        self.bus.busy.emit("rec", False)
        self.bus.status.emit("rec", tr("Záznam ukončen – uloženo skladeb: {n}", n=self.saved), None, "done")
        self.bus.notify.emit("rec")


# =================================================================== Remaster
class RemasterTab(QWidget):
    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s = bus, settings
        self.cancel = threading.Event()
        lay = QVBoxLayout(self)
        h = QHBoxLayout()
        self.files = QListWidget(); self.files.setSelectionMode(QAbstractItemView.ExtendedSelection)
        h.addWidget(self.files, 1)
        side = QVBoxLayout()
        for text, fn in ((tr("Přidat soubory…"), self.add_files), (tr("Přidat složku…"), self.add_folder),
                         (tr("Smazat vybrané"), self.remove), (tr("Vyprázdnit"), self.files.clear)):
            b = QPushButton(text); b.clicked.connect(fn); side.addWidget(b)
        side.addStretch(1)
        h.addLayout(side)
        lay.addLayout(h, 1)

        form = QFormLayout()
        self.ref = QLineEdit(self.s.value("rm/ref", ""))
        self.ref.textChanged.connect(lambda t: self.s.setValue("rm/ref", t))
        r = QHBoxLayout(); r.addWidget(self.ref)
        b = QPushButton("…"); b.setFixedWidth(32); b.clicked.connect(self.pick_ref); r.addWidget(b)
        bsel = QPushButton(tr("Použít vybranou ze seznamu")); bsel.clicked.connect(self.ref_from_list); r.addWidget(bsel)
        form.addRow(tr("Referenční skladba:"), r)
        self.match = QCheckBox(tr("Přizpůsobit zvuk referenci (ekvalizace, šířka sterea)"))
        self.match.setChecked(True)
        form.addRow("", self.match)
        self.lufs = QDoubleSpinBox(); self.lufs.setRange(-30, -6); self.lufs.setSingleStep(0.5)
        self.lufs.setValue(float(self.s.value("rm/lufs", -14.0))); self.lufs.setSuffix(" LUFS")
        self.ceiling = QDoubleSpinBox(); self.ceiling.setRange(-6, 0); self.ceiling.setSingleStep(0.1)
        self.ceiling.setValue(-0.5); self.ceiling.setSuffix(" dBFS")
        self.lufs.setFixedWidth(120); self.ceiling.setFixedWidth(120)
        self.norm = QCheckBox(tr("Společná hlasitost:"))
        self.norm.setChecked(self.s.value("rm/norm", "true") in (True, "true"))
        self.norm.toggled.connect(self.lufs.setEnabled)
        self.lufs.setEnabled(self.norm.isChecked())
        form.addRow(self.norm, hrow(self.lufs, tr("Max. špička:"), self.ceiling, help_button("loudness"), (QWidget(), 1)))
        self.trim = QCheckBox(tr("Automaticky oříznout ticho")); self.trim.setChecked(True)
        form.addRow("", with_help(self.trim, "trim"))
        self.bits = QComboBox(); self.bits.addItems(["FLAC 16 bit (CD)", "FLAC 24 bit"])
        self.out = QLineEdit(self.s.value("rm/out", ""))
        self.bits.setFixedWidth(150)
        form.addRow(tr("Výstup:"), hrow(self.bits, tr("Výstupní složka:"), (folder_row(self.out, self, tr("Výstupní složka"), "rm/out"), 1)))
        lay.addLayout(form)
        self.status = QLabel(""); lay.addWidget(self.status)
        self.bar = ProgressBar(); lay.addWidget(self.bar)
        btns = QHBoxLayout()
        self.go = QPushButton(tr("Remasterovat")); self.go.clicked.connect(self.run)
        self.bstop = QPushButton(tr("■ Zastavit")); self.bstop.setEnabled(False); self.bstop.clicked.connect(self.stop)
        btns.addWidget(self.go, 1); btns.addWidget(self.bstop)
        lay.addLayout(btns)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(160)
        lay.addWidget(self.log)
        bus.progress.connect(self.on_progress)

    def add_paths(self, paths):
        have = {self.files.item(i).text() for i in range(self.files.count())}
        for p in sorted(paths):
            if p.lower().endswith(AUDIO_EXT) and p not in have:
                self.files.addItem(p)

    def add_recorded(self, path):
        """Nově nahraná skladba ze záložky Záznam."""
        self.add_paths([path])
        if not self.out.text():
            self.out.setText(os.path.join(os.path.dirname(path), "remastered"))

    def add_files(self):
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), last_dir("rm_files"), tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        if fs:
            remember_dir("rm_files", fs[0])
        self.add_paths(fs)

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"), last_dir("rm_folder"))
        if d:
            remember_dir("rm_folder", d)
            self.add_paths([os.path.join(d, f) for f in os.listdir(d)])
            if not self.out.text():
                self.out.setText(os.path.join(d, "remastered"))

    def remove(self):
        for it in self.files.selectedItems():
            self.files.takeItem(self.files.row(it))

    def pick_ref(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("Referenční skladba"), last_dir("rm_ref"), tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        if f:
            remember_dir("rm_ref", f)
            self.ref.setText(f)

    def ref_from_list(self):
        it = self.files.currentItem()
        if it:
            self.ref.setText(it.text())

    def on_progress(self, tab, i, n, name):
        if tab != "rm":
            return
        self.bar.setRange(0, n); self.bar.setValue(i - 1 if name else i)
        if name:
            txt = tr("Zpracovávám {i}/{n}: {name} (zbývá {left})", i=i, n=n, name=name, left=n - i)
            self.status.setText(txt)
            self.bus.status.emit("rm", txt, (i - 1) / n, "normal")

    def stop(self):
        self.cancel.set()
        self.bstop.setEnabled(False)
        txt = tr("Zastavuji po dokončení aktuální skladby…")
        self.status.setText(txt)
        self.bus.status.emit("rm", txt, None, "normal")

    def run(self):
        files = [self.files.item(i).text() for i in range(self.files.count())]
        out, ref = self.out.text().strip(), self.ref.text().strip()
        if not files or not out:
            QMessageBox.warning(self, tr("Remastering"), tr("Přidejte skladby a vyberte výstupní složku."))
            return
        if self.match.isChecked() and not os.path.isfile(ref):
            QMessageBox.warning(self, tr("Remastering"), tr("Vyberte referenční skladbu (nebo vypněte úpravu zvuku)."))
            return
        self.s.setValue("rm/out", out); self.s.setValue("rm/lufs", self.lufs.value())
        self.s.setValue("rm/norm", "true" if self.norm.isChecked() else "false")
        opts = dict(reference=ref if self.match.isChecked() else None,
                    target_lufs=self.lufs.value() if self.norm.isChecked() else None,
                    ceiling_db=self.ceiling.value(), trim=self.trim.isChecked(),
                    bits=16 if self.bits.currentIndex() == 0 else 24)
        self.go.setEnabled(False); self.bstop.setEnabled(True)
        self.cancel.clear()
        bus, cancel = self.bus, self.cancel
        self.result = (0, len(files), False)
        self.produced = []

        def job():
            from core.remaster import remaster_file
            os.makedirs(out, exist_ok=True)
            done = 0
            for i, f in enumerate(files, 1):
                if cancel.is_set():
                    break
                name = os.path.basename(f)
                bus.progress.emit("rm", i, len(files), name)
                dst = os.path.join(out, os.path.splitext(name)[0] + ".flac")
                try:
                    r = remaster_file(f, dst, **opts)
                    msg = tr("{name}: {lufs} LUFS, špička {peak} dBFS, ticho −{lead} s / −{tail} s",
                             name=name, lufs=r['lufs'], peak=r['peak'], lead=r['lead_trim'], tail=r['tail_trim'])
                    if r["quieter_by"]:
                        msg += tr(" – ztišeno o {db} dB kvůli špičkám", db=r['quieter_by'])
                    bus.log.emit("rm", msg)
                    self.produced.append(dst)
                    done += 1
                except Exception as e:
                    bus.log.emit("rm", tr("{name}: CHYBA – {e}", name=name, e=e))
            self.result = (done, len(files), cancel.is_set())
        run_bg(job, bus, "rm")

    def finished(self):
        self.go.setEnabled(True); self.bstop.setEnabled(False)
        done, n, stopped = self.result
        self.bar.setRange(0, n); self.bar.setValue(done)
        txt = (tr("Zastaveno – zpracováno {d} z {n} skladeb", d=done, n=n) if stopped
               else tr("Hotovo: {n} skladeb", n=done))
        self.status.setText(txt)
        self.bus.status.emit("rm", txt, None, "normal" if stopped else "done")
        if getattr(self, "produced", None):
            self.bus.remastered.emit(list(self.produced))
        if not stopped:
            self.bus.notify.emit("rm")


def note_pixmap(color, size=56):
    """Ikona noty pro prázdný obal alba (stejný styl linky jako ikony záložek)."""
    from PySide6.QtGui import QPixmap, QPainter, QPen
    from PySide6.QtCore import QPointF
    s = 2
    pm = QPixmap(size * s, size * s); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.scale(s * size / 56, s * size / 56)
    pen = QPen(QColor(color), 3); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen); p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(17, 41), 7, 5.5)
    p.drawEllipse(QPointF(39, 36), 7, 5.5)
    p.drawLine(QPointF(24, 41), QPointF(24, 12))
    p.drawLine(QPointF(46, 36), QPointF(46, 7))
    p.drawLine(QPointF(24, 12), QPointF(46, 7))
    p.drawLine(QPointF(24, 19), QPointF(46, 14))
    p.end()
    pm.setDevicePixelRatio(s)
    return pm


# =================================================================== Tagy
class TagTab(QWidget):
    """Jednoduchý editor tagů a obalu alba. Hotové skladby z Remasteringu přibývají sem,
    po uložení tagů se předají na záložku Vypalování."""
    COLS = ["Č.", "Název", "Interpret", "Soubor"]

    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s = bus, settings
        self.cover = None          # bytes obrázku obalu
        self.cover_changed = False
        self.cover_removed = False
        self.to_cd = None          # funkce z hlavního okna: předání skladeb k vypálení
        self.result = None
        lay = QVBoxLayout(self)
        grp, g = group(tr("Album"))
        self.album = QLineEdit(); self.artist = QLineEdit()
        self.year = QLineEdit(); self.year.setMaximumWidth(80)
        self.genre = QLineEdit()
        from PySide6.QtWidgets import QGridLayout
        grid = QGridLayout(); grid.setHorizontalSpacing(8); grid.setVerticalSpacing(8)
        grid.addWidget(QLabel(tr("Album:")), 0, 0); grid.addWidget(self.album, 0, 1)
        grid.addWidget(QLabel(tr("Interpret alba:")), 0, 2); grid.addWidget(self.artist, 0, 3)
        grid.addWidget(QLabel(tr("Žánr:")), 1, 0); grid.addWidget(self.genre, 1, 1)
        grid.addWidget(QLabel(tr("Rok:")), 1, 2); grid.addWidget(self.year, 1, 3, Qt.AlignLeft)
        grid.setColumnStretch(1, 3); grid.setColumnStretch(3, 2)
        form = QVBoxLayout(); form.setSpacing(8)
        form.addLayout(grid)
        self.rename = QCheckBox(tr("Přejmenovat soubory podle tagů (01. Název skladby)"))
        self.rename.setChecked(self.s.value("tag/rename", "true") == "true")
        form.addLayout(with_help(self.rename, "rename"))
        top = QHBoxLayout(); top.setSpacing(14)
        top.addLayout(form, 1)
        cov = QVBoxLayout(); cov.setSpacing(4)
        self.cover_lbl = QLabel(); self.cover_lbl.setFixedSize(96, 96); self.cover_lbl.setAlignment(Qt.AlignCenter)
        self.cover_lbl.setObjectName("coverBox")
        cov.addWidget(self.cover_lbl, 0, Qt.AlignHCenter)
        cb = QHBoxLayout(); cb.setSpacing(4)
        b = QPushButton(tr("Obal…")); b.clicked.connect(self.pick_cover); cb.addWidget(b)
        b = QPushButton("✕"); b.setFixedWidth(28); b.setToolTip(tr("Odebrat obal")); b.clicked.connect(self.clear_cover); cb.addWidget(b)
        cov.addLayout(cb)
        top.addLayout(cov)
        g.addRow(top)
        lay.addWidget(grp)
        h = QHBoxLayout()
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels([tr(c) for c in self.COLS])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        h.addWidget(self.table, 1)
        side = QVBoxLayout()
        for text, fn in ((tr("Přidat soubory…"), self.add_files), (tr("Přidat složku…"), self.add_folder),
                         (tr("▲ Nahoru"), lambda: self.move(-1)), (tr("▼ Dolů"), lambda: self.move(1)),
                         (tr("Odebrat"), self.remove), (tr("Vyprázdnit"), lambda: self.table.setRowCount(0)),
                         (tr("Očíslovat podle pořadí"), self.renumber)):
            b = QPushButton(text); b.clicked.connect(fn); side.addWidget(b)
        side.addStretch(1)
        h.addLayout(side)
        lay.addLayout(h, 1)
        self.bar = ProgressBar(); lay.addWidget(self.bar)
        btns = QHBoxLayout()
        self.bsave = QPushButton(tr("Uložit tagy")); self.bsave.clicked.connect(self.run)
        self.bclear = QPushButton(tr("Smazat tagy…")); self.bclear.clicked.connect(self.clear_tags)
        btns.addWidget(self.bsave, 3); btns.addWidget(self.bclear, 1)
        lay.addLayout(btns)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(110)
        lay.addWidget(self.log)
        bus.progress.connect(self.on_progress)
        self._show_cover()

    # --- obal alba
    def _show_cover(self):
        from PySide6.QtGui import QPixmap
        if self.cover:
            pm = QPixmap(); pm.loadFromData(self.cover)
            if not pm.isNull():
                self.cover_lbl.setPixmap(pm.scaled(94, 94, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                self.cover_lbl.setToolTip("")
                return
        self.cover_lbl.setText("")
        self.cover_lbl.setPixmap(note_pixmap(self.palette().color(self.palette().ColorRole.PlaceholderText)))
        self.cover_lbl.setToolTip(tr("bez obalu"))

    def pick_cover(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("Obal alba"), last_dir("tag_cover"), tr("Obrázky (*.jpg *.jpeg *.png)"))
        if f:
            remember_dir("tag_cover", f)
            with open(f, "rb") as fh:
                self.cover = fh.read()
            self.cover_changed, self.cover_removed = True, False
            self._show_cover()

    def clear_cover(self):
        self.cover = None
        self.cover_changed, self.cover_removed = False, True
        self._show_cover()

    # --- seznam skladeb
    def add_files(self):
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), last_dir("tag_files"), tr("Zvuk (*.flac *.mp3 *.m4a *.ogg)"))
        if fs:
            remember_dir("tag_files", fs[0])
        self.add_paths(fs)

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"), last_dir("tag_folder"))
        if d:
            remember_dir("tag_folder", d)
            self.add_paths(sorted(os.path.join(d, f) for f in os.listdir(d)))

    def paths(self):
        return [self.table.item(r, 3).data(Qt.UserRole) for r in range(self.table.rowCount())]

    def add_paths(self, paths):
        from core import tags
        have = {os.path.normcase(p) for p in self.paths()}
        rows = []
        for p in paths:
            if not p.lower().endswith(tags.TAG_EXT) or os.path.normcase(p) in have:
                continue
            d = tags.read(p)
            rows.append((d["tracknumber"] or 9999, os.path.basename(p), d, p))
            if not self.album.text() and d["album"]:
                self.album.setText(d["album"])
            if not self.artist.text() and (d["albumartist"] or d["artist"]):
                self.artist.setText(d["albumartist"] or d["artist"])
            if not self.year.text() and d["date"]:
                self.year.setText(d["date"][:4])
            if not self.genre.text() and d["genre"]:
                self.genre.setText(d["genre"])
            if self.cover is None and d["cover"] and not self.cover_removed:
                self.cover = d["cover"]; self._show_cover()
        rows.sort(key=lambda x: (x[0], x[1]))
        for no, _, d, p in rows:
            r = self.table.rowCount(); self.table.insertRow(r)
            self._set_row(r, [str(d["tracknumber"] or r + 1), d["title"], d["artist"], p])

    def add_remastered(self, paths):
        """Hotové skladby ze záložky Remastering."""
        self.add_paths(paths)

    def _set_row(self, r, vals):
        for c, v in enumerate(vals):
            it = QTableWidgetItem(os.path.basename(v) if c == 3 else str(v))
            if c == 3:
                it.setData(Qt.UserRole, v); it.setToolTip(v)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            if c == 0:
                it.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, c, it)

    def _row(self, r):
        return [self.table.item(r, c).text() for c in range(3)] + [self.table.item(r, 3).data(Qt.UserRole)]

    def move(self, step):
        r = self.table.currentRow(); t = r + step
        if r < 0 or not 0 <= t < self.table.rowCount():
            return
        a, b = self._row(r), self._row(t)
        self._set_row(r, b); self._set_row(t, a)
        self.table.selectRow(t)

    def remove(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)

    def clear_tags(self):
        """Smaže tagy i obal z vybraných skladeb (bez výběru ze všech)."""
        from core import tags
        rows = sorted({i.row() for i in self.table.selectedIndexes()}) or list(range(self.table.rowCount()))
        if not rows:
            return
        allrows = len(rows) == self.table.rowCount()
        q = (tr("Smazat všechny tagy a obal ze všech {n} skladeb v seznamu?", n=len(rows)) if allrows
             else tr("Smazat všechny tagy a obal z {n} vybraných skladeb?", n=len(rows)))
        if QMessageBox.question(self, tr("Smazat tagy"), q) != QMessageBox.Yes:
            return
        ok = 0
        for r in rows:
            p = self.table.item(r, 3).data(Qt.UserRole)
            try:
                tags.clear(p)
                self.table.item(r, 1).setText(os.path.splitext(os.path.basename(p))[0])
                self.table.item(r, 2).setText("")
                ok += 1
            except ValueError:
                self.log.appendPlainText(tr("{name}: formát WAV tagy nepodporuje – přeskočeno", name=os.path.basename(p)))
            except Exception as e:
                self.log.appendPlainText(tr("{name}: CHYBA – {e}", name=os.path.basename(p), e=e))
        if allrows:
            for e in (self.album, self.artist, self.genre, self.year):
                e.clear()
            self.cover = None; self.cover_changed = False; self.cover_removed = False
            self._show_cover()
        self.log.appendPlainText(tr("Tagy smazány: {ok} z {n} skladeb", ok=ok, n=len(rows)))

    def renumber(self):
        for r in range(self.table.rowCount()):
            self.table.item(r, 0).setText(str(r + 1))

    # --- uložení
    def run(self):
        n = self.table.rowCount()
        if not n:
            QMessageBox.warning(self, tr("Tagy"), tr("Přidejte skladby."))
            return
        self.s.setValue("tag/rename", "true" if self.rename.isChecked() else "false")
        album = dict(album=self.album.text().strip(), albumartist=self.artist.text().strip(),
                     date=self.year.text().strip(), genre=self.genre.text().strip())
        items = []
        for r in range(n):
            no, title, artist, p = self._row(r)
            try:
                no = int(no)
            except ValueError:
                no = r + 1
            items.append((r, dict(album, tracknumber=no, title=title.strip(),
                                  artist=artist.strip() or album["albumartist"]), p))
        cover = self.cover if self.cover_changed else None
        remove_cover, rename = self.cover_removed, self.rename.isChecked()
        self.bsave.setEnabled(False); self.bclear.setEnabled(False)
        self.bar.setRange(0, n); self.bar.setValue(0)
        bus = self.bus
        self.result = dict(ok=0, n=n, paths={}, old={r: p for r, _, p in items})

        def job():
            from core import tags
            for i, (r, d, p) in enumerate(items, 1):
                name = os.path.basename(p)
                bus.progress.emit("tag", i, n, name)
                try:
                    tags.write(p, d, total=n, cover=cover, remove_cover=remove_cover)
                    if rename:
                        p = tags.rename(p, d["tracknumber"], d["title"])
                    self.result["paths"][r] = p
                    self.result["ok"] += 1
                except ValueError:
                    self.result["paths"][r] = p
                    bus.log.emit("tag", tr("{name}: formát WAV tagy nepodporuje – přeskočeno", name=name))
                except Exception as e:
                    self.result["paths"][r] = p
                    bus.log.emit("tag", tr("{name}: CHYBA – {e}", name=name, e=e))
        run_bg(job, bus, "tag")

    def on_progress(self, tab, i, n, name):
        if tab != "tag":
            return
        self.bar.setRange(0, n); self.bar.setValue(i)
        self.bus.status.emit("tag", tr("Ukládám tagy {i}/{n}: {name}", i=i, n=n, name=name), i / n, "normal")

    def finished(self):
        res = self.result or {}
        self.bsave.setEnabled(True); self.bclear.setEnabled(True)
        for r, p in res.get("paths", {}).items():
            if r < self.table.rowCount():
                it = self.table.item(r, 3); it.setData(Qt.UserRole, p); it.setText(os.path.basename(p)); it.setToolTip(p)
        self.cover_changed = False
        ok, n = res.get("ok", 0), res.get("n", 0)
        txt = tr("Tagy uloženy: {ok} z {n} skladeb", ok=ok, n=n)
        self.bar.setValue(n)
        self.bus.status.emit("tag", txt, None, "done" if ok == n else "error")
        self.bus.log.emit("tag", txt)
        if self.to_cd and res.get("paths"):
            pairs = [(res["old"][r], p) for r, p in sorted(res["paths"].items())]
            self.to_cd(pairs, self.album.text().strip(), self.artist.text().strip())
            self.bus.log.emit("tag", tr("Skladby jsou připravené na záložce Vypalování."))


# =================================================================== CD
class CdTab(QWidget):
    COLS = ["Název", "Interpret", "Délka", "Mezera před (s)", "Soubor"]

    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s = bus, settings
        self.media_state = None
        self.burning = False
        lay = QVBoxLayout(self)
        grp, g = group(tr("CD-TEXT"))
        self.album = QLineEdit(); self.performer = QLineEdit()
        g.addRow(tr("Album:"), hrow((self.album, 3), tr("Interpret:"), (self.performer, 2)))
        self.ascii = QCheckBox(tr("Zapsat bez diakritiky"))
        self.ascii.setChecked(True)
        g.addRow("", with_help(self.ascii, "ascii"))
        lay.addWidget(grp)
        h = QHBoxLayout()
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels([tr(c) for c in self.COLS])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.itemChanged.connect(lambda *_: self.update_total())
        h.addWidget(self.table, 1)
        side = QVBoxLayout()
        for text, fn in ((tr("Přidat soubory…"), self.add_files), (tr("Přidat složku…"), self.add_folder),
                         (tr("▲ Nahoru"), lambda: self.move(-1)), (tr("▼ Dolů"), lambda: self.move(1)),
                         (tr("Odebrat"), self.remove), (tr("Vyprázdnit"), lambda: (self.table.setRowCount(0), self.update_total()))):
            b = QPushButton(text); b.clicked.connect(fn); side.addWidget(b)
        side.addSpacing(10)
        self.gap_all = QDoubleSpinBox(); self.gap_all.setRange(0, 10); self.gap_all.setValue(2); self.gap_all.setSuffix(" s")
        side.addWidget(QLabel(tr("Mezera pro všechny:"))); side.addWidget(self.gap_all)
        b = QPushButton(tr("Nastavit všem")); b.clicked.connect(self.set_all_gaps); side.addWidget(b)
        side.addStretch(1)
        h.addLayout(side)
        lay.addLayout(h, 1)

        grp2, g2 = group(tr("Zápis"))
        self.total = QLabel()
        g2.addRow(self.total)
        from PySide6.QtWidgets import QToolButton
        self.drive = QComboBox()
        self.refresh = QToolButton(); self.refresh.setText("⟳"); self.refresh.setObjectName("refreshBtn")
        self.refresh.setToolTip(bubble(tr("Znovu načíst mechaniky (např. po připojení externí vypalovačky).")))
        self.refresh.setFixedSize(28, 26)
        self.refresh.clicked.connect(self.load_drives)
        self.speed = QComboBox(); self.speed.addItems(["4x", "8x", "16x", "24x", "MAX"]); self.speed.setCurrentText("16x")
        self.speed.setFixedWidth(90)
        g2.addRow(tr("Mechanika:"), hrow((self.drive, 1), self.refresh, tr("Rychlost:"), self.speed))
        self.simulate = QCheckBox(tr("Test zápisu bez vypálení"))
        self.verify = QCheckBox(tr("Po vypálení zkontrolovat"))
        g2.addRow("", hrow(with_help(self.simulate, "simulate"), with_help(self.verify, "verify"), (QWidget(), 1)))
        self.burner_info = QLabel(); self.burner_info.setStyleSheet("color: #888780;")
        g2.addRow(tr("Vypalovat pomocí:"), self.burner_info)
        self._burner_changed()
        self.work = QLineEdit(self.s.value("cd/work", os.path.join(os.environ.get("TEMP", os.path.expanduser("~")), "ReMaster_CD")))
        g2.addRow(tr("Pracovní složka:"), folder_row(self.work, self, tr("Pracovní složka pro obraz CD"), "cd/work"))
        btns = QHBoxLayout()
        self.bimg = QPushButton(tr("Jen připravit obraz (CUE + WAV)")); self.bimg.clicked.connect(lambda: self.run(False))
        self.bburn = QPushButton(tr("💿 Vypálit Audio CD")); self.bburn.clicked.connect(lambda: self.run(True))
        btns.addWidget(self.bimg); btns.addWidget(self.bburn)
        g2.addRow(btns)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(120)
        g2.addRow(self.log)
        lay.addWidget(grp2)
        bus.progress.connect(self.on_progress)
        bus.media.connect(self.on_media)
        self.drive.currentIndexChanged.connect(lambda *_: self.request_media())
        self.load_drives()
        self.update_total()

    # --- mechaniky a disk
    def burner(self):
        """Vypalovací nástroj z Nastavení; když zvolený chybí, použije se ten dostupný."""
        from core.cdburn import find_cdrdao, find_imgburn
        b = self.s.value("cd/burner", "cdrdao")
        if b == "imgburn" and not find_imgburn() and find_cdrdao():
            b = "cdrdao"
        if b == "cdrdao" and not find_cdrdao() and find_imgburn():
            b = "imgburn"
        return b

    def _burner_changed(self, *_):
        cdr = self.burner() == "cdrdao"
        self.burner_info.setText((tr("Vestavěná aplikace (CDRDAO)") if cdr else tr("Externí aplikace ImgBurn"))
                                 + "   " + tr("(změníte v Nastavení)"))
        self.simulate.setEnabled(cdr); self.verify.setEnabled(cdr)

    def load_drives(self):
        from core.drives import list_drives
        cur = self.drive.currentData()
        self.drive.blockSignals(True)
        self.drive.clear()
        drives = list_drives()
        for d in drives:
            self.drive.addItem(d["label"], d["letter"])
        if not drives:
            self.drive.addItem(tr("(mechanika nenalezena)"), "")
        i = self.drive.findData(cur) if cur else -1
        self.drive.setCurrentIndex(max(i, 0))
        self.drive.blockSignals(False)
        self.request_media()

    def request_media(self):
        self.media_state = None
        self._media_wanted = self.drive.currentData() or ""

    def on_media(self, st):
        if self.burning or st.get("letter") != (self.drive.currentData() or ""):
            return
        self.media_state = st
        d = st.get("letter", "")
        state = st["state"]
        if state == "blank":
            txt = tr("V mechanice {d} je prázdné {m} – {t} volného místa", d=d, m=st["media"], t=fmt_time(st["seconds"]))
            self.bus.status.emit("cd", txt, None, "ready")
        elif state == "none":
            self.bus.status.emit("cd", tr("Vložte prázdné CD-R do mechaniky {d}.", d=d), None, "normal")
        elif state == "notblank":
            self.bus.status.emit("cd", tr("Disk v mechanice {d} není prázdný.", d=d), None, "error")
        elif state == "unsupported":
            self.bus.status.emit("cd", tr("V mechanice {d} je {m} – pro audio CD vložte médium CD-R.", d=d, m=st["media"]), None, "error")
        elif not d:
            self.bus.status.emit("cd", tr("Vypalovací mechanika nebyla nalezena."), None, "error")
        else:
            self.bus.status.emit("cd", tr("Vložte prázdné médium CD-R."), None, "normal")
        self.update_total()

    # --- seznam skladeb
    def add_paths(self, paths):
        import soundfile as sf
        from mutagen import File
        rows = []
        for p in paths:
            if not p.lower().endswith(AUDIO_EXT):
                continue
            try:
                dur = sf.info(p).duration
            except Exception:
                try:
                    dur = File(p).info.length
                except Exception:
                    continue
            title, artist, no = os.path.splitext(os.path.basename(p))[0], "", 9999
            try:
                t = File(p, easy=True)
                if t and t.tags:
                    title = (t.tags.get("title") or [title])[0]
                    artist = (t.tags.get("artist") or [""])[0]
                    no = int(str((t.tags.get("tracknumber") or ["9999"])[0]).split("/")[0])
                    if not self.album.text() and t.tags.get("album"):
                        self.album.setText(t.tags["album"][0])
                    if not self.performer.text() and (t.tags.get("albumartist") or t.tags.get("artist")):
                        self.performer.setText((t.tags.get("albumartist") or t.tags.get("artist"))[0])
            except Exception:
                pass
            rows.append((no, os.path.basename(p), title, artist, dur, p))
        rows.sort()
        self.table.blockSignals(True)
        for _, _, title, artist, dur, p in rows:
            r = self.table.rowCount(); self.table.insertRow(r)
            self._set_row(r, [title, artist, fmt_time(dur), "2", p], dur)
        self.table.blockSignals(False)
        self.update_total()

    def _set_row(self, r, vals, dur):
        for c, v in enumerate(vals):
            it = QTableWidgetItem(str(v))
            if c in (2, 4):
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            if c == 2:
                it.setData(Qt.UserRole, dur)
            self.table.setItem(r, c, it)

    def _row(self, r):
        return [self.table.item(r, c).text() for c in range(5)], self.table.item(r, 2).data(Qt.UserRole)

    def add_files(self):
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), last_dir("cd_files"), tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        if fs:
            remember_dir("cd_files", fs[0])
        self.add_paths(fs)

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"), last_dir("cd_folder"))
        if d:
            remember_dir("cd_folder", d)
            self.add_paths([os.path.join(d, f) for f in os.listdir(d)])

    def move(self, step):
        r = self.table.currentRow(); t = r + step
        if r < 0 or not 0 <= t < self.table.rowCount():
            return
        self.table.blockSignals(True)
        a, da = self._row(r); b, db_ = self._row(t)
        self._set_row(r, b, db_); self._set_row(t, a, da)
        self.table.blockSignals(False)
        self.table.selectRow(t)
        self.update_total()

    def remove(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)
        self.update_total()

    def set_all_gaps(self):
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            self.table.item(r, 3).setText(f"{self.gap_all.value():g}")
        self.table.blockSignals(False)
        self.update_total()

    def tracks(self):
        out = []
        for r in range(self.table.rowCount()):
            (title, artist, _, gap, path), dur = self._row(r)
            try:
                g = max(0.0, float(gap.replace(",", ".")))
            except ValueError:
                g = 2.0
            out.append(dict(title=title, artist=artist, duration=dur, gap=g, path=path))
        return out

    def capacity(self):
        from core.cdburn import CD_MAX_SECONDS
        st = self.media_state or {}
        return st["seconds"] if st.get("state") == "blank" and st.get("seconds") else CD_MAX_SECONDS

    def update_total(self):
        from core.cdburn import total_seconds
        tracks = self.tracks()
        t = total_seconds(tracks) if tracks else 0
        cap = self.capacity()
        ok = t <= cap
        self.total.setText(tr("Skladeb: {n}   Celkem: {t} z {cap}", n=len(tracks), t=fmt_time(t), cap=fmt_time(cap))
                           + ("" if ok else tr("   ⚠ Nevejde se na CD!")))
        self.total.setStyleSheet("" if ok else "color: #D85A30; font-weight: bold;")

    def on_progress(self, tab, i, n, name):
        if tab == "cd" and name:
            txt = tr("Připravuji stopu {i}/{n}: {name} (zbývá {left})", i=i, n=n, name=name, left=n - i)
            self.bus.status.emit("cd", txt, (i - 1) / n * 0.15, "normal")

    def _precheck(self, drive, need):
        """Kontrola disku před vypalováním – srozumitelný dialog místo chyby cdrdao."""
        from core.drives import media_status
        st = media_status(drive)
        st["letter"] = drive
        state = st["state"]
        if state == "none":
            return tr("Chybí disk."), tr("V mechanice {d} není disk. Vložte prázdné médium CD-R a spusťte vypalování znovu.", d=drive)
        if state == "notblank":
            return tr("Disk není prázdný."), tr("Disk v mechanice {d} už obsahuje data. Vložte prázdné médium CD-R, nebo smazané CD-RW.", d=drive)
        if state == "unsupported":
            return tr("Nevhodný disk"), tr("V mechanice {d} je {m}. Audio CD lze vypálit jen na médium CD-R nebo CD-RW.", d=drive, m=st["media"])
        if state == "blank" and st.get("seconds") and need > st["seconds"]:
            return tr("Nedostatek místa na disku."), tr("Skladby trvají {t}, ale na vložený disk se vejde jen {cap}. Odeberte některé skladby, nebo použijte 80minutové médium.",
                                              t=fmt_time(need), cap=fmt_time(st["seconds"]))
        return None

    def run(self, do_burn):
        from core.cdburn import build_image, burn, total_seconds, CD_MAX_SECONDS, find_imgburn, find_cdrdao
        tracks = self.tracks()
        if not tracks:
            QMessageBox.information(self, tr("Vypalování"), tr("Nejdřív přidejte skladby."))
            return
        need = total_seconds(tracks)
        if need > CD_MAX_SECONDS:
            QMessageBox.warning(self, tr("Nedostatek místa na disku."), tr("Skladby se nevejdou na CD (max. 79:57)."))
            return
        drive = self.drive.currentData() or ""
        burner = self.burner()
        ok_burner = find_cdrdao() if burner == "cdrdao" else find_imgburn()
        if do_burn:
            if not drive:
                QMessageBox.warning(self, tr("Mechanika nebyla nalezena."), tr("Nebyla nalezena žádná vypalovací mechanika. Připojte ji a klikněte na tlačítko ⟳ vedle výběru mechaniky."))
                return
            if not ok_burner:
                QMessageBox.warning(self, tr("Vypalování"), tr("Vybraná vypalovací aplikace není k dispozici."))
                return
            problem = self._precheck(drive, need)
            if problem:
                QMessageBox.warning(self, *problem)
                self.request_media()
                return
        work = self.work.text()
        self.s.setValue("cd/work", work)
        album, perf, asc = self.album.text(), self.performer.text(), self.ascii.isChecked()
        speed = self.speed.currentText()
        cdr = burner == "cdrdao"
        verify, simulate = self.verify.isChecked() and cdr, self.simulate.isChecked() and cdr
        self.bimg.setEnabled(False); self.bburn.setEnabled(False); self.refresh.setEnabled(False)
        self.burning = True
        bus, say = self.bus, (lambda t: self.bus.log.emit("cd", t))
        self.result = ("normal", "")

        def job():
            from core.cdburn import BurnError, burn_cdrdao
            if os.path.isdir(work):
                for f in os.listdir(work):
                    if (f.startswith("track") and f.endswith(".wav")) or f in ("disc.cue", "disc.toc", "verify.toc"):
                        os.remove(os.path.join(work, f))
            cue = build_image(tracks, album, perf, work, ascii_only=asc, log=say,
                              progress=lambda i, n, t: bus.progress.emit("cd", i, n, t))
            if not do_burn:
                self.result = ("done", tr("Obraz CD připraven: {cue}", cue=work))
                return
            try:
                if cdr:
                    bus.status.emit("cd", tr("Zkušební zápis…") if simulate else tr("Vypaluji CD…"), 0.15, "normal")
                    burn_cdrdao(work, drive, speed=speed, simulate=simulate, verify=verify, log=say,
                                progress=lambda f, line: bus.status.emit(
                                    "cd", (tr("Zkušební zápis – {p} %") if simulate else tr("Vypaluji CD – {p} %")).format(p=int(f * 100)),
                                    0.15 + 0.85 * f, "normal"))
                    self.result = ("done", tr("Zkušební zápis proběhl bez chyb") if simulate
                                   else tr("Vypáleno bez chyb – vložte další prázdné CD-R"))
                else:
                    say(tr("Vypalování probíhá v okně aplikace ImgBurn."))
                    bus.status.emit("cd", tr("Vypaluji CD v programu ImgBurn…"), None, "normal")
                    rc = burn(cue, drive, speed=speed, verify=False, log=say)
                    self.result = ("done", tr("Vypáleno bez chyb – vložte další prázdné CD-R")) if rc == 0 else \
                        ("error", tr("Vypalování se nezdařilo."))
            except BurnError as e:
                self.result = ("error", e.title)
                bus.alert.emit(e.title, e.message)
        run_bg(job, bus, "cd")

    def finished(self):
        self.bimg.setEnabled(True); self.bburn.setEnabled(True); self.refresh.setEnabled(True)
        self.burning = False
        state, txt = getattr(self, "result", ("normal", ""))
        if txt:
            self.bus.status.emit("cd", txt, None, state)
        if state == "done":
            self.bus.notify.emit("cd")
        self.request_media()


class MediaWatcher(threading.Thread):
    """Na pozadí sleduje, jaký disk je v mechanice (každé 2 s, jen když je otevřená záložka Vypalování)."""

    def __init__(self, cd_tab, bus):
        super().__init__(daemon=True)
        self.cd, self.bus = cd_tab, bus
        self.active = False
        self.stop_evt = threading.Event()

    def run(self):
        try:
            import comtypes
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except Exception:
            pass
        from core.drives import media_status
        last = None
        while not self.stop_evt.wait(0.3):
            letter = getattr(self.cd, "_media_wanted", "")
            if not self.active or self.cd.burning:
                continue
            key = (letter, int(__import__("time").time() // 2))
            if key == last:
                continue
            last = key
            st = media_status(letter) if letter else dict(state="unknown", media="", seconds=0)
            st["letter"] = letter
            self.bus.media.emit(st)


# =================================================================== vzhled
TAB_DIM = {"dark": "#8E8C85", "gray": "#5F5E5A", "light": "#888780"}


def apply_theme(app, theme):
    app.setStyle("Fusion")
    pal = QPalette()
    if theme == "dark":
        base, win, text, mid, btn = "#191919", "#232323", "#E6E4DD", "#5F5E5A", "#2C2C2A"
        hl, hltext = "#1D9E75", "#FFFFFF"
    elif theme == "gray":
        base, win, text, mid, btn = "#E6E5E0", "#D3D1CB", "#2C2C2A", "#8E8C85", "#C2C0B9"
        hl, hltext = "#0F6E56", "#FFFFFF"
    else:
        base, win, text, mid, btn = "#FFFFFF", "#F7F6F2", "#2C2C2A", "#B4B2A9", "#ECEAE3"
        hl, hltext = "#1D9E75", "#FFFFFF"
    for role, col in ((QPalette.Window, win), (QPalette.Base, base), (QPalette.AlternateBase, btn),
                      (QPalette.Text, text), (QPalette.WindowText, text), (QPalette.ButtonText, text),
                      (QPalette.Button, btn), (QPalette.Highlight, hl), (QPalette.HighlightedText, hltext),
                      (QPalette.ToolTipBase, base), (QPalette.ToolTipText, text), (QPalette.PlaceholderText, mid),
                      (QPalette.Mid, mid)):
        pal.setColor(role, QColor(col))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(mid))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(mid))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(mid))
    app.setPalette(pal)
    sub = "#888780"
    app.setStyleSheet(f"QToolButton#helpBtn {{ border: 1px solid {mid}; border-radius: 10px; font-weight: bold; "
                      f"color: {hl}; padding: 0; }}"
                      f"QToolButton#helpBtn:hover {{ background: {hl}; color: white; border-color: {hl}; }}"
                      f"QGroupBox {{ border: 1px solid {mid}; border-radius: 6px; margin-top: 10px; padding: 8px 8px 4px 8px; }}"
                      f"QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; font-weight: bold; }}"
                      f"QToolButton#guideBtn {{ border: 1px solid {mid}; border-radius: 6px; padding: 4px 12px; color: {hl}; font-weight: bold; }}"
                      f"QToolButton#guideBtn:hover {{ background: {hl}; color: white; border-color: {hl}; }}"
                      f"QToolButton#refreshBtn {{ border: 1px solid {mid}; border-radius: 6px; font-size: 15px; }}"
                      f"QToolTip {{ padding: 6px; border: 1px solid {mid}; }}"
                      f"QLabel#coverBox {{ border: 1px dashed {mid}; border-radius: 4px; color: {sub}; background: {base}; }}"
                      f"QToolButton#settingsBtn {{ padding: 5px 14px; border: 1px solid {mid}; border-radius: 6px; }}"
                      f"QToolButton#settingsBtn::menu-indicator {{ image: none; width: 0; }}"
                      f"QTabWidget::pane {{ background: {win}; border: 1px solid {mid}; border-radius: 0; top: -1px; }}"
                      f"QTabWidget > QWidget > QWidget {{ background: {win}; }}"
                      f"QTabBar::tab {{ padding: 6px 18px; background: {btn}; border: 1px solid {mid}; border-bottom: none; "
                      f"border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; margin-top: 3px; }}"
                      f"QTabBar::tab:!selected {{ color: {TAB_DIM.get(theme, sub)}; }}"
                      f"QTabBar::tab:selected {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {hl}, stop:0.1 {hl}, "
                      f"stop:0.101 {win}, stop:1 {win}); border-bottom: none; "
                      f"margin-top: 0; padding-top: 9px; padding-bottom: 7px; margin-bottom: -1px; font-weight: bold; }}"
                      f"QTabBar::tab:!selected:hover {{ color: {text}; border-color: {hl}; }}"
                      f"QProgressBar {{ border: 1px solid {mid}; border-radius: 4px; text-align: center; height: 16px; }}"
                      f"QProgressBar::chunk {{ background: {hl}; border-radius: 3px; }}")


# =================================================================== O aplikaci
TECH = [
    ("Python 3.11", "programovací jazyk", "PSF License"),
    ("Qt 6 / PySide6", "uživatelské rozhraní", "LGPL-3.0"),
    ("NumPy, SciPy", "výpočty se zvukem", "BSD-3-Clause"),
    ("soundfile / libsndfile", "čtení a zápis FLAC/WAV", "BSD-3-Clause / LGPL-2.1"),
    ("python-soxr / libsoxr", "převzorkování", "LGPL-2.1+"),
    ("Matchering 2", "remastering podle reference", "GPL-3.0"),
    ("pyloudnorm", "měření hlasitosti (EBU R128)", "MIT"),
    ("mutagen", "tagy a obaly", "GPL-2.0+"),
    ("psutil", "zjištění procesu Spotify", "BSD-3-Clause"),
    ("PyAudioWPatch / PortAudio", "záznam zvuku systému (WASAPI)", "MIT"),
    ("comtypes + Windows Application Loopback API", "záznam zvuku jedné aplikace", "MIT"),
    ("cdrdao 1.2.6", "vypalování CD s CD-TEXTem", "GPL-2.0+"),
    ("Cygwin (cygwin1.dll)", "běhové prostředí pro cdrdao", "LGPL-3.0+"),
    ("Inno Setup", "instalátor", "Inno Setup License"),
    ("ImgBurn", "vypalování CD (volitelný externí program)", "Freeware"),
]


def about_dialog(parent, theme):
    from PySide6.QtWidgets import QDialog, QDialogButtonBox
    from banner import Logo
    d = QDialog(parent)
    d.setWindowTitle(tr("O aplikaci"))
    d.setMinimumWidth(760)
    lay = QVBoxLayout(d)
    top = QHBoxLayout()
    logo = Logo(); logo.set_theme(theme)
    top.addWidget(logo); top.addStretch(1)
    ver = QLabel(tr("Verze {v}", v=VERSION))
    ver.setStyleSheet("font-size: 14px; font-weight: bold;")
    top.addWidget(ver, 0, Qt.AlignVCenter)
    lay.addLayout(top)
    info = QLabel(tr("Autor: {a}", a="Martin Jonáš") + "<br>" + tr("Webové stránky:") +
                  ' <a style="color:#1D9E75;" href="https://remaster.majo.cz">remaster.majo.cz</a>')
    info.setOpenExternalLinks(True)
    info.setTextFormat(Qt.RichText)
    lay.addWidget(info)
    desc = QLabel(tr("Re-Master umožňuje záznam ze streamovací služby Spotify, remastering záznamu podle referenční skladby a vypálení audio CD s CD-TEXTem."))
    desc.setWordWrap(True)
    lay.addWidget(desc)
    lay.addSpacing(6)
    h = QLabel(tr("Použité technologie a licence")); h.setStyleSheet("font-weight: bold;")
    lay.addWidget(h)
    t = QTableWidget(len(TECH), 3)
    t.setHorizontalHeaderLabels([tr("Technologie"), tr("Účel"), tr("Licence")])
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.NoSelection)
    for r, (name, purpose, lic) in enumerate(TECH):
        for c, v in enumerate((name, tr(purpose), lic)):
            t.setItem(r, c, QTableWidgetItem(v))
    t.verticalHeader().setDefaultSectionSize(24)
    hh = t.horizontalHeader()
    hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
    hh.setSectionResizeMode(1, QHeaderView.Stretch)
    hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
    t.setFixedHeight(24 * len(TECH) + hh.sizeHint().height() + 12)
    t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lay.addWidget(t)
    for text in (tr("Aplikace je šířena pod licencí GNU GPL v3, jelikož používá Matchering (GPL-3.0), mutagen a cdrdao (GPL-2.0+). Zdrojové kódy najdete ve složce source v místě instalace aplikace."),
                 tr("Záznam ze streamovací služby Spotify je určen jen pro soukromou potřebu. Podmínky služby Spotify nahrávání nepovolují. Vytvořený záznam nebo médium prosím nešiřte dále.")):
        l = QLabel(text); l.setWordWrap(True); l.setStyleSheet("color: #888780;")
        lay.addWidget(l)
    bb = QDialogButtonBox()
    bb.addButton(tr("Zavřít"), QDialogButtonBox.AcceptRole)
    bb.accepted.connect(d.accept)
    lay.addWidget(bb)
    from PySide6.QtWidgets import QLayout
    lay.setSizeConstraint(QLayout.SetMinimumSize)
    for l in d.findChildren(QLabel):
        if l.wordWrap():
            l.setMinimumWidth(720)
            l.setMinimumHeight(l.heightForWidth(720))
    d.adjustSize()
    d.exec()


# =================================================================== okno
class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        from banner import Banner, Header
        self.setWindowTitle("Re-Master")
        self.resize(920, 780)
        self.settings = QSettings("Hudebnik", "Hudebnik")
        geo = self.settings.value("ui/geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        self.theme = self.settings.value("ui/theme", "dark")
        self.lang = self.settings.value("ui/lang", "cs")
        set_lang(self.lang)
        apply_theme(QApplication.instance(), self.theme)
        self.bus = Bus()
        self.header = Header(self.show_settings, lambda: self.check_updates(manual=True), self.show_about)
        self.header.set_theme(self.theme)
        self.banner = Banner(self.theme)
        self.tabs = tabs = QTabWidget()
        self.rec, self.rm, self.cd = RecordTab(self.bus, self.settings), RemasterTab(self.bus, self.settings), CdTab(self.bus, self.settings)
        self.tag = TagTab(self.bus, self.settings)
        self.tag.to_cd = self.send_to_cd
        tabs.addTab(self.rec, tr("Záznam"))
        tabs.addTab(self.rm, tr("Remastering"))
        tabs.addTab(self.tag, tr("Tagy"))
        tabs.addTab(self.cd, tr("Vypalování"))
        tabs.currentChanged.connect(self.tab_changed)
        tabs.setIconSize(QSize(18, 18))
        self._tab_busy = {"rec": False, "rm": False, "tag": False, "cd": False}
        self.update_tab_icons()
        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.header)
        lay.addWidget(self.banner)
        body = QVBoxLayout(); body.setContentsMargins(8, 8, 8, 8); body.addWidget(tabs)
        lay.addLayout(body, 1)
        self.setCentralWidget(central)
        self.bus.log.connect(self.on_log)
        self.bus.done.connect(self.on_done)
        self.bus.busy.connect(self.banner.set_busy)
        self.bus.busy.connect(self.tab_busy)
        self.bus.status.connect(self.banner.set_status)
        self.bus.saved.connect(self.rm.add_recorded)
        self.bus.remastered.connect(self.tag.add_remastered)
        self.bus.alert.connect(self.on_alert)
        self.bus.notify.connect(self.notify)
        self.bus.update.connect(self.on_update)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(3000, self.check_updates)
        self.watcher = MediaWatcher(self.cd, self.bus)
        self.watcher.start()
        self.tab_changed(self.tabs.currentIndex())

    def tab_changed(self, i):
        from banner import Banner
        self.update_tab_icons()
        self.banner.set_mode(Banner.MODES[i])
        self.watcher.active = (i == 3)
        if i == 3:
            self.cd.request_media()

    TAB_ICON_COLOR = {"dark": "#D3D1C7", "gray": "#2C2C2A", "light": "#444441"}

    def update_tab_icons(self):
        """Ikony záložek podle motivu; při probíhající práci s oranžovou tečkou."""
        from banner import tab_icon
        color = self.TAB_ICON_COLOR.get(self.theme, "#D3D1C7")
        cur = self.tabs.currentIndex()
        for i, kind in enumerate(("rec", "rm", "tag", "cd")):
            self.tabs.setTabIcon(i, tab_icon(kind, color if i == cur else TAB_DIM.get(self.theme, "#888780"), self._tab_busy[kind]))

    def tab_busy(self, tab, busy):
        """Probíhající proces: oranžová tečka u ikony záložky."""
        self._tab_busy[tab] = bool(busy)
        self.update_tab_icons()

    version = VERSION

    def check_updates(self, manual=False):
        """Kontrola nové verze na pozadí; automaticky jen jednou za zvolený interval."""
        import time
        days = int(self.settings.value("upd/days", 7))
        last = float(self.settings.value("upd/last", 0) or 0)
        if not manual and (days == 0 or time.time() - last < days * 86400):
            return
        bus = self.bus

        def job():
            from core.updates import check
            try:
                r = check(VERSION)
                r["manual"] = manual
                self.settings.setValue("upd/last", time.time())
            except Exception as e:
                r = dict(error=str(e), manual=manual)
            bus.update.emit(r)
        threading.Thread(target=job, daemon=True).start()

    @staticmethod
    def app_pixmap(size=64):
        """Ikona programu (logo Re-Master) pro dialogy."""
        from PySide6.QtGui import QIcon
        for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__))):
            for ico in (os.path.join(base, "remaster.ico"), os.path.join(base, "packaging", "remaster.ico")):
                if base and os.path.exists(ico):
                    return QIcon(ico).pixmap(size, size)
        return QApplication.instance().windowIcon().pixmap(size, size)

    def new_badge_pixmap(self):
        """Logo s oranžovým štítkem NEW – označuje nalezenou novou verzi."""
        from PySide6.QtGui import QPixmap, QPainter, QFont
        from PySide6.QtCore import QRectF
        base = self.app_pixmap(64)
        pm = QPixmap(76, 72); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 4, base)
        badge = QRectF(36, 44, 38, 20)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#D85A30"))
        p.drawRoundedRect(badge, 10, 10)
        f = QFont(p.font()); f.setPixelSize(11); f.setBold(True); p.setFont(f)
        p.setPen(QColor("#FFFFFF")); p.drawText(badge, Qt.AlignCenter, "NEW")
        p.end()
        return pm

    def ok_badge_pixmap(self):
        """Logo se zelenou fajfkou – nainstalovaná verze je nejnovější."""
        from PySide6.QtGui import QPixmap, QPainter, QPen
        from PySide6.QtCore import QPointF
        base = self.app_pixmap(64)
        pm = QPixmap(76, 72); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 4, base)
        c = QPointF(60, 56)
        p.setPen(QPen(QColor("#FFFFFF"), 2)); p.setBrush(QColor("#1D9E75"))
        p.drawEllipse(c, 13, 13)
        pen = QPen(QColor("#FFFFFF"), 3); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline([QPointF(54, 56), QPointF(58.5, 60.5), QPointF(66, 51.5)])
        p.end()
        return pm

    def on_update(self, r):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        if r.get("error"):
            if r.get("manual"):
                QMessageBox.warning(self, tr("Aktualizace"), tr("Novou verzi se nepodařilo zjistit. Zkontrolujte připojení k internetu."))
            return
        if r.get("newer"):
            box = QMessageBox(self)
            box.setIconPixmap(self.new_badge_pixmap())
            box.setWindowTitle(tr("Aktualizace"))
            box.setText(tr("Je k dispozici nová verze Re-Master {v}. Nainstalovaná verze je {cur}.", v=r["latest"], cur=VERSION))
            dl = box.addButton(tr("Stáhnout"), QMessageBox.AcceptRole)
            box.addButton(tr("Později"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is dl:
                QDesktopServices.openUrl(QUrl(r["url"]))
        elif r.get("manual"):
            box = QMessageBox(self)
            box.setIconPixmap(self.ok_badge_pixmap())
            box.setWindowTitle(tr("Aktualizace"))
            box.setText(tr("Máte nejnovější verzi Re-Master {v}.", v=VERSION))
            box.addButton("OK", QMessageBox.AcceptRole)
            box.exec()

    def show_settings(self):
        from settings_dialog import SettingsDialog
        SettingsDialog(self).exec()

    def show_about(self):
        about_dialog(self, self.theme)

    def apply_settings(self, theme, lang):
        if theme != self.theme:
            self.set_theme(theme)
        self.cd._burner_changed()
        if lang != self.lang:
            self.set_language(lang)

    def notify(self, event):
        from core import sounds
        sounds.play(sounds.resolve(self.settings.value(f"notify/{event}", sounds.DEFAULTS[event])))

    def on_alert(self, title, text):
        self.notify("error")
        QMessageBox.warning(self, title, text)

    def set_theme(self, theme):
        self.theme = theme
        self.settings.setValue("ui/theme", theme)
        apply_theme(QApplication.instance(), theme)
        self.banner.set_theme(theme)
        self.header.set_theme(theme)
        self.update_tab_icons()

    def set_language(self, lang):
        if lang == self.lang:
            return
        if self.rec.rec or any(self.banner.busy.values()):
            QMessageBox.information(self, tr("Jazyk"), tr("Jazyk nelze změnit během záznamu. Nejdřív záznam zastavte."))
            return
        self.settings.setValue("ui/lang", lang)
        self.settings.setValue("ui/geometry", self.saveGeometry())
        # okno se znovu sestaví v novém jazyce
        app = QApplication.instance()
        app._main = Main()
        app._main.tabs.setCurrentIndex(self.tabs.currentIndex())
        app._main.show()
        self._closing_for_rebuild = True
        self.close()

    def on_log(self, tab, text):
        {"rec": self.rec, "rm": self.rm, "tag": self.tag, "cd": self.cd}[tab].log.appendPlainText(text)

    def on_done(self, tab):
        {"rec": self.rec, "rm": self.rm, "tag": self.tag, "cd": self.cd}[tab].finished()

    def send_to_cd(self, pairs, album, artist):
        """Skladby s uloženými tagy na záložku Vypalování; přejmenované soubory nahradí své původní řádky."""
        gone = {os.path.normcase(p) for pair in pairs for p in pair}
        for r in reversed(range(self.cd.table.rowCount())):
            it = self.cd.table.item(r, 4)
            if it and os.path.normcase(it.text()) in gone:
                self.cd.table.removeRow(r)
        if album:
            self.cd.album.setText(album)
        if artist:
            self.cd.performer.setText(artist)
        self.cd.add_paths([new for _, new in pairs])

    def closeEvent(self, e):
        if self.rec.rec:
            if QMessageBox.question(self, tr("Záznam"), tr("Záznam stále běží. Zastavit a uložit?")) != QMessageBox.Yes:
                e.ignore(); return
            self.rec.rec.stop()
        if not getattr(self, "_closing_for_rebuild", False):
            self.settings.setValue("ui/geometry", self.saveGeometry())
        self.watcher.stop_evt.set()
        e.accept()


def single_instance(app):
    """Program běží jen jednou. Další spuštění jen přenese okno běžící instance do popředí.
    Vrací False, když už program běží (tato instance se má ukončit)."""
    import getpass
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    try:
        user = getpass.getuser()
    except Exception:
        user = "user"
    name = "Re-Master-" + "".join(ch for ch in user if ch.isalnum())
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(500):
        sock.write(b"show"); sock.flush(); sock.waitForBytesWritten(500)
        sock.disconnectFromServer()
        return False
    QLocalServer.removeServer(name)  # zbytek po pádu programu
    server = QLocalServer(app)
    server.listen(name)

    def activate():
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.disconnectFromServer()
        w = getattr(app, "_main", None)
        if w is not None:
            if w.isMinimized():
                w.showNormal()
            w.show(); w.raise_(); w.activateWindow()
    server.newConnection.connect(activate)
    app._single = server
    return True


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Re-Master")
    if not single_instance(app):
        sys.exit(0)
    from PySide6.QtGui import QIcon
    for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__))):
        for ico in (os.path.join(base, "remaster.ico"), os.path.join(base, "packaging", "remaster.ico")):
            if base and os.path.exists(ico):
                app.setWindowIcon(QIcon(ico))
                break
    app._main = Main(); app._main.show()
    sys.exit(app.exec())
