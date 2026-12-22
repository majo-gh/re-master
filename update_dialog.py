# SPDX-License-Identifier: GPL-3.0-or-later
"""Aktualizace programu: stažení nové verze s průběhem, spuštění instalátoru a potvrzení po instalaci."""
import os
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from core import crashlog, i18n, updates
from core.i18n import tr

GREY = "color: #888780;"
MB = 1024 * 1024


class DownloadDialog(QDialog):
    """Průběh stahování. Zavření okna stahování nepřeruší, to umí jen tlačítko Zrušit."""

    def __init__(self, updater, main, parent):
        super().__init__(parent)
        import app as ui
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(tr("Aktualizace")); self.setFixedWidth(480)
        row = QHBoxLayout(self); row.setContentsMargins(16, 16, 16, 14); row.setSpacing(16)
        icon = QLabel(); icon.setPixmap(main.new_badge_pixmap()); row.addWidget(icon, 0, Qt.AlignTop)
        lay = QVBoxLayout(); lay.setSpacing(8); row.addLayout(lay, 1)
        self.head = QLabel(); lay.addWidget(self.head)
        self.bar = ui.ProgressBar(); self.bar.setRange(0, 100); lay.addWidget(self.bar)
        self.info = QLabel(" "); self.info.setStyleSheet(GREY); lay.addWidget(self.info)
        self.note = QLabel(tr("Po stažení se program zavře, aktualizuje a znovu spustí.")); self.note.setWordWrap(True)
        lay.addWidget(self.note); lay.addSpacing(6)
        btns = QHBoxLayout(); btns.addStretch(1)
        self.hide_btn = QPushButton(tr("Pokračovat na pozadí")); self.hide_btn.setDefault(True)
        self.hide_btn.clicked.connect(self.close)
        self.cancel_btn = QPushButton(tr("Zrušit")); self.cancel_btn.clicked.connect(updater.cancel)
        btns.addWidget(self.hide_btn); btns.addWidget(self.cancel_btn); lay.addLayout(btns)

    def show_state(self, version, got, total, left, installing):
        self.head.setText("<b>" + (tr("Spouštím instalaci verze {v}…", v=version) if installing
                                   else tr("Stahuji Re-Master {v}…", v=version)) + "</b>")
        for w in (self.note, self.hide_btn, self.cancel_btn):
            w.setVisible(not installing)
        self.bar.setValue(int(got * 100 / total) if total else 0)
        if installing:
            self.info.setText(tr("Pokud se Windows zeptá, instalaci povolte."))
        elif total:
            text = tr("Staženo {a} z {b} MB", a=int(got / MB), b=round(total / MB))
            if left is not None:
                text += "   ·   " + (tr("zbývá asi {n} min", n=round(left / 60)) if left >= 90
                                     else tr("zbývá asi {n} s", n=max(1, round(left))))
            self.info.setText(text)


