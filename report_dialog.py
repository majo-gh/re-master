# SPDX-License-Identifier: GPL-3.0-or-later
"""Menu → Odeslat hlášení o chybě…: krátký formulář, ke kterému se samy přiloží uložené protokoly."""
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout)

from core import i18n, report
from core.i18n import tr

GREY = "color: #888780;"


class ReportDialog(QDialog):
    sent = Signal(str, str)              # (odkaz na založený záznam, kód chyby)

    def __init__(self, main):
        super().__init__(main)
        import app as ui
        self.ui, self.version = ui, ui.VERSION
        self.setWindowTitle(tr("Odeslat hlášení o chybě"))
        self.setFixedWidth(560)
        tabs = [(name, list(getattr(t.log, "raw", []))) for name, t in
                (("Záznam", main.rec), ("Remastering", main.rm), ("Tagy", main.tag), ("Vypalování", main.cd))]
        self.logs = report.collect(tabs)
        lay = QVBoxLayout(self); lay.setSpacing(6); lay.setContentsMargins(16, 14, 16, 14)

        lay.addWidget(QLabel(tr("Co se stalo?")))
        self.desc = self._edit(tr("Např. Skladby se nahrávají, ale neukládají se do složky."), 100)
        lay.addWidget(self.desc)
        lay.addSpacing(6)
        lay.addWidget(QLabel(tr("Postup, jak chybu vyvolat (nepovinné):")))
        self.steps = self._edit(tr("Např. 1. Zahájím záznam. 2. Ve Spotify spustím album."), 70)
        lay.addWidget(self.steps)
        lay.addSpacing(6)
        lay.addWidget(QLabel(tr("E-mail pro odpověď (nepovinné):")))
        self.mail = QLineEdit(); self.mail.setMaxLength(120)
        lay.addWidget(self.mail)
        lay.addSpacing(8)
        self.attach = QCheckBox(tr("Přiložit protokoly")); self.attach.setChecked(bool(self.logs))
        self.attach.setEnabled(bool(self.logs))
        self.show_logs = QPushButton(tr("Zobrazit protokoly…")); self.show_logs.setEnabled(bool(self.logs))
        self.show_logs.setAutoDefault(False)     # zvýrazněné je jen Odeslat
        self.show_logs.clicked.connect(self._preview)
        row = QHBoxLayout(); row.addLayout(ui.with_help(self.attach, "report_logs"), 1); row.addWidget(self.show_logs)
        lay.addLayout(row)
        lay.addSpacing(4)
        link = f"<a style='color:{ui.accent()};' href='{report.ISSUES}'>Issues</a>"
        note = QLabel(i18n.no_orphans(tr("Hlášení a protokoly se zveřejní na GitHubu v části {link} bez osobních údajů. E-mail uvidí pouze autor programu.")).replace("{link}", link))
        note.setTextFormat(Qt.RichText); note.setOpenExternalLinks(True)
        note.setWordWrap(True); note.setStyleSheet(GREY)
        note.setMinimumHeight(note.heightForWidth(560 - 32))      # zalomený text jinak ubere místo polím nad ním
        lay.addWidget(note)
        lay.addSpacing(8)
        box = QDialogButtonBox()
        self.go = box.addButton(tr("Odeslat"), QDialogButtonBox.AcceptRole)
        self.no = box.addButton(tr("Zrušit"), QDialogButtonBox.RejectRole)
        self.go.setDefault(True); self.go.setEnabled(False)
        self.state = QLabel(""); self.state.setStyleSheet(GREY)
        row = QHBoxLayout(); row.addWidget(self.state, 1); row.addWidget(box)
        lay.addLayout(row)
        box.accepted.connect(self._send); box.rejected.connect(self.reject)
        self.desc.textChanged.connect(self._check)
        self.sent.connect(self._done)
        self.desc.setFocus()

    def _edit(self, hint, height):
        e = QPlainTextEdit(); e.setPlaceholderText(hint); e.setFixedHeight(height)
        e.setTabChangesFocus(True)
        return e

    def _check(self):
        self.go.setEnabled(len(self.desc.toPlainText().strip()) >= 10)

    def _preview(self):
        """Přesně to, co se odešle – každý protokol na vlastní záložce."""
        d = QDialog(self); d.setWindowTitle(tr("Protokoly k odeslání")); d.resize(760, 520)
        lay = QVBoxLayout(d); tabs = QTabWidget(); tabs.setUsesScrollButtons(True)
        for name, text in self.logs:
            e = QPlainTextEdit(text); e.setReadOnly(True); e.setLineWrapMode(QPlainTextEdit.NoWrap)
            tabs.addTab(e, name.removesuffix(".txt"))
        lay.addWidget(tabs)
        box = QDialogButtonBox(); box.addButton(tr("Zavřít"), QDialogButtonBox.RejectRole); box.rejected.connect(d.reject)
        lay.addWidget(box)
        d.exec()

    def _busy(self, on):
        for w in (self.desc, self.steps, self.mail):
            w.setReadOnly(on)
        self.attach.setEnabled(not on and bool(self.logs))
        self.go.setEnabled(not on); self.no.setEnabled(not on)
        self.state.setText(tr("Odesílám hlášení…") if on else "")

    def reject(self):
        if self.no.isEnabled():                  # během odesílání se okno nezavírá
            super().reject()

    def _send(self):
        self._busy(True)
        args = dict(description=self.desc.toPlainText().strip()[:5000], steps=self.steps.toPlainText().strip()[:3000],
                    email=self.mail.text(), logs=self.logs if self.attach.isChecked() else [],
                    version=self.version, lang=i18n.LANG)

        def job():
            try:
                res = (report.send(**args), "")
            except report.ReportError as e:
                res = ("", e.code)
            except Exception:  # noqa: BLE001
                res = ("", "failed")
            try:
                self.sent.emit(*res)
            except RuntimeError:                 # program se mezitím ukončil
                pass
        threading.Thread(target=job, daemon=True).start()

    def _done(self, link, error):
        self._busy(False)
        if error:
            QMessageBox.warning(self, self.windowTitle(),
                                tr("Dnes už bylo odesláno příliš mnoho hlášení.\nZkuste to prosím později.") if error == "limit" else
                                tr("Hlášení se nepodařilo odeslat.\nZkontrolujte připojení k internetu a zkuste to znovu. Vyplněný text zůstane zachovaný."))
            return
        box = QMessageBox(QMessageBox.Information, self.windowTitle(), tr("Děkujeme, hlášení bylo odesláno."), QMessageBox.Ok, self)
        box.setTextFormat(Qt.RichText)
        box.setInformativeText(f"<a style='color:{self.ui.accent()};' href='{link}'>{tr('Zobrazit hlášení na GitHubu')}</a>")
        box.exec()
        self.accept()
