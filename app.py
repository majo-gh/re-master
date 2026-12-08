"""Re-Master – záznam ze Spotify, remaster a vypalování audio CD (Windows)."""
import os
import sys
import threading
import traceback

from PySide6.QtCore import QObject, Qt, Signal, QSettings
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
    status = Signal(str, str, object)  # (záložka, text, průběh 0..1 nebo None)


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


def folder_row(edit, parent, title):
    row = QHBoxLayout()
    row.addWidget(edit)
    b = QPushButton("…")
    b.setFixedWidth(32)
    b.clicked.connect(lambda: (lambda d: d and edit.setText(d))(
        QFileDialog.getExistingDirectory(parent, title, edit.text())))
    row.addWidget(b)
    return row


def help_button(key):
    """Kulatá ikonka s otazníkem; po najetí nebo kliknutí zobrazí doporučení."""
    from PySide6.QtWidgets import QToolButton, QToolTip
    from PySide6.QtGui import QCursor
    b = QToolButton()
    b.setText("?")
    b.setObjectName("helpBtn")
    b.setFixedSize(20, 20)
    b.setCursor(Qt.WhatsThisCursor)
    text = help_text(key)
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
        else:
            row.addWidget(it)
    return row


# =================================================================== Záznam
class RecordTab(QWidget):
    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s, self.rec = bus, settings, None
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.out = QLineEdit(self.s.value("rec/out", os.path.join(os.path.expanduser("~"), "Music", "Hudebnik")))
        form.addRow(tr("Cílová složka:"), folder_row(self.out, self, tr("Cílová složka")))
        self.album = QLineEdit(); self.year = QLineEdit(); self.genre = QLineEdit()
        self.start_no = QSpinBox(); self.start_no.setRange(1, 999); self.start_no.setValue(1)
        self.minlen = QSpinBox(); self.minlen.setRange(0, 600); self.minlen.setValue(30); self.minlen.setSuffix(" s")
        self.bits = QComboBox(); self.bits.addItems(["16 bit (CD)", "24 bit"])
        from core.process_loopback import supported
        self.source = QComboBox()
        self.source.addItem(tr("Jen Spotify – jiné zvuky se nenahrají (Windows 11)"), "spotify")
        self.source.addItem(tr("Vše, co hraje v počítači"), "system")
        if not supported():
            self.source.model().item(0).setEnabled(False)
            self.source.setCurrentIndex(1)
            self.source.setToolTip(tr("Záznam jedné aplikace vyžaduje Windows 11 (build 20348 nebo novější)."))
        else:
            self.source.setCurrentIndex(0 if self.s.value("rec/source", "spotify") == "spotify" else 1)
        self.year.setFixedWidth(80); self.start_no.setFixedWidth(80); self.minlen.setFixedWidth(90)
        self.bits.setFixedWidth(130)
        form.addRow(tr("Album (tag):"), hrow((self.album, 1), tr("Rok:"), self.year))
        form.addRow(tr("Žánr (tag):"), hrow((self.genre, 1), tr("Číslovat od:"), self.start_no, tr("Nejkratší skladba:"), self.minlen))
        form.addRow(tr("Formát FLAC:"), hrow(self.bits, tr("Zdroj zvuku:"), (self.source, 1)))
        self.partial = QCheckBox(tr("Ukládat i neúplné skladby"))
        form.addRow("", with_help(self.partial, "partial"))
        lay.addLayout(form)

        self.now = QLabel(tr("Nehraje"))
        self.now.setStyleSheet("font-size: 15px; font-weight: bold;")
        lay.addWidget(self.now)
        self.meter = QProgressBar(); self.meter.setRange(-60, 0); self.meter.setFormat("%v dBFS")
        self.meter.setValue(-60)
        lay.addWidget(self.meter)
        btns = QHBoxLayout()
        self.bstart = QPushButton(tr("● Začít nahrávat")); self.bstop = QPushButton(tr("■ Zastavit"))
        self.bstop.setEnabled(False)
        self.bstart.clicked.connect(self.start); self.bstop.clicked.connect(self.stop)
        btns.addWidget(self.bstart); btns.addWidget(self.bstop)
        lay.addLayout(btns)
        tip = QLabel(tr(
            "Postup: ve Spotify vypněte Prolínání skladeb, Automix a Normalizaci hlasitosti, "
            "kvalitu nastavte na Velmi vysoká. Hlasitost Spotify i Windows na 100 %. "
            "Klikněte na Začít nahrávat, pak ve Spotify spusťte album od první skladby. "
            "Se zdrojem „Jen Spotify“ se nenahraje nic jiného (video, upozornění). "
            "Se zdrojem „Vše, co hraje“ během záznamu nepouštějte jiné zvuky."))
        tip.setWordWrap(True); tip.setStyleSheet("color: #666;")
        lay.addWidget(tip)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)
        bus.level.connect(lambda d: self.meter.setValue(int(max(-60, min(0, d)))))
        bus.now.connect(self.now.setText)

    def start(self):
        from core.recorder import Recorder
        self.s.setValue("rec/out", self.out.text())
        self.s.setValue("rec/source", self.source.currentData())
        say = lambda t: self.bus.log.emit("rec", t)
        self.rec = Recorder(self.out.text(), self.album.text(), self.year.text(), self.genre.text(),
                            bits=16 if self.bits.currentIndex() == 0 else 24,
                            save_partial=self.partial.isChecked(), min_length=self.minlen.value(),
                            start_number=self.start_no.value(), log=say,
                            source=self.source.currentData(),
                            on_level=self.bus.level.emit,
                            on_now_playing=self._now_playing,
                            on_saved=self._saved)
        self.saved = 0
        try:
            self.rec.start()
        except Exception as e:
            QMessageBox.critical(self, tr("Záznam"), tr("Záznam nelze spustit:\n{e}", e=e))
            self.rec = None
            return
        self.bstart.setEnabled(False); self.bstop.setEnabled(True)
        self.bus.busy.emit("rec", True)

    def _now_playing(self, t):
        self.now_text = t
        self.bus.now.emit("▶ " + t)
        self._banner()

    def _saved(self, path):
        self.saved += 1
        self._banner()

    def _banner(self):
        self.bus.status.emit("rec", tr("Nahrávám: {now}   ·   uloženo skladeb: {n}", now=getattr(self, 'now_text', ''), n=self.saved), None)

    def stop(self):
        self.bstop.setEnabled(False)
        rec, self.rec = self.rec, None
        if rec:
            self.start_no.setValue(rec.number)
            self.bus.status.emit("rec", tr("Ukládám poslední skladbu…"), None)
            run_bg(rec.stop, self.bus, "rec", busy=False)

    def finished(self):
        self.bstart.setEnabled(True)
        self.bus.busy.emit("rec", False)
        self.bus.status.emit("rec", tr("Záznam ukončen – uloženo skladeb: {n}", n=self.saved), None)


