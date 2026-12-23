# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog Nastavení: vzhled, jazyk, zdroj záznamu, vypalovací nástroj a zvuková oznámení."""
import os

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (QCheckBox, QComboBox, QLineEdit, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox, QTabWidget,
                               QHBoxLayout, QLabel, QPushButton, QRadioButton, QSlider, QVBoxLayout, QWidget)

from core.i18n import tr
from core import sounds

CUSTOM = "__custom__"


def sub_tabs(*pages):
    """Podzáložky uvnitř záložky Nastavení – vypadají jinak než hlavní záložky (zaoblená tlačítka)."""
    tw = QTabWidget(); tw.setProperty("sub", True)
    for w, name in pages:
        tw.addTab(w, name)
    return tw


class SettingsDialog(QDialog):
    apps_found = Signal(list)            # aplikace, které přehrávají zvuk (zjištěné na pozadí)

    def __init__(self, main):
        super().__init__(main)
        self.main, self.s = main, main.settings
        self.setWindowTitle(tr("Nastavení"))
        self.setMinimumWidth(640)
        lay = QVBoxLayout(self)
        from PySide6.QtWidgets import QTabWidget
        self.tabs = QTabWidget()
        import sys as _sys
        _ui = _sys.modules[type(main).__module__]
        self.tabs.setTabBar(_ui.SideTabBar())
        lay.addWidget(self.tabs)

        # --- vzhled a jazyk
        import sys
        ui = sys.modules[type(main).__module__]   # pomocné funkce hlavního okna (nápověda s otazníkem)
        g = QWidget(); f = QFormLayout(g); title = tr("Vzhled a chování")
        self.dark = QRadioButton(tr("Tmavý")); self.gray = QRadioButton(tr("Šedý")); self.light = QRadioButton(tr("Světlý"))
        {"dark": self.dark, "gray": self.gray}.get(main.theme, self.light).setChecked(True)
        row = QHBoxLayout(); row.addWidget(self.dark); row.addWidget(self.gray); row.addWidget(self.light); row.addStretch(1)
        f.addRow(tr("Režim zobrazení:"), row)
        # barevný motiv (barva zvýraznění a animací)
        from PySide6.QtGui import QPixmap, QPainter, QIcon, QColor
        from banner import ui_accent
        self.accent = QComboBox(); self.accent.setFixedWidth(160)
        for key, name in (("green", tr("Zelená")), ("orange", tr("Oranžová")), ("blue", tr("Modrá")),
                          ("purple", tr("Fialová")), ("salmon", tr("Lososová")), ("brown", tr("Hnědá"))):
            pm = QPixmap(28, 28); pm.fill(Qt.transparent)
            p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen)
            p.setBrush(QColor(ui_accent("light", key))); p.drawRoundedRect(3, 3, 22, 22, 6, 6); p.end()
            pm.setDevicePixelRatio(2)
            self.accent.addItem(QIcon(pm), name, key)
        self.accent.setCurrentIndex(max(0, self.accent.findData(getattr(main, "accent_name", "green"))))
        f.addRow(tr("Barva:"), self.accent)
        from core.i18n import LANGS
        self.lang = QComboBox()
        for code, name in LANGS:
            self.lang.addItem(name, code)
        self.lang.setCurrentIndex(max(0, self.lang.findData(main.lang))); self.lang.setFixedWidth(160)
        f.addRow(tr("Jazyk:"), self.lang)
        self.meter_h = QRadioButton(tr("Vodorovná")); self.meter_l = QRadioButton(tr("Svislá vlevo"))
        self.meter_v = QRadioButton(tr("Svislá vpravo"))
        {"horizontal": self.meter_h, "left": self.meter_l}.get(self.s.value("rec/meter", "horizontal"), self.meter_v).setChecked(True)
        mrow = QHBoxLayout(); mrow.addWidget(self.meter_h); mrow.addWidget(self.meter_l); mrow.addWidget(self.meter_v)
        mrow.addWidget(ui.help_button("meter_pos")); mrow.addStretch(1)
        from PySide6.QtWidgets import QButtonGroup
        self._meter_grp = QButtonGroup(self)
        for b in (self.meter_h, self.meter_l, self.meter_v):
            self._meter_grp.addButton(b)
        self.hide_banner = QCheckBox(tr("Skrýt záhlaví s animací"))
        self.hide_banner.setChecked(self.s.value("ui/hide_banner", "false") == "true")
        f.addRow("", self.hide_banner)
        self.hide_logs = QCheckBox(tr("Nezobrazovat protokoly"))
        self.hide_logs.setChecked(self.s.value("ui/hide_logs", "false") == "true")
        f.addRow("", ui.with_help(self.hide_logs, "hide_logs"))
        self.tray = QCheckBox(tr("Při zavření minimalizovat do oznamovací oblasti"))
        self.tray.setChecked(self.s.value("ui/tray", "false") == "true")
        f.addRow("", ui.with_help(self.tray, "tray"))
        self.no_help = QCheckBox(tr("Nezobrazovat kontextovou nápovědu"))
        self.no_help.setChecked(self.s.value("ui/no_help", "false") == "true")
        f.addRow("", ui.with_help(self.no_help, "no_help"))
        # --- samostatná oblast: volby týkající se záložek
        tg = QWidget(); tf = QFormLayout(tg); tf.setContentsMargins(12, 12, 12, 12)
        self.tabs_top = QRadioButton(tr("Nahoře")); self.tabs_bottom = QRadioButton(tr("Dole"))
        self.tabs_left = QRadioButton(tr("Vlevo"))
        {"left": self.tabs_left, "bottom": self.tabs_bottom}.get(self.s.value("ui/tabs_pos", "top"), self.tabs_top).setChecked(True)
        self.icons_only = QCheckBox(tr("Jen ikony"))
        self.icons_only.setChecked(self.s.value("ui/icons_only", "false") == "true")
        trow = QHBoxLayout(); trow.addWidget(self.tabs_top); trow.addWidget(self.tabs_bottom); trow.addWidget(self.tabs_left); trow.addSpacing(18)
        trow.addLayout(ui.with_help(self.icons_only, "icons_only")); trow.addStretch(1)
        tf.addRow(tr("Zobrazení:"), trow)
        self.remember = QCheckBox(tr("Pamatovat si přidané soubory v záložkách"))
        self.remember.setChecked(self.s.value("ui/remember_files", "true") == "true")
        tf.addRow("", ui.with_help(self.remember, "remember"))
        self.header_sort = QCheckBox(tr("Vypnout řazení sloupců"))
        self.header_sort.setChecked(self.s.value("ui/header_sort", "true") != "true")
        tf.addRow("", ui.with_help(self.header_sort, "header_sort"))
        self.chain = QCheckBox(tr("Přidávat zpracované soubory do dalších záložek"))
        self.chain.setChecked(self.s.value("flow/chain", "true") == "true")
        tf.addRow("", ui.with_help(self.chain, "chain"))
        self.rec_all = QCheckBox(tr("Přidávat nahrané soubory do dalších záložek"))
        self.rec_all.setChecked(self.s.value("flow/rec_all", "false") == "true")
        tf.addRow("", ui.with_help(self.rec_all, "rec_all"))
        self.sync_tabs = QCheckBox(tr("Synchronizovat záložky"))
        self.sync_tabs.setChecked(self.s.value("flow/sync", "false") == "true")
        tf.addRow("", ui.with_help(self.sync_tabs, "sync_tabs"))
        # --- samostatná oblast: úroveň záznamu
        lg = QWidget(); lf = QFormLayout(lg); lf.setContentsMargins(12, 12, 12, 12)
        lf.addRow(tr("Pozice:"), mrow)
        # vzhled ukazatele (náhled v nabídce) a indikace přebuzení
        self.meter_style = QComboBox(); self.meter_style.setIconSize(QSize(96, 16))
        for key, name in ui.METER_STYLES:
            self.meter_style.addItem(ui.meter_preview(key), "  " + tr(name), key)
        self.meter_style.setCurrentIndex(max(0, self.meter_style.findData(self.s.value("rec/meter_style", "big"))))
        srow2 = QHBoxLayout(); srow2.addWidget(self.meter_style); srow2.addWidget(ui.help_button("meter_style")); srow2.addStretch(1)
        lf.addRow(tr("Vzhled:"), srow2)
        self.meter_clip = QCheckBox(tr("Indikovat přebuzení"))
        self.meter_clip.setChecked(self.s.value("rec/meter_clip", "false") == "true")
        lf.addRow("", ui.with_help(self.meter_clip, "meter_clip"))
        # --- samostatná oblast: miniaplikace na ploše
        mg = QWidget(); mf = QFormLayout(mg); mf.setContentsMargins(12, 12, 12, 12)
        self.w_min = QCheckBox(tr("Při minimalizaci zobrazit miniaplikaci"))
        self.w_min.setChecked(self.s.value("widget/on_min", "false") == "true")
        mf.addRow("", ui.with_help(self.w_min, "widget"))
        self.w_close = QCheckBox(tr("Při zavření zobrazit miniaplikaci"))
        self.w_close.setChecked(self.s.value("widget/on_close", "false") == "true")
        mf.addRow("", ui.with_help(self.w_close, "widget_close"))
        self.w_close.setEnabled(self.tray.isChecked())      # jen se zapnutou minimalizací do oznamovací oblasti
        self.tray.toggled.connect(self.w_close.setEnabled)
        self.w_full = QRadioButton(tr("S popisem")); self.w_compact = QRadioButton(tr("Kompaktní"))
        (self.w_compact if self.s.value("widget/compact", "false") == "true" else self.w_full).setChecked(True)
        wrow = QHBoxLayout(); wrow.addWidget(self.w_full); wrow.addWidget(self.w_compact); wrow.addStretch(1)
        mf.addRow(tr("Vzhled:"), wrow)
        self.w_op = QSlider(Qt.Horizontal); self.w_op.setRange(0, 70); self.w_op.setSingleStep(5); self.w_op.setPageStep(10)
        self.w_op.setFixedWidth(200)
        self.w_op.setValue(int(self.s.value("widget/transparency", 0)))
        self.w_op_lbl = QLabel(); self.w_op_lbl.setMinimumWidth(40)
        self.w_op.valueChanged.connect(lambda v: self.w_op_lbl.setText(f"{v} %"))
        self.w_op_lbl.setText(f"{self.w_op.value()} %")
        orow = QHBoxLayout(); orow.addWidget(self.w_op); orow.addWidget(self.w_op_lbl); orow.addStretch(1)
        mf.addRow(tr("Průhlednost:"), orow)
        self.w_top = QCheckBox(tr("Zobrazit navrchu"))
        self.w_top.setChecked(self.s.value("widget/top", "true") == "true")
        mf.addRow("", ui.with_help(self.w_top, "widget_top"))
        # --- samostatná oblast: přehrávač
        pg = QWidget(); pf = QFormLayout(pg); pf.setContentsMargins(12, 12, 12, 12)
        from PySide6.QtWidgets import QSpinBox
        self.clip_s = QSpinBox(); self.clip_s.setRange(1, 10); self.clip_s.setSuffix(" s"); self.clip_s.setFixedWidth(90)
        self.clip_s.setValue(int(self.s.value("player/clip_s", 6)))
        crow = QHBoxLayout(); crow.addWidget(self.clip_s); crow.addWidget(ui.help_button("player_clip")); crow.addStretch(1)
        pf.addRow(tr("Opakované přehrávání:"), crow)
        self.ver_keep = QCheckBox(tr("Pamatovat si volbu Původní / Remasterovaná"))
        self.ver_keep.setChecked(self.s.value("player/version_keep", "true") == "true")
        pf.addRow("", ui.with_help(self.ver_keep, "player_version"))
        # Záložky, Úroveň záznamu, Miniaplikace a Přehrávač na vlastních podzáložkách – dialog je nižší
        self.ui_tabs = sub_tabs((tg, tr("Záložky")), (lg, tr("Úroveň záznamu")), (mg, tr("Miniaplikace")), (pg, tr("Přehrávač")))
        sp = QWidget(); sp.setFixedHeight(10); f.addRow(sp)       # malá mezera nad podzáložkami
        f.addRow(self.ui_tabs)
        self._page(g, title)

        # --- záznam
        g = QWidget(); f = QFormLayout(g); title = tr("Záznam")
        from core.process_loopback import supported
        self.source = QComboBox()
        self.source.addItem(tr("Jen aplikace Spotify"), "spotify")
        self.source.addItem(tr("Jen vybraná aplikace"), "app")
        self.source.addItem(tr("Veškeré zvuky z počítače"), "system")
        src = self.s.value("rec/source", "spotify")
        if not supported():
            self.source.model().item(0).setEnabled(False)
            self.source.model().item(1).setEnabled(False)
            self.source.setCurrentIndex(2)
        else:
            self.source.setCurrentIndex(max(0, self.source.findData(src)))
        f.addRow(tr("Zdroj zvuku:"), self.source)
        self.auto_quiet = QCheckBox(tr("Automaticky ztišit přebuzenou skladbu"))
        self.auto_quiet.setChecked(self.s.value("rec/auto_quiet", "false") == "true")
        self.skip_ads = QCheckBox(tr("Nenahrávat reklamy"))
        self.skip_ads.setChecked(self.s.value("rec/skip_ads", "false") == "true")
        # výběr aplikace (jen pro zdroj „Jen vybraná aplikace“)
        self.app = QComboBox(); self.app.setMinimumWidth(320)
        refresh = QPushButton("⟳"); refresh.setFixedWidth(32); refresh.setToolTip(tr("Obnoví seznam aplikací pro záznam."))
        refresh.clicked.connect(lambda: self.load_apps())
        self.apps_found.connect(self._fill_apps)
        arow = QHBoxLayout(); arow.addWidget(self.app, 1); arow.addWidget(refresh)
        self.app_lbl = QLabel(tr("Aplikace:"))
        f.addRow(self.app_lbl, arow)
        self.app_hint = QLabel(tr("Spusťte přehrávání v aplikaci, ze které chcete nahrávat, a seznam obnovte."))
        self.app_hint.setWordWrap(True); self.app_hint.setStyleSheet("color: #888780;")
        f.addRow("", self.app_hint)
        self.app_widgets = (self.app_lbl, self.app, refresh, self.app_hint)
        self.source.currentIndexChanged.connect(self._source_changed)
        self.load_apps()
        self._source_changed()
        spot = WrapLabel("<p style='margin:0;'>" + tr("<b>Jen aplikace Spotify</b> - nahrává se pouze zvuk z aplikace Spotify, ostatní zvuky z počítače a ostatních aplikací se do záznamu nedostanou. Názvy skladeb se čtou přímo z aplikace Spotify.")
                         + " " + tr("Ve Spotify musí být v části <b>Připojit k zařízení</b> vybraný <b>Tenhle počítač</b>.")
                         + " " + tr("Pokud Spotify hraje na jiném zařízení (např. v telefonu nebo na reproduktoru), nic se nenahraje.") + "</p>")
        spot.setTextFormat(Qt.RichText); spot.setWordWrap(True); spot.setStyleSheet("color: #888780;")
        spot.setObjectName("spotNote")
        # návod, jak nastavit Spotify – pod otazníkem u popisu volby
        from PySide6.QtWidgets import QToolTip
        from PySide6.QtGui import QCursor
        guide = ui.bubble_html(tr(
            "Doporučujeme placený tarif <b>Spotify Premium</b> – je bez reklam a jen v něm lze nastavit nejvyšší kvalitu zvuku. Ve Spotify vypněte <b>Prolínání skladeb</b>, <b>Automix</b> a <b>Normalizaci hlasitosti</b>, kvalitu nastavte na <b>Velmi vysoká</b>. Hlasitost Spotify nastavte na 100 %. Klikněte na <b>Začít nahrávat</b>, pak ve Spotify spusťte album od první skladby. S vybraným zdrojem <b>Jen aplikace Spotify</b> se nenahrají žádné zvuky z jiných aplikací a operačního systému. Se zdrojem <b>Veškeré zvuky z počítače</b> se nahrává vše, co slyšíte.")
            + "<br><br>" + tr("Ve Spotify musí být v části <b>Připojit k zařízení</b> vybraný <b>Tenhle počítač</b>."), 380)
        sh = ui._help_button_class()(); sh.setText("?"); sh.setObjectName("helpBtn"); sh.setFixedSize(22, 22); sh.setAttribute(Qt.WA_Hover)
        sh.setCursor(Qt.WhatsThisCursor); sh.setToolTip(guide)
        sh.clicked.connect(lambda: QToolTip.showText(QCursor.pos(), guide, sh))
        srow = QHBoxLayout(); srow.setSpacing(6); srow.setContentsMargins(0, 0, 0, 4); srow.addWidget(spot, 1); srow.addWidget(sh, 0, Qt.AlignTop)
        f.addRow(srow)
        lines = [tr("<b>Jen vybraná aplikace</b> - nahrává se pouze zvuk z vybrané aplikace (např. Deezer, Apple Music, Tidal nebo webový prohlížeč), ostatní zvuky z počítače se do záznamu nedostanou."),
                 tr("<b>Veškeré zvuky z počítače</b> - nahrává se vše, co v počítači přehrajete. Proto během záznamu nepouštějte jiné zvuky či aplikace."),
                 tr("U voleb <b>Jen vybraná aplikace</b> a <b>Veškeré zvuky z počítače</b> přebírá Re-Master názvy skladeb a rozdělení záznamu na skladby z informací, které přehrávající aplikace posílá do Windows (stejné, jaké vidíte u ovládání hlasitosti).")]
        # možnosti jako samostatné odstavce se svislou mezerou
        html = "".join(f"<p style='margin:0 0 10px 0;'>{l}</p>" for l in lines)
        if not supported():
            html += "<p style='margin:0;'>" + tr("Volby <b>Jen aplikace Spotify</b> a <b>Jen vybraná aplikace</b> jsou dostupné pouze pro operační systém Windows 11.") + "</p>"
        note = WrapLabel(html)
        note.setTextFormat(Qt.RichText)
        note.setWordWrap(True); note.setStyleSheet("color: #888780;")
        f.addRow(note)
        # volby ukládání nahraných skladeb – společná sekce
        sp = QWidget(); sp.setFixedHeight(16); f.addRow(sp)      # mezera nad oblastí Úpravy skladeb
        box = QGroupBox(tr("Úpravy skladeb")); bl = QVBoxLayout(box); bl.setSpacing(6)
        bl.addLayout(ui.with_help(self.auto_quiet, "auto_quiet"))
        bl.addLayout(ui.with_help(self.skip_ads, "skip_ads"))
        link = (f"<a href='https://www.spotify.com/premium/' style='color:{ui.accent()}; text-decoration:underline;'>"
                f"<b>Spotify Premium</b></a>")
        prem = QLabel(tr("Reklamy přerušují album a snižují kvalitu záznamu. Pro nahrávání bez reklam a v nejvyšší kvalitě zvuku doporučujeme {link}.", link=link))
        prem.setTextFormat(Qt.RichText); prem.setWordWrap(True); prem.setOpenExternalLinks(True)
        prem.setToolTip("https://www.spotify.com/premium/")
        prem.setStyleSheet("color: #888780; margin-left: 24px;")
        bl.addWidget(prem)
        f.addRow(box)
        # stejné upozornění jako v okně O aplikaci
        sp = QWidget(); sp.setFixedHeight(6); f.addRow(sp)
        legal = QLabel(tr("Záznam ze streamovacích služeb používejte jen pro soukromou potřebu. Podmínky většiny streamovacích služeb nahrávání nepovolují. Vytvořené záznamy nebo média prosím nešiřte dále."))
        legal.setWordWrap(True); legal.setStyleSheet("color: #888780;")
        f.addRow(legal)
        self._page(g, title)

        # --- remastering: zálohy původních skladeb
        from PySide6.QtWidgets import QSpinBox as _Spin
        from core import backup as _bk
        g = QWidget(); f = QFormLayout(g); title = tr("Remastering")
        self.bk_on = QCheckBox(tr("Zálohovat původní skladby"))
        self.bk_on.setChecked(self.s.value("rm/backup", "false") == "true")
        f.addRow("", ui.with_help(self.bk_on, "backup"))
        self.bk_dir = QLineEdit(main.rm.backup_dir())
        f.addRow(tr("Složka záloh:"), ui.folder_row(self.bk_dir, self, tr("Složka záloh")))
        self.bk_auto = QCheckBox(tr("Automaticky smazat zálohy starší než"))
        self.bk_auto.setChecked(self.s.value("rm/backup_auto", "true") == "true")
        self.bk_days = _Spin(); self.bk_days.setRange(1, 365); self.bk_days.setSuffix(" " + tr("dní")); self.bk_days.setFixedWidth(100)
        self.bk_days.setValue(int(self.s.value("rm/backup_days", 30)))
        self.bk_days.setEnabled(self.bk_auto.isChecked()); self.bk_auto.toggled.connect(self.bk_days.setEnabled)
        brow = QHBoxLayout(); brow.addWidget(self.bk_auto); brow.addWidget(self.bk_days); brow.addStretch(1)
        f.addRow("", brow)
        sp = QWidget(); sp.setFixedHeight(8); f.addRow(sp)
        self.bk_used = QLabel(); self.bk_used.setTextFormat(Qt.RichText)
        self.bk_del = QPushButton(tr("Smazat nyní")); self.bk_del.clicked.connect(self._delete_backups)
        urow = QHBoxLayout(); urow.addWidget(self.bk_used); urow.addWidget(self.bk_del); urow.addStretch(1)
        f.addRow("", urow)
        self._bk = _bk
        self._backup_usage()
        self.bk_dir.textChanged.connect(lambda *_: self._backup_usage())
        from core.i18n import no_orphans
        bnote = QLabel(no_orphans(tr("Remasterovanou skladbu vrátíte do původní podoby v seznamu pravým tlačítkem myši → <b>Vrátit do původní podoby</b>. Jde to jen u skladeb, které mají zálohu.")))
        bnote.setTextFormat(Qt.RichText); bnote.setWordWrap(True); bnote.setStyleSheet("color: #888780;")
        f.addRow(bnote)
        self._page(g, title)

        # --- vypalování
        from core.cdburn import find_cdrdao, find_imgburn
        g = QWidget(); f = QFormLayout(g); title = tr("Vypalování")
        from PySide6.QtWidgets import QToolButton
        self.drive = QComboBox()
        rb = QToolButton(); rb.setText("⟳"); rb.setObjectName("refreshBtn"); rb.setFixedSize(28, 26)
        rb.setToolTip(ui.bubble(tr("Znovu načte mechaniky (např. po připojení externí vypalovačky).")))
        rb.clicked.connect(self.load_drives)
        drow = QHBoxLayout(); drow.addWidget(self.drive, 1); drow.addWidget(rb)
        f.addRow(tr("Mechanika:"), drow)
        self.load_drives()
        self.work = QLineEdit(main.cd.work_dir())
        f.addRow(tr("Pracovní složka:"), ui.folder_row(self.work, self, tr("Pracovní složka pro přípravu souborů k vypálení")))
        wh = QLabel(tr("Sem se před vypálením dočasně ukládají připravené soubory (obraz CD nebo MP3). Potřebuje volné místo zhruba jako obsah disku."))
        wh.setWordWrap(True); wh.setStyleSheet("color: #888780;")
        f.addRow("", wh)
        self.confirm = QCheckBox(tr("Před vypálením zobrazit potvrzení"))
        self.confirm.setChecked(self.s.value("cd/confirm", "true") == "true")
        f.addRow("", ui.with_help(self.confirm, "confirm"))
        self.burn_check = QCheckBox(tr("Před vypálením zkontrolovat skladby"))
        self.burn_check.setChecked(self.s.value("cd/check", "true") == "true")
        f.addRow("", ui.with_help(self.burn_check, "burn_check"))
        self.burner = QComboBox()
        self.burner.addItem(tr("Vestavěný modul (CDRDAO)"), "cdrdao")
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
        gap = QWidget(); gap.setFixedHeight(14); f.addRow(gap)     # odsazení od mechaniky a pracovní složky
        f.addRow(tr("Vypalovat pomocí:"), self.burner)
        desc = QLabel(
            "<b>" + tr("Vestavěný modul (CDRDAO)") + "</b> – " +
            tr("je součástí aplikace. Vypaluje v režimu Disc-At-Once, zapisuje CD-TEXT, umí libovolné mezery mezi skladbami, "
               "test zápisu i kontrolu po vypálení. Průběh vidíte přímo v aplikaci.") + "<br><br>" +
            "<b>" + tr("Externí aplikace ImgBurn") + "</b> – " +
            tr("samostatný program zdarma, který je potřeba nainstalovat. Vypaluje ve vlastním okně podle připraveného obrazu CD. "
               "Hodí se jako záloha, pokud by vestavěný modul s vaší mechanikou nefungoval.") +
            f' <a style="color:{ui.accent()};" href="https://www.imgburn.com/index.php?act=download">' + tr("Stáhnout ImgBurn") + "</a>")
        desc.setTextFormat(Qt.RichText); desc.setOpenExternalLinks(True)
        desc.setWordWrap(True); desc.setStyleSheet("color: #888780;")
        f.addRow(desc)
        self._page(g, title)

        # --- zvuková oznámení
        g = QWidget(); f = QFormLayout(g); title = tr("Zvuková oznámení")
        self.snd = {}
        labels = {"rec_start": tr("Záznam zahájen:"), "rec": tr("Záznam dokončen:"), "rm": tr("Remastering dokončen:"),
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
        self._page(g, title)

        # --- klávesové zkratky
        from core import shortcuts as sc
        g = QWidget(); v = QVBoxLayout(g); title = tr("Klávesové zkratky")
        self.key_edits = {}
        self.key_tabs = sub_tabs()            # Přehrávač / Seznamy skladeb na vlastních záložkách – dialog je nižší
        for grp, name in sc.GROUPS:
            box = QWidget(); f = QFormLayout(box); f.setContentsMargins(12, 12, 12, 12)
            for a, ag, desc, default in sc.ACTIONS:
                if ag != grp:
                    continue
                ed = KeyEdit(sc.key(a)); ed.changed.connect(lambda k, a=a: self._key_set(a, k))
                rst = QPushButton("↺"); rst.setFixedWidth(34)
                rst.setToolTip(tr("Vrátí výchozí klávesovou zkratku: {k}", k=sc.pretty(default)))
                rst.clicked.connect(lambda _=False, a=a: self._key_set(a, sc.DEFAULTS[a]))
                row = QHBoxLayout(); row.addWidget(ed); row.addWidget(rst); row.addStretch(1)
                f.addRow(QLabel(ui.clip_text(tr(desc)) + ":"), row)
                self.key_edits[a] = ed
            self.key_tabs.addTab(box, tr(name))
        v.addWidget(self.key_tabs)
        v.addSpacing(14)                   # tlačítko platí pro obě části, ne jen pro seznamy
        self.key_msg = QLabel(""); self.key_msg.setStyleSheet("color: #F0A04B;"); self.key_msg.hide()
        v.addWidget(self.key_msg)
        ball = QPushButton(tr("Obnovit výchozí klávesy"))
        ball.clicked.connect(lambda: [self._key_set(a, d) for a, d in sc.DEFAULTS.items()])
        row = QHBoxLayout(); row.addWidget(ball); row.addWidget(ui.help_button("shortcuts")); row.addStretch(1)
        v.addLayout(row)
        self._page(g, title)

        # --- aktualizace
        g = QWidget(); f = QFormLayout(g); title = tr("Aktualizace")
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
        # nejdůležitější novinky poslední verze
        from core import changelog
        cv, items = changelog.latest(main.version)
        head = QLabel("<b>" + tr("Novinky ve verzi {v}", v=cv) + "</b>")
        news = QLabel("".join(f"<p style='margin:0 0 4px 0;'>•&nbsp;&nbsp;{tr(s)}</p>" for s in items))
        news.setTextFormat(Qt.RichText); news.setWordWrap(True); news.setStyleSheet("color: #888780;")
        news.setObjectName("newsText"); news.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        # seznam novinek nikdy nezvětší dialog: je v oblasti s posuvníkem, která vyplní zbylé místo stránky
        from PySide6.QtWidgets import QScrollArea, QFrame, QSizePolicy
        class NewsArea(QScrollArea):
            def sizeHint(self):       # výška podle obsahu – když se nevejde, zmenší se a ukáže posuvník
                w = self.widget()
                return QSize(super().sizeHint().width(), w.heightForWidth(max(200, self.viewport().width())) + 2)
        sa = NewsArea(); sa.setWidget(news); sa.setWidgetResizable(True); sa.setFrameShape(QFrame.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sa.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum); sa.setMinimumHeight(60)
        sa.viewport().setAutoFillBackground(False); news.setAutoFillBackground(False)
        allc = QLabel(f'<a style="color:{ui.accent()};" href="https://remasteraudio.com/changelog">' + tr("Kompletní seznam změn") + "</a>")
        allc.setTextFormat(Qt.RichText); allc.setOpenExternalLinks(True); allc.setToolTip("https://remasteraudio.com/changelog")
        page = QWidget(); v = QVBoxLayout(page); v.setContentsMargins(14, 14, 14, 14)
        f.setContentsMargins(0, 0, 0, 0)
        v.addWidget(g); v.addSpacing(10); v.addWidget(head); v.addWidget(sa); v.addWidget(allc); v.addStretch(1)
        self.tabs.addTab(page, title)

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
            if l.wordWrap() and l.objectName() != "newsText":
                l.setMinimumWidth(554 if l.objectName() == "spotNote" else 580)
                if not isinstance(l, WrapLabel):
                    l.setMinimumHeight(l.heightForWidth(l.minimumWidth()))
                # text nahoru: ve širším okně má méně řádků a zbylé místo nesmí vzniknout nad ním (mezera mezi odstavci)
                l.setAlignment((l.alignment() & Qt.AlignHorizontal_Mask) | Qt.AlignTop)
        # jedna pevná velikost pro všechny záložky (podle nejvyšší), přepínání záložek velikost okna nemění
        self.adjustSize()
        tb = self.tabs.tabBar()       # záložky se musí vejít vedle sebe (bez šipek na posun)
        need = sum(tb.tabSizeHint(i).width() for i in range(tb.count())) + 60
        self.resize(max(self.width(), need), self.height())

    def showEvent(self, e):
        import sys as _sys
        _ui = _sys.modules[type(self.main).__module__]
        _ui.tab_layout(self.tabs, self.s.value("ui/tabs_pos", "top") == "left", self.main.theme)
        super().showEvent(e)

    def load_drives(self):
        from core.drives import list_drives
        cur = self.drive.currentData() or self.s.value("cd/drive", "") or self.main.cd.drive.currentData()
        self.drive.clear()
        drives = list_drives()
        for dv in drives:
            self.drive.addItem(dv["label"], dv["letter"])
        if not drives:
            self.drive.addItem(tr("(mechanika nenalezena)"), "")
        i = self.drive.findData(cur) if cur else -1
        self.drive.setCurrentIndex(max(i, 0))

    def _backup_usage(self):
        n, size = self._bk.usage(self.bk_dir.text().strip())
        self.bk_used.setText(tr("Zálohy teď zabírají <b>{size}</b> ({n} skladeb).", size=self._bk.fmt_size(size), n=n) if n
                             else tr("Zatím nejsou žádné zálohy."))
        self.bk_del.setEnabled(bool(n))

    def _delete_backups(self):
        from PySide6.QtWidgets import QMessageBox
        folder = self.bk_dir.text().strip()
        n, size = self._bk.usage(folder)
        if not n:
            return
        q = (tr("Smazat všechny zálohy původních skladeb ({size}, {n} skladeb)?", size=self._bk.fmt_size(size), n=n) + "\n"
             + tr("Remasterované skladby pak už nepůjde vrátit do původní podoby."))
        if QMessageBox.question(self, tr("Smazat zálohy"), q) != QMessageBox.Yes:
            return
        self._bk.delete_backups(folder)
        self._backup_usage()

    def _page(self, w, title):
        """Jedna záložka nastavení: obsah nahoře, zbytek volný."""
        page = QWidget(); v = QVBoxLayout(page); v.setContentsMargins(14, 14, 14, 14)
        w.layout().setContentsMargins(0, 0, 0, 0)
        v.addWidget(w); v.addStretch(1)
        self.tabs.addTab(page, title)

    def _key_set(self, action, k):
        """Nová klávesa akce; klávesu, kterou už ve stejné skupině používá jiná akce, nepřijme."""
        from core import shortcuts as sc
        grp = next(g for a, g, _, _ in sc.ACTIONS if a == action)
        other = next((a for a, g, _, _ in sc.ACTIONS
                      if g == grp and a != action and k and self.key_edits[a].key == k), None)
        if grp == sc.REC and k and not (("Ctrl+" in k or "Alt+" in k or "Meta+" in k)
                                        or k.split("+")[-1] in {f"F{i}" for i in range(1, 25)}):
            # globální zkratka záznamu: samotné písmeno by překáželo při psaní v jiných aplikacích
            self.key_msg.setText(tr("Pro záznam použijte klávesu s Ctrl nebo Alt (nebo F1–F12), aby nepřekážela při psaní v jiných aplikacích."))
            self.key_msg.show()
            self.key_edits[action].set_key(self.key_edits[action].key)
            return
        if other:
            self.key_msg.setText(tr("Klávesu {k} už používá: {a}. Nastavte jinou klávesu.",
                                    k=sc.pretty(k), a=sc.label(other)))
            self.key_msg.show()
            self.key_edits[action].set_key(self.key_edits[action].key)
            return
        self.key_msg.hide()
        self.key_edits[action].set_key(k)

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

    def load_apps(self):
        """Seznam aplikací, které právě přehrávají zvuk. Dotaz do Windows běží na pozadí: z vlákna okna
        ho Windows odmítají a otevření Nastavení by na něj čekalo."""
        import threading
        from core.audio_apps import list_apps, pretty
        if not self.app.count():             # do načtení seznamu je vybraná naposledy zvolená aplikace
            cur = self.s.value("rec/app", "Spotify.exe")
            self.app.addItem(pretty(cur), cur)

        def job():
            apps = list_apps()
            try:
                self.apps_found.emit(apps)
            except RuntimeError:             # dialog se mezitím zavřel
                pass
        threading.Thread(target=job, daemon=True).start()

    def _fill_apps(self, apps):
        """Naposledy zvolená aplikace zůstane v seznamu, i když teď nehraje."""
        from core.audio_apps import pretty
        cur = self.app.currentData() or self.s.value("rec/app", "Spotify.exe")
        self.app.clear()
        for a in apps:
            label = a["name"] + (f"   —   {a['title']}" if a.get("title") else "")
            self.app.addItem(label, a["exe"])
        # naposledy zvolená aplikace, která teď nehraje – jen když ji seznam už nemá (i pod jiným názvem programu,
        # např. Spotify z Microsoft Store), jinak by tam byla dvakrát: „Spotify – skladba“ i „Spotify (právě nehraje)“
        same = next((a["exe"] for a in apps if a["exe"].lower() == cur.lower() or a["name"] == pretty(cur)), None) if cur else None
        if cur and same is None:
            self.app.addItem(tr("{name} (právě nehraje)", name=pretty(cur)), cur)
        elif same:
            cur = same
        i = self.app.findData(cur)
        self.app.setCurrentIndex(max(0, i))

    def _source_changed(self, *_):
        on = self.source.currentData() == "app"
        for w in self.app_widgets:
            w.setVisible(on)

    def save(self):
        self.s.setValue("rec/source", self.source.currentData())
        from core import shortcuts as sc
        sc.set_keys({a: ed.key for a, ed in self.key_edits.items()})
        self.s.setValue("rec/auto_quiet", "true" if self.auto_quiet.isChecked() else "false")
        self.s.setValue("rec/skip_ads", "true" if self.skip_ads.isChecked() else "false")
        self.s.setValue("rec/meter", "horizontal" if self.meter_h.isChecked() else "left" if self.meter_l.isChecked() else "vertical")
        if self.app.currentData():
            self.s.setValue("rec/app", self.app.currentData())
        self.s.setValue("cd/burner", self.burner.currentData())
        if self.drive.currentData():
            self.s.setValue("cd/drive", self.drive.currentData())
        if self.work.text().strip():
            self.s.setValue("cd/work", self.work.text().strip())
        self.s.setValue("cd/confirm", "true" if self.confirm.isChecked() else "false")
        self.s.setValue("cd/check", "true" if self.burn_check.isChecked() else "false")
        self.s.setValue("upd/days", self.upd.currentData())
        self.s.setValue("ui/hide_banner", "true" if self.hide_banner.isChecked() else "false")
        self.s.setValue("flow/chain", "true" if self.chain.isChecked() else "false")
        self.s.setValue("flow/rec_all", "true" if self.rec_all.isChecked() else "false")
        self.s.setValue("flow/sync", "true" if self.sync_tabs.isChecked() else "false")
        self.s.setValue("rm/backup", "true" if self.bk_on.isChecked() else "false")
        if self.bk_dir.text().strip():
            self.s.setValue("rm/backup_dir", self.bk_dir.text().strip())
        self.s.setValue("rm/backup_auto", "true" if self.bk_auto.isChecked() else "false")
        self.s.setValue("rm/backup_days", self.bk_days.value())
        self.s.setValue("ui/tray", "true" if self.tray.isChecked() else "false")
        self.s.setValue("ui/hide_logs", "true" if self.hide_logs.isChecked() else "false")
        self.s.setValue("ui/tabs_pos", "left" if self.tabs_left.isChecked() else "bottom" if self.tabs_bottom.isChecked() else "top")
        self.s.setValue("ui/icons_only", "true" if self.icons_only.isChecked() else "false")
        self.s.setValue("widget/on_min", "true" if self.w_min.isChecked() else "false")
        self.s.setValue("widget/compact", "true" if self.w_compact.isChecked() else "false")
        self.s.setValue("widget/transparency", self.w_op.value())
        self.s.setValue("widget/top", "true" if self.w_top.isChecked() else "false")
        self.s.setValue("widget/on_close", "true" if self.w_close.isChecked() else "false")
        self.s.setValue("rec/meter_style", self.meter_style.currentData())
        self.s.setValue("rec/meter_clip", "true" if self.meter_clip.isChecked() else "false")
        self.s.setValue("player/clip_s", self.clip_s.value())
        self.s.setValue("player/version_keep", "true" if self.ver_keep.isChecked() else "false")
        self.s.setValue("ui/header_sort", "false" if self.header_sort.isChecked() else "true")
        self.s.setValue("ui/no_help", "true" if self.no_help.isChecked() else "false")
        self.s.setValue("ui/remember_files", "true" if self.remember.isChecked() else "false")
        for ev, c in self.snd.items():
            self.s.setValue(f"notify/{ev}", c.currentData() if c.currentData() != CUSTOM else "")
        self.s.sync()
        import sys as _sys
        _sys.modules[type(self.main).__module__].refresh_key_tips(self.main)   # klávesy a řazení v textech hned
        self.accept()
        self.main.apply_settings(theme="dark" if self.dark.isChecked() else "gray" if self.gray.isChecked() else "light",
                                 lang=self.lang.currentData(), accent_name=self.accent.currentData())


class WrapLabel(QLabel):
    """Zalomený popisek, jehož výška přesně odpovídá textu při skutečné šířce
    (QLabel u textu s tučným písmem počítal o řádek víc a pod textem zůstávala mezera)."""

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        from PySide6.QtGui import QTextDocument
        doc = QTextDocument(); doc.setDefaultFont(self.font()); doc.setDocumentMargin(0)
        doc.setHtml(self.text()); doc.setTextWidth(w)
        return int(doc.size().height() + 0.99)

    def sizeHint(self):
        sh = super().sizeHint()
        sh.setHeight(self.heightForWidth(self.width() if self.width() > 50 else sh.width()))
        return sh

    def minimumSizeHint(self):
        return self.sizeHint().__class__(super().minimumSizeHint().width(), self.heightForWidth(max(self.width(), 554)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        h = self.heightForWidth(self.width())
        if self.minimumHeight() != h:
            self.setMinimumHeight(h); self.setMaximumHeight(h)


class KeyEdit(QPushButton):
    """Pole pro klávesu: klikněte a stiskněte novou klávesu (i s Shift / Ctrl / Alt)."""
    changed = Signal(str)

    def __init__(self, key):
        super().__init__()
        self.setMinimumWidth(170); self.setCheckable(True)
        self.setToolTip(tr("Klikněte a stiskněte novou klávesu."))
        self.toggled.connect(self._toggled)
        self.set_key(key)

    def set_key(self, key):
        from core import shortcuts as sc
        self.key = key
        self.setChecked(False)
        self.setText(sc.pretty(key))

    def _toggled(self, on):
        if on:
            self.setText(tr("Stiskněte klávesu…"))
            self.grabKeyboard()
        else:
            from core import shortcuts as sc
            self.releaseKeyboard()
            self.setText(sc.pretty(self.key))

    def event(self, e):
        from PySide6.QtCore import QEvent
        if self.isChecked() and e.type() == QEvent.KeyPress:      # i Tab a Esc jsou platné klávesy
            from core import shortcuts as sc
            k = sc.from_event(e)
            if k:
                self.releaseKeyboard()
                self.changed.emit(k)
            return True
        return super().event(e)

    def focusOutEvent(self, e):
        if self.isChecked():
            self.set_key(self.key)             # kliknutí jinam = beze změny
        super().focusOutEvent(e)