class Updater(QObject):
    """Řídí aktualizaci. Patří k aplikaci, ne k oknu – hlavní okno se při změně jazyka nebo vzhledu tvoří znovu."""
    progress = Signal(object, object, object)    # staženo, celkem, zbývá sekund
    finished = Signal(str, str)                  # cesta k instalátoru, chyba ("" = v pořádku)

    @classmethod
    def get(cls):
        qapp = QApplication.instance()
        if getattr(qapp, "_updater", None) is None:
            qapp._updater = cls(qapp)
        return qapp._updater

    def __init__(self, parent):
        super().__init__(parent)
        self.state = ""              # "" | download | wait (čeká na konec práce) | install
        self.info = None
        self.path = ""
        self.proc = None
        self.dlg = None
        self.note = None
        self.told = False
        self.last = (0, 0, None)
        self._cancel = threading.Event()
        self.progress.connect(self._progress)
        self.finished.connect(self._downloaded)
        self.timer = QTimer(self); self.timer.setInterval(400); self.timer.timeout.connect(self._poll)
        self.idle = 0                # kolikrát po sobě byl program bez práce

    @property
    def running(self):
        return bool(self.state)

    @property
    def main(self):
        return getattr(QApplication.instance(), "_main", None)

    # --- okna
    def _box(self, text, icon=None):
        m = self.main
        box = QMessageBox(QApplication.activeModalWidget() or m)
        box.setWindowTitle(tr("Aktualizace"))
        if icon is None:
            box.setIcon(QMessageBox.Warning)
        else:
            box.setIconPixmap(icon)
        box.setText(text)
        return box

    def _close(self, name):
        w = getattr(self, name); setattr(self, name, None)
        if w is not None:
            try:
                w.close()
            except RuntimeError:
                pass                 # okno už zaniklo spolu se svým rodičem

    def show(self):
        """Ukáže průběh stahování, i když ho uživatel předtím schoval."""
        if self.state == "wait":
            self._tell_wait(); return
        self._close("dlg")
        m = self.main
        self.dlg = DownloadDialog(self, m, QApplication.activeModalWidget() or m)
        self._refresh()
        self.dlg.show()

    def _refresh(self):
        if self.dlg is not None:
            try:
                self.dlg.show_state(self.info["latest"], *self.last, self.state == "install")
            except RuntimeError:
                self.dlg = None

    def _reset(self):
        self.timer.stop()
        self.state = ""; self.proc = None
        self._close("dlg"); self._close("note")

    # --- stahování
    def start(self, info):
        self.info, self.state = info, "download"
        self.last, self.told, self.path = (0, info.get("size") or 0, None), False, ""
        self._cancel = stop = threading.Event()

        def job():
            try:
                path, err = updates.download(info, self.progress.emit, stop.is_set), ""
            except updates.Cancelled:
                return
            except Exception as e:
                path, err = "", str(e) or type(e).__name__
            if not stop.is_set():
                self.finished.emit(path, err)
        threading.Thread(target=job, daemon=True).start()
        self.show()

    def cancel(self):
        if self.state == "download":
            self._cancel.set()
            self._reset()

    def _progress(self, got, total, left):
        if self.state == "download":
            self.last = (got, total, left)
            self._refresh()

    def _downloaded(self, path, err):
        if self.state != "download":
            return
        if err:
            self._failed(tr("Novou verzi se nepodařilo stáhnout.\nZkontrolujte připojení k internetu. "
                            "Nainstalovaná verze {cur} zůstala beze změny.", cur=self.main.version))
            return
        self.path = path
        self._close("dlg")
        if self._work():
            self.state = "wait"; self.idle = 0
            self._tell_wait()
            self.timer.start()
        else:
            self._install()

    def _failed(self, text):
        self._reset()
        box = self._box(text)
        again = box.addButton(tr("Zkusit znovu"), QMessageBox.AcceptRole)
        box.addButton(tr("Zavřít"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is again and not self.running:
            self.start(self.info)

    # --- čekání na konec práce
    def _work(self):
        """Co právě běží: rec / rm / cd / other, nebo "" když nic."""
        m = self.main
        busy = m._tab_busy
        if m.rec.rec or busy.get("rec"):
            return "rec"
        if busy.get("rm"):
            return "rm"
        if m.cd.burning:
            return "cd"
        return "other" if any(busy.values()) else ""

    def _tell_wait(self):
        self._close("note")
        why = {"rec": tr("Právě probíhá záznam, proto se nainstaluje až po jeho skončení."),
               "rm": tr("Právě probíhá remastering, proto se nainstaluje až po jeho skončení."),
               "cd": tr("Právě probíhá vypalování, proto se nainstaluje až po jeho skončení."),
               }.get(self._work(), tr("Program právě pracuje, proto se nainstaluje, až práce skončí."))
        self.note = self._box(tr("Nová verze {v} je stažená a připravená.", v=self.info["latest"]) + "\n" + why,
                              self.main.new_badge_pixmap())
        self.note.addButton("OK", QMessageBox.AcceptRole)
        self.note.setModal(False)
        self.note.show()

    def _poll(self):
        if self.state == "wait":
            # po záznamu se může počítač vypínat a práce na sebe může navazovat – chvíli počkat
            blocked = self._work() or self.main.rec.shutdown.isChecked() or QApplication.activeModalWidget() is not None
            self.idle = 0 if blocked else self.idle + 1
            if self.idle >= 8:
                self._install()
        elif self.state == "install":
            if self.proc.poll() is not None:             # instalátor skončil dřív, než si řekl o zavření programu
                self._not_allowed()
            elif updates.install_started(self.path) and not self._work():
                self._quit()

    # --- instalace
    def _install(self):
        self.timer.stop(); self._close("note")
        self.state = "install"
        self.last = (1, 1, None)
        try:
            self.proc = updates.install(self.path, i18n.LANG, os.path.join(crashlog.log_dir(), "aktualizace.txt"))
        except OSError:                                  # spuštění zakázal systém (např. Smart App Control)
            self._not_allowed(); return
        self.show()
        self.timer.start()

    def _not_allowed(self):
        self._failed(tr("Novou verzi se nepodařilo nainstalovat, protože to Windows nepovolil.\n"
                        "Nainstalovaná verze {cur} zůstala beze změny.", cur=self.main.version))

    def _quit(self):
        """Instalátor má oprávnění a čeká, až se program zavře."""
        self.timer.stop(); self._close("dlg")
        m = self.main
        m.settings.setValue("upd/from", m.version); m.settings.sync()
        m.save_state()
        m._quitting = True
        m.close()

    def after_start(self):
        """První spuštění po aktualizaci: potvrdit novou verzi."""
        m = self.main
        if m is None:
            return
        # instalátor hned po spuštění nové verze ještě dobíhá, stažený soubor proto smazat až za chvíli
        QTimer.singleShot(30000, lambda: self.running or threading.Thread(target=updates.clean, daemon=True).start())
        old = m.settings.value("upd/from", "")
        if self.running or not old:
            return
        m.settings.remove("upd/from")
        if updates._ver(m.version) <= updates._ver(old):
            return
        box = self._box(tr("Re-Master byl aktualizován na verzi {v}.\nNastavení a seznamy skladeb zůstaly zachované.", v=m.version),
                        m.ok_badge_pixmap())
        box.addButton("OK", QMessageBox.AcceptRole)
        news = box.addButton(tr("Zobrazit novinky"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is news:
            self.main.show_settings("Aktualizace")