# =================================================================== Remaster
class RemasterTab(QWidget):
    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s = bus, settings
        lay = QVBoxLayout(self)
        h = QHBoxLayout()
        self.files = QListWidget(); self.files.setSelectionMode(QAbstractItemView.ExtendedSelection)
        h.addWidget(self.files, 1)
        side = QVBoxLayout()
        for text, fn in ((tr("Přidat soubory…"), self.add_files), (tr("Přidat složku…"), self.add_folder),
                         (tr("Odebrat vybrané"), self.remove), (tr("Vyprázdnit"), self.files.clear)):
            b = QPushButton(text); b.clicked.connect(fn); side.addWidget(b)
        side.addStretch(1)
        h.addLayout(side)
        lay.addLayout(h, 1)

        form = QFormLayout()
        self.ref = QLineEdit()
        r = QHBoxLayout(); r.addWidget(self.ref)
        b = QPushButton("…"); b.setFixedWidth(32); b.clicked.connect(self.pick_ref); r.addWidget(b)
        bsel = QPushButton(tr("Použít vybranou ze seznamu")); bsel.clicked.connect(self.ref_from_list); r.addWidget(bsel)
        form.addRow(tr("Referenční skladba:"), r)
        self.match = QCheckBox(tr("Přizpůsobit zvuk (ekvalizaci, šířku sterea) referenci"))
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
        form.addRow(self.norm, hrow(self.lufs, tr("Max. špička:"), self.ceiling, (QWidget(), 1)))
        self.trim = QCheckBox(tr("Oříznout ticho na začátku a konci")); self.trim.setChecked(True)
        form.addRow("", self.trim)
        self.bits = QComboBox(); self.bits.addItems(["FLAC 16 bit (CD)", "FLAC 24 bit"])
        self.out = QLineEdit(self.s.value("rm/out", ""))
        self.bits.setFixedWidth(150)
        form.addRow(tr("Výstup:"), hrow(self.bits, tr("Výstupní složka:"), (folder_row(self.out, self, tr("Výstupní složka")), 1)))
        lay.addLayout(form)
        self.status = QLabel(""); lay.addWidget(self.status)
        self.bar = QProgressBar(); lay.addWidget(self.bar)
        self.go = QPushButton(tr("Remasterovat")); self.go.clicked.connect(self.run); lay.addWidget(self.go)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(160)
        lay.addWidget(self.log)
        bus.progress.connect(self.on_progress)

    def add_paths(self, paths):
        have = {self.files.item(i).text() for i in range(self.files.count())}
        for p in sorted(paths):
            if p.lower().endswith(AUDIO_EXT) and p not in have:
                self.files.addItem(p)

    def add_files(self):
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), "", tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        self.add_paths(fs)

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"))
        if d:
            self.add_paths([os.path.join(d, f) for f in os.listdir(d)])
            if not self.out.text():
                self.out.setText(os.path.join(d, "remastered"))

    def remove(self):
        for it in self.files.selectedItems():
            self.files.takeItem(self.files.row(it))

    def pick_ref(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("Referenční skladba"), "", tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        if f:
            self.ref.setText(f)

    def ref_from_list(self):
        it = self.files.currentItem()
        if it:
            self.ref.setText(it.text())

    def on_progress(self, tab, i, n, name):
        if tab != "rm":
            return
        self.bar.setRange(0, n); self.bar.setValue(i - 1 if name else i)
        txt = tr("Zpracovávám {i}/{n}: {name} (zbývá {left})", i=i, n=n, name=name, left=n - i) if name else tr("Hotovo: {n} skladeb", n=n)
        self.status.setText(txt)
        self.bus.status.emit("rm", txt, None)

    def run(self):
        files = [self.files.item(i).text() for i in range(self.files.count())]
        out, ref = self.out.text().strip(), self.ref.text().strip()
        if not files or not out:
            QMessageBox.warning(self, "Remaster", tr("Přidejte skladby a vyberte výstupní složku."))
            return
        if self.match.isChecked() and not os.path.isfile(ref):
            QMessageBox.warning(self, "Remaster", tr("Vyberte referenční skladbu (nebo vypněte přizpůsobení zvuku)."))
            return
        self.s.setValue("rm/out", out); self.s.setValue("rm/lufs", self.lufs.value())
        self.s.setValue("rm/norm", "true" if self.norm.isChecked() else "false")
        opts = dict(reference=ref if self.match.isChecked() else None,
                    target_lufs=self.lufs.value() if self.norm.isChecked() else None,
                    ceiling_db=self.ceiling.value(), trim=self.trim.isChecked(),
                    bits=16 if self.bits.currentIndex() == 0 else 24)
        self.go.setEnabled(False)
        bus = self.bus

        def job():
            from core.remaster import remaster_file
            os.makedirs(out, exist_ok=True)
            for i, f in enumerate(files, 1):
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
                except Exception as e:
                    bus.log.emit("rm", tr("{name}: CHYBA – {e}", name=name, e=e))
            bus.progress.emit("rm", len(files), len(files), "")
        run_bg(job, bus, "rm")

    def finished(self):
        self.go.setEnabled(True)


# =================================================================== CD
class CdTab(QWidget):
    COLS = ["Název", "Interpret", "Délka", "Mezera před (s)", "Soubor"]

    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s = bus, settings
        lay = QVBoxLayout(self)
        from PySide6.QtWidgets import QGroupBox
        grp = QGroupBox(tr("CD-TEXT"))
        g = QFormLayout(grp)
        self.album = QLineEdit(); self.performer = QLineEdit()
        g.addRow(tr("Album:"), hrow((self.album, 3), tr("Interpret:"), (self.performer, 2)))
        self.ascii = QCheckBox(tr("CD-TEXT bez diakritiky"))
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
        self.total = QLabel(); lay.addWidget(self.total)

        form2 = QFormLayout()
        self.drive = QComboBox()
        from core.cdburn import optical_drives
        self.drive.addItems(optical_drives() or [tr("(mechanika nenalezena)")])
        self.speed = QComboBox(); self.speed.addItems(["4x", "8x", "16x", "24x", "MAX"]); self.speed.setCurrentText("16x")
        self.speed.setFixedWidth(90)
        form2.addRow(tr("Mechanika:"), hrow((self.drive, 1), tr("Rychlost:"), self.speed))
        from core.cdburn import find_cdrdao, find_imgburn
        self.burner = QComboBox()
        self.burner.addItem(tr("Vestavěný (cdrdao) – CD-TEXT, libovolné mezery"), "cdrdao")
        self.burner.addItem(tr("ImgBurn (externí program)"), "imgburn")
        if not find_cdrdao():
            self.burner.model().item(0).setEnabled(False)
            self.burner.setCurrentIndex(1)
        if not find_imgburn():
            self.burner.model().item(1).setEnabled(False)
        form2.addRow(tr("Vypalovat pomocí:"), self.burner)
        self.verify = QCheckBox(tr("Po vypálení zkontrolovat (ImgBurn)"))
        self.simulate = QCheckBox(tr("Jen zkušební vypálení – laser nezapisuje (cdrdao)"))
        form2.addRow("", hrow(self.simulate, self.verify, (QWidget(), 1)))
        self.work = QLineEdit(self.s.value("cd/work", os.path.join(os.environ.get("TEMP", os.path.expanduser("~")), "Hudebnik_CD")))
        form2.addRow(tr("Pracovní složka:"), folder_row(self.work, self, tr("Pracovní složka pro obraz CD")))
        lay.addLayout(form2)
        btns = QHBoxLayout()
        self.bimg = QPushButton(tr("Jen připravit obraz (CUE + WAV)")); self.bimg.clicked.connect(lambda: self.run(False))
        self.bburn = QPushButton(tr("💿 Vypálit CD")); self.bburn.clicked.connect(lambda: self.run(True))
        btns.addWidget(self.bimg); btns.addWidget(self.bburn)
        lay.addLayout(btns)
        self.status = QLabel(""); lay.addWidget(self.status)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(140)
        lay.addWidget(self.log)
        bus.progress.connect(self.on_progress)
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
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), "", tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        self.add_paths(fs)

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"))
        if d:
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

    def update_total(self):
        from core.cdburn import total_seconds, CD_MAX_SECONDS
        tracks = self.tracks()
        t = total_seconds(tracks) if tracks else 0
        ok = t <= CD_MAX_SECONDS
        self.total.setText(tr("Skladeb: {n}   Celkem: {t} z 79:57", n=len(tracks), t=fmt_time(t))
                           + ("" if ok else tr("   ⚠ Nevejde se na 80min CD!")))
        self.total.setStyleSheet("" if ok else "color: #c00; font-weight: bold;")

    def on_progress(self, tab, i, n, name):
        if tab == "cd":
            txt = tr("Připravuji stopu {i}/{n}: {name} (zbývá {left})", i=i, n=n, name=name, left=n - i) if name else ""
            self.status.setText(txt)
            if name:
                self.bus.status.emit("cd", txt, (i - 1) / n)

    def run(self, do_burn):
        from core.cdburn import build_image, burn, total_seconds, CD_MAX_SECONDS, find_imgburn
        tracks = self.tracks()
        if not tracks:
            return
        if total_seconds(tracks) > CD_MAX_SECONDS:
            QMessageBox.warning(self, "CD", tr("Skladby se nevejdou na CD (max. 79:57)."))
            return
        drive = self.drive.currentText()
        burner = self.burner.currentData()
        from core.cdburn import find_cdrdao
        ok_burner = find_cdrdao() if burner == "cdrdao" else find_imgburn()
        if do_burn and (not drive.endswith(":") or not ok_burner):
            QMessageBox.warning(self, "CD", tr("K vypálení je potřeba vypalovací mechanika a vybraný vypalovací program. "
                                "Obraz CD můžete připravit i bez něj."))
            return
        work = self.work.text()
        self.s.setValue("cd/work", work)
        album, perf, asc = self.album.text(), self.performer.text(), self.ascii.isChecked()
        speed, verify, simulate = self.speed.currentText(), self.verify.isChecked(), self.simulate.isChecked()
        self.bimg.setEnabled(False); self.bburn.setEnabled(False)
        bus, say = self.bus, (lambda t: self.bus.log.emit("cd", t))

        def job():
            import shutil
            if os.path.isdir(work):
                for f in os.listdir(work):
                    if f.startswith("track") and f.endswith(".wav") or f == "disc.cue":
                        os.remove(os.path.join(work, f))
            cue = build_image(tracks, album, perf, work, ascii_only=asc, log=say,
                              progress=lambda i, n, t: bus.progress.emit("cd", i, n, t))
            bus.progress.emit("cd", 0, 0, "")
            if do_burn:
                say(tr("Vložte prázdné CD-R. Vypalování probíhá v okně ImgBurn.") if burner == "imgburn"
                    else tr("Vypaluji CD pomocí cdrdao…"))
                if burner == "cdrdao":
                    bus.status.emit("cd", tr("Vypaluji CD…"), 0.0)
                    from core.cdburn import burn_cdrdao
                    burn_cdrdao(work, drive, speed=speed, simulate=simulate, log=say,
                                progress=lambda f, line: bus.status.emit(
                                    "cd", tr("Vypaluji CD – {p} %", p=int(f * 100)), f))
                else:
                    bus.status.emit("cd", tr("Vypaluji CD v programu ImgBurn…"), None)
                    burn(cue, drive, speed=speed, verify=verify, log=say)
        run_bg(job, bus, "cd")

    def finished(self):
        self.bimg.setEnabled(True); self.bburn.setEnabled(True)
        self.bus.status.emit("cd", tr("Hotovo – vložte další prázdné CD-R"), None)


