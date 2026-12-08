"""Dialog Nastavení: vzhled, jazyk, zdroj záznamu, vypalovací nástroj a zvuková oznámení."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QPushButton, QRadioButton, QVBoxLayout, QWidget)

from core.i18n import tr
from core import sounds

CUSTOM = "__custom__"


class SettingsDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main, self.s = main, main.settings
        self.setWindowTitle(tr("Nastavení"))
        self.setMinimumWidth(640)
        lay = QVBoxLayout(self)

        # --- vzhled a jazyk
        g = QGroupBox(tr("Vzhled a jazyk")); f = QFormLayout(g)
        self.dark = QRadioButton(tr("Tmavý")); self.gray = QRadioButton(tr("Šedý")); self.light = QRadioButton(tr("Světlý"))
        {"dark": self.dark, "gray": self.gray}.get(main.theme, self.light).setChecked(True)
        row = QHBoxLayout(); row.addWidget(self.dark); row.addWidget(self.gray); row.addWidget(self.light); row.addStretch(1)
        f.addRow(tr("Režim zobrazení:"), row)
        self.lang = QComboBox(); self.lang.addItem("Čeština", "cs"); self.lang.addItem("English", "en")
        self.lang.setCurrentIndex(0 if main.lang == "cs" else 1); self.lang.setFixedWidth(160)
        f.addRow(tr("Jazyk:"), self.lang)
        lay.addWidget(g)

        # --- záznam
        g = QGroupBox(tr("Záznam")); f = QFormLayout(g)
        from core.process_loopback import supported
        self.source = QComboBox()
        self.source.addItem(tr("Jen aplikace Spotify"), "spotify")
        self.source.addItem(tr("Veškeré zvuky z počítače"), "system")
        if not supported():
            self.source.model().item(0).setEnabled(False)
            self.source.setCurrentIndex(1)
        else:
            self.source.setCurrentIndex(0 if self.s.value("rec/source", "spotify") == "spotify" else 1)
        f.addRow(tr("Zdroj zvuku:"), self.source)
        lines = [tr("<b>Jen aplikace Spotify</b> - nahrává se pouze zvuk z aplikace Spotify, ostatní zvuky z počítače a ostatních aplikací se do záznamu nedostanou."),
                 tr("<b>Veškeré zvuky z počítače</b> - nahrává se vše, co v počítači přehrajete. Proto během záznamu nepouštějte jiné zvuky či aplikace.")]
        # obě možnosti jako samostatné odstavce se svislou mezerou
        html = "".join(f"<p style='margin:0 0 10px 0;'>{l}</p>" for l in lines)
        if not supported():
            html += "<p style='margin:0;'>" + tr("Volba <b>Jen aplikace Spotify</b> je dostupná pouze pro operační systém Windows 11.") + "</p>"
        note = QLabel(html)
        note.setTextFormat(Qt.RichText)
        note.setWordWrap(True); note.setStyleSheet("color: #888780;")
        f.addRow(note)
        lay.addWidget(g)

        # --- vypalování
        from core.cdburn import find_cdrdao, find_imgburn
        g = QGroupBox(tr("Vypalování")); f = QFormLayout(g)
        self.burner = QComboBox()
        self.burner.addItem(tr("Vestavěná aplikace (CDRDAO)"), "cdrdao")
        self.burner.addItem(tr("Externí aplikace ImgBurn") + ("" if find_imgburn() else tr(" (není nainstalována)")), "imgburn")
        if not find_cdrdao():
            self.burner.model().item(0).setEnabled(False)
        if not find_imgburn():
            self.burner.model().item(1).setEnabled(False)
        want = self.s.value("cd/burner", "cdrdao")
        i = self.burner.findData(want)
        if i < 0 or not self.burner.model().item(i).isEnabled():
            i = 0 if find_cdrdao() or not find_imgburn() else 1
        self.burner.setCurrentIndex(i)
        f.addRow(tr("Vypalovat pomocí:"), self.burner)
        desc = QLabel(
            "<b>" + tr("Vestavěná aplikace (CDRDAO)") + "</b> – " +
            tr("je součástí Re-Master. Vypaluje v režimu Disc-At-Once, zapisuje CD-TEXT, umí libovolné mezery mezi skladbami, "
               "test zápisu i kontrolu po vypálení. Průběh vidíte přímo v aplikaci.") + "<br><br>" +
            "<b>" + tr("Externí aplikace ImgBurn") + "</b> – " +
            tr("samostatný program zdarma, který je potřeba nainstalovat. Vypaluje ve vlastním okně podle připraveného obrazu CD. "
               "Hodí se jako záloha, pokud by vestavěná aplikace s vaší mechanikou nefungovala.") +
            ' <a style="color:#1D9E75;" href="https://www.imgburn.com/index.php?act=download">' + tr("Stáhnout ImgBurn") + "</a>")
        desc.setTextFormat(Qt.RichText); desc.setOpenExternalLinks(True)
        desc.setWordWrap(True); desc.setStyleSheet("color: #888780;")
        f.addRow(desc)
        lay.addWidget(g)

        # --- zvuková oznámení
        g = QGroupBox(tr("Zvuková oznámení")); f = QFormLayout(g)
        self.snd = {}
        labels = {"rec": tr("Záznam dokončen:"), "rm": tr("Remastering dokončen:"),
                  "cd": tr("Vypalování dokončeno:"), "error": tr("Chyba:")}
        for ev in sounds.EVENTS:
            combo = QComboBox(); combo.setMinimumWidth(260)
            combo.addItem(tr("(bez zvuku)"), "")
            for fn, name in sounds.BUILTIN.items():
                combo.addItem(tr(name), fn)
            combo.addItem(tr("Vlastní zvuk…"), CUSTOM)
            cur = self.s.value(f"notify/{ev}", sounds.DEFAULTS[ev])
            idx = combo.findData(cur)
            if idx < 0 and cur:
                combo.insertItem(combo.count() - 1, os.path.basename(cur), cur); idx = combo.count() - 2
            combo.setCurrentIndex(max(idx, 0))
            combo.activated.connect(lambda _i, c=combo: self._custom(c))
            test = QPushButton("▶"); test.setFixedWidth(34); test.setToolTip(tr("Přehrát"))
            test.clicked.connect(lambda _=False, c=combo: sounds.play(sounds.resolve(c.currentData())))
            row = QHBoxLayout(); row.addWidget(combo, 1); row.addWidget(test)
            f.addRow(labels[ev], row)
            self.snd[ev] = combo
        hint = QLabel(tr("Vlastní zvuk musí být soubor ve formátu WAV."))
        hint.setStyleSheet("color: #888780;")
        f.addRow(hint)
        lay.addWidget(g)

        # --- aktualizace
        g = QGroupBox(tr("Aktualizace")); f = QFormLayout(g)
        self.upd = QComboBox()
        for label, days in ((tr("Každý týden"), 7), (tr("Každý měsíc"), 30), (tr("Nikdy"), 0)):
            self.upd.addItem(label, days)
        self.upd.setCurrentIndex(max(0, self.upd.findData(int(self.s.value("upd/days", 7)))))
        self.upd.setFixedWidth(180)
        bnow = QPushButton(tr("Zkontrolovat nyní"))
        bnow.clicked.connect(lambda: main.check_updates(manual=True))
        row = QHBoxLayout(); row.addWidget(self.upd); row.addWidget(bnow); row.addStretch(1)
        f.addRow(tr("Kontrolovat nové verze:"), row)
        import time
        last = float(self.s.value("upd/last", 0) or 0)
        info = QLabel(tr("Nainstalovaná verze: {v}", v=main.version) + "   ·   " +
                      (tr("Naposledy zkontrolováno: {d}", d=time.strftime("%d.%m.%Y %H:%M", time.localtime(last)))
                       if last else tr("Zatím nezkontrolováno")))
        info.setStyleSheet("color: #888780;")
        f.addRow(info)
        lay.addWidget(g)

        # --- tlačítka
        bb = QDialogButtonBox()
        about = bb.addButton(tr("O aplikaci"), QDialogButtonBox.HelpRole)
        about.clicked.connect(main.show_about)
        bb.addButton(tr("Uložit"), QDialogButtonBox.AcceptRole)
        bb.addButton(tr("Zrušit"), QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.save); bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        from PySide6.QtWidgets import QLayout
        lay.setSizeConstraint(QLayout.SetMinimumSize)
        for l in self.findChildren(QLabel):
            if l.wordWrap():
                l.setMinimumWidth(580)
                l.setMinimumHeight(l.heightForWidth(580))
        self.adjustSize()

    def _custom(self, combo):
        if combo.currentData() != CUSTOM:
            return
        from app import last_dir, remember_dir
        path, _ = QFileDialog.getOpenFileName(self, tr("Vlastní zvuk…"), last_dir("sound"), tr("Zvuk WAV (*.wav)"))
        if path:
            remember_dir("sound", path)
            i = combo.findData(path)
            if i < 0:
                combo.insertItem(combo.count() - 1, os.path.basename(path), path); i = combo.count() - 2
            combo.setCurrentIndex(i)
        else:
            combo.setCurrentIndex(combo.findData(sounds.DEFAULTS.get(next(k for k, v in self.snd.items() if v is combo), "")))

    def save(self):
        self.s.setValue("rec/source", self.source.currentData())
        self.s.setValue("cd/burner", self.burner.currentData())
        self.s.setValue("upd/days", self.upd.currentData())
        for ev, c in self.snd.items():
            self.s.setValue(f"notify/{ev}", c.currentData() if c.currentData() != CUSTOM else "")
        self.accept()
        self.main.apply_settings(theme="dark" if self.dark.isChecked() else "gray" if self.gray.isChecked() else "light", lang=self.lang.currentData())