# =================================================================== vzhled
def apply_theme(app, theme):
    app.setStyle("Fusion")
    pal = QPalette()
    if theme == "dark":
        base, win, text, mid, btn = "#191919", "#232323", "#E6E4DD", "#5F5E5A", "#2C2C2A"
        hl, hltext = "#1D9E75", "#FFFFFF"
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
                      f"QToolButton#settingsBtn {{ padding: 5px 12px; border: 1px solid {mid}; border-radius: 6px; }}"
                      f"QToolButton#settingsBtn::menu-indicator {{ image: none; width: 0; }}"
                      f"QTabBar::tab {{ padding: 6px 18px; }}"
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
    desc = QLabel(tr("Záznam ze streamovacích služeb, remastering podle referenční skladby a vypalování audio CD s CD-TEXTem."))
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
    t.setFixedHeight(24 * len(TECH) + hh.sizeHint().height() + 4)
    t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lay.addWidget(t)
    for text in (tr("Celá aplikace se šíří pod licencí GNU GPL v3, protože používá Matchering (GPL-3.0), mutagen a cdrdao (GPL-2.0+). Zdrojové kódy jsou ve složce source v instalaci."),
                 tr("Záznam ze streamovacích služeb je určen jen pro soukromou potřebu. Podmínky služeb nahrávání obvykle nepovolují.")):
        l = QLabel(text); l.setWordWrap(True); l.setStyleSheet("color: #888780;")
        lay.addWidget(l)
    bb = QDialogButtonBox()
    bb.addButton(tr("Zavřít"), QDialogButtonBox.AcceptRole)
    bb.accepted.connect(d.accept)
    lay.addWidget(bb)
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
        self.header = Header(self.set_theme, self.set_language, lambda: about_dialog(self, self.theme), self.lang)
        self.header.set_theme(self.theme)
        self.banner = Banner(self.theme)
        self.tabs = tabs = QTabWidget()
        self.rec, self.rm, self.cd = RecordTab(self.bus, self.settings), RemasterTab(self.bus, self.settings), CdTab(self.bus, self.settings)
        tabs.addTab(self.rec, tr("Záznam"))
        tabs.addTab(self.rm, tr("Remastering"))
        tabs.addTab(self.cd, tr("Vypalování"))
        tabs.currentChanged.connect(lambda i: self.banner.set_mode(Banner.MODES[i]))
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
        self.bus.status.connect(self.banner.set_status)

    def set_theme(self, theme):
        self.theme = theme
        self.settings.setValue("ui/theme", theme)
        apply_theme(QApplication.instance(), theme)
        self.banner.set_theme(theme)
        self.header.set_theme(theme)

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
        {"rec": self.rec, "rm": self.rm, "cd": self.cd}[tab].log.appendPlainText(text)

    def on_done(self, tab):
        {"rec": self.rec, "rm": self.rm, "cd": self.cd}[tab].finished()

    def closeEvent(self, e):
        if self.rec.rec:
            if QMessageBox.question(self, tr("Záznam"), tr("Záznam stále běží. Zastavit a uložit?")) != QMessageBox.Yes:
                e.ignore(); return
            self.rec.rec.stop()
        if not getattr(self, "_closing_for_rebuild", False):
            self.settings.setValue("ui/geometry", self.saveGeometry())
        e.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Re-Master")
    from PySide6.QtGui import QIcon
    for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__))):
        for ico in (os.path.join(base, "remaster.ico"), os.path.join(base, "packaging", "remaster.ico")):
            if base and os.path.exists(ico):
                app.setWindowIcon(QIcon(ico))
                break
    app._main = Main(); app._main.show()
    sys.exit(app.exec())
