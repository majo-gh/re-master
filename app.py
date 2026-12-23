# SPDX-License-Identifier: GPL-3.0-or-later
"""Re-Master – záznam ze streamovacích služeb, remaster, tagy a vypalování audio CD (Windows)."""
import os
import sys
import threading
import traceback

from PySide6.QtCore import QObject, QPoint, Qt, Signal, QSettings, QSize, QRect, QTimer, QUrl, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QFontMetrics, QIcon, QPalette, QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QApplication, QCheckBox, QDialog, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QTabBar, QTabWidget, QVBoxLayout, QWidget, QAbstractItemView, QAbstractSpinBox, QTextEdit,
)

from core.audio_utils import fmt_time
from core.i18n import tr, set_lang, help_text, WARN, no_orphans

VERSION = "2.08"

AUDIO_EXT = (".flac", ".wav", ".mp3", ".ogg", ".m4a", ".aiff", ".aif")


class Bus(QObject):
    """Signály pro bezpečný přenos zpráv z pracovních vláken do GUI."""
    log = Signal(str, str)          # (cílová záložka, text)
    level = Signal(float)
    levels = Signal(float, float)           # špička levého a pravého kanálu (dBFS)
    now = Signal(str)
    progress = Signal(str, int, int, str)
    done = Signal(str)
    busy = Signal(str, bool)
    status = Signal(str, str, object, str)  # (záložka, text, průběh 0..1 nebo None, stav normal/done/error)
    rec_started = Signal(object, str)       # záznam se rozběhl: (Recorder, text chyby nebo "")
    saved = Signal(str)                     # nově nahraná skladba
    recording = Signal(str)                 # právě nahrávaná skladba ("" = žádná)
    alert = Signal(str, str)                # (nadpis, text) – dialog pro uživatele
    media = Signal(object)                  # stav disku v mechanice
    notify = Signal(str)                    # zvukové oznámení (rec/rm/cd/error)
    update = Signal(object)                 # výsledek kontroly nové verze
    remastered = Signal(list)               # hotové remasterované skladby
    loading = Signal(bool)                  # médium v mechanice se načítá (disk v záhlaví se točí)
    capacity = Signal(object)
    to_remaster = Signal(list)              # Vypalování → Remastering: skladby doporučené k remasteringu               # zaplnění vloženého disku (pro záhlaví)
    silence_stop = Signal()                 # záznam má skončit po nastavené délce ticha
    artist_stop = Signal()                  # záznam má skončit – začala skladba jiného interpreta
    deleted = Signal(list)                  # nahrané skladby smazané z disku
    dropped = Signal(list)                  # nahrané skladby odebrané ze seznamu – nepředávat dál
    shutdown = Signal(bool)                 # volba Vypnout počítač po skončení záznamu zapnutá / vypnutá
    rm_track = Signal(str, str, object)     # remastering skladby: (zdroj, working/done/error, výsledek)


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


def parent_dir(d):
    """Nadřazená složka – výběr složky začne tam, kde jsou vedle sebe i ostatní alba."""
    p = os.path.dirname(os.path.normpath(d))
    return p if p and os.path.isdir(p) else d


def folder_start(tab):
    """Kde začne výběr složky: o úroveň výš než naposledy přidané skladby (aby byla vidět i sousední alba)."""
    s = QSettings("Hudebnik", "Hudebnik").value(f"dirs/{tab}_src", "")
    if s and os.path.isdir(s):
        return parent_dir(s)
    return last_dir(f"{tab}_folder")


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
    import html, re
    body = re.sub(r"\*([^*]+)\*", r"<b>\1</b>", html.escape(text))   # *text* = tučně
    body = body.replace("\n", "<br>")                                   # nový řádek / odstavec
    return f"<table width='{width}' cellpadding='2'><tr><td>{body}</td></tr></table>"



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

METER = {"style": "big", "clip": False}     # vzhled ukazatele úrovně a indikace přebuzení (Nastavení → Úroveň záznamu)
METER_STYLES = (("big", "Čtverečkovaný – velký"), ("small", "Čtverečkovaný – malý"), ("rect", "Obdélníkový"),
                ("dot", "Tečkovaný"), ("dash", "Čárkovaný"), ("solid", "Plný"))


def load_meter_prefs(settings):
    METER["style"] = settings.value("rec/meter_style", "big")
    METER["clip"] = settings.value("rec/meter_clip", "false") == "true"


def paint_level(p, rect, db, vertical, pal, style=None, clip=None, over=False):
    """Ukazatel úrovně: rozsvícené prvky v barvě motivu (kolem 0 dBFS světlejší, s indikací přebuzení
    přechod do červené), zhasnuté jen naznačené. rect = celá plocha ukazatele (QRectF).
    Vzhled: big / small = čtverečky, rect = tenké obdélníky, dot = kulaté ledky, dash = tenké čárky, solid = plný pruh.
    over = právě nastalo přebuzení – s indikací přebuzení svítí konec ukazatele červeně."""
    from PySide6.QtGui import QPainterPath, QLinearGradient
    from PySide6.QtCore import QRectF, QPointF
    style = style or METER["style"]
    clip = METER["clip"] if clip is None else clip
    over = over and clip                       # bez indikace přebuzení barva zůstává (jen světlejší konec)
    p.save(); p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath(); path.addRoundedRect(rect, 4, 4)
    p.fillPath(path, pal.color(QPalette.Base)); p.setPen(pal.color(QPalette.Mid)); p.drawPath(path)
    inner = rect.adjusted(3, 3, -3, -3)
    across = inner.width() if vertical else inner.height()
    along = inner.height() if vertical else inner.width()
    frac = max(0.0, min(1.0, (db + 60) / 60))
    off = QColor(pal.color(QPalette.Mid)); off.setAlpha(70)
    acc = QColor(accent())
    col_at = lambda seg_db: (QColor(RED_HOT) if over and seg_db > HOT_DB else
                             acc if seg_db <= HOT_DB else hot_color(seg_db, clip))
    p.setPen(Qt.NoPen)
    if style == "solid":
        # plný pruh: zhasnutá dráha + rozsvícená část s plynulým přechodem barvy u 0 dBFS
        track = QPainterPath(); track.addRoundedRect(inner, 2, 2); p.fillPath(track, off)
        if frac > 0:
            lit = (QRectF(inner.left(), inner.bottom() - along * frac, inner.width(), along * frac) if vertical
                   else QRectF(inner.left(), inner.top(), along * frac, inner.height()))
            a0 = QPointF(inner.left(), inner.bottom()) if vertical else QPointF(inner.left(), inner.top())
            a1 = QPointF(inner.left(), inner.top()) if vertical else QPointF(inner.right(), inner.top())
            g = QLinearGradient(a0, a1)
            for k in range(0, 61, 3):
                g.setColorAt(k / 60, col_at(-60 + k))
            lp = QPainterPath(); lp.addRoundedRect(lit, 2, 2); p.fillPath(lp, g)
        p.restore(); return
    # velikost jednoho prvku podél (sa) a napříč (sc) ukazatele, mezera g
    if style == "small":
        g = 1.5; na = max(1, int(round((across + g) / 5))); sc = (across - g * (na - 1)) / na; sa = sc
    elif style == "rect":
        g = 2.0; na = 1; sc = across; sa = 3.0
    elif style == "dash":
        g = 2.5; na = 1; sc = across; sa = 1.5
    elif style == "dot":
        g = 2.0; na = max(1, int(round((across + g) / 8))); sc = (across - g * (na - 1)) / na; sa = sc
    else:                                               # big – čtverečky kolem 7 px, napříč vyplní celou šířku
        g = 2.0; na = max(1, int(round((across + g) / 9))); sc = (across - g * (na - 1)) / na; sa = sc
    nl = max(1, int((along + g) // (sa + g)))
    oa = (across - (na * (sc + g) - g)) / 2; ol = (along - (nl * (sa + g) - g)) / 2
    lit_n = int(round(frac * nl))
    for j in range(nl):
        seg_db = -60 + 60 * (j + 1) / nl
        p.setBrush(col_at(seg_db) if j < lit_n else off)
        a = ol + j * (sa + g)
        for i in range(na):
            b = oa + i * (sc + g)
            r = (QRectF(inner.left() + b, inner.bottom() - a - sa, sc, sa) if vertical
                 else QRectF(inner.left() + a, inner.top() + b, sa, sc))
            if style == "dot":
                p.drawEllipse(r)
            else:
                p.drawRoundedRect(r, 0.6 if style in ("rect", "dash") else 1, 0.6 if style in ("rect", "dash") else 1)
    p.restore()


def meter_preview(style, w=96, h=16):
    """Malý náhled vzhledu ukazatele pro výběr v Nastavení."""
    from PySide6.QtGui import QPixmap
    from PySide6.QtCore import QRectF
    pm = QPixmap(w * 2, h * 2); pm.setDevicePixelRatio(2); pm.fill(Qt.transparent)
    p = QPainter(pm)
    paint_level(p, QRectF(0.5, 0.5, w - 1, h - 1), -9, False, QApplication.palette(), style, False)
    p.end()
    return QIcon(pm)


class VMeter(QProgressBar):
    """Svislý ukazatel úrovně (dBFS) z čtverečků: plní se zdola, bez číselné hodnoty."""

    def __init__(self, *a):
        super().__init__(*a)
        self.setOrientation(Qt.Vertical)
        super().setTextVisible(False)
        self.setFixedWidth(ProgressBar().sizeHint().height())   # stejná tloušťka jako původní vodorovný ukazatel
        self.setMinimumHeight(110)

    def paintEvent(self, _):
        from PySide6.QtCore import QRectF
        p = QPainter(self)
        paint_level(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.value(), True, self.palette(),
                    over=getattr(self, "over", False))
        p.end()


class HMeter(ProgressBar):
    """Vodorovný ukazatel úrovně z čtverečků; hodnota v dBFS uprostřed na podložce."""

    def paintEvent(self, _):
        from PySide6.QtCore import QRectF
        p = QPainter(self); pal = self.palette()
        paint_level(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.value(), False, pal,
                    over=getattr(self, "over", False))
        if self._show:
            p.setRenderHint(QPainter.Antialiasing)
            txt = self.text(); fm = self.fontMetrics()
            # pevná šířka podložky podle nejdelší možné hodnoty (−60) – s měnící se hodnotou se nerozšiřuje ani nezužuje
            widest = self.format().replace("%v", "-60")
            w = max(fm.horizontalAdvance(widest), fm.horizontalAdvance(txt)) + 14; h = min(self.height() - 4, fm.height() + 2)
            box = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
            p.setPen(Qt.NoPen); p.setBrush(pal.color(QPalette.Base)); p.drawRoundedRect(box, 3, 3)
            p.setPen(pal.color(QPalette.Text)); p.drawText(box, Qt.AlignCenter, txt)
        p.end()


class _SameWidth(QObject):
    """Při každé změně velikosti sloupce tlačítek nastaví stejnou šířku i jinému tlačítku."""

    def __init__(self, target, source):
        super().__init__(source)
        self.target = target

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.Resize and self.target.width() != obj.width():
            self.target.setFixedWidth(obj.width())
        return False


def match_width(target, source):
    """target bude vždy stejně široký jako source (např. sloupec bočních tlačítek)."""
    source.installEventFilter(_SameWidth(target, source))


def bubble_html(text, width=300):
    """Jako bubble(), ale text už obsahuje HTML (např. tučné písmo)."""
    return f"<table width='{width}' cellpadding='2'><tr><td>{text}</td></tr></table>"


def with_keys(text):
    """Do textu nápovědy doplní aktuální klávesy z Nastavení: {up}, {down}, {add}, {remove}, {delete}."""
    if "{" not in text:
        return text
    from core import shortcuts as sc
    for a in ("up", "down", "add", "remove", "delete", "find", "undo"):
        text = text.replace("{" + a + "}", sc.pretty(sc.key(a)))
    return text


def _help_button_class():
    from PySide6.QtWidgets import QToolButton

    class HelpButton(QToolButton):
        """Otazník kreslený jako kolečko s odstupem od okraje – při zvětšení písma ve Windows
        (125 %, 150 %) se kolečko nahoře ani dole neořízne."""
        def paintEvent(self, _):
            from PySide6.QtGui import QPen
            from PySide6.QtCore import QRectF
            p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
            hl = QColor(accent()); hover = self.underMouse()
            r = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
            p.setPen(QPen(hl if hover else self.palette().color(QPalette.Mid), 1))
            p.setBrush(hl if hover else Qt.NoBrush)
            p.drawEllipse(r)
            f = self.font(); f.setBold(True); p.setFont(f)
            p.setPen(QColor("white") if hover else hl)
            p.drawText(self.rect(), Qt.AlignCenter, "?")
            p.end()
    return HelpButton


def help_button(key):
    """Kulatá ikonka s otazníkem; po najetí nebo kliknutí zobrazí doporučení."""
    from PySide6.QtWidgets import QToolTip
    from PySide6.QtGui import QCursor
    b = _help_button_class()()
    b.setText("?")
    b.setObjectName("helpBtn")
    b.setFixedSize(22, 22)
    b.setAttribute(Qt.WA_Hover)
    b.setCursor(Qt.WhatsThisCursor)
    b.setProperty("helpKey", key)
    b.setToolTip(bubble(with_keys(help_text(key))))
    b.clicked.connect(lambda: QToolTip.showText(QCursor.pos(), b.toolTip(), b))
    return b


class _DialogText(QObject):
    """Úprava textu všech dialogů (QMessageBox) těsně před zobrazením:
    * jednopísmenné předložky a spojky (v, k, s, z, o, u, a, i, w) nezůstanou na konci řádku
      (pevná mezera za nimi),
    * dialog je tak široký, aby se první věta vešla na jeden řádek (nejvýš jako dialog Kontrola před vypálením),
      a text má vpravo odstup od okraje – nikdy se neusekne."""
    _inst = None
    MIN, MAX, PAD = 320, 520, 16
    MAXBOX = 612                # celková šířka dialogu Kontrola před vypálením
    _ONE = None

    @classmethod
    def apply(cls):
        if cls._inst is None:
            cls._inst = cls(QApplication.instance())
            QApplication.instance().installEventFilter(cls._inst)

    @classmethod
    def fix(cls, t):
        import re
        if cls._ONE is None:
            cls._ONE = re.compile(r"(^|[\s(„>])([AIKOSUVZWaikosuvzw]) ", re.M)
        return cls._ONE.sub(lambda m: m.group(1) + m.group(2) + "\u00a0", t) if t else t

    @staticmethod
    def paragraphs(t):
        import re
        if "<" in t and ">" in t:
            t = re.sub(r"<br\s*/?>|</p>", "\n", t)
            t = re.sub(r"<[^>]+>", "", t)
        return [p.strip() for p in t.split("\n") if p.strip()]

    @staticmethod
    def first_line(t):
        import re
        rich = "<" in t and ">" in t
        if rich:
            t = re.sub(r"<br\s*/?>|</p>", "\n", t)
            t = re.sub(r"<[^>]+>", "", t)
        t = t.strip().split("\n")[0]
        m = re.search(r"[.?!:](\s|$)", t)
        return t[:m.end()].strip() if m else t

    @staticmethod
    def _size(box, w):
        """Šířka dialogu podle textu; vpravo stejná mezera jako mezi ikonou a textem."""
        try:
            lab = box.findChild(QLabel, "qt_msgbox_label")
            icon = box.findChild(QLabel, "qt_msgboxex_icon_label")
            lay = box.layout()
            if lab is None or lay is None:
                return
            x = lab.geometry().left()
            gap = x - icon.geometry().right() - 1 if icon is not None and icon.isVisible() else lay.contentsMargins().left()
            pad = max(0, gap - lay.contentsMargins().right())     # vpravo stejná mezera jako mezi ikonou a textem
            labs = [lb for lb in (lab, box.findChild(QLabel, "qt_msgbox_informativelabel")) if lb is not None and lb.isVisible()]
            m = lay.contentsMargins(); sp = max(lay.verticalSpacing(), 6)
            w = min(w, _DialogText.MAXBOX - x - pad - m.right())     # nejvýš tak široký jako Kontrola před vypálením
            h = m.top()
            for lb in labs:
                lb.setWordWrap(True); lb.setContentsMargins(0, 0, pad, 0); lb.setMinimumWidth(w + pad)
                h += lb.heightForWidth(w + pad) + sp
            if icon is not None and icon.isVisible():
                h = max(h, m.top() + icon.sizeHint().height() + sp)
            cb = box.checkBox()
            if cb is not None and cb.isVisible():
                h += cb.sizeHint().height() + sp
            bb = box.findChild(QWidget, "qt_msgbox_buttonbox")
            h += sp + (bb.sizeHint().height() if bb is not None else 0) + m.bottom()   # nad tlačítky trochu víc místa
            width = x + w + pad + m.right()
            box.setMinimumSize(0, 0); box.setMaximumSize(16777215, 16777215)
            box.setFixedSize(width, h)
            box.setProperty("wantSize", box.size())
        except RuntimeError:
            pass                                        # dialog už je zavřený

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.LayoutRequest and isinstance(obj, QMessageBox) and obj.property("wantSize") is not None:
            # Qt by tu rozměry spočítalo znovu a vypnulo zalamování řádků – konec delší věty by se uříznul
            obj.layout().activate()
            return True
        if e.type() == QEvent.Resize and isinstance(obj, QMessageBox):
            want = obj.property("wantSize")             # Qt dialog občas zmenší zpět – vrátíme správnou velikost
            if want is not None and e.size() != want:
                QTimer.singleShot(0, lambda o=obj, s=want: o.setFixedSize(s) if o.size() != s else None)
            return False
        if e.type() == QEvent.Show and isinstance(obj, QMessageBox) and not obj.property("textFixed"):
            obj.setProperty("textFixed", True)
            labs = [obj.findChild(QLabel, n) for n in ("qt_msgbox_label", "qt_msgbox_informativelabel")]
            labs = [lb for lb in labs if lb is not None and lb.text()]
            w = self.MIN
            for lb in labs:
                lb.setText(self.fix(lb.text()))
                f = lb.font()
                if lb.objectName() == "qt_msgbox_label" and "<b>" in lb.text()[:4]:
                    f.setBold(True)
                fm = QFontMetrics(f)
                w = max(w, fm.horizontalAdvance(self.first_line(lb.text())) + 6)
                fn = QFont(lb.font()); fn.setBold("<b>" in lb.text())    # tučné části měřit tučně (raději širší)
                for par in self.paragraphs(lb.text()):     # odstavec na jeden řádek, nebo rovnoměrně do více řádků
                    pw = QFontMetrics(fn).horizontalAdvance(par) + 6
                    rows = -(-pw // self.MAX)
                    w = max(w, pw if rows == 1 else pw // rows + 40)
            w = min(w, self.MAX)
            for lb in labs:
                lb.setWordWrap(True); lb.setMinimumWidth(w)
            QTimer.singleShot(0, lambda o=obj, w=w: self._size(o, w))
        return False


class _NoTips(QObject):
    """Volba Nezobrazovat kontextovou nápovědu (Vzhled a chování): popisky po najetí myší se neukazují.
    Otazníky (?) dál fungují – nápověda u nich se ukáže po najetí i kliknutí."""
    _inst = None
    on = False

    @classmethod
    def apply(cls):
        if cls._inst is None:
            cls._inst = cls(QApplication.instance())
            QApplication.instance().installEventFilter(cls._inst)
        cls.on = QSettings("Hudebnik", "Hudebnik").value("ui/no_help", "false") == "true"

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.ToolTip and self._cut_text_tip(obj, e):
            return True
        if self.on and e.type() == QEvent.ToolTip and obj.objectName() != "helpBtn":
            return True
        return False

    @staticmethod
    def _cut_text_tip(obj, e):
        """Seznamy: najetí myší na uříznutý text (nevejde se do sloupce, třeba cesta k souboru)
        ukáže místo nápovědy celý text. Ukazuje se i při vypnuté kontextové nápovědě."""
        from PySide6.QtWidgets import QAbstractItemView, QToolTip
        view = obj.parent() if obj is not None else None
        if not isinstance(view, QAbstractItemView) or obj is not view.viewport():
            return False
        idx = view.indexAt(e.pos())
        text = idx.data(Qt.DisplayRole) if idx.isValid() else None
        if not text or not isinstance(text, str):
            return False
        rect = view.visualRect(idx)
        need = view.fontMetrics().horizontalAdvance(text) + 14          # text + okraje buňky
        if idx.data(Qt.DecorationRole) is not None:
            need += view.iconSize().width() + 6 if view.iconSize().width() > 0 else 22
        if need <= rect.width():
            return False
        full = idx.data(Qt.UserRole)          # u názvů souborů je v datech celá cesta
        if not (isinstance(full, str) and full.endswith(text)):
            full = text
        QToolTip.showText(e.globalPos(), full, obj, rect)
        return True


def with_help(widget, key):
    row = QHBoxLayout()
    row.setSpacing(6)
    row.addWidget(widget)
    row.addWidget(help_button(key))
    row.addStretch(1)
    return row


def side_help(button, key):
    """Tlačítko ve sloupci bočních tlačítek s otazníkem vedle: tlačítko vyplní zbytek šířky sloupce,
    takže všechna taková tlačítka na všech záložkách jsou stejně široká."""
    row = QHBoxLayout()
    row.setSpacing(6)
    row.addWidget(button, 1)
    row.addWidget(help_button(key))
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


def sel_rows(view):
    return sorted({i.row() for i in view.selectedIndexes()})


def path_key(p):
    """Porovnatelná podoba cesty: ve Windows nezáleží na lomítkách ani velikosti písmen."""
    return os.path.normcase(os.path.normpath(p)) if p else p


def _tag_ext():
    from core import tags
    return tags.TAG_EXT


def space_ok(parent, folder, need, title, kind):
    """Kontrola volného místa před záznamem / Remasteringem. Když místa nestačí, upozorní
    a nechá uživatele rozhodnout. Vrací True = pokračovat."""
    import shutil
    from core.backup import fmt_size
    d = os.path.abspath(folder or ".")
    while d and not os.path.isdir(d):
        up = os.path.dirname(d)
        if up == d:
            return True
        d = up
    try:
        free = shutil.disk_usage(d).free
    except OSError:
        return True
    if free >= need:
        return True
    drive = os.path.splitdrive(d)[0] or d
    if kind == "rec":
        text = tr("Na disku {d} zbývá jen {f} volného místa.\nZáznam se nemusí celý uložit. Uvolněte místo nebo zvolte jinou výstupní složku.",
                  d=drive, f=fmt_size(free))
    else:
        text = tr("Na disku {d} zbývá jen {f} volného místa.\nRemastering potřebuje asi {n}. Uvolněte místo nebo zvolte jinou výstupní složku.",
                  d=drive, f=fmt_size(free), n=fmt_size(need))
    box = QMessageBox(QMessageBox.NoIcon, title, tr("Málo místa na disku"), QMessageBox.NoButton, parent)
    box.setIconPixmap(glyph_icon(WARN_COLOR, "!").pixmap(40, 40))      # upozornění oranžově
    box.setInformativeText(text)
    go = box.addButton(tr("Přesto pokračovat"), QMessageBox.AcceptRole)
    box.setDefaultButton(box.addButton(tr("Zrušit"), QMessageBox.RejectRole))
    box.exec()
    return box.clickedButton() is go


def add_checked(page, paths, adder, existing, exts=AUDIO_EXT):
    """Přidání skladeb uživatelem: skladby, které už v seznamu jsou, se znovu nepřidají
    a ukáže se jedno souhrnné upozornění (ne okno za každý soubor)."""
    have = {path_key(p) for p in existing()}
    dup, new, seen = [], [], set()
    for p in paths:
        k = path_key(p)
        if p.lower().endswith(exts) and k in have:
            if k not in seen:
                dup.append(p)
        else:
            new.append(p)
        seen.add(k)
    page.same = []
    adder(new)
    same = {path_key(p) for p in page.same}          # tatáž skladba v jiné podobě (jen Remastering)
    new = [p for p in new if path_key(p) not in same]
    main = page.window()
    if new and hasattr(main, "sync_add"):
        main.sync_add(page, [p for p in new if p.lower().endswith(exts)])     # Synchronizovat záložky
    if dup:
        names = [os.path.basename(p) for p in dup]
        more = len(names) - 8
        lst = "\n".join(names[:8]) + (("\n" + tr("… a další ({n})", n=more)) if more > 0 else "")
        txt = (tr("Skladba {name} už v seznamu je, znovu se nepřidala.", name=names[0]) if len(names) == 1
               else tr("Tyto skladby už v seznamu jsou, znovu se nepřidaly ({n}):", n=len(names)) + "\n" + lst)
        QMessageBox.information(page, tr("Skladba už v seznamu je") if len(names) == 1 else tr("Skladby už v seznamu jsou"), txt)


def file_kinds(paths):
    """Věta do dotazu na smazání: maže se původní skladba, remasterovaná verze, nebo záloha? "" když o ní nic nevíme."""
    from core import backup
    n = dict(orig=0, rm=0, bk=0)
    known = False
    for p in paths:
        k = "rm" if backup.read_mark(p) else "bk" if backup.source_of(p) else "orig"
        n[k] += 1
        known = known or k != "orig" or pair_of(p) is not None
    if not known:
        return ""
    if len(paths) > 1:
        return tr("Původní skladby: {a}, remasterované: {b}, zálohy: {c}.", a=n["orig"], b=n["rm"], c=n["bk"])
    if n["rm"]:
        return (tr("Je to remasterovaná verze, původní skladba na disku zůstane.")
                if backup.original_of(backup.read_mark(paths[0])) else tr("Je to remasterovaná verze a původní skladba už na disku není."))
    if n["bk"]:
        return tr("Je to záloha původní skladby. Bez ní už nemusí jít remasterovaná skladba vrátit do původní podoby.")
    return tr("Je to původní skladba, remasterovaná verze na disku zůstane.")


def trash_files(parent, paths):
    """Po potvrzení přesune soubory do Koše. Vrátí (smazané, nesmazané názvy), nebo None při zrušení."""
    from PySide6.QtCore import QFile
    if not paths:
        return None
    q = (tr("Smazat skladbu z disku?") + "\n" + os.path.splitext(os.path.basename(paths[0]))[0]
         if len(paths) == 1 else tr("Smazat {n} skladeb z disku?", n=len(paths)))
    box = QMessageBox(QMessageBox.Question, tr("Smazat z disku"), q, QMessageBox.Yes | QMessageBox.No, parent)
    kind = file_kinds(paths)
    box.setInformativeText((kind + "\n" if kind else "") + tr("Soubory se přesunou do Koše, odkud je lze obnovit."))
    box.button(QMessageBox.Yes).setText(tr("Smazat")); box.button(QMessageBox.No).setText(tr("Zrušit"))
    box.setDefaultButton(QMessageBox.No)
    if box.exec() != QMessageBox.Yes:
        return None
    PlayerDialog.forget(paths)      # přehrávaný soubor by ve Windows nešel smazat – přehrávač ho nejdřív pustí
    gone, failed = [], []
    for p in paths:
        ok = True
        if os.path.exists(p):
            res = QFile.moveToTrash(p)
            ok = res[0] if isinstance(res, tuple) else bool(res)   # podle verze PySide6 bool nebo (bool, cesta)
        (gone.append(p) if ok else failed.append(os.path.basename(p)))
    if failed:
        QMessageBox.warning(parent, tr("Smazat z disku"),
                            tr("Tyto soubory nelze smazat:\n{files}", files="\n".join(failed)))
    return gone, failed


class ShutdownDialog(QMessageBox):
    """Odpočet 20 s před vypnutím počítače po skončení záznamu; vypnutí lze zrušit."""
    SECONDS = 20

    @classmethod
    def ask(cls, parent, on_cancel=None):
        d = cls(parent)
        if d.exec() == QMessageBox.Cancel:
            if on_cancel:
                on_cancel()
            return False
        main = getattr(QApplication.instance(), "_main", None)
        if main is not None:
            main.save_state()          # před vypnutím uložit seznamy skladeb a protokoly
        power_off()
        return True

    def __init__(self, parent=None):
        super().__init__(QMessageBox.Warning, tr("Vypnout počítač"), "", QMessageBox.Ok | QMessageBox.Cancel, parent)
        self.left = self.SECONDS
        self.setInformativeText(tr("Záznam skončil. Všechny skladby jsou uložené."))
        self.button(QMessageBox.Ok).setText(tr("Vypnout hned"))
        self.button(QMessageBox.Cancel).setText(tr("Zrušit vypnutí"))
        self.setDefaultButton(QMessageBox.Cancel)
        self.setIconPixmap(glyph_icon(WARN_COLOR, "!").pixmap(40, 40))     # upozornění oranžově
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(1000)
        self._text()

    def _text(self):
        self.setText(tr("Počítač se vypne za {n} s.", n=self.left))

    def _tick(self):
        self.left -= 1
        if self.left <= 0:
            self.timer.stop(); self.done(QMessageBox.Ok)
        else:
            self._text()


def power_off():
    """Vypne počítač (Windows)."""
    import subprocess
    if sys.platform == "win32":
        subprocess.Popen(["shutdown", "/s", "/t", "0"], creationflags=0x08000000)   # bez okna konzole


HOT_DB = -6          # od této úrovně ukazatel plynule světlá až po 0 dBFS


RED_HOT = "#D93B2B"   # červená přebuzení (stejná jako vykřičník Přerušit zápis)


def hot_color(db, red=False):
    """Barva ukazatele na dané úrovni: pod HOT_DB barva motivu, k 0 dBFS plynule světlejší –
    s indikací přebuzení (red=True) plynule do červené."""
    c = QColor(accent()); hi = QColor(RED_HOT) if red else c.lighter(175)
    t = max(0.0, min(1.0, (db - HOT_DB) / -HOT_DB))
    return QColor.fromRgbF(c.redF() + (hi.redF() - c.redF()) * t, c.greenF() + (hi.greenF() - c.greenF()) * t,
                           c.blueF() + (hi.blueF() - c.blueF()) * t)


class StereoMeter(QWidget):
    """Ukazatel úrovně pod záložkami vlevo: široký = levý a pravý kanál zvlášť s hodnotami,
    úzký (záložky jen s ikonami) = jeden společný sloupec bez hodnot."""

    def __init__(self):
        super().__init__()
        self.left = self.right = -60.0
        self.wide = True
        self.clip = False          # přebuzení (barva se nemění, světlejší je jen konec kolem 0 dBFS)

    def set_clip(self, on):
        if on != self.clip:
            self.clip = on; self.update()

    def set_wide(self, wide):
        self.wide = wide; self.update()

    def set_levels(self, left, right):
        if (round(left), round(right)) != (round(self.left), round(self.right)):
            self.left, self.right = left, right; self.update()

    def paintEvent(self, _):
        from PySide6.QtCore import QRectF
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette(); fm = self.fontMetrics()
        text = pal.color(QPalette.WindowText)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        unit_h = 0
        if self.wide:                                          # malý nápis jednotky nad hodnotami
            small = QFont(self.font()); small.setPointSizeF(self.font().pointSizeF() * 0.8)
            p.setFont(small); p.setPen(pal.color(QPalette.PlaceholderText))
            unit_h = QFontMetrics(small).height() + 2
            p.drawText(QRectF(r.left(), r.top(), r.width(), unit_h), Qt.AlignCenter, "dBFS")
            p.setFont(self.font())
            r = r.adjusted(0, unit_h, 0, 0)
        top_h = fm.height() + 6 if self.wide else 0           # hodnoty nad sloupci
        bot_h = fm.height() + 4 if self.wide else 0           # písmena L / P pod sloupci
        chans = [("L", self.left), (tr("P"), self.right)] if self.wide else [("", max(self.left, self.right))]
        gap = 8
        bw = (r.width() - gap * (len(chans) - 1)) / len(chans)
        for i, (name, db) in enumerate(chans):
            x = r.left() + i * (bw + gap)
            bar = QRectF(x, r.top() + top_h, bw, r.height() - top_h - bot_h)
            paint_level(p, bar, db, True, pal, over=self.clip)
            if self.wide:
                p.setPen(text)
                p.drawText(QRectF(x, r.top(), bw, top_h), Qt.AlignCenter, f"{round(db)}")
                p.drawText(QRectF(x, bar.bottom() + 2, bw, bot_h), Qt.AlignCenter, name)
        p.end()


class WaveView(QWidget):
    """Průběh skladby (obálka hlasitosti) nad posuvníkem přehrávače; přehraná část v barvě motivu,
    kliknutím se přeskočí na dané místo."""
    seek = Signal(float)
    BARS = 1600              # jemné rozlišení – zhruba jeden svislý proužek na pixel

    class _Done(QObject):
        ready = Signal(str, object, int)

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(80)
        self.peaks, self.frac, self.path = [], 0.0, None      # peaks = [(min, max), …] skutečného signálu
        self.total = 0                                        # kolik proužků bude po načtení celé skladby
        self._done = self._Done(); self._done.ready.connect(self._ready)
        self.setCursor(Qt.PointingHandCursor)

    def load(self, path):
        self.path, self.peaks, self.frac, self.total = path, [], 0.0, 0
        self.update()

        def job(p=path):
            # průběh se načítá postupně – křivka se během načítání zleva doprava vybarvuje
            peaks = []
            try:
                import soundfile as sf
                info = sf.info(p)
                step = max(1, info.frames // self.BARS)
                total = min(self.BARS + 1, -(-info.frames // step))
                for block in sf.blocks(p, blocksize=step, dtype="float32", always_2d=True):
                    if self.path != p:
                        return              # mezitím otevřená jiná skladba
                    if len(block):
                        mono = block.mean(axis=1)
                        peaks.append((float(mono.min()), float(mono.max())))
                    if len(peaks) % 40 == 0:
                        self._done.ready.emit(p, list(peaks[:total]), total)
                self._done.ready.emit(p, peaks[:total], total)
            except Exception:
                try:
                    self._done.ready.emit(p, [], 0)   # formát, který soundfile nepřečte – průběh se nezobrazí
                except RuntimeError:
                    pass                              # program se mezitím zavřel
        threading.Thread(target=job, daemon=True).start()

    def _ready(self, path, peaks, total):
        if path == self.path:
            top = max((max(-lo, hi) for lo, hi in peaks), default=0)
            self.peaks = [(lo / top, hi / top) for lo, hi in peaks] if top > 0 else []
            self.total = max(total, len(self.peaks))
            self.update()

    def load_none(self):
        self.path, self.peaks, self.frac, self.total = None, [], 0.0, 0
        self.update()

    def set_progress(self, frac):
        frac = max(0.0, min(1.0, frac))
        if abs(frac - self.frac) > 0.001:
            self.frac = frac; self.update()

    def mousePressEvent(self, e):
        x = e.position().x() if hasattr(e, "position") else e.x()
        if self.width() > 0:
            self.seek.emit(max(0.0, min(1.0, x / self.width())))

    def paintEvent(self, _):
        """Skutečný průběh zvuku jako v editorech: hustě vedle sebe svislé proužky od nejnižší
        po nejvyšší hodnotu signálu v daném místě, na tmavém podkladu."""
        from PySide6.QtGui import QPainter, QPen
        from PySide6.QtCore import QLineF
        p = QPainter(self)
        r = self.rect(); W, H = r.width(), r.height(); mid = H / 2
        pal = self.palette()
        win, txt = pal.color(QPalette.Window).name(), pal.color(QPalette.Text).name()
        # tlumený podklad: o kousek tmavší než okno (ve světlém vzhledu bílé pozadí oslňovalo)
        bg = mix(win, txt, 0.10) if pal.color(QPalette.Window).lightness() > 128 else pal.color(QPalette.Base).name()
        p.fillRect(r, QColor(bg))
        acc = QColor(accent())
        if not self.peaks:
            p.setPen(pal.color(QPalette.Mid)); p.drawLine(0, int(mid), W, int(mid)); p.end(); return
        n = self.total or len(self.peaks); have = len(self.peaks); amp = mid - 3
        split = self.frac * W
        lines_done, lines_rest = [], []
        for x in range(W):
            i0 = int(x * n / W); i1 = max(i0 + 1, int((x + 1) * n / W))
            if i0 >= have:                  # ještě nenačtená část – zatím jen středová čára
                p.setPen(pal.color(QPalette.Mid)); p.drawLine(QLineF(x, mid, W, mid)); break
            lo = min(v[0] for v in self.peaks[i0:i1]); hi = max(v[1] for v in self.peaks[i0:i1])
            ln = QLineF(x + 0.5, mid - hi * amp, x + 0.5, mid - lo * amp + 0.5)
            (lines_done if x < split else lines_rest).append(ln)
        # dynamické barvy: svislý přechod od tmavšího odstínu barvy motivu u středu po světlejší,
        # do teplejšího tónu posunutý odstín na špičkách – hlasitá místa tak září víc než tichá
        from PySide6.QtGui import QLinearGradient, QBrush
        h, sat, val, _ = acc.getHsvF()
        core = QColor.fromHsvF(h, min(1.0, sat * 1.1), val * 0.45)
        body = QColor(acc)
        tip = QColor.fromHsvF((h + 0.14) % 1.0, sat * 0.7, 1.0)

        def brush(alpha):
            g = QLinearGradient(0, mid - amp, 0, mid + amp)
            for pos, c in ((0.08, tip), (0.32, body), (0.5, core), (0.68, body), (0.92, tip)):
                c = QColor(c); c.setAlpha(alpha); g.setColorAt(pos, c)
            return QBrush(g)
        p.setPen(QPen(brush(95), 1)); p.drawLines(lines_rest)
        p.setPen(QPen(brush(255), 1)); p.drawLines(lines_done)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(pal.color(QPalette.Text), 1.5)); p.drawLine(QLineF(split, 0, split, H))
        p.end()


COMPARE = {}      # path_key(původní i remasterované) -> dvojice pro porovnání před/po


class Eta:
    """Odhad zbývajícího času podle dosavadního průběhu (0..1)."""

    def __init__(self):
        import time
        self.t0 = time.monotonic()

    def left(self, frac):
        import time
        el = time.monotonic() - self.t0
        if frac is None or frac < 0.03 or el < 3:
            return None                  # na začátku by byl odhad nespolehlivý
        return max(0.0, el * (1 - frac) / frac)


def eta_text(sec):
    """„zbývá asi 4 min“ / „zbývá méně než minuta“ (nebo "" bez odhadu)."""
    if sec is None:
        return ""
    if sec < 60:
        return tr("zbývá méně než minuta")
    return tr("zbývá asi {m} min", m=int(round(sec / 60)))


def remember_pair(src, dst, r):
    """Po remasteringu: přehrávač pak umí přepínat mezi původní a remasterovanou skladbou."""
    pair = dict(src=src, dst=dst, lead=r.get("lead_trim") or 0.0,
                gain=(r["lufs"] - r["src_lufs"]) if r.get("src_lufs") is not None else 0.0)
    COMPARE[path_key(src)] = COMPARE[path_key(dst)] = pair


def pair_of(path):
    """Dvojice původní / remasterovaná ke skladbě (i z minulých spuštění programu a ke skladbě přidané ze záloh).
    Když původní soubor na svém místě už není, vezme se jeho záloha; bez ní (nebo bez remasterovaného) None."""
    from core import backup
    pair = COMPARE.get(path_key(path))
    if pair is None:
        s = QSettings("Hudebnik", "Hudebnik")
        src = origin = path
        h = backup.history_of(s, origin)
        if h is None:                                  # soubor ze složky záloh: porovnává se tahle záloha
            origin = backup.source_of(path)
            h = backup.history_of(s, origin) if origin else None
        if h is None:                                  # cesta je možná remasterovaný soubor
            src = origin = (backup.read_mark(path) or {}).get("source")
            h = backup.history_of(s, origin) if origin else None
            if h and path_key(h[1]) != path_key(path):
                h = None
        if h and len(h) >= 4 and h[3] is not None and path_key((backup.read_mark(h[1]) or {}).get("source")) == path_key(origin):
            pair = dict(src=src, dst=h[1], lead=h[2] or 0.0, gain=h[3])
            COMPARE[path_key(src)] = COMPARE[path_key(h[1])] = pair
    if pair and not os.path.isfile(pair["src"]):
        spare = backup.original_of(backup.read_mark(pair["dst"]))
        if spare:
            pair = dict(pair, src=spare)
            COMPARE[path_key(spare)] = COMPARE[path_key(pair["dst"])] = pair
    if pair and os.path.isfile(pair["src"]) and os.path.isfile(pair["dst"]):
        return pair
    return None


def pairs_renamed(moved):
    """Záložka Tagy přejmenovala remasterované soubory {stará cesta: nová} – porovnání a vrácení fungují dál."""
    from core import backup
    for old, new in moved.items():
        pair = COMPARE.pop(path_key(old), None)
        if pair:
            for k in ("src", "dst"):
                if path_key(pair[k]) == path_key(old):
                    pair[k] = new
            COMPARE[path_key(new)] = pair
    if moved:
        backup.history_renamed(QSettings("Hudebnik", "Hudebnik"), moved)


def round_slider(fill=False):
    """Vodorovný posuvník přehrávače s kulatým kolečkem. Kreslí se sám, svisle přesně uprostřed,
    takže se kolečko nikdy neořízne (ve Windows bylo kolečko kreslené stylem nahoře uříznuté).
    fill=True: část vlevo od kolečka v barvě motivu (hlasitost)."""
    from PySide6.QtWidgets import QSlider, QStyle
    from PySide6.QtCore import QRectF

    class _Round(QSlider):
        D = 14            # průměr kolečka

        def __init__(self):
            super().__init__(Qt.Horizontal)
            self.setFixedHeight(self.D + 8)
            self.cols = ("#dddddd", "#999999", "#e06c5a")

        def set_colors(self, groove, mid, acc):
            self.cols = (groove, mid, acc)
            # styl jen kvůli rozměru kolečka (kam jde kliknout a táhnout); kreslí paintEvent
            self.setStyleSheet(f"QSlider::groove:horizontal {{ height: 6px; }}"
                               f"QSlider::handle:horizontal {{ width: {self.D}px; margin: -4px 0; }}")
            self.update()

        def paintEvent(self, _):
            groove, mid, acc = (QColor(c) for c in self.cols)
            p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
            d, w, cy = self.D, self.width(), self.height() / 2
            x = QStyle.sliderPositionFromValue(self.minimum(), self.maximum(), self.value(), w - d) + d / 2 \
                if self.maximum() > self.minimum() else d / 2
            p.setPen(mid); p.setBrush(groove)
            p.drawRoundedRect(QRectF(0.5, cy - 3.5, w - 1, 7), 3.5, 3.5)
            if fill and x > d / 2:
                p.setPen(acc); p.setBrush(acc)
                p.drawRoundedRect(QRectF(0.5, cy - 3.5, x, 7), 3.5, 3.5)
            p.setPen(Qt.NoPen); p.setBrush(acc if self.isEnabled() else mid)
            p.drawEllipse(QRectF(x - d / 2, cy - d / 2, d, d))

    return _Round()


def dbl_play(path, w):
    """Dvojklik na skladbu v kterémkoli seznamu: vždy vestavěný přehrávač, nikdy přehrávač Windows.
    Během záznamu nebo remasteringu nic (stejně jako tlačítko Přehrát), aby se poslech nenahrál."""
    busy = getattr(w.window(), "_tab_busy", {}) or {}
    if not path or busy.get("rec") or busy.get("rm"):
        return
    PlayerDialog.open(path, w)


def clip_text(text, n=None):
    """Texty s délkou úseku přehrávače (výchozí 6 s) podle Nastavení → Přehrávač."""
    import re
    n = PlayerDialog.clip_s() if n is None else n
    text = re.sub(r"(?<![\d,.])6 (sekund|seconds|Sekunden|sekúnd)\b", f"{n} s", text)
    return re.sub(r"(?<![\d,.])6 s\b", f"{n} s", text)


def list_paths(w):
    """Cesty skladeb v seznamu záložky, ze které se přehrává – v pořadí, v jakém jsou právě vidět."""
    while w is not None:
        if isinstance(w, TagTab):
            return w.paths()
        if isinstance(w, CdTab):
            return [w.table.item(r, 4).text() for r in range(w.table.rowCount())]
        if isinstance(w, (RecordTab, RemasterTab)):
            return [w.files.item(i).text() for i in range(w.files.count())]
        w = w.parentWidget()
    return []


class PlayerDialog(QWidget):
    """Malý přehrávač: posuvník, přehrát/pozastavit a poslech prvních / posledních 6 sekund
    (kontrola ticha na začátku a konci skladby). Jedno okno pro celou aplikaci."""
    _inst = None

    @property
    def CLIP(self):
        """Délka úseku začátku / konce v ms (Nastavení → Vzhled a chování → Přehrávač, 1–10 s)."""
        return self.clip_s() * 1000

    @staticmethod
    def clip_s():
        try:
            return max(1, min(10, int(QSettings("Hudebnik", "Hudebnik").value("player/clip_s", 6))))
        except (TypeError, ValueError):
            return 6

    @classmethod
    def open(cls, path, parent=None):
        first = cls._inst is None
        if first:
            cls._inst = cls(parent.window() if parent else None)
        keys = [path_key(p) for p in list_paths(parent)]    # seznam pro předchozí / další skladbu
        cls._inst.source = parent
        if QSettings("Hudebnik", "Hudebnik").value("player/version_keep", "true") != "true":
            QSettings("Hudebnik", "Hudebnik").setValue("player/version", "orig")     # otevření začíná původní verzí
        cls._inst.row = keys.index(path_key(path)) if path_key(path) in keys else None
        cls._inst.load(cls._inst._version(path))
        if first:
            cls._inst._restore_pos()
        cls._inst.show(); cls._inst.raise_(); cls._inst.activateWindow()
        return cls._inst

    def _restore_pos(self):
        """Přehrávač se otevře tam, kde byl naposledy (jen když je to místo na některé obrazovce vidět)."""
        try:
            x, y = (int(v) for v in str(QSettings("Hudebnik", "Hudebnik").value("player/pos", "")).split(","))
        except ValueError:
            return
        from PySide6.QtCore import QRect
        r = QRect(x, y, max(self.width(), 200), 60)
        if any(sc.availableGeometry().intersects(r) for sc in QApplication.screens()):
            self.move(x, y)

    def moveEvent(self, e):
        super().moveEvent(e)
        if self.isVisible():
            QSettings("Hudebnik", "Hudebnik").setValue("player/pos", f"{self.x()},{self.y()}")

    def clip_changed(self):
        """Nová délka úseku z Nastavení: popisky tlačítek a nápověda."""
        n = self.clip_s()
        self.bfirst.setText(tr("Prvních {n} s", n=n)); self.blast.setText(tr("Posledních {n} s", n=n))
        self.keys_changed()

    def __init__(self, parent=None):
        from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
        super().__init__(parent, Qt.Dialog)
        self.setWindowTitle(tr("Přehrávač"))
        self.setMinimumWidth(460)
        self.player = QMediaPlayer(self); self.out = QAudioOutput(self); self.player.setAudioOutput(self.out)
        self.stop_at = None          # ms – konec ukázky prvních 6 s
        self.source = self.row = None    # záložka, ze které se hraje, a pořadí skladby v jejím seznamu
        self.path = None
        lay = QVBoxLayout(self); lay.setSpacing(10)
        self.name = QLabel(); self.name.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.name.setWordWrap(True)
        lay.addWidget(self.name)
        # porovnání před/po – jen u skladby, která už prošla remasteringem
        from PySide6.QtWidgets import QButtonGroup
        self.cmp_w = QWidget(); crow = QHBoxLayout(self.cmp_w); crow.setContentsMargins(0, 0, 0, 0); crow.setSpacing(0)
        crow.addWidget(QLabel(tr("Porovnat:"))); crow.addSpacing(8)
        self.borig = QPushButton(tr("Původní")); self.brm = QPushButton(tr("Remasterovaná"))
        self.cmp_grp = QButtonGroup(self)
        for i, b in enumerate((self.borig, self.brm)):
            b.setCheckable(True); b.setObjectName("segL" if i == 0 else "segR"); b.setMinimumWidth(140)
            self.cmp_grp.addButton(b, i); crow.addWidget(b)
        self.cmp_grp.idClicked.connect(self._switch)
        crow.addSpacing(16)
        self.same = QCheckBox(tr("Stejná hlasitost")); self.same.setChecked(True)
        self.same.toggled.connect(lambda *_: self._volume())
        crow.addWidget(self.same); crow.addSpacing(6); crow.addWidget(help_button("compare")); crow.addStretch(1)
        lay.addWidget(self.cmp_w)
        self.pair = None; self._seek_to = None; self._resume = False
        self.player.mediaStatusChanged.connect(self._media_status)
        self.wave = WaveView()            # průběh skladby nad posuvníkem
        self.wave.seek.connect(lambda f: self.player.setPosition(int(f * self.player.duration())))
        self.slider = round_slider(); self.slider.setRange(0, 0)   # kolečko se celé vejde, nikdy neořízne
        self.time = QLabel("0:00 / 0:00"); self.time.setMinimumWidth(90); self.time.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(self.wave)          # přes celou šířku okna
        row = QHBoxLayout(); row.addWidget(self.slider, 1); row.addWidget(self.time)
        lay.addLayout(row)
        self.bplay = QPushButton(); self.bplay.clicked.connect(self.toggle)
        n = self.clip_s()
        self.bfirst = QPushButton(tr("Prvních {n} s", n=n)); self.bfirst.clicked.connect(self.play_first)
        self.blast = QPushButton(tr("Posledních {n} s", n=n)); self.blast.clicked.connect(self.play_last)
        # se zapnutým Opakovat zůstane tlačítko začátku / konce svítit a úsek se přehrává dokola
        self.loop = None
        self.last_clip = None       # naposledy pouštěný úsek – Opakovat zapnuté až potom ho také roztočí dokola
        brow = QHBoxLayout(); # kraje: předchozí / další, uprostřed začátek – přehrát – konec
        self.bprev = QPushButton(); self.bprev.clicked.connect(lambda: self.step(-1))
        self.bnext = QPushButton(); self.bnext.clicked.connect(lambda: self.step(1))
        brow.addWidget(self.bprev); brow.addWidget(self.bfirst, 1); brow.addWidget(self.bplay, 2)
        brow.addWidget(self.blast, 1); brow.addWidget(self.bnext)
        self.keys_help = help_button("player_keys"); brow.addWidget(self.keys_help)
        lay.addLayout(brow)
        # hlasitost poslechu a opakování (pamatují se)
        st = QSettings("Hudebnik", "Hudebnik")
        self.bmute = QPushButton(); self.bmute.setCheckable(True); self.bmute.setFixedWidth(36)
        self.bmute.setChecked(st.value("player/mute", "false") == "true"); self.bmute.toggled.connect(self._vol_changed)
        self.vol = round_slider(fill=True); self.vol.setRange(0, 100); self.vol.setFixedWidth(150)
        self.vol.setValue(int(st.value("player/volume", 80))); self.vol.valueChanged.connect(self._vol_changed)
        self.vol_lbl = QLabel(); self.vol_lbl.setMinimumWidth(44)
        self.brepeat = QPushButton(tr("Opakovat")); self.brepeat.setCheckable(True)
        self.brepeat.setChecked(st.value("player/repeat", "false") == "true")
        self.brepeat.toggled.connect(lambda on: QSettings("Hudebnik", "Hudebnik").setValue("player/repeat", "true" if on else "false"))
        self.brepeat.toggled.connect(lambda *_: self._style())
        self.brepeat.toggled.connect(self._repeat_toggled)
        vrow = QHBoxLayout(); vrow.setSpacing(6)
        vrow.addWidget(QLabel(tr("Hlasitost:"))); vrow.addWidget(self.bmute); vrow.addWidget(self.vol); vrow.addWidget(self.vol_lbl)
        vrow.addStretch(1); vrow.addWidget(self.brepeat)
        lay.addLayout(vrow)
        self.keys_changed()
        self._volume()
        self._dragging = False
        self.slider.sliderPressed.connect(lambda: setattr(self, "_dragging", True))
        self.slider.sliderReleased.connect(self._seek_released)
        self.player.durationChanged.connect(self._duration)
        self.player.positionChanged.connect(self._position)
        self.player.playbackStateChanged.connect(lambda *_: self._ui())
        self._style()
        self._ui()
        # stejné šířky tlačítek v každém stavu: rozsvícené tlačítko smyčky má jiný vnitřní okraj,
        # proto se šířky neřídí obsahem tlačítek, ale jen poměrem 1 : 2 : 1 (s pevnou nejmenší šířkou)
        from PySide6.QtWidgets import QSizePolicy
        # šířka i pro nejdelší možný popisek (10 s), aby se tlačítka po změně v Nastavení nerozšiřovala
        fm0 = self.bfirst.fontMetrics()
        pad = self.blast.sizeHint().width() - fm0.horizontalAdvance(self.blast.text())
        side = max(fm0.horizontalAdvance(tr("Prvních {n} s", n=10)), fm0.horizontalAdvance(tr("Posledních {n} s", n=10))) + pad
        extra = self.bplay.sizeHint().width() - self.bplay.fontMetrics().horizontalAdvance(self.bplay.text())
        play = max(self.bplay.fontMetrics().horizontalAdvance(t) for t in (tr("Přehrát"), tr("Pozastavit"))) + extra
        for b, w in ((self.bfirst, side), (self.blast, side), (self.bplay, play)):
            b.setMinimumWidth(w); b.setSizePolicy(QSizePolicy.Ignored, b.sizePolicy().verticalPolicy())
        # Opakovat: zapnuté má tučné písmo – šířka se počítá pro tučné, aby se tlačítko při zapnutí neroztáhlo
        from PySide6.QtGui import QFontMetrics
        bf = self.brepeat.font(); bf.setBold(True)
        rw = self.brepeat.sizeHint().width() - self.brepeat.fontMetrics().horizontalAdvance(self.brepeat.text())
        self.brepeat.setFixedWidth(rw + QFontMetrics(bf).horizontalAdvance(self.brepeat.text()) + 4)
        h = self.bplay.sizeHint().height()
        for b in (self.brepeat, self.bmute, self.bprev, self.bnext):
            b.setFixedHeight(h)
        for b in (self.bprev, self.bnext):
            b.setFixedWidth(36)
        # okno nikdy užší, než kolik potřebují řádky tlačítek (v každém jazyce)
        lay.activate(); self.setMinimumWidth(max(460, lay.minimumSize().width()))
        # klik myší nesmí tlačítkům a posuvníkům předat klávesy (mezerník a šipky patří přehrávači)
        for x in (self.bplay, self.bfirst, self.blast, self.bprev, self.bnext, self.bmute, self.brepeat,
                  self.borig, self.brm, self.same, self.vol, self.slider):
            x.setFocusPolicy(Qt.TabFocus); x.installEventFilter(self)

    def eventFilter(self, obj, e):
        """Klávesy přehrávače fungují i s vybraným tlačítkem nebo posuvníkem (jen mezerník tlačítko stiskne)."""
        from PySide6.QtCore import QEvent
        from core import shortcuts
        if e.type() == QEvent.KeyPress and shortcuts.action(e, shortcuts.PLAYER) not in (None, "play"):
            self.keyPressEvent(e)
            return True
        return super().eventFilter(obj, e)

    def changeEvent(self, e):
        from PySide6.QtCore import QEvent
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange and getattr(self, "path", None):
            self._step_ui()                 # seznam se mezitím mohl změnit

    def _neighbour(self, d):
        """(pořadí, cesta) předchozí (-1) nebo další (+1) skladby v seznamu, None na jeho konci."""
        paths = list_paths(self.source)
        mine = {path_key(self.path)}
        if self.pair:                       # v seznamu Remasteringu je původní skladba, hrát může remasterovaná
            mine |= {path_key(self.pair["src"]), path_key(self.pair["dst"])}
        here = [i for i, p in enumerate(paths) if path_key(p) in mine]
        if self.row in here:                # stejná skladba může být v seznamu víckrát
            i = self.row + d
        elif here:
            i = here[0] + d
        elif self.row is not None:          # hraná skladba ze seznamu zmizela: na jejím místě je teď další
            i = self.row + d if d < 0 else self.row
        else:
            return None
        while 0 <= i < len(paths):
            if os.path.isfile(paths[i]):
                return i, paths[i]
            i += d
        return None

    def _step_ui(self):
        """Na začátku a na konci seznamu tlačítko předchozí / další skladba nejde stisknout."""
        from banner import tab_icon
        off = self.palette().color(QPalette.Disabled, QPalette.ButtonText).name()
        for b, d, ic in ((self.bprev, -1, "prev"), (self.bnext, 1, "next")):
            on = self._neighbour(d) is not None
            b.setEnabled(on); b.setIcon(tab_icon(ic, icon_color() if on else off))

    def _playing(self):
        """Hraje se – i když se skladba teprve načítá a za okamžik se sama spustí (rychlé přepínání)."""
        from PySide6.QtMultimedia import QMediaPlayer
        return (self.player.playbackState() == QMediaPlayer.PlayingState
                or (self.player.mediaStatus() == QMediaPlayer.LoadingMedia and self._resume))

    def step(self, d):
        """Předchozí / další skladba v seznamu. Když se hraje, hraje se dál i ta další; pozastavený přehrávač zůstane stát."""
        to = self._neighbour(d)
        if to is None:
            return
        playing = self._playing()
        self.row, path = to
        self.load(self._version(path), play=playing)

    @staticmethod
    def _version(path):
        """Verze skladby podle naposledy zvolené volby Původní / Remasterovaná (pamatuje se i po zavření programu,
        nebo jen do nového otevření přehrávače – podle Nastavení → Přehrávač).
        Platí pro původní skladbu v seznamu; remasterovaný soubor v seznamu se přehraje vždy sám."""
        if QSettings("Hudebnik", "Hudebnik").value("player/version", "orig") != "rm":
            return path
        pair = pair_of(path)
        return pair["dst"] if pair and path_key(pair["src"]) == path_key(path) else path

    def _style(self):
        pal = self.palette()
        groove = pal.color(QPalette.Button).name(); mid = pal.color(QPalette.Mid).name(); acc = accent()
        self.slider.set_colors(groove, mid, acc)   # přehranou část ukazuje průběh nad ním
        btn = pal.color(QPalette.Button).name(); txt = pal.color(QPalette.ButtonText).name()
        seg = (f"QPushButton {{ background: {btn}; border: 1px solid {mid}; padding: 4px 12px; color: {txt}; }}"
               f"QPushButton:checked {{ background: {acc}; border-color: {acc}; color: white; font-weight: bold; }}")
        self.borig.setStyleSheet(seg + "QPushButton { border-top-left-radius: 4px; border-bottom-left-radius: 4px; border-right: none; }")
        self.vol.set_colors(groove, mid, acc)
        # nezapnuté Opakovat a ztlumení vypadají stejně jako ostatní tlačítka přehrávače, zapnuté svítí barvou motivu
        on = f"QPushButton:checked {{ background: {acc}; border: 1px solid {acc}; color: white; font-weight: bold; border-radius: 3px; }}"
        self.brepeat.setStyleSheet(on); self.bmute.setStyleSheet(on)
        from banner import tab_icon as _ti
        self.brepeat.setIcon(_ti("repeat", "white" if self.brepeat.isChecked() else icon_color()))
        self.brm.setStyleSheet(seg + "QPushButton { border-top-right-radius: 4px; border-bottom-right-radius: 4px; }")
        from banner import tab_icon
        # rozsvícené tlačítko smyčky: stejný tvar jako ostatní tlačítka, jen podklad v barvě motivu
        for b, w, ic in ((self.bfirst, "first", "playstart"), (self.blast, "last", "playend")):
            lit = self.loop == w
            if lit:     # stejná plná barva jako zapnuté Opakovat; výška a písmo zůstávají
                b.setFixedHeight(self.bplay.sizeHint().height())
                b.setStyleSheet(f"QPushButton {{ background: {acc}; border: 1px solid {acc}; border-radius: 3px; color: white; }}")
            else:
                b.setStyleSheet("")
            b.setIcon(tab_icon(ic, "white" if lit else icon_color()))

    def load(self, path, seek=None, play=True):
        self.stop_at = None
        self._set_loop(None); self.last_clip = None
        self.path = path
        self.pair = pair_of(path)
        self.cmp_w.setVisible(self.pair is not None)
        if self.pair:
            (self.brm if path_key(path) == path_key(self.pair["dst"]) else self.borig).setChecked(True)
        self._volume()                      # ještě před zastavením, viz _halt
        self._halt()
        self._seek_to, self._resume = seek, play
        self.name.setText(os.path.splitext(os.path.basename(path))[0])
        self.setToolTip(path)
        self._style(); self._step_ui()
        self.wave.load(path)
        self.player.setSource(QUrl.fromLocalFile(path))
        if seek is None and play:
            self.player.play()

    def _halt(self):
        """Zastaví přehrávání a krátce počká, než Qt na pozadí uklidí zvukový výstup. Úklid potřebuje Python;
        kdyby se v tu chvíli měnila hlasitost, obě vlákna by na sebe čekala a program by zamrzl.
        (time.sleep Python na chvíli uvolní.)"""
        import time
        from PySide6.QtMultimedia import QMediaPlayer
        running = self.player.playbackState() != QMediaPlayer.StoppedState
        self.player.stop()
        if running:
            time.sleep(0.03)

    def _switch(self, i):
        """Přepnutí Původní / Remasterovaná na stejném místě skladby (u původní se přičte oříznuté ticho)."""
        if self.pair:
            self.pair = pair_of(self.path)       # soubor mohl mezitím zmizet; místo původní skladby pak hraje její záloha
            self.cmp_w.setVisible(self.pair is not None)
        if not self.pair:
            return
        QSettings("Hudebnik", "Hudebnik").setValue("player/version", "rm" if i == 1 else "orig")
        target = self.pair["dst"] if i == 1 else self.pair["src"]
        if path_key(target) == path_key(self.path):
            return
        lead = int(self.pair["lead"] * 1000)
        pos = self.player.position() + (lead if i == 0 else -lead)
        playing = self._playing()
        self.load(target, seek=max(0, pos), play=playing)

    def _media_status(self, st):
        from PySide6.QtMultimedia import QMediaPlayer
        if st == QMediaPlayer.EndOfMedia and self.loop == "last":
            self.player.setPosition(max(0, self.player.duration() - self.CLIP)); self.player.play()   # konec dokola
            return
        if st == QMediaPlayer.EndOfMedia and self.brepeat.isChecked() and self.stop_at is None:
            self.player.setPosition(0); self.player.play()          # opakovat skladbu dokola
            return
        if st in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia) and self._seek_to is not None:
            self.player.setPosition(self._seek_to); self._seek_to = None
            if self._resume:
                self.player.play()

    def _volume(self):
        """Stejná hlasitost: hlasitější verze se při poslechu ztiší na úroveň tišší, aby se porovnával zvuk, ne hlasitost."""
        g = 1.0
        if self.pair and self.same.isChecked():
            diff = self.pair["gain"]          # o kolik dB je remasterovaná hlasitější
            on_rm = path_key(self.path) == path_key(self.pair["dst"])
            if diff > 0 and on_rm:
                g = 10 ** (-diff / 20)
            elif diff < 0 and not on_rm:
                g = 10 ** (diff / 20)
        self.out.setVolume(g * self.vol.value() / 100)
        self.out.setMuted(self.bmute.isChecked())
        from banner import tab_icon
        self.bmute.setIcon(tab_icon("mute" if self.bmute.isChecked() or not self.vol.value() else "volume",
                                    "white" if self.bmute.isChecked() else icon_color()))
        self.vol_lbl.setText(f"{self.vol.value()} %")

    def _vol_changed(self, *_):
        st = QSettings("Hudebnik", "Hudebnik")
        st.setValue("player/volume", self.vol.value()); st.setValue("player/mute", "true" if self.bmute.isChecked() else "false")
        self._volume()

    def toggle(self):
        from PySide6.QtMultimedia import QMediaPlayer
        self.stop_at = None
        if self.loop is None:
            self.last_clip = None       # běžné přehrávání – Opakovat pak opakuje celou skladbu
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _set_loop(self, which):
        """Smyčka začátku / konce (jen se zapnutým Opakovat): rozsvícené tlačítko = úsek se přehrává dokola."""
        self.loop = which
        self._style()

    def _repeat_toggled(self, on):
        """Opakovat vypnuté smyčku ukončí; zapnuté po Prvních / Posledních 6 s ten úsek roztočí dokola."""
        from PySide6.QtMultimedia import QMediaPlayer
        if not on:
            self._set_loop(None); return
        if self.last_clip and self.loop is None:
            if self.player.playbackState() == QMediaPlayer.PlayingState:
                self.stop_at = None; self._set_loop(self.last_clip)     # úsek právě hraje – jen se zacyklí
            else:
                self._clip(self.last_clip)                               # úsek už dohrál – pustí se znovu dokola

    def _clip(self, which):
        from PySide6.QtMultimedia import QMediaPlayer
        self.last_clip = which
        if self.brepeat.isChecked():
            if self.loop == which:                    # druhé stisknutí rozsvíceného tlačítka smyčku ukončí
                self._set_loop(None); self.stop_at = None; self.player.pause(); self.last_clip = None
                return
            self._set_loop(which)
        else:
            self._set_loop(None)
        if which == "first":
            self.stop_at = None if self.loop else self.CLIP
            self.player.setPosition(0)
        else:
            self.stop_at = None
            self.player.setPosition(max(0, self.player.duration() - self.CLIP))
        if self.player.playbackState() != QMediaPlayer.PlayingState:
            self.player.play()

    def play_first(self):
        self._clip("first")

    def play_last(self):
        self._clip("last")

    def _seek_released(self):
        self._dragging = False
        self._set_loop(None); self.last_clip = None
        self.player.setPosition(self.slider.value())

    def _duration(self, d):
        self.slider.setRange(0, max(0, d)); self._position(self.player.position())

    def _position(self, pos):
        if self.loop == "first" and pos >= self.CLIP:
            self.player.setPosition(0)                # začátek dokola
            pos = 0
        if self.stop_at is not None and pos >= self.stop_at:
            self.stop_at = None; self.player.pause()
        if not self._dragging:
            self.slider.setValue(pos)
        d = self.player.duration()
        self.wave.set_progress(pos / d if d > 0 else 0.0)
        f = lambda ms: f"{int(ms // 60000)}:{int(ms // 1000 % 60):02d}"
        self.time.setText(f"{f(pos)} / {f(self.player.duration())}")

    def _ui(self):
        from PySide6.QtMultimedia import QMediaPlayer
        from banner import tab_icon
        playing = self.player.playbackState() == QMediaPlayer.PlayingState
        self.bplay.setText(tr("Pozastavit") if playing else tr("Přehrát"))
        self.bplay.setIcon(tab_icon("pause" if playing else "play", icon_color()))

    def keyPressEvent(self, e):
        """Klávesové zkratky přehrávače – klávesy jdou změnit v Nastavení → Klávesové zkratky."""
        from core import shortcuts
        a = shortcuts.action(e, shortcuts.PLAYER)
        pos, dur = self.player.position(), self.player.duration()
        steps = {"back": -5000, "fwd": 5000, "back_long": -30000, "fwd_long": 30000}
        if a == "play":
            self.toggle()
        elif a in steps:
            self.stop_at = None
            self._set_loop(None)
            self.player.setPosition(max(0, min(dur, pos + steps[a])))
        elif a == "first":
            self.play_first()
        elif a == "last":
            self.play_last()
        elif a == "compare" and self.pair:
            self._switch(0 if path_key(self.path) == path_key(self.pair["dst"]) else 1)
            (self.brm if path_key(self.path) == path_key(self.pair["dst"]) else self.borig).setChecked(True)
        elif a in ("vol_up", "vol_down"):
            self.bmute.setChecked(False)
            self.vol.setValue(self.vol.value() + (5 if a == "vol_up" else -5))
        elif a in ("prev", "next"):
            self.step(-1 if a == "prev" else 1)
        elif a == "mute":
            self.bmute.toggle()
        elif a == "repeat":
            self.brepeat.toggle()
        elif a == "close":
            self.close()
        else:
            super().keyPressEvent(e)

    def keys_changed(self):
        """Po změně kláves v Nastavení: nápověda a popisky tlačítek ukazují aktuální klávesy."""
        from core import shortcuts as sc
        self.keys_help.setToolTip(bubble(no_orphans(clip_text("*" + tr("Klávesové zkratky přehrávače") + "*\n" + sc.help_lines(sc.PLAYER)
                                         + "\n\n" + tr("Začátek nebo konec skladby se přehrává dokola, když zapnete *Opakovat* a stisknete *Prvních 6 s* nebo *Posledních 6 s*. Na pořadí nezáleží, *Opakovat* můžete zapnout i až během přehrávání úseku. Tlačítko úseku pak svítí, dokud ho znovu nestisknete nebo nevypnete *Opakovat*.")
                                         + "\n\n" + tr("Předchozí a další skladba se berou ze seznamu, ze kterého přehráváte. Když skladba hraje, rovnou se pustí i ta další. Když je pozastavená, další skladba počká na *Přehrát*.")
                                         + "\n\n" + tr("*Hlasitost*, *Opakovat* a umístění okna si přehrávač pamatuje i po zavření.")
                                         + " " + tr("Klávesy si můžete změnit v Nastavení → Klávesové zkratky.")))))
        self.bplay.setToolTip(tr("Přehrát / pozastavit") + f" ({sc.pretty(sc.key('play'))})")
        self.bprev.setToolTip(tr("Předchozí skladba v seznamu") + f" ({sc.pretty(sc.key('prev'))})")
        self.bnext.setToolTip(tr("Další skladba v seznamu") + f" ({sc.pretty(sc.key('next'))})")
        self.bfirst.setToolTip(tr("Přehraje začátek skladby – kontrola ticha na začátku") + f" ({sc.pretty(sc.key('first'))})")
        self.blast.setToolTip(tr("Přehraje konec skladby – kontrola ticha na konci") + f" ({sc.pretty(sc.key('last'))})")
        self.bmute.setToolTip(tr("Ztlumit / zrušit ztlumení") + f" ({sc.pretty(sc.key('mute'))})")
        self.vol.setToolTip(tr("Hlasitost poslechu") + f" ({sc.pretty(sc.key('vol_up'))} / {sc.pretty(sc.key('vol_down'))})")
        self.brepeat.setToolTip(tr("Po skončení přehraje skladbu znovu od začátku") + f" ({sc.pretty(sc.key('repeat'))})")

    def closeEvent(self, e):
        self.player.stop()
        super().closeEvent(e)

    @classmethod
    def forget(cls, paths):
        """Mazaná skladba: přehrávač ji zastaví, uvolní soubor a zavře se."""
        me = cls._inst
        if me is None or not me.wave.path or path_key(me.wave.path) not in {path_key(p) for p in paths}:
            return
        from PySide6.QtCore import QUrl
        me._halt(); me.player.setSource(QUrl()); me.wave.load_none(); me.hide()


def with_selection(parent, view, fn):
    """Tlačítko vedle seznamu: bez vybrané skladby jen upozorní, jinak zavolá fn."""
    def run(*_):
        if not view.selectionModel().hasSelection():
            QMessageBox.information(parent, tr("Žádná skladba"), tr("Nejprve vyberte v seznamu alespoň jednu skladbu."))
            return
        fn()
    return run


def list_buttons(parent, view, remove, delete):
    """Stejná tlačítka u seznamu na všech záložkách: Odebrat ze seznamu a Smazat (z disku do Koše)."""
    out = []
    for text, fn in ((tr("Odebrat ze seznamu"), remove), (tr("Smazat"), delete)):
        b = QPushButton(text); b.clicked.connect(with_selection(parent, view, fn)); out.append(b)
        key_tip(b, "remove" if fn is remove else "delete")
    return out


def files_menu(parent, view, pos, paths, remove, delete, play=None, extra=()):
    """Nabídka pravým tlačítkem nad seznamem skladeb – stejná na všech záložkách."""
    from PySide6.QtWidgets import QMenu
    if view.itemAt(pos) is None or not paths:
        return None
    menu = QMenu(parent)
    for text, fn, enabled in extra:
        a = menu.addAction(text, fn); a.setEnabled(enabled)
    if extra:
        menu.addSeparator()
    menu.addAction(tr("Přehrát"), play or (lambda: PlayerDialog.open(paths[0], parent)))
    if getattr(view, "_search", None):
        from core import shortcuts as _sc
        menu.addAction(tr("Hledat v seznamu…") + "\t" + _sc.pretty(_sc.key("find")), view._search.open_bar)
    menu.addAction(tr("Otevřít složku"), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(paths[0]))))
    menu.addSeparator()
    from core import shortcuts as sc
    locked = getattr(view, "_locked", False)        # během práce na záložce se seznam nemění
    menu.addAction(tr("Odebrat ze seznamu") + "\t" + sc.pretty(sc.key("remove")), remove).setEnabled(not locked)
    menu.addAction(tr("Smazat z disku…") + "\t" + sc.pretty(sc.key("delete")), delete).setEnabled(not locked)
    undo = getattr(view, "_undo", None)
    if undo is not None:
        a = menu.addAction(tr("Vrátit zpět") + "\t" + sc.pretty(sc.key("undo")), undo.undo)
        a.setEnabled(bool(undo.stack) and not locked)
    parent._menu = menu
    menu.popup(view.viewport().mapToGlobal(pos))
    return menu


def key_tip(w, action):
    """Popisek tlačítka s klávesovou zkratkou; po změně kláves v Nastavení se obnoví (refresh_key_tips)."""
    from core import shortcuts as sc
    w.setProperty("keyAction", action)
    w.setToolTip(f"{sc.label(action)} ({sc.pretty(sc.key(action))})")


def order_text():
    """Věta o změně pořadí skladeb – vždy s aktuálními klávesami z Nastavení."""
    from core import shortcuts as sc
    return tr("Pořadí skladeb změníte přetažením myší nebo klávesami {u} / {d}.",
              u=sc.pretty(sc.key("up")), d=sc.pretty(sc.key("down")))


def order_tip(w, before=""):
    """Bublina s větou o pořadí (případně za textem `before`); obnoví se po změně kláves."""
    w.setProperty("orderTip", before or " ")
    w.setToolTip((before + " " if before else "") + order_text())


def refresh_key_tips(root):
    _NoTips.apply()
    _DialogText.apply()
    if isinstance(root, QMainWindow):
        _InsertKey.bind(root)            # nová klávesa pro přidání skladeb i jako zkratka okna
    for w in root.findChildren(QWidget):
        a = w.property("keyAction")
        if a:
            key_tip(w, a)
        b = w.property("orderTip")
        if b:
            order_tip(w, b.strip())
        hk = w.property("helpKey")
        if hk:
            w.setToolTip(bubble(with_keys(help_text(hk))))
    for t in root.findChildren(QTableWidget):
        if getattr(t, "_sort_apply", None):
            t._sort_apply()
    for ed in root.findChildren(QWidget):
        if ed.property("searchBox"):
            ed._placeholder()
    for h in root.findChildren(_EmptyHint):
        h.refresh()
    if PlayerDialog._inst is not None:
        PlayerDialog._inst.keys_changed()


def enable_files_menu(view, handler, delete):
    view.setContextMenuPolicy(Qt.CustomContextMenu)
    view.customContextMenuRequested.connect(handler)
    view._list_keys.shift_delete = delete


# =================================================================== Záznam
class RecordTab(QWidget):
    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s, self.rec = bus, settings, None
        self._starting, self._stop_wanted = False, None     # záznam se právě spouští na pozadí
        bus.rec_started.connect(self._started)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.out = QLineEdit(self.s.value("rec/out", os.path.join(os.path.expanduser("~"), "Music", "Re-Master")))
        form.addRow(tr("Cílová složka:"), folder_row(self.out, self, tr("Cílová složka"), "rec/out"))
        self.bits = QComboBox(); self.bits.addItems(["FLAC 16 bit (CD)", "FLAC 24 bit", "MP3 320 kb/s"]); self.bits.setFixedWidth(150)
        self.bits.setCurrentIndex(int(self.s.value("rec/fmt", 0)))
        self.bits.currentIndexChanged.connect(lambda i: self.s.setValue("rec/fmt", i))
        self.minlen = QSpinBox(); self.minlen.setRange(0, 600); self.minlen.setValue(30); self.minlen.setSuffix(" s")
        self.minlen.setFixedWidth(90)
        self.partial = QCheckBox(tr("Ukládat i neúplné skladby"))
        part = with_help(self.partial, "partial"); part.insertSpacing(0, 10)
        # po skončení záznamu vypnout počítač – zcela vpravo (jen pro tento běh programu, neukládá se)
        self.shutdown = QCheckBox(tr("Vypnout počítač"))
        self.shutdown.toggled.connect(self.bus.shutdown.emit)
        part.addWidget(self.shutdown); part.addWidget(help_button("shutdown"))
        form.addRow(tr("Formát:"), hrow(self.bits, help_button("format"), tr("Nejkratší skladba:"), self.minlen, (part, 1)))
        # automatické zastavení po tichu (např. když dohraje album)
        self.autostop = QCheckBox(tr("Zastavit záznam po"))
        self.autostop.setChecked(self.s.value("rec/autostop", "false") == "true")
        self.autostop_s = QSpinBox(); self.autostop_s.setRange(5, 600); self.autostop_s.setSuffix(" s")
        self.autostop_s.setValue(int(self.s.value("rec/autostop_s", 30))); self.autostop_s.setFixedWidth(90)
        self.autostop_s.setEnabled(self.autostop.isChecked())
        self.autostop.toggled.connect(self.autostop_s.setEnabled)
        self.autostop.toggled.connect(lambda on: self.s.setValue("rec/autostop", "true" if on else "false"))
        self.autostop_s.valueChanged.connect(lambda v: self.s.setValue("rec/autostop_s", v))
        self.nodupes = QCheckBox(tr("Přeskočit už nahrané skladby"))
        self.nodupes.setChecked(self.s.value("rec/nodupes", "true") == "true")
        self.nodupes.toggled.connect(lambda on: self.s.setValue("rec/nodupes", "true" if on else "false"))
        gap = QWidget(); gap.setFixedWidth(18); gap2 = QWidget(); gap2.setFixedWidth(18)
        # zastavit, když začne hrát skladba jiného interpreta (např. doporučené skladby po dohrání alba)
        self.other_artist = QCheckBox(tr("Zastavit záznam jiného interpreta"))
        self.other_artist.setChecked(self.s.value("rec/other_artist", "false") == "true")
        self.other_artist.toggled.connect(lambda on: self.s.setValue("rec/other_artist", "true" if on else "false"))
        stop_row = hrow(self.autostop, self.autostop_s, QLabel(tr("ticha")), help_button("autostop"),
                        gap, self.nodupes, help_button("nodupes"), gap2, self.other_artist, help_button("other_artist"))
        stop_row.addStretch(1)
        form.addRow("", stop_row)
        lay.addLayout(form)

        grp, g = group(tr("Tagy"))
        self.album = QLineEdit(); self.year = QLineEdit(); self.genre = QLineEdit()
        self.start_no = QSpinBox(); self.start_no.setRange(1, 999); self.start_no.setValue(1)
        self.year.setFixedWidth(80); self.start_no.setFixedWidth(80)
        g.addRow(tr("Album:"), hrow((self.album, 1), tr("Rok:"), self.year))
        self.numbering = QCheckBox(tr("Číslovat od:"))
        self.numbering.setChecked(self.s.value("rec/numbering", "true") == "true")
        self.numbering.toggled.connect(self.start_no.setEnabled)
        self.numbering.toggled.connect(lambda on: self.s.setValue("rec/numbering", "true" if on else "false"))
        self.start_no.setEnabled(self.numbering.isChecked())
        g.addRow(tr("Žánr:"), hrow((self.genre, 1), self.numbering, self.start_no))
        lay.addWidget(grp)

        self.now = QLabel(tr("Nehraje"))
        self.now.setStyleSheet("font-size: 15px; font-weight: bold;")
        lay.addWidget(self.now)
        self.meter = VMeter(); self.meter.setRange(-60, 0)
        # vodorovný ukazatel (původní podoba) – podle Nastavení se zobrazí jeden z nich
        self.hmeter = HMeter(); self.hmeter.setRange(-60, 0); self.hmeter.setFormat("%v dBFS"); self.hmeter.setValue(-60)
        self.meter.setValue(-60)
        btns = QHBoxLayout()
        self.bstart = QPushButton(tr("● Začít nahrávat").lstrip("●■ ")); self.bstop = QPushButton(tr("■ Zastavit").lstrip("●■ "))
        self.bstop.setEnabled(False)
        self.bstart.clicked.connect(self.start); self.bstop.clicked.connect(lambda: self.stop())
        btns.addWidget(self.bstart); btns.addWidget(self.bstop)
        lay.addLayout(btns)
        lay.addStretch(0)
        lay.addWidget(self.hmeter)
        # nahrané skladby – stejná tabulka jako na ostatních záložkách
        self.files = FileTable()
        self.files.itemDoubleClicked2.connect(lambda it: dbl_play(it.text(), self))   # vestavěný přehrávač
        list_keys(self.files, self.remove_files, lambda: None)
        ListUndo(self.files, self, lambda r: self.files.item(r).text())
        # nabídka pravým tlačítkem a Shift+Delete: smazat nahrané skladby i z disku (do Koše)
        enable_files_menu(self.files, self._files_menu, self.delete_files)
        h = QHBoxLayout()
        h.addWidget(with_search(self.files, self), 1)
        side = QVBoxLayout(); side.setContentsMargins(0, 0, 0, 0)
        for b in list_buttons(self, self.files, self.remove_files, self.delete_files):
            side.addWidget(b)
        side.addSpacing(10)
        self.bplay = QPushButton(); self.bplay.clicked.connect(self.play_selected)   # vždy v okně přehrávače
        side.addWidget(self.bplay); self._play_ui()
        side.addStretch(1)
        side.addWidget(list_total(self.files, lambda r: self.files.item(r).text()))
        side_w = QWidget(); side_w.setLayout(side); side.setContentsMargins(0, 0, 0, 0)
        self.side_w = side_w                         # šířku sjednotí Main pro všechny záložky
        h.addWidget(side_w)
        bus.saved.connect(self._add_saved)
        self.rec_row = RecordingRow(self.files)          # řádek právě nahrávané skladby s pulzující tečkou
        # prázdný seznam: jak začít; po zahájení záznamu text zmizí a přibývají nahrané skladby
        self.files._empty_hint = _EmptyHint(
            self.files, False, "Zahajte záznam tlačítkem výše.\nPoté spusťte přehrávání v aplikaci, ze které chcete "
            "nahrávat zvuk. Nahrávka začne až s prvním tónem, ticho nahráno nebude.\n\nPokud nahráváte jen z aplikace Spotify, "
            "je potřeba nejprve Spotify otevřít, zde zahájit záznam a pak spustit přehrávání ve Spotify.",
            lambda: getattr(self, "rec", None) is not None or not self.bstart.isEnabled())
        bus.recording.connect(self.rec_row.set_title)
        self.log = LogBox("rec")
        # ukazatel úrovně svisle vlevo nebo vpravo podél seznamu i protokolu, tloušťkou jako dřív vodorovný
        left = QVBoxLayout(); left.addLayout(h, 3); left.addWidget(self.log, 1)
        self._outer = QHBoxLayout(); self._outer.addLayout(left, 1); self._outer.addWidget(self.meter)
        lay.addLayout(self._outer, 4)
        # ukazatel hlasitosti s balistikou: rychlý náběh, pomalý pokles, překreslení 25× za sekundu –
        # jinak by skákal s každým blokem zvuku a blikal
        self._lvl_in, self._lvl_shown = -60.0, -60.0
        self._clip_hit, self._clip_hold, self._clip_logged = False, 0, None     # hlídání přebuzení
        bus.level.connect(self._level_in)
        # ukazatel L/P pod záložkami vlevo (umístí ho Main); stejná balistika jako hlavní ukazatel
        self.side_meter = StereoMeter()
        self._lr_in, self._lr_shown = [-60.0, -60.0], [-60.0, -60.0]
        bus.levels.connect(self._levels_in)
        self._lvl_timer = QTimer(self); self._lvl_timer.timeout.connect(self._level_tick); self._lvl_timer.start(40)
        bus.now.connect(self._set_now)
        bus.silence_stop.connect(lambda: self.stop(complete=True))
        bus.artist_stop.connect(lambda: self.stop())          # rozehraná skladba jiného interpreta se neuloží
        # celkový čas v záhlaví běží každou sekundu (uložené skladby + právě nahrávaná)
        self._time_timer = QTimer(self); self._time_timer.setInterval(1000); self._time_timer.timeout.connect(self._banner)
        self.set_meter_mode()

    def _set_now(self, text):
        """Právě hrající skladba nad tlačítky; ikonka přehrávání v barvě vzhledu."""
        from html import escape
        if text.startswith("▶ "):
            self.now.setText(f"<span style='color:{accent()};'>▶</span> {escape(text[2:])}")
        else:
            self.now.setText(escape(text))

    def _level_in(self, d):
        if d > 0.0:
            self._clip_hit = True          # signál překročil 0 dBFS – přebuzení
        self._lvl_in = max(self._lvl_in, float(max(-60.0, min(0.0, d))))   # špička od posledního překreslení

    def _levels_in(self, left, right):
        c = lambda d: float(max(-60.0, min(0.0, d)))
        self._lr_in = [max(self._lr_in[0], c(left)), max(self._lr_in[1], c(right))]

    def _level_tick(self):
        new, shown = self._lvl_in, self._lvl_shown
        shown = new if new > shown else max(new, shown - 1.2)   # pokles asi 30 dB za sekundu
        self._lvl_in = -60.0
        if int(round(shown)) != int(round(self._lvl_shown)) or shown == -60.0:
            if self.meter.value() != int(round(shown)):
                v = int(round(shown))
                self.meter.setValue(v); self.hmeter.setValue(v)
        self._lvl_shown = shown
        lr = []
        for k in (0, 1):
            n, sh = self._lr_in[k], self._lr_shown[k]
            lr.append(n if n > sh else max(n, sh - 1.2))
        self._lr_in, self._lr_shown = [-60.0, -60.0], lr
        self.side_meter.set_levels(*lr)
        # přebuzení: popisek „přebuzení“ na 2 s, do protokolu jedna zpráva pro každou skladbu
        if self._clip_hit:
            self._clip_hit = False
            if self._clip_hold == 0:
                self._set_clip(True)
            self._clip_hold = 50
            name = self.now.text()
            if name != self._clip_logged:
                self._clip_logged = name
                tip = (tr("Ve Spotify vypněte Normalizaci hlasitosti.") if self.source() == "spotify"
                       else tr("Snižte hlasitost v přehrávající aplikaci."))
                self.bus.log.emit("rec", WARN + tr("Pozor: přebuzení ve skladbě „{name}“ – úroveň překročila 0 dBFS.", name=name)
                                  + " " + tip)
        elif self._clip_hold:
            self._clip_hold -= 1
            if self._clip_hold == 0:
                self._set_clip(False)

    def _set_clip(self, on):
        # přebuzení: barva ukazatele zůstává (světlejší je jen konec kolem 0 dBFS), jen popisek
        self.hmeter.setFormat(tr("%v dBFS – přebuzení") if on else "%v dBFS")
        self.side_meter.set_clip(on)
        self.hmeter.over = self.meter.over = on          # s indikací přebuzení konec ukazatele svítí červeně
        self.hmeter.update(); self.meter.update()

    def set_meter_mode(self, under_tabs=None):
        """Ukazatel úrovně vodorovně nad seznamem, nebo svisle vlevo / vpravo podél seznamu (Nastavení);
        se záložkami vlevo je ukazatel pod záložkami (StereoMeter) a na záložce se neukazuje."""
        mode = self.s.value("rec/meter", "horizontal")
        vertical = mode != "horizontal"
        if under_tabs is None:
            under_tabs = self.s.value("ui/tabs_pos", "top") == "left"
        self._outer.removeWidget(self.meter)
        self._outer.insertWidget(0 if mode == "left" else self._outer.count(), self.meter)
        self.meter.setVisible(vertical and not under_tabs); self.hmeter.setVisible(not vertical and not under_tabs)

    def _sel_paths(self):
        return [it.text() for it in self.files.selectedItems()]

    def _files_menu(self, pos):
        files_menu(self, self.files, pos, self._sel_paths(), self.remove_files, self.delete_files)

    def _play_ui(self):
        from banner import tab_icon
        self.bplay.setText(tr("Přehrát")); self.bplay.setIcon(tab_icon("play", icon_color()))

    def play_selected(self):
        it = self.files.currentItem() or (self.files.item(0) if self.files.count() else None)
        if it is None:
            QMessageBox.information(self, tr("Záznam"), tr("Vyberte v seznamu skladbu, kterou chcete přehrát."))
            return
        PlayerDialog.open(it.text(), self)

    def remove_files(self):
        """Odebere označené skladby ze seznamu. Už předané do Remasteringu odtud zmizí také."""
        rows = sorted({i.row() for i in self.files.selectedIndexes()}, reverse=True)
        paths = [self.files.item(r).text() for r in rows]
        self.files._undo.save_removed(rows)
        for r in rows:
            self.files.takeItem(r)
        if paths:
            self.bus.dropped.emit(paths)

    def delete_files(self, everything=False):
        """Smaže označené (nebo všechny) nahrané skladby z disku – do Koše, takže je jde obnovit."""
        paths = ([self.files.item(r).text() for r in range(self.files.count())] if everything
                 else self._sel_paths())
        res = trash_files(self, paths)
        if res and res[0]:
            self.forget(res[0])
            self.bus.log.emit("rec", tr("Smazáno do Koše: {n} skladeb", n=len(res[0])))
            self.bus.deleted.emit(res[0])

    def forget(self, paths):
        gone = {path_key(p) for p in paths}
        for r in reversed(range(self.files.count())):
            if path_key(self.files.item(r).text()) in gone:
                self.files.takeItem(r)

    def _add_saved(self, path):
        if path and os.path.exists(path):
            self.files.addItem(path)
            self._follow()
            QTimer.singleShot(0, self._follow)        # i po dokončení rozvržení (posuvník se ukáže hned)

    def _follow(self):
        """Seznam vždy ukáže nově nahrávanou skladbu – i když byl odrolovaný jinam; posuvník se hned přepočítá."""
        self.files.updateGeometries()
        self.files.scrollToBottom()
        self.rec_row._place()

    def start(self):
        from core.recorder import Recorder
        from core import sounds
        if not self.bstart.isEnabled():
            return
        if not space_ok(self, self.out.text(), 1_000_000_000, tr("Záznam"), "rec"):
            return
        self.s.setValue("rec/out", self.out.text())
        say = lambda t: self.bus.log.emit("rec", t)
        self.rec = Recorder(self.out.text(), self.album.text(), self.year.text(), self.genre.text(),
                            bits=24 if self.bits.currentIndex() == 1 else 16,
                            fmt=("flac16", "flac24", "mp3")[self.bits.currentIndex()],
                            save_partial=self.partial.isChecked(), min_length=self.minlen.value(),
                            start_number=self.start_no.value() if self.numbering.isChecked() else None, log=say,
                            source=self.source(), app=self.s.value("rec/app", "Spotify.exe"),
                            on_level=self.bus.level.emit, on_levels=self.bus.levels.emit,
                            on_now_playing=self._now_playing,
                            on_recording=self.bus.recording.emit,
                            on_saved=self._saved,
                            on_progress=self._progress,
                            auto_quiet=self.s.value("rec/auto_quiet", "false") == "true",
                            skip_dupes=self.nodupes.isChecked(),
                            skip_ads=self.s.value("rec/skip_ads", "false") == "true",
                            stop_after_silence=self.autostop_s.value() if self.autostop.isChecked() else 0,
                            on_silence_stop=self.bus.silence_stop.emit,
                            stop_other_artist=self.other_artist.isChecked(),
                            on_artist_stop=self.bus.artist_stop.emit)
        self.saved = 0
        self.frac = None
        self.saved_secs = 0.0
        self._starting, self._stop_wanted = True, None
        self.bstart.setEnabled(False)
        self.bus.status.emit("rec", tr("Spouštím záznam…"), None, "normal")
        rec, sound = self.rec, sounds.resolve(self.s.value("notify/rec_start", sounds.DEFAULTS["rec_start"]))

        def job():
            # příprava může trvat i několik sekund, proto běží mimo okno – to mezitím dál reaguje
            err = ""
            try:
                sounds.play(sound, wait=True)      # dohraje ještě před nahráváním, do záznamu se nedostane
                rec.start()
            except Exception as e:  # noqa: BLE001
                err = str(e) or type(e).__name__
            self.bus.rec_started.emit(rec, err)
        threading.Thread(target=job, daemon=True).start()

    def _started(self, rec, err):
        """Záznam se rozběhl, nebo se ho nepodařilo spustit (err)."""
        if rec is not self.rec:
            return
        self._starting = False
        if err:
            self.rec = None
            self.bstart.setEnabled(True)
            self.bus.status.emit("rec", "", None, "normal")     # Recorder už stihl ohlásit „Nahrávám…“
            self.bus.now.emit(tr("Nehraje"))
            msg = err
            if not msg.startswith(tr("Záznam nelze spustit")):          # neznámá chyba – s úvodní větou
                msg = tr("Záznam nelze spustit:\n{e}", e=err)
            def rich(t):                                     # tučné názvy voleb → formátovaný text, odstavce s mezerou
                if "<b>" not in t:
                    return t
                pars = [q.replace("\n", "<br>") for q in t.split("\n\n")]
                return "".join(f"<p style='margin:0 0 {0 if i == len(pars) - 1 else 8}px 0'>{q}</p>"
                               for i, q in enumerate(pars))
            head, _, rest = msg.partition("\n\n")
            if "\n" in head and "<b>" in msg:              # „Záznam nelze spustit.“ zvlášť, vysvětlení odsazené pod ním
                head, _, first = head.partition("\n")
                rest = first + ("\n\n" + rest if rest else "")
            box = QMessageBox(QMessageBox.Critical, tr("Záznam"), rich(head), QMessageBox.Ok, self)
            if rest:
                box.setInformativeText(rich(rest))           # doplňující text pod hlavním
            box.exec()
            return
        self.bstop.setEnabled(True)
        if self.s.value("rec/auto_quiet", "false") == "true":
            self.bus.log.emit("rec", tr("Přebuzené skladby budou automaticky ztišené. Ztišení je povolené v nastavení záznamu."))
        self._time_timer.start()
        self.bus.busy.emit("rec", True)
        self.files._empty_hint.refresh()
        self._banner()
        if self._stop_wanted is not None:
            self.stop(complete=self._stop_wanted)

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
        self.saved_secs = getattr(self, "saved_secs", 0.0) + (track_seconds(path) or 0.0)
        self.bus.saved.emit(path)
        self._banner()

    def _progress(self, frac):
        if frac != getattr(self, "frac", None):
            self.frac = frac
            self._banner()

    def total_time(self):
        """Celkový čas: uložené skladby + právě nahrávaná skladba (běží v reálném čase)."""
        import time
        t = getattr(self, "saved_secs", 0.0)
        if self.rec_row.title:
            t += time.monotonic() - getattr(self.rec_row, "since", time.monotonic())
        t = int(t)
        return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"

    def _banner(self):
        if self.rec is None:
            return
        self.bus.status.emit("rec", tr("Nahrávám: {now}   ·   uloženo skladeb: {n}",
                                       now=getattr(self, 'now_text', ''), n=self.saved)
                             + "   ·   " + tr("Celkový čas: {t}", t=self.total_time()), getattr(self, "frac", None), "normal")

    def stop(self, complete=False):
        """complete=True: zastaveno samo po tichu – poslední skladba dohrála celá."""
        if self._starting:                   # zastaví se hned, jak spouštění doběhne
            self._stop_wanted = complete
            return
        self.bstop.setEnabled(False)
        rec, self.rec = self.rec, None
        self._time_timer.stop()
        self.bus.recording.emit("")          # rozpracovaná skladba se ukládá – řádek „Nahrává se…“ zmizí
        if rec:
            self._stopped = rec       # číslo další skladby se převezme až po uložení poslední (viz finished)
            self.bus.status.emit("rec", tr("Ukládám poslední skladbu…"), None, "normal")
            run_bg(lambda: rec.stop(complete=complete), self.bus, "rec", busy=False)

    def finished(self):
        self.bus.recording.emit("")
        rec, self._stopped = getattr(self, "_stopped", None), None
        if rec is not None and rec.number:
            self.start_no.setValue(rec.number)
        self.bstart.setEnabled(True)
        self.bus.busy.emit("rec", False)
        self.files._empty_hint.refresh()
        self.bus.status.emit("rec", tr("Záznam ukončen – uloženo skladeb: {n}", n=self.saved), None, "done")
        self.bus.notify.emit("rec")
        if self.shutdown.isChecked():
            ShutdownDialog.ask(self.window(), lambda: self.shutdown.setChecked(False))


# =================================================================== Remaster
class RemasterTab(QWidget):
    def __init__(self, bus, settings):
        super().__init__()
        self.gone = set()     # skladby odebrané ze seznamu – nezpracovat a nepředat dál
        self.bus, self.s = bus, settings
        self.cancel = threading.Event()
        lay = QVBoxLayout(self)
        h = QHBoxLayout()
        self.files = FileTable(tr("Zelená fajfka u názvu znamená, že je skladba hotová – remastering proběhl a upravený soubor je uložený ve výstupní složce. Místo uložení uvidíte po najetí myší na skladbu."))
        list_keys(self.files, lambda: self.remove(), lambda: self.add_files(), self)
        ListUndo(self.files, self, lambda r: self.files.item(r).text(),
                 lambda kind, paths: self.gone.difference_update(path_key(p) for p in paths))
        enable_file_drops(self, self._drop_paths, self.files)        # skladby i složky přetažené z Průzkumníka
        enable_files_menu(self.files, self._files_menu, self.delete_files)
        h.addWidget(with_search(self.files, self), 1)
        side = QVBoxLayout()
        for text, fn in ((tr("Přidat soubory…"), self.add_files), (tr("Přidat složku…"), self.add_folder)):
            b = QPushButton(text); b.clicked.connect(fn); side.addWidget(b)
            act = {tr("▲ Nahoru"): "up", tr("▼ Dolů"): "down", tr("Přidat soubory…"): "add"}.get(text)
            if act:
                key_tip(b, act)
            if fn is not None and text == tr("Očíslovat dle pořadí"):
                order_tip(b, tr("Očísluje skladby od 1 podle pořadí v seznamu (zvlášť pro každé album)."))
        for b in list_buttons(self, self.files, self.remove, self.delete_files):
            side.addWidget(b)
        side.addSpacing(10)
        self.bplay = QPushButton(); self.bplay.clicked.connect(self.toggle_play)
        side.addWidget(self.bplay)
        side.addSpacing(10)                          # odsazení jako u Uložit seznam… na Vypalování
        self.bcheck = QPushButton(tr("Zkontrolovat ticho")); self.bcheck.clicked.connect(self.check_silence)
        side.addLayout(side_help(self.bcheck, "silence"))
        side.addStretch(1)
        side.addWidget(list_total(self.files, lambda r: self.files.item(r).text()))
        side_w = QWidget(); side_w.setLayout(side); side.setContentsMargins(0, 0, 0, 0)
        self.side_w = side_w                         # šířku sjednotí Main pro všechny záložky
        h.addWidget(side_w)
        lay.addLayout(h, 3)
        self.checking = False
        self.files.itemDoubleClicked2.connect(lambda it: dbl_play(it.text(), self))
        self._play_ui(False)

        form = QFormLayout()
        self.ref = QLineEdit(self.s.value("rm/ref", ""))
        self.ref.textChanged.connect(lambda t: self.s.setValue("rm/ref", t))
        r = QHBoxLayout(); r.addWidget(self.ref)
        b = QPushButton("…"); b.setFixedWidth(32); b.clicked.connect(self.pick_ref); r.addWidget(b)
        bsel = QPushButton(tr("Použít vybranou")); bsel.clicked.connect(self.ref_from_list)
        bsel.setToolTip(tr("Použije jako referenci skladbu vybranou v seznamu."))
        r.addWidget(bsel)
        match_width(bsel, side_w)                             # stejně široké jako sloupec tlačítek nad ním
        form.addRow(tr("Referenční skladba:"), r)
        self.match = QCheckBox(tr("Přizpůsobit zvuk referenci (ekvalizace, šířka sterea)"))
        self.match.setChecked(self.s.value("rm/match", "true") in (True, "true"))
        form.addRow("", self.match)
        self.lufs = QDoubleSpinBox(); self.lufs.setRange(-30, -6); self.lufs.setSingleStep(0.5)
        self.lufs.setValue(float(self.s.value("rm/lufs", -14.0))); self.lufs.setSuffix(" LUFS")
        self.ceiling = QDoubleSpinBox(); self.ceiling.setRange(-6, 0); self.ceiling.setSingleStep(0.1)
        self.ceiling.setValue(float(self.s.value("rm/ceiling", -0.5))); self.ceiling.setSuffix(" dBFS")
        self.lufs.setFixedWidth(120); self.ceiling.setFixedWidth(120)
        self.norm = QCheckBox(tr("Společná hlasitost:"))
        self.norm.setChecked(self.s.value("rm/norm", "true") in (True, "true"))
        self.norm.toggled.connect(self.lufs.setEnabled)
        self.lufs.setEnabled(self.norm.isChecked())
        self.trim = QCheckBox(tr("Automaticky oříznout ticho")); self.trim.setChecked(self.s.value("rm/trim", "true") in (True, "true"))
        trim_row = with_help(self.trim, "trim")
        gap = QWidget(); gap.setFixedWidth(18)
        form.addRow(self.norm, hrow(self.lufs, tr("Max. špička:"), self.ceiling, help_button("loudness"),
                                    gap, trim_row, (QWidget(), 1)))
        self.bits = QComboBox(); self.bits.addItems(["FLAC 16 bit (CD)", "FLAC 24 bit", "MP3 320 kb/s", "FLAC 16 bit + MP3 320 kb/s"])
        self.bits.setCurrentIndex(int(self.s.value("rm/fmt", 0)))
        self.out = QLineEdit(self.s.value("rm/out", ""))
        self.bits.setFixedWidth(210)
        form.addRow(tr("Výstup:"), hrow(self.bits, tr("Výstupní složka:"), (folder_row(self.out, self, tr("Výstupní složka"), "rm/out"), 1)))
        lay.addLayout(form)
        self.status = QLabel(""); lay.addWidget(self.status)
        btns = QHBoxLayout()
        self.go = QPushButton(tr("Remasterovat vše")); self.go.clicked.connect(lambda: self.run())
        self.gosel = QPushButton(tr("Remasterovat vybrané")); self.gosel.clicked.connect(lambda: self.run(selected=True))
        self.bstop = QPushButton(tr("■ Zastavit").lstrip("●■ ")); self.bstop.setEnabled(False); self.bstop.clicked.connect(self.stop)
        btns.addWidget(self.go, 1); btns.addWidget(self.gosel, 1); btns.addWidget(self.bstop, 1)   # všechna tři stejně široká
        lay.addLayout(btns)
        self.bar = ProgressBar(); lay.addWidget(self.bar)
        self.log = LogBox("rm")
        lay.addWidget(self.log, 1)
        bus.progress.connect(self.on_progress)
        bus.rm_track.connect(self._track_state)

    def _ident(self, it):
        """Klíč skladby v řádku seznamu; stejný pro původní soubor, zálohu i remasterovanou verzi."""
        from core import backup
        if not it.data(IDENT):
            it.setData(IDENT, path_key(backup.origin_of(it.text())))
        return it.data(IDENT)

    def add_paths(self, paths, unique=True):
        """Přidá skladby; vrátí ty, které už byly remasterované: [(cesta, "remastered" / "earlier", popis)].
        unique: skladba, která v seznamu už je v jiné podobě (původní / záloha / remasterovaná), se podruhé
        nepřidá (vypíše se do self.same). Z více podob přidaných najednou má přednost původní soubor, pak záloha."""
        from core import backup
        have = {path_key(self.files.item(i).text()) for i in range(self.files.count())}
        paths = [p for p in sorted(paths) if p.lower().endswith(AUDIO_EXT) and path_key(p) not in have]
        self.same = []
        idents = {p: path_key(backup.origin_of(p)) for p in paths}
        if unique:
            rows = {self._ident(self.files.item(i)) for i in range(self.files.count())}
            rank = lambda p: 0 if idents[p] == path_key(p) else 2 if backup.read_mark(p) else 1
            keep = {}
            for p in sorted(paths, key=rank):
                if idents[p] in rows or idents[p] in keep:
                    self.same.append(p)
                else:
                    keep[idents[p]] = p
            paths = [p for p in paths if keep.get(idents[p]) == p]
        flagged, maps = [], {}
        for p in paths:
            if path_key(p) not in have:
                have.add(path_key(p))
                self.files.addItem(p)
                it = self.files.item(self.files.count() - 1)
                it.setData(IDENT, idents[p])
                mark = backup.read_mark(p)
                if mark:
                    can = backup.original_of(mark) is not None
                    tip = (tr("Remasterováno {d}. Do původní podoby ji vrátíte pravým tlačítkem myši → Vrátit do původní podoby.",
                              d=fmt_date(mark["date"])) if can
                           else tr("Remasterováno {d}. Záloha původní skladby není k dispozici.", d=fmt_date(mark["date"])))
                    apply_mark(it, "remastered", tip); it.setData(ICON_KIND, "restore")
                    flagged.append((p, "remastered", can))
                    continue
                h = backup.history_of(self.s, idents[p])
                if h and self._has_output(idents[p], h, maps):
                    apply_mark(it, "earlier", tr("Už byla remasterována {d} do {path}.", d=fmt_date(h[0]), path=h[1]))
                    flagged.append((p, "earlier", False))
        return flagged

    @staticmethod
    def _has_output(ident, h, maps):
        """Existuje ještě některý remasterovaný soubor skladby (i přejmenovaný)? maps = už prošlé složky."""
        from core import backup
        dsts = backup.outputs_of(h)
        if any(os.path.isfile(d) for d in dsts):
            return True
        for folder in {os.path.dirname(d) for d in dsts}:
            if folder not in maps:
                maps[folder] = backup.outputs_in(folder)
            if maps[folder].get(path_key(ident)):
                return True
        return False

    def backup_dir(self):
        return self.s.value("rm/backup_dir", "") or os.path.join(os.path.expanduser("~"), "Music", "Re-Master zálohy")

    def _user_add(self, paths):
        """Přidání skladeb uživatelem: upozorní na skladby, které už byly remasterované."""
        flagged = self.add_paths(paths)
        if self.same:
            names = [os.path.basename(p) for p in self.same]
            more = len(names) - 8
            QMessageBox.information(
                self, tr("Skladba už v seznamu je") if len(names) == 1 else tr("Skladby už v seznamu jsou"),
                tr("Skladba {name} už v seznamu je v jiné podobě (původní, záloha nebo remasterovaná), znovu se nepřidala.", name=names[0])
                if len(names) == 1 else
                tr("Tyto skladby už v seznamu jsou v jiné podobě (původní, záloha nebo remasterovaná), znovu se nepřidaly ({n}):", n=len(names))
                + "\n" + "\n".join(names[:8]) + (("\n" + tr("… a další ({n})", n=more)) if more > 0 else ""))
        if not flagged:
            return
        rem = [p for p, k, _ in flagged if k == "remastered"]
        ear = [p for p, k, _ in flagged if k == "earlier"]
        parts = []
        if rem:
            parts.append((tr("Skladba {name} už byla remasterována.", name=os.path.basename(rem[0])) if len(rem) == 1
                          else tr("{n} z přidaných skladeb už byly remasterované.", n=len(rem)))
                         + "\n" + tr("Jsou v seznamu označené ikonou ↺. Do původní podoby je vrátíte pravým tlačítkem myši → Vrátit do původní podoby."))
        if ear:
            parts.append(tr("Skladba {name} už byla dříve remasterována – je označená zelenou fajfkou.", name=os.path.basename(ear[0]))
                         if len(ear) == 1 else
                         tr("{n} z přidaných skladeb už byly dříve remasterované – jsou označené zelenou fajfkou.", n=len(ear)))
        QMessageBox.information(self, tr("Remastering"), "\n\n".join(parts))

    def forget(self, paths):
        """Skladby odebrané nebo smazané na záložce Záznam zmizí i odsud."""
        gone = {path_key(p) for p in paths}
        for r in reversed(range(self.files.count())):
            if path_key(self.files.item(r).text()) in gone:
                self.files.takeItem(r)
        self.gone.update(gone)

    def clear_all(self):
        self.files._undo.save_removed(range(self.files.count()))
        self.gone.update(path_key(self.files.item(i).text()) for i in range(self.files.count()))
        self.files.clear()

    def _sel_paths(self):
        return [it.text() for it in self.files.selectedItems()]

    def _files_menu(self, pos):
        paths = self._sel_paths()
        can = [p for p in paths if self._remastered_files(p)]
        extra = [(tr("Vrátit do původní podoby"), lambda: self.revert(can), bool(can) and not getattr(self.files, "_locked", False))]
        files_menu(self, self.files, pos, paths, self.remove, self.delete_files, extra=extra)

    def _remastered_files(self, path):
        """[(remasterovaný soubor, původní skladba)], které patří ke skladbě v seznamu.
        Po remasteringu je v seznamu dál původní skladba a remasterovaný soubor je ve výstupní složce;
        v seznamu ale může být i přímo remasterovaný soubor (přidaný z výstupní složky)."""
        from core import backup
        own = backup.read_mark(path)
        ident = path_key(backup.origin_of(path))
        dsts = [(COMPARE.get(path_key(path)) or {}).get("dst")]
        for h in (backup.history_of(self.s, ident), backup.history_of(self.s, path)):
            dsts += backup.outputs_of(h)
        found = {}

        def look(f):
            if path_key(f) in found or not os.path.isfile(f):
                return
            mark = backup.read_mark(f)
            orig = backup.original_of(mark)
            if orig and path_key(orig) != path_key(f) and path_key(backup.origin_of(f)) == ident:
                found[path_key(f)] = (f, orig)
        if own:
            look(path)
        for dst in dict.fromkeys(d for d in dsts if d):
            stem, n = os.path.splitext(dst)[0], len(found)
            for ext in (".flac", ".mp3"):                # výstup FLAC + MP3 jsou dva soubory
                look(stem + ext)
            if len(found) == n and not any(os.path.dirname(f) == os.path.dirname(dst) for f, _ in found.values()):
                for f in backup.outputs_in(os.path.dirname(dst)).get(ident, []):      # soubor mezitím někdo přejmenoval
                    look(f)
        return list(found.values())

    def _revert_file(self, p, orig):
        """Místo remasterovaného souboru p uloží původní skladbu. Vrací novou cestu (jiný formát = jiná přípona)."""
        import shutil
        from core import backup
        from PySide6.QtCore import QFile
        ext_o, ext_p = os.path.splitext(orig)[1].lower(), os.path.splitext(p)[1].lower()
        new = p
        if ext_o != ext_p:                      # jiný formát: původní skladba vedle, remasterovaná do Koše
            stem = os.path.splitext(p)[0]; new, i = stem + ext_o, 2
            while os.path.exists(new):
                new = f"{stem} ({i}){ext_o}"; i += 1
        shutil.copyfile(orig, new)
        backup.clear_mark(new)
        if new != p:
            QFile.moveToTrash(p)
        return new

    def _revert_row(self, p, new):
        """Řádek skladby po vrácení: bez značky a s hodnotami původní skladby."""
        for r in range(self.files.count()):
            it = self.files.item(r)
            if path_key(it.text()) != path_key(p):
                continue
            if new != p and isinstance(it, _PathItem):
                it.path = new
                QTableWidgetItem.setText(it, os.path.splitext(os.path.basename(new))[0])
            it.setIcon(QIcon()); it.setToolTip(new); it.setData(MARK, None); it.setData(ICON_KIND, None)
            it.setData(IDENT, None)
            if self.files.item(r, 4) is not None:
                self.files.item(r, 4).setText(new)
            for c in (2, 3):
                x = self.files.item(r, c)
                if x is not None:
                    x.setData(KEEP_LEVELS, None); x.setText("…"); x.setToolTip("")
            Levels.get().measure(new)

    def revert(self, paths):
        """Vrátí remasterované skladby do původní podoby ze zálohy (nebo z původního souboru, pokud ještě existuje).
        Je-li v seznamu původní skladba, nahradí se její remasterovaný soubor ve výstupní složce."""
        from core import backup
        from PySide6.QtCore import QFile
        if not paths:
            return
        q = (tr("Vrátit skladbu {name} do původní podoby?", name=os.path.basename(paths[0])) if len(paths) == 1
             else tr("Vrátit {n} skladeb do původní podoby?", n=len(paths)))
        box = QMessageBox(QMessageBox.Question, tr("Vrátit do původní podoby"), q, QMessageBox.Yes | QMessageBox.No, self)
        many = any(len({os.path.dirname(f) for f, _ in self._remastered_files(p)}) > 1 for p in paths)
        box.setInformativeText(tr("Remasterovaná verze se nahradí původní skladbou.")
                               + ("\n" + tr("Remasterovaná skladba je ve více složkách, vrátí se ve všech.") if many else ""))
        if box.exec() != QMessageBox.Yes:
            return
        ok = 0
        for p in paths:
            files = self._remastered_files(p)
            if not files:
                continue
            ident = backup.origin_of(p)
            PlayerDialog.forget([p] + [f for f, _ in files])
            try:
                row_new = p
                done_in = {}                         # FLAC + MP3 ve složce: původní skladba se vrátí jednou, druhý soubor do Koše
                for f, orig in sorted(files, key=lambda x: os.path.splitext(x[0])[1].lower() != os.path.splitext(x[1])[1].lower()):
                    folder = path_key(os.path.dirname(f))
                    if folder not in done_in:
                        done_in[folder] = self._revert_file(f, orig)
                    else:
                        QFile.moveToTrash(f)
                    kept = done_in[folder]
                    for k in [k for k, v in COMPARE.items() if path_key(v["dst"]) == path_key(f)]:
                        del COMPARE[k]
                    if path_key(f) == path_key(p):
                        row_new = kept
                    elif kept != f:                  # soubor zmizel i pro další záložky, místo něj je původní skladba
                        tag = self.window().tag
                        used = any(path_key(x) == path_key(f) for x in tag.paths())
                        self.bus.deleted.emit([f])
                        if used:
                            tag.add_paths([kept])
                    else:
                        Levels.get().measure(kept)   # nové hodnoty i na dalších záložkách
                        self.window().tag.reload(kept)
                COMPARE.pop(path_key(p), None)
                backup.history_remove(self.s, p); backup.history_remove(self.s, ident)
                self._revert_row(p, row_new)
                ok += 1
                self.bus.log.emit("rm", tr("{name}: vráceno do původní podoby.", name=os.path.basename(row_new)))
            except OSError as e:
                self.bus.log.emit("rm", tr("{name}: CHYBA – {e}", name=os.path.basename(p), e=e))
        if ok < len(paths):
            QMessageBox.warning(self, tr("Vrátit do původní podoby"),
                                tr("Některé skladby nešly vrátit – záloha ani původní soubor už neexistují."))

    def delete_files(self):
        res = trash_files(self, self._sel_paths())
        if res and res[0]:
            self.forget(res[0])
            self.bus.log.emit("rm", tr("Smazáno do Koše: {n} skladeb", n=len(res[0])))
            self.bus.deleted.emit(res[0])

    def _rm_paths(self):
        return [self.files.item(i).text() for i in range(self.files.count())]

    def _drop_paths(self, paths):
        """Přetažené skladby; výstupní složka jako u Přidat složku… (pokud ještě není zvolená)."""
        add_checked(self, paths, self._user_add, self._rm_paths)
        if paths and not self.out.text():
            self.out.setText(os.path.join(os.path.dirname(paths[0]), "remastered"))

    def add_recorded(self, path):
        """Nově nahraná skladba ze záložky Záznam."""
        self.add_paths([path])
        if not self.out.text():
            self.out.setText(os.path.join(os.path.dirname(path), "remastered"))

    def add_files(self):
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), last_dir("rm_src", last_dir("rm_files")), tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        if fs:
            remember_dir("rm_src", fs[0])
        add_checked(self, fs, self._user_add, self._rm_paths)

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"), folder_start("rm"))
        if d:
            remember_dir("rm_src", d)
            add_checked(self, [os.path.join(d, f) for f in os.listdir(d)], self._user_add, self._rm_paths)
            if not self.out.text():
                self.out.setText(os.path.join(d, "remastered"))

    def remove(self):
        self.files._undo.save_removed(it.row() for it in self.files.selectedItems())
        for r in sorted({it.row() for it in self.files.selectedItems()}, reverse=True):
            self.gone.add(path_key(self.files.item(r).text()))     # odebraná během remasteringu se už nezpracuje ani nepředá
            self.files.takeItem(r)

    # --- poslech vybrané skladby
    # --- poslech vybrané skladby – vždy v okně přehrávače
    def _play_ui(self, playing=False):
        from banner import tab_icon
        self.bplay.setText(tr("Přehrát"))
        self.bplay.setIcon(tab_icon("play", icon_color()))

    def toggle_play(self):
        it = self.files.currentItem() or (self.files.item(0) if self.files.count() else None)
        if it is None:
            QMessageBox.information(self, tr("Remastering"), tr("Vyberte v seznamu skladbu, kterou chcete přehrát."))
            return
        self.play(it.text())

    def play(self, path):
        PlayerDialog.open(path, self)

    # --- kontrola ticha na začátku a konci
    def check_silence(self):
        from core.audio_utils import load_audio, trim_silence
        items = self.files.selectedItems() or [self.files.item(i) for i in range(self.files.count())]
        paths = [it.text() for it in items]
        if not paths:
            QMessageBox.information(self, tr("Remastering"), tr("Přidejte skladby."))
            return
        self.checking = True
        self.go.setEnabled(False); self.gosel.setEnabled(False); self.bcheck.setEnabled(False)
        bus = self.bus
        self.silence = {}

        def job():
            n = len(paths)
            for i, p in enumerate(paths, 1):
                bus.progress.emit("rm", i, n, os.path.basename(p))
                try:
                    _, lead, tail = trim_silence(load_audio(p))
                    self.silence[p] = (lead, tail)
                except Exception as e:
                    bus.log.emit("rm", tr("{name}: CHYBA – {e}", name=os.path.basename(p), e=e))
        run_bg(job, bus, "rm")

    def _silence_done(self):
        """Výsledek kontroly: v seznamu vykřičník u skladeb s delším tichem, souhrn do protokolu."""
        LEAD, TAIL = 0.3, 1.0
        icon = warn_icon()
        bad = 0
        for i in range(self.files.count()):
            it = self.files.item(i)
            r = self.silence.get(it.text())
            if r is None:
                continue
            lead, tail = r
            name = os.path.basename(it.text())
            if lead > LEAD or tail > TAIL:
                bad += 1
                parts = []
                if lead > LEAD:
                    parts.append(tr("na začátku {s} s", s=num1(lead)))
                if tail > TAIL:
                    parts.append(tr("na konci {s} s", s=num1(tail)))
                txt = tr("Ticho {where}", where=" · ".join(parts))
                it.setIcon(icon); it.setToolTip(txt); it.setData(ICON_KIND, None); it.setData(MARK, "silence_warn")
                self.bus.log.emit("rm", f"{name}: {txt}")
            else:
                it.setIcon(ok_icon()); it.setToolTip(tr("Začátek i konec bez zbytečného ticha."))
                it.setData(ICON_KIND, "ok")          # po změně vzhledu se fajfka přebarví
                it.setData(MARK, "silence_ok")
        n = len(self.silence)
        self.bar.setRange(0, max(1, n)); self.bar.setValue(max(1, n))
        txt = (tr("Kontrola ticha: {bad} z {n} skladeb má delší ticho – při remasteringu ho odstraní volba Automaticky oříznout ticho.", bad=bad, n=n)
               if bad else tr("Kontrola ticha: všech {n} skladeb je v pořádku.", n=n))
        self.status.setText(txt)
        self.bus.log.emit("rm", txt)
        self.bus.status.emit("rm", txt, None, "done")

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
            if self.checking:
                txt = tr("Kontroluji ticho {i}/{n}: {name}", i=i, n=n, name=name)
            else:
                txt = tr("Remasteruji {i}/{n}: {name}", i=i, n=n, name=name)
                e = getattr(self, "_eta", None)
                left = eta_text(e["eta"].left(e["done"] / e["total"])) if e else ""
                if left:
                    txt += " · " + left
            self.status.setText(txt)
            self.bus.status.emit("rm", txt, (i - 1) / n, "normal")

    def _track_state(self, src, state, r):
        """Průběžně v seznamu: právě zpracovávaná skladba tučně s ikonou průběhu, hotové se zelenou fajfkou
        a s novou hlasitostí a špičkou (původní hodnoty v bublině)."""
        e = getattr(self, "_eta", None)
        key = path_key(src)
        row = next((i for i in range(self.files.count()) if path_key(self.files.item(i).text()) == key), None)
        if state == "working" and e is not None:
            e["cur"] = key
            if not getattr(self, "_work_timer", None):
                self._work_timer = QTimer(self); self._work_timer.setInterval(500)
                self._work_timer.timeout.connect(self._work_tick)
            e["t_cur"] = __import__("time").monotonic()
            self._work_timer.start()
        elif e is not None:
            e["done"] += e["secs"].get(key, 180)
            e["cur"] = None
            if getattr(self, "_work_timer", None):
                self._work_timer.stop()
        if row is None:
            return
        it = self.files.item(row)
        f = it.font(); f.setBold(state == "working")
        for c in range(self.files.columnCount()):
            x = self.files.item(row, c)
            if x is not None:
                x.setFont(f)
        if state == "working":
            it.setIcon(work_icon(0.0)); it.setData(ICON_KIND, None)
        elif state == "error":
            it.setIcon(warn_icon()); it.setData(ICON_KIND, None); it.setData(MARK, None)
            it.setToolTip(tr("Skladbu se nepodařilo remasterovat. Podrobnosti jsou v protokolu."))
        elif state == "done" and r:
            from core import backup
            same = r.get("from_original") and r.get("src_lufs") is not None
            backup.history_add(self.s, r.get("src") or src, r["dst"],      # při dalším přidání upozorní
                               *((r.get("lead_trim") or 0.0, r["lufs"] - r["src_lufs"]) if same else ()))
            it.setIcon(done_icon()); it.setData(ICON_KIND, None); it.setData(MARK, "done")
            it.setToolTip(done_tip(r["dst"]))
            num = lambda v: f"{0.0 if abs(v) < 0.05 else v:.1f}".replace("-", "−").replace(".", ",")
            for c, v, unit in ((2, r.get("lufs"), "LUFS"), (3, r.get("peak"), "dBFS")):
                x = self.files.item(row, c)
                if x is None or v is None:
                    continue
                old = x.text()
                x.setText(num(v)); x.setForeground(self.files.palette().color(QPalette.Text)); x.setData(KEEP_LEVELS, True)
                if old and old != "…":
                    x.setToolTip(bubble(tr("Před remasteringem: {v} {u}", v=old, u=unit)))
        else:
            it.setIcon(QIcon())

    def _work_tick(self):
        """Ikona právě zpracovávané skladby se plní podle odhadu průběhu."""
        e = getattr(self, "_eta", None)
        if not e or not e.get("cur"):
            return
        import time
        el = time.monotonic() - e["t_cur"]
        rate = e["done"] / max(1e-6, time.monotonic() - e["eta"].t0 - el) if e["done"] else None
        need = e["secs"].get(e["cur"], 180) / rate if rate else 60.0
        frac = min(0.95, el / max(1.0, need))
        for i in range(self.files.count()):
            if path_key(self.files.item(i).text()) == e["cur"]:
                self.files.item(i).setIcon(work_icon(frac))
                break

    def stop(self):
        self.cancel.set()
        self.bstop.setEnabled(False)
        txt = tr("Zastavuji po dokončení aktuální skladby…")
        self.status.setText(txt)
        self.bus.status.emit("rm", txt, None, "normal")

    def run(self, selected=False):
        if selected:
            # jen označené skladby, v pořadí seznamu
            files = [self.files.item(r).text() for r in sorted({it.row() for it in self.files.selectedItems()})]
            if self.files.count() and not files:
                QMessageBox.information(self, tr("Remastering"), tr("Označte v seznamu skladby, které chcete remasterovat."))
                return
        else:
            files = [self.files.item(i).text() for i in range(self.files.count())]
        out, ref = self.out.text().strip(), self.ref.text().strip()
        if not files or not out:
            QMessageBox.warning(self, tr("Remastering"), tr("Přidejte skladby a vyberte výstupní složku."))
            return
        if self.match.isChecked() and not os.path.isfile(ref):
            QMessageBox.warning(self, tr("Remastering"), tr("Vyberte referenční skladbu (nebo vypněte úpravu zvuku)."))
            return
        fmt_i = self.bits.currentIndex()
        size = sum(os.path.getsize(f) for f in files if os.path.isfile(f))
        need = size * (1.0, 1.5, 0.3, 1.3)[fmt_i]         # odhad podle velikosti zdrojových skladeb
        if self.s.value("rm/backup", "false") == "true":
            need += size                        # zálohy původních skladeb
        if not space_ok(self, out, int(need) + 50_000_000, tr("Remastering"), "rm"):
            return
        self.s.setValue("rm/out", out); self.s.setValue("rm/lufs", self.lufs.value())
        self.s.setValue("rm/norm", "true" if self.norm.isChecked() else "false")
        self.s.setValue("rm/ceiling", self.ceiling.value())
        self.s.setValue("rm/trim", "true" if self.trim.isChecked() else "false")
        self.s.setValue("rm/match", "true" if self.match.isChecked() else "false")
        opts = dict(reference=ref if self.match.isChecked() else None,
                    target_lufs=self.lufs.value() if self.norm.isChecked() else None,
                    ceiling_db=self.ceiling.value(), trim=self.trim.isChecked(),
                    bits=24 if self.bits.currentIndex() == 1 else 16)
        fmt = ("flac", "flac", "mp3", "flac+mp3")[self.bits.currentIndex()]
        self.s.setValue("rm/fmt", self.bits.currentIndex())
        self.go.setEnabled(False); self.gosel.setEnabled(False); self.bstop.setEnabled(True); self.bcheck.setEnabled(False)
        self.cancel.clear()
        bus, cancel = self.bus, self.cancel
        self.result = (0, len(files), False)
        self.produced = []
        self.failed = 0
        self.gone = set()
        gone = self.gone
        # odhad zbývajícího času podle délky skladeb (dlouhé skladby trvají déle)
        secs = {}
        for r_ in range(self.files.count()):
            secs[path_key(self.files.item(r_).text())] = parse_time(self.files.item(r_, 1).text()) or 180
        self._eta = dict(eta=Eta(), total=sum(secs.get(path_key(f), 180) for f in files) or 1, done=0.0, secs=secs,
                         cur=None)

        norm = lambda p: os.path.normcase(os.path.abspath(p))
        exts = {"mp3": (".mp3",), "flac+mp3": (".flac", ".mp3")}.get(fmt, (".flac",))
        used = set()
        # soubor z výstupní složky otevřený v přehrávači by ve Windows nešel přepsat
        if PlayerDialog._inst is not None and PlayerDialog._inst.path and norm(os.path.dirname(PlayerDialog._inst.path)) == norm(out):
            PlayerDialog.forget([PlayerDialog._inst.path])

        def target(name, ident, inp, inputs, outs):
            """Cesta výstupu bez přípony. Přepíše se jen dřívější výstup téže skladby (i přejmenovaný v Tagách).
            Zdrojová skladba, výstup jiné skladby ani cizí soubor stejného názvu se nepřepíše – výstup dostane
            číslo: „Název (2)“."""
            mine = {norm(p) for p in outs.get(ident, [])}

            def free(cand):
                for e in exts:
                    p = norm(cand + e)
                    if p in inputs or p in used:
                        return False
                    if os.path.exists(cand + e) and p not in mine and not backup_mod.same_audio(cand + e, inp):
                        return False
                return True
            base = os.path.join(out, os.path.splitext(name)[0])
            last = [d for d in backup_mod.outputs_of(history.get(ident)) if norm(d) in mine]
            stems = [os.path.splitext(p)[0] for p in last + outs.get(ident, [])]
            cand = next((c for c in ([base] if norm(base) in {norm(c) for c in stems} else []) + stems if free(c)), base)
            k = 2
            while not free(cand):
                cand, k = f"{base} ({k})", k + 1
            used.update(norm(cand + e) for e in exts)
            return cand

        from core import backup as backup_mod
        history = backup_mod.history(self.s)
        bk_dir = self.backup_dir() if self.s.value("rm/backup", "false") == "true" else None

        def job():
            import shutil
            import tempfile
            from core.remaster import remaster_file
            from core import backup, tags
            bk_run = backup.run_name(bk_dir) if bk_dir else ""    # každé spuštění má ve složce záloh vlastní podsložku
            os.makedirs(out, exist_ok=True)
            outs = backup.outputs_in(out)                         # čí jsou soubory, které ve výstupní složce už leží
            tmp, ref_in = None, opts["reference"]
            if ref_in and norm(os.path.dirname(ref_in)) == norm(out):
                # reference z výstupní složky se může během práce přepsat – všechny skladby dostanou její dosavadní podobu
                tmp = tempfile.mkdtemp(prefix="remaster-ref-")
                opts["reference"] = shutil.copyfile(ref_in, os.path.join(tmp, os.path.basename(ref_in)))
            plan = {}
            for f in files:
                # už remasterovaná skladba: vychází se z původní (opakovaným remasteringem by zvuk ztrácel dynamiku)
                orig = backup.original_of(backup.read_mark(f))
                plan[f] = orig if orig and not (ref_in and norm(f) == norm(ref_in)) else f
            inputs = {norm(p) for p in plan.values()}
            done = 0
            for i, f in enumerate(files, 1):
                if cancel.is_set():
                    break
                if path_key(f) in gone:
                    continue        # mezitím odebraná ze seznamu
                name = os.path.basename(f)
                bus.rm_track.emit(f, "working", None)
                bus.progress.emit("rm", i, len(files), name)
                try:
                    inp = plan[f]
                    if not os.path.isfile(inp):
                        raise FileNotFoundError(tr("Soubor na disku chybí."))
                    mark = backup.read_mark(f)
                    orig_src = backup.origin_of(f)                        # opakovaný remastering: původní zdroj zůstane
                    is_bk = backup.source_of(inp) is not None
                    base = target(os.path.basename(orig_src) if is_bk and not mark else name, path_key(orig_src), inp, inputs, outs)
                    dst = base + exts[0]
                    if ref_in and norm(dst) == norm(ref_in):
                        bus.log.emit("rm", tr("Referenční skladba leží ve výstupní složce a nahradí se novou verzí. Pro tento remastering program použije její dosavadní podobu."))
                    if inp != f:
                        bus.log.emit("rm", tr("{name}: vycházím z původní skladby, ne z už remasterované.", name=name))
                    # tagy a obal upravené v dřívějším výstupu zůstanou, pokud původní skladba není upravená později
                    old = {p: tags.snapshot(p) for p in (base + e for e in exts)
                           if os.path.isfile(p) and os.path.getmtime(p) >= os.path.getmtime(inp)}
                    if not old and inp != f:
                        old = {base + e: tags.snapshot(f) for e in exts}
                    bk = inp if is_bk else (mark or {}).get("backup") or None      # záloha je vždy první původní skladba
                    if bk_dir and not (bk and os.path.isfile(bk)):
                        try:
                            bk = backup.make_backup(inp, bk_dir, bk_run)
                        except OSError as e:
                            bus.log.emit("rm", tr("{name}: zálohu se nepodařilo vytvořit – {e}", name=name, e=e))
                    ref = f if ref_in and norm(f) == norm(ref_in) else opts["reference"]      # reference sama se nepřizpůsobuje
                    r = remaster_file(inp, dst, mp3_dst=base + ".mp3" if fmt == "flac+mp3" else None, **dict(opts, reference=ref))
                    for out_p in (base + e for e in exts):
                        if old.get(out_p):
                            tags.restore(out_p, old[out_p])
                        backup.write_mark(out_p, orig_src, bk)           # značka v souboru – pozná se i po přesunu
                        outs.setdefault(path_key(orig_src), []).append(out_p)
                    msg = tr("{name}: {lufs} LUFS, špička {peak} dBFS, ticho −{lead} s / −{tail} s",
                             name=name, lufs=r['lufs'], peak=r['peak'], lead=r['lead_trim'], tail=r['tail_trim'])
                    if r["quieter_by"]:
                        msg += tr(" – ztišeno o {db} dB kvůli špičkám", db=r['quieter_by'])
                    bus.log.emit("rm", msg)
                    remember_pair(inp, dst, r)
                    if inp != f:
                        COMPARE.pop(path_key(f), None) if path_key(f) != path_key(dst) else None
                    self.produced.append((f, dst))
                    done += 1
                    bus.rm_track.emit(f, "done", dict(r, dst=dst, src=orig_src, from_original=inp != f or not mark))
                except Exception as e:
                    bus.log.emit("rm", tr("{name}: CHYBA – {e}", name=name, e=e))
                    bus.rm_track.emit(f, "error", None)
                    self.failed += 1
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)
            self.result = (done, len(files), cancel.is_set())
        run_bg(job, bus, "rm")

    def finished(self):
        if self.checking:
            self.checking = False
            self.go.setEnabled(True); self.gosel.setEnabled(True); self.bcheck.setEnabled(True)
            self._silence_done()
            return
        self.go.setEnabled(True); self.gosel.setEnabled(True); self.bstop.setEnabled(False); self.bcheck.setEnabled(True)
        done, n, stopped = self.result
        self.bar.setRange(0, n); self.bar.setValue(done)
        txt = (tr("Zastaveno – zpracováno {d} z {n} skladeb", d=done, n=n) if stopped
               else tr("Hotovo: {n} skladeb, nepodařilo se: {e}", n=done, e=self.failed) if self.failed
               else tr("Hotovo: {n} skladeb", n=done))
        self.status.setText(txt)
        self.bus.status.emit("rm", txt, None, "normal" if stopped else "error" if self.failed else "done")
        # dál jdou jen skladby, které v seznamu zůstaly (odebrané během remasteringu ne)
        have = {self.files.item(i).text() for i in range(self.files.count())}
        out = [dst for src, dst in getattr(self, "produced", []) if src in have and os.path.isfile(dst)]
        # zelená fajfka u hotových skladeb (zůstává i po posunu v seznamu)
        for r in range(self.files.count()):
            it = self.files.item(r)
            dst = next((d for s_, d in getattr(self, "produced", []) if s_ == it.text() and os.path.isfile(d)), None)
            if dst:
                it.setIcon(done_icon()); it.setData(MARK, "done")
                it.setToolTip(done_tip(dst))
        if out:
            main = self.window()
            if hasattr(main, "sync_replace"):      # Synchronizovat záložky: remasterovaná nahradí původní
                main.sync_replace({src: dst for src, dst in self.produced if src in have and os.path.isfile(dst)})
            self.bus.remastered.emit(out)
            self.bus.log.emit("rm", tr("Původní a remasterovanou verzi porovnáte v přehrávači – tlačítko Přehrát, pak přepínač Původní / Remasterovaná."))
            self.bus.log.emit("rm", tr("Když se vám některá skladba nelíbí, klikněte na ni pravým tlačítkem myši a zvolte Vrátit do původní podoby."))
        if not stopped:
            self.bus.notify.emit("rm")


IMAGE_EXT = (".jpg", ".jpeg", ".png")


def dropped_paths(mime):
    """Soubory přetažené z Průzkumníka; u složky soubory v ní."""
    out = []
    for u in mime.urls() if mime.hasUrls() else []:
        p = u.toLocalFile()
        if not p:
            continue
        if os.path.isdir(p):          # jako Přidat složku…: jen soubory přímo ve složce (ne např. podsložka remastered)
            out += [os.path.join(p, f) for f in sorted(os.listdir(p)) if os.path.isfile(os.path.join(p, f))]
        else:
            out.append(p)
    return out


class _DropOverlay(QWidget):
    """Při přetahování souborů přes záložku: čárkovaný rámeček v barvě motivu a popisek, co se stane."""

    def __init__(self, page):
        super().__init__(page)
        self.text = ""
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def show_text(self, text):
        self.text = text
        self.setGeometry(self.parentWidget().rect()); self.raise_(); self.show(); self.update()

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter, QPen, QColor
        from PySide6.QtCore import QRectF
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        acc = QColor(accent())
        bg = QColor(self.palette().color(QPalette.Window)); bg.setAlpha(250)
        r = QRectF(self.rect()).adjusted(6, 6, -6, -6)
        p.setBrush(bg); pen = QPen(acc, 2); pen.setDashPattern([5, 4]); p.setPen(pen)
        p.drawRoundedRect(r, 10, 10)
        f = self.font(); f.setPointSizeF(f.pointSizeF() * 1.35); f.setBold(True); p.setFont(f)
        p.setPen(self.palette().color(QPalette.WindowText))
        p.drawText(r.adjusted(30, 0, -30, 0), Qt.AlignCenter | Qt.TextWordWrap, self.text)
        p.end()


class _FileDrops(QObject):
    """Přetažení skladeb (a složek) z Průzkumníka kamkoli na záložku; na Tagy i obrázku obalu."""

    def __init__(self, page, add_paths, exts, on_image=None):
        super().__init__(page)
        self.page, self.add, self.exts, self.on_image = page, add_paths, exts, on_image
        self.overlay = _DropOverlay(page)
        page.setAcceptDrops(True)
        page.installEventFilter(self)

    def _split(self, mime):
        paths = dropped_paths(mime)
        audio = [p for p in paths if p.lower().endswith(self.exts)]
        image = next((p for p in paths if p.lower().endswith(IMAGE_EXT)), None) if self.on_image else None
        return audio, image

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        t = e.type()
        if t in (QEvent.DragEnter, QEvent.DragMove, QEvent.Drop) and getattr(self.page, "_locked", False) \
                and e.source() is None:
            e.ignore(); return True              # během práce na záložce se nic nepřidává
        if t in (QEvent.DragEnter, QEvent.DragMove):
            if e.source() is not None:           # přetahování uvnitř aplikace (pořadí v seznamu) neřešíme
                return False
            audio, image = self._split(e.mimeData())
            if not audio and not image:
                e.ignore(); return True
            e.acceptProposedAction()
            if t == QEvent.DragEnter:
                if audio:
                    msg = tr("Pusťte – do seznamu se přidají skladby: {n}", n=len(audio))
                else:
                    msg = tr("Pusťte – obrázek se použije jako obal alba")
                self.overlay.show_text(msg)
            return True
        if t == QEvent.DragLeave:
            self.overlay.hide(); return False
        if t == QEvent.Drop:
            self.overlay.hide()
            if e.source() is not None:
                return False
            audio, image = self._split(e.mimeData())
            e.acceptProposedAction()
            if audio:
                QTimer.singleShot(0, lambda: self.add(audio))
            elif image:
                QTimer.singleShot(0, lambda: self.on_image(image))
            return True
        return False


class _EmptyHint(QObject):
    """Šedý popisek uprostřed prázdného seznamu: jak do něj skladby dostat."""

    def __init__(self, view, cover, text=None, hide_when=None):
        super().__init__(view)
        from PySide6.QtWidgets import QLabel
        self.view, self.cover = view, cover
        self.text, self.hide_when = text, hide_when     # vlastní text (Záznam) a kdy ho schovat (během nahrávání)
        self.movable = isinstance(view, MovableTable)      # Tagy a Vypalování: pořadí jde měnit
        self.lbl = QLabel(view.viewport()); self.lbl.setAlignment(Qt.AlignCenter); self.lbl.setWordWrap(True)
        self.lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.lbl.setStyleSheet("color: #888780; background: transparent;")
        view.viewport().installEventFilter(self)
        m = view.model()
        for sig in (m.rowsInserted, m.rowsRemoved, m.modelReset):
            sig.connect(lambda *_: self.refresh())
        self.refresh()

    def refresh(self):
        try:
            self._refresh()
        except RuntimeError:          # seznam se právě ruší (zavírání aplikace)
            pass

    def _refresh(self):
        from core import shortcuts as sc
        if self.text:
            self.lbl.setText(tr(self.text))
            self.lbl.setGeometry(self.view.viewport().rect().adjusted(20, 0, -20, 0))
            self.lbl.setVisible(self.view.model().rowCount() == 0 and not (self.hide_when and self.hide_when()))
            return
        text = tr("Přetáhněte sem skladby nebo celou složku z Průzkumníka.")
        if self.cover:
            text += "\n" + tr("Přetažený obrázek se použije jako obal alba.")
        text += "\n" + tr("Nebo použijte tlačítko Přidat soubory… ({k}).", k=sc.pretty(sc.key("add")))
        if self.movable:
            text += "\n\n" + order_text()
        self.lbl.setText(text)
        self.lbl.setGeometry(self.view.viewport().rect().adjusted(20, 0, -20, 0))
        self.lbl.setVisible(self.view.model().rowCount() == 0)

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.Resize:
            self.refresh()
        return False


def enable_file_drops(page, add_paths, view, exts=AUDIO_EXT, on_image=None):
    """Přetažení z Průzkumníka kamkoli na záložku + nápověda v prázdném seznamu."""
    page._file_drops = _FileDrops(page, add_paths, exts, on_image)
    view._empty_hint = _EmptyHint(view, on_image is not None)


class CoverBox(QLabel):
    """Čtverec obalu alba: přesný čárkovaný rámeček se zaoblenými rohy, obrázek oříznutý do rámečku."""

    on_double_click = None

    def mouseDoubleClickEvent(self, e):
        # dvojklik na prázdný obal otevře výběr obalu (Z disku / Z internetu)
        if self.on_double_click and not getattr(self, "cover", False) and self.isEnabled():
            self.on_double_click()
        else:
            super().mouseDoubleClickEvent(e)

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter, QPen, QPainterPath
        from PySide6.QtCore import QRectF
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        pal = self.palette()
        path = QPainterPath(); path.addRoundedRect(r, 5, 5)
        p.fillPath(path, pal.color(pal.ColorRole.Base))
        pm = self.pixmap()
        has_cover = pm is not None and not pm.isNull() and getattr(self, "cover", False)
        if pm is not None and not pm.isNull():
            if has_cover:
                p.save(); p.setClipPath(path)
                pw, ph = pm.width(), pm.height(); side = min(pw, ph)
                p.drawPixmap(r, pm, QRectF((pw - side) / 2, (ph - side) / 2, side, side))
                p.restore()
            else:
                w, h = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
                p.drawPixmap(QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), pm, QRectF(pm.rect()))
        pen = QPen(pal.color(pal.ColorRole.Mid), 1)
        if not has_cover:
            pen.setDashPattern([4, 3])
        p.setPen(pen); p.setBrush(Qt.NoBrush); p.drawPath(path)
        p.end()


class _ListKeys(QObject):
    """Klávesy seznamu skladeb (dají se změnit v Nastavení → Klávesové zkratky)."""

    def __init__(self, view, on_delete, on_insert):
        super().__init__(view)
        self.fns = {"remove": on_delete}
        self.shift_delete = None      # volitelně smazat i z disku (výchozí Shift+Delete)
        self.on_move = None           # volitelně posun označené skladby (výchozí Ctrl+↑ / Ctrl+↓)

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        from core import shortcuts
        if e.type() != QEvent.KeyPress:
            return False
        a = shortcuts.action(e, shortcuts.LISTS)
        if a in ("remove", "delete", "up", "down") and getattr(obj, "_locked", False):
            return True                  # během práce se seznam nemění
        fn = {"remove": self.fns["remove"], "delete": self.shift_delete,
              "up": self.on_move and (lambda: self.on_move(-1)),
              "down": self.on_move and (lambda: self.on_move(1))}.get(a)
        if fn:
            if a in ("up", "down"):
                fn()                     # posun hned, ať jde držet klávesu
                if getattr(obj, "_sort_reset", None):
                    obj._sort_reset()
                from PySide6.QtCore import QItemSelectionModel
                r = obj.currentRow()     # označená zůstane jen posunutá skladba
                if r >= 0:
                    obj.selectionModel().setCurrentIndex(obj.model().index(r, 0),
                                                         QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)
            else:
                QTimer.singleShot(0, fn)     # dialog až po zpracování klávesy
            return True
        return False


def list_keys(view, on_delete, on_insert, page=None, on_move=None):
    """Klávesa Delete smaže označené skladby (jen když je aktivní seznam – při úpravě buňky maže text),
    Insert otevře přidání souborů kdekoli na záložce (`page`), i když seznam nemá fokus."""
    add_files = on_insert

    def sel_rows():
        return sorted({i.row() for i in view.selectedIndexes()})

    def keep(row):
        """Po smazání / přidání zůstane označený řádek a fokus v seznamu – další Delete funguje hned."""
        n = view.rowCount()
        if n:
            row = max(0, min(row, n - 1))
            view.setCurrentCell(row, 0)
            view.selectRow(row)
            view.scrollToItem(view.item(row, 0))
        view.setFocus()

    def do_delete():
        rows = sel_rows()
        if not rows:
            return
        on_delete()
        keep(rows[0])            # další skladba se posune na místo smazané

    def do_insert():
        before = view.rowCount()
        cur = view.currentRow()
        add_files()
        keep(before if view.rowCount() > before else max(cur, 0))   # první nově přidaná, jinak původní

    view._list_keys = _ListKeys(view, do_delete, do_insert)
    view._list_keys.on_move = on_move
    view.installEventFilter(view._list_keys)
    if page is not None:
        _InsertKey.register(page, do_insert)


class _InsertKey(QObject):
    """Klávesa Insert (nebo vlastní klávesa pro přidání skladeb) pro celou záložku. Zachytává se na úrovni aplikace (ne přes QShortcut),
    aby fungovala vždy: ať má fokus tlačítko, pole, seznam, nebo nic, a i na numerické klávesnici."""
    _inst = None

    def __init__(self):
        super().__init__(QApplication.instance())
        self.pages = []

    @classmethod
    def register(cls, page, fn, action="add"):
        """action: "add" (přidat skladby), "find" (hledat v seznamu) nebo "undo" (vrátit zpět) – klávesy z Nastavení."""
        if cls._inst is None:
            cls._inst = cls()
            QApplication.instance().installEventFilter(cls._inst)
        cls._inst.pages.append((page, fn, action))

    def run(self, act, fw=None):
        """Spustí akci na viditelné záložce, které patří prvek s fokusem (nebo hlavní okno)."""
        fw = fw or QApplication.focusWidget()
        for page, fn, a in self.pages:
            if a != act:
                continue
            try:
                if not page.isVisible():
                    continue
                if fw is None or fw is page or page.isAncestorOf(fw) or fw.window() is page.window():
                    if not getattr(page, "_locked", False):        # během práce se nepřidává ani nevrací
                        QTimer.singleShot(0, fn)
                    return True
            except RuntimeError:          # záložka už neexistuje (např. po změně jazyka)
                continue
        return False

    @classmethod
    def bind(cls, window):
        """Klávesa pro přidání skladeb i jako zkratka hlavního okna (QShortcut). Ve Windows se klávesa Insert
        nemusí do filtru událostí vůbec dostat – zkratka okna zachytí stisk dřív než jakýkoli prvek."""
        from PySide6.QtGui import QShortcut, QKeySequence
        from core import shortcuts
        if cls._inst is None:
            return
        old = getattr(window, "_add_shortcut", None)
        if old is not None:
            old.setParent(None); old.deleteLater()
        k = shortcuts.key("add")
        if not k:
            window._add_shortcut = None
            return
        sc = QShortcut(QKeySequence(k), window)
        sc.setContext(Qt.WindowShortcut)
        sc.activated.connect(lambda: cls._inst.run("add"))
        window._add_shortcut = sc

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        from core import shortcuts
        if e.type() != QEvent.KeyPress:
            return False
        act = shortcuts.action(e, shortcuts.LISTS)
        if act not in ("add", "find", "undo"):
            return False
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            return False
        fw = QApplication.focusWidget()
        if act == "undo" and isinstance(fw, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
            return False                  # v textovém poli vrací Ctrl + Z psaní, ne seznam
        return self.run(act, fw)


def _plain(t):
    """Text pro hledání: malá písmena bez diakritiky (hledání „cerveny“ najde „Červený“)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.casefold()) if unicodedata.category(c) != "Mn")


class _SearchBar(QFrame):
    """Malé plovoucí okénko pro hledání (jako ve Firefoxu po Ctrl + F). Nezabírá místo: objeví se jen po klávese
    pro hledání, za úchyt jde přetáhnout kamkoli na obrazovku (i mimo seznam), Esc nebo × ho zavře."""

    def __init__(self, table):
        from PySide6.QtWidgets import QLineEdit, QToolButton
        super().__init__(table)
        self.table = table
        self.setObjectName("searchBar")
        self.setAutoFillBackground(True)
        h = QHBoxLayout(self); h.setContentsMargins(4, 5, 5, 5); h.setSpacing(6)
        grip = QLabel("⠿"); grip.setCursor(Qt.SizeAllCursor); grip.setStyleSheet("color: #888780; font-size: 16px; padding: 0 2px;")
        grip.setToolTip(tr("Přetažením okénko posunete kamkoli na obrazovku."))
        grip.installEventFilter(self); self.grip = grip; self._drag = None
        self.pos_key = None          # kde si pamatovat umístění (nastaví with_search)
        h.addWidget(grip)
        self.ed = QLineEdit(); self.ed.setClearButtonEnabled(True); self.ed.setMinimumWidth(220)
        self.info = QLabel(""); self.info.setStyleSheet("color: #888780;")
        close = QToolButton(); close.setText("✕"); close.setAutoRaise(True); close.setToolTip(tr("Zavře hledání (Esc)"))
        close.clicked.connect(self.close_bar)
        h.addWidget(self.ed, 1); h.addWidget(self.info); h.addWidget(help_button("search")); h.addWidget(close)
        self.ed.setProperty("searchBox", True)
        self.ed._placeholder = self.placeholder
        self.placeholder()
        self.ed.textChanged.connect(self.apply)
        self.ed.keyPressEvent = self._key
        table.installEventFilter(self)
        m = table.model()
        m.rowsInserted.connect(lambda *_: QTimer.singleShot(0, self.apply))
        m.rowsRemoved.connect(lambda *_: QTimer.singleShot(0, self.apply))
        m.dataChanged.connect(lambda *_: self.ed.text() and self.apply())
        table.selectionModel().selectionChanged.connect(self.drop_hidden)
        self.hide()

    def placeholder(self):
        self.ed.setPlaceholderText(tr("Hledat v seznamu…"))

    def open_bar(self):
        if self.parent() is not self.table.window():           # samostatné okénko nad oknem aplikace
            self.setParent(self.table.window(), Qt.Tool | Qt.FramelessWindowHint)
        bg = self.table.palette().color(QPalette.Window).name()      # barvy podle aktuálního motivu
        self.setStyleSheet(f"QFrame#searchBar {{ background: {bg}; border: 1px solid {accent()}; border-radius: 6px; }}")
        self.place(); self.show(); self.raise_(); self.activateWindow()
        self.ed.setFocus(); self.ed.selectAll()

    def close_bar(self):
        self.ed.clear(); self.hide()
        if self.table.isVisible():
            self.table.window().activateWindow(); self.table.setFocus()

    def place(self):
        """Umístění: naposledy přetažené místo na obrazovce, jinak pravý horní roh seznamu."""
        self.adjustSize()
        w = max(self.sizeHint().width(), 380); h = self.sizeHint().height()
        hh = self.table.horizontalHeader()
        p = self.table.mapToGlobal(QPoint(self.table.width() - w - 10, hh.height() + 6))
        saved = QSettings("Hudebnik", "Hudebnik").value(self.pos_key) if self.pos_key else None
        if saved:
            try:
                p = QPoint(*(int(v) for v in str(saved).split(",")))
            except ValueError:
                pass
        scr = QApplication.screenAt(p) or QApplication.primaryScreen()      # monitor mezitím odpojený → zpět na obrazovku
        r = scr.availableGeometry()
        p = QPoint(max(r.left(), min(p.x(), r.right() - w)), max(r.top(), min(p.y(), r.bottom() - h)))
        self.setGeometry(p.x(), p.y(), w, h)

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        t = e.type()
        if obj is self.table:
            if t == QEvent.Hide and self.isVisible():       # jiná záložka nebo zavřené okno: hledání se zavře
                self.close_bar()
            return False
        if obj is self.grip:               # přetahování okénka za úchyt – kamkoli na obrazovku
            if t == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
                self._drag = e.globalPosition().toPoint() - self.pos(); return True
            if t == QEvent.MouseMove and self._drag is not None:
                self.move(e.globalPosition().toPoint() - self._drag); return True
            if t == QEvent.MouseButtonRelease and self._drag is not None:
                self._drag = None
                if self.pos_key:
                    QSettings("Hudebnik", "Hudebnik").setValue(self.pos_key, f"{self.x()},{self.y()}")
                return True
        return False

    def _key(self, e):
        from PySide6.QtWidgets import QLineEdit
        if e.key() == Qt.Key_Escape:
            self.close_bar(); return
        if e.key() in (Qt.Key_Down, Qt.Key_Return, Qt.Key_Enter):    # do seznamu na první nalezenou skladbu
            for r in range(self.table.rowCount()):
                if not self.table.isRowHidden(r):
                    self.table.setFocus(); self.table.selectRow(r); return
        QLineEdit.keyPressEvent(self.ed, e)

    def apply(self, *_):
        words = _plain(self.ed.text()).split()
        t = self.table; n, shown = t.rowCount(), 0
        for r in range(n):
            ok = True
            if words:
                hay = " ".join(_plain(QTableWidgetItem.text(t.item(r, c)) if t.item(r, c) else "") for c in range(t.columnCount()))
                ok = all(w in hay for w in words)
            t.setRowHidden(r, not ok); shown += ok
        self.info.setText(tr("{a} z {n}", a=shown, n=n) if words else "")
        self.drop_hidden()

    def drop_hidden(self, *_):
        """Skryté (nenalezené) skladby nesmí zůstat označené – Odebrat / Smazat se jich nedotkne."""
        from PySide6.QtCore import QItemSelectionModel
        sm = self.table.selectionModel()
        for r in {i.row() for i in sm.selectedIndexes() if self.table.isRowHidden(i.row())}:
            sm.select(self.table.model().index(r, 0), QItemSelectionModel.Deselect | QItemSelectionModel.Rows)


def with_search(table, page):
    """Hledání v seznamu: plovoucí lišta nad seznamem, otevře ji klávesa z Nastavení (výchozí Ctrl + F)
    nebo položka v nabídce pravého tlačítka. Vrací seznam beze změny – nezabírá žádné místo."""
    table._search = _SearchBar(table)
    table._search.pos_key = "ui/search_pos"     # místo okénka na obrazovce (společné pro všechny záložky)
    _InsertKey.register(page, table._search.open_bar, "find")
    return table


def fit_small_columns(table, samples, pad=12):
    """Úzké sloupce s pevnou šířkou: název i obsah se vejdou a mají stejný okraj vlevo i vpravo,
    takže název je přesně uprostřed (ResizeToContents ho v některých písmech tlačil doleva)."""
    hh = table.horizontalHeader()
    fm = QFontMetrics(hh.font()); bold = QFont(hh.font()); bold.setBold(True); fmb = QFontMetrics(bold)
    for c, sample in samples.items():
        it = table.horizontalHeaderItem(c)
        head = it.text() if it else ""
        w = max(fmb.horizontalAdvance(head), fm.horizontalAdvance(sample)) + 2 * pad
        hh.setSectionResizeMode(c, QHeaderView.Fixed)
        table.setColumnWidth(c, w)


def compact_rows(table):
    """Nízké řádky tabulky – jen o kousek vyšší než text."""
    vh = table.verticalHeader()
    h = table.fontMetrics().height() + 2
    vh.setMinimumSectionSize(h)
    vh.setDefaultSectionSize(h)
    table.setStyleSheet("QTableWidget::item { padding: 0 4px; }")
    # názvy sloupců vždy netučně (Qt je jinak ztuční u sloupců s vybranou buňkou – na každé záložce jinak)
    table.horizontalHeader().setHighlightSections(False)
    table.verticalHeader().setHighlightSections(False)


class SideTabBar(QTabBar):
    """Lišta záložek: nahoře běžně, vlevo s vodorovným textem (ikona + název vedle sebe)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setDrawBase(False)     # Fusion jinak kreslí nad záložkami rušivou čáru

    def west(self):
        return self.shape() in (QTabBar.RoundedWest, QTabBar.TriangularWest)

    def tabSizeHint(self, i):
        sz = super().tabSizeHint(i)
        if not self.west():
            return sz
        from PySide6.QtCore import QSize
        fm = self.fontMetrics()
        f = QFont(self.font()); f.setBold(True)
        tw = QFontMetrics(f).horizontalAdvance(self.tabText(i)) if self.tabText(i) else 0
        icon = self.iconSize().width() if not self.tabIcon(i).isNull() else 0
        w = 10 + icon + (7 if icon and tw else 0) + tw + 12
        return QSize(max(w, 36), fm.height() + 12)

    def paintEvent(self, e):
        if not self.west():
            return super().paintEvent(e)
        from PySide6.QtWidgets import QStylePainter, QStyleOptionTab, QStyle
        p = QStylePainter(self)
        for i in range(self.count()):
            opt = QStyleOptionTab(); self.initStyleOption(opt, i)
            p.drawControl(QStyle.CE_TabBarTabShape, opt)
            r = self.tabRect(i)
            if i == self.currentIndex():
                # označení aktivní záložky stejné jako u vodorovných: pruh v barvě motivu
                # stejné tloušťky, jen podél levého okraje a se zaoblenými rohy záložky
                from PySide6.QtGui import QPainterPath
                from PySide6.QtCore import QRectF
                p.save(); p.setRenderHint(p.RenderHint.Antialiasing)
                tab = QPainterPath(); tab.addRoundedRect(QRectF(r).adjusted(0.5, 0.5, 6, -0.5), 6, 6)
                p.setClipPath(tab)
                p.fillRect(QRectF(r.left(), r.top(), 3.5, r.height()), QColor(accent()))
                p.restore()
            x = r.left() + 10
            ic = self.tabIcon(i)
            if not ic.isNull():
                s = self.iconSize()
                ic.paint(p, x, r.center().y() - s.height() // 2, s.width(), s.height())
                x += s.width() + 7
            if self.tabText(i):
                f = QFont(self.font()); f.setBold(i == self.currentIndex()); p.setFont(f)
                p.setPen(self.palette().color(QPalette.WindowText) if i == self.currentIndex()
                         else QColor(TAB_DIM.get(getattr(self, "theme", "light"), "#888780")))
                p.drawText(QRect(x, r.top(), r.right() - x, r.height()), Qt.AlignVCenter | Qt.AlignLeft, self.tabText(i))


def tab_layout(tabs, west, theme="light"):
    """Rozmístění záložek: nahoře, dole, nebo vlevo (svisle). `west` je True/False nebo "top"/"bottom"/"left"."""
    pos = west if isinstance(west, str) else ("left" if west else "top")
    bar = tabs.tabBar()
    if isinstance(bar, SideTabBar):
        bar.theme = theme
    tabs.setTabPosition({"left": QTabWidget.West, "bottom": QTabWidget.South}.get(pos, QTabWidget.North))
    tabs.setProperty("west", "true" if pos == "left" else "false")
    tabs.setProperty("south", "true" if pos == "bottom" else "false")
    tabs.style().unpolish(tabs); tabs.style().polish(tabs)
    bar.update()


class _PathItem(QTableWidgetItem):
    """Buňka s názvem skladby; text() vrací celou cestu k souboru (jako položka dřívějšího seznamu)."""

    def __init__(self, path):
        super().__init__(os.path.splitext(os.path.basename(path))[0])
        self.path = path
        self.setToolTip(path)

    def text(self):
        return self.path

    def clone(self):
        it = _PathItem(self.path)
        for role in (Qt.ForegroundRole, Qt.DecorationRole, Qt.ToolTipRole, ICON_KIND, MARK, IDENT):
            it.setData(role, self.data(role))
        return it


def _copy_item(it):
    """Kopie položky tabulky. Musí vzniknout v Pythonu: o smazání položky vytvořené uvnitř Qt (it.clone())
    se PySide nedozví a program pak může spadnout, až na stejném místě v paměti vznikne jiný objekt."""
    if it is None or isinstance(it, _PathItem):
        return it.clone() if it is not None else None
    new = QTableWidgetItem()
    for role in [*range(0, 16), *range(Qt.UserRole, Qt.UserRole + 64)]:
        value = it.data(role)
        if value is not None:
            new.setData(role, value)
    new.setFlags(it.flags())
    return new


class Levels(QObject):
    """Měření hlasitosti (LUFS) a špičky skladeb na pozadí, výsledky se pamatují (cesta + čas změny)."""
    done = Signal(str, object, object)
    _inst = None

    @classmethod
    def get(cls):
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def __init__(self):
        super().__init__()
        import queue
        self.q = queue.Queue(); self.cache = {}
        threading.Thread(target=self._run, daemon=True).start()

    def measure(self, path):
        try:
            key = (path_key(path), os.path.getmtime(path))
        except OSError:
            return
        if key in self.cache:
            QTimer.singleShot(0, lambda: self.done.emit(path, *self.cache[key]))
        else:
            self.q.put((path, key))

    def now(self, path):
        """(LUFS, špička) hned – z paměti, nebo změří (pro kontrolu před vypálením)."""
        try:
            key = (path_key(path), os.path.getmtime(path))
        except OSError:
            return (None, None)
        if key not in self.cache:
            self._compute(path, key)
        return self.cache[key]

    def _run(self):
        while True:
            path, key = self.q.get()
            if key not in self.cache:
                self._compute(path, key)
            self.done.emit(path, *self.cache[key])

    def _compute(self, path, key):
        import numpy as np
        try:
            import soundfile as sf, pyloudnorm as pyln
            x, sr = sf.read(path, dtype="float64", always_2d=True)
            lufs = pyln.Meter(sr).integrated_loudness(x)
            pk = float(np.abs(x).max()) if len(x) else 0.0
            self.cache[key] = (round(lufs, 1) if np.isfinite(lufs) else None,
                               round(20 * np.log10(pk), 1) if pk > 0 else None)
        except Exception:
            try:     # MP3, M4A … přes společné načítání aplikace
                from core.audio_utils import load_audio, SR
                import pyloudnorm as pyln
                x = load_audio(path).astype(np.float64)
                lufs = pyln.Meter(SR).integrated_loudness(x); pk = float(np.abs(x).max())
                self.cache[key] = (round(lufs, 1) if np.isfinite(lufs) else None,
                                   round(20 * np.log10(pk), 1) if pk > 0 else None)
            except Exception:
                self.cache[key] = (None, None)


def _sort_key(kind, it):
    """Klíč pro řazení buňky: text (čísla v názvech přirozeně: 2 < 10), čas m:ss, číslo (−14,2). Prázdné vždy na konec."""
    import re
    t = (it.data(Qt.DisplayRole) or "").strip() if it is not None else ""
    if kind == "time":
        d = it.data(Qt.UserRole) if it is not None else None
        if isinstance(d, (int, float)):
            return (0, float(d))
        m = re.fullmatch(r"(\d+):(\d\d)", t)
        return (0, int(m[1]) * 60 + int(m[2])) if m else (1, 0)
    if kind == "num":
        try:
            return (0, float(t.replace("−", "-").replace(",", ".")))
        except ValueError:
            return (1, 0)
    if not t or t == "–":
        return (1, [])
    return (0, [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", t.casefold()) if x])


def enable_header_sort(table, kinds, on_sorted=None):
    """Kliknutí na záhlaví sloupce seřadí seznam podle něj (další kliknutí obráceně).
    Seřadí se jednou – pořadí jde pak dál měnit ručně (myší, klávesami); šipka v záhlaví pak zmizí."""
    hh = table.horizontalHeader()
    state = {"col": None, "desc": False}
    tips = {c: table.horizontalHeaderItem(c).toolTip() for c in kinds if table.horizontalHeaderItem(c) is not None}

    def apply():
        """Zapnutí / vypnutí řazení podle Nastavení (Vzhled a chování)."""
        on = QSettings("Hudebnik", "Hudebnik").value("ui/header_sort", "true") == "true"
        hh.setSectionsClickable(on)
        tip = tr("Kliknutím seřadíte seznam podle tohoto sloupce, dalším kliknutím obráceně.")
        for c, old in tips.items():
            new = old if not on else bubble(tip) if not old else old.replace("</td></tr></table>", "<br><br>" + tip + "</td></tr></table>")
            table.horizontalHeaderItem(c).setToolTip(new)
        if not on:
            reset()

    def clicked(c):
        if c not in kinds or table.rowCount() < 2 or not hh.sectionsClickable():
            return
        state["desc"] = (not state["desc"]) if state["col"] == c else False
        state["col"] = c
        if getattr(table, "_undo", None):
            table._undo.save_order()
        n, cols = table.rowCount(), table.columnCount()
        order = sorted(range(n), key=lambda r: _sort_key(kinds[c], table.item(r, c)), reverse=state["desc"])
        if state["desc"]:            # prázdné hodnoty i obráceně na konec
            order = [r for r in order if _sort_key(kinds[c], table.item(r, c))[0] == 0] + \
                    [r for r in order if _sort_key(kinds[c], table.item(r, c))[0] != 0]
        sel = {r for r in (i.row() for i in table.selectedIndexes())}
        cur = table.currentRow()
        blocked = table.blockSignals(True)
        rows = [[QTableWidget.takeItem(table, r, k) for k in range(cols)] for r in range(n)]   # FileTable má vlastní takeItem(row)
        for new, old in enumerate(order):
            for k, it in enumerate(rows[old]):
                table.setItem(new, k, it)
        table.blockSignals(blocked)
        table.clearSelection()
        from PySide6.QtCore import QItemSelectionModel
        for new, old in enumerate(order):
            if old in sel:
                table.selectionModel().select(table.model().index(new, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)
            if old == cur:
                table.selectionModel().setCurrentIndex(table.model().index(new, 0), QItemSelectionModel.NoUpdate)
        hh.setSortIndicatorShown(True)
        # šipka nahoru = od nejmenšího (jako v Průzkumníku); styl Fusion kreslí šipky obráceně
        hh.setSortIndicator(c, Qt.AscendingOrder if state["desc"] else Qt.DescendingOrder)
        if on_sorted:
            on_sorted()

    def reset(*_):
        """Ruční změna pořadí nebo nové skladby: seznam už není seřazený – šipka zmizí."""
        state["col"] = None
        hh.setSortIndicatorShown(False)

    hh.sectionClicked.connect(clicked)
    table.model().rowsInserted.connect(reset)
    table._sort_reset = reset
    table._sort_apply = apply
    apply()


class RecordingRow(QWidget):
    """Řádek právě nahrávané skladby pod seznamem na záložce Záznam: pulzující červená tečka, název,
    prázdná délka a „Nahrává se…“. Není to položka seznamu – nedá se vybrat ani předat dál; po uložení
    se skladba objeví v seznamu jako obvykle a řádek patří další skladbě."""
    RED = "#E24B4A"

    def __init__(self, table):
        super().__init__(table)
        self.t, self.title, self.phase = table, "", 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        from PySide6.QtCore import QTimer
        self.timer = QTimer(self); self.timer.setInterval(60); self.timer.timeout.connect(self._tick)
        for sig in (table.model().rowsInserted, table.model().rowsRemoved, table.model().layoutChanged,
                    table.verticalScrollBar().valueChanged, table.horizontalHeader().sectionResized):
            sig.connect(lambda *_: self._place())
        table.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() in (QEvent.Resize, QEvent.Show):
            self._place()
        return False

    def set_title(self, title):
        import time
        if (title or "") != self.title:
            self.since = time.monotonic()           # délka nahrávané skladby běží od začátku skladby
        self.title = title or ""
        if self.title:
            self.timer.start()
        else:
            self.timer.stop()
        self._place()
        if self.title:          # nová nahrávaná skladba: seznam se posune na ni (pod poslední uloženou)
            from PySide6.QtCore import QTimer as _T
            _T.singleShot(0, lambda: (self.t.updateGeometries(), self.t.scrollToBottom(), self._place()))

    def _tick(self):
        self.phase = (self.phase + 0.06) % 1.0
        self.update()

    def _rh(self):
        return self.t.verticalHeader().defaultSectionSize()

    def _place(self):
        """Řádek leží u spodního okraje seznamu (pod poslední skladbou). Místo pro něj vytvoří delší posuvník
        (FileTable.extra_bottom) – okraje plochy seznamu si tabulka při každé změně (např. po 10. skladbě,
        kdy se rozšíří sloupec čísel) nastavuje sama, proto se už nepoužívají."""
        t = self.t
        if not self.title:
            if t.extra_bottom:
                t.extra_bottom = 0; t.updateGeometries()
            self.hide(); return
        rh = self._rh()
        if t.extra_bottom != rh:
            t.extra_bottom = rh
            t.updateGeometries()                   # posuvník hned podle místa, které řádek zabere
        vp = t.viewport().geometry()
        n = t.rowCount()
        y = vp.top() + (t.rowViewportPosition(n - 1) + t.rowHeight(n - 1) if n else 0)
        y = min(y, vp.bottom() + 1 - rh)
        self.setGeometry(t.frameWidth(), y, t.width() - 2 * t.frameWidth(), rh)
        self.show(); self.raise_(); self.update()

    def paintEvent(self, _):
        import math
        from PySide6.QtGui import QPen
        t = self.t; p = QPainter(self); pal = t.palette()
        vh = t.verticalHeader().width() if t.verticalHeader().isVisible() else 0
        x0 = t.viewport().geometry().left() - t.frameWidth()
        H = self.height()
        p.fillRect(self.rect(), pal.color(QPalette.Base))
        p.fillRect(self.rect(), QColor(226, 75, 74, 28))                 # jemný červený nádech
        if vh:
            p.fillRect(0, 0, x0, H, pal.color(QPalette.Button))
            p.setPen(pal.color(QPalette.ButtonText))
            p.drawText(0, 0, x0, H, Qt.AlignCenter, str(t.rowCount() + 1))
        p.setPen(QPen(pal.color(QPalette.Mid), 1)); p.drawLine(x0, H - 1, self.width(), H - 1)
        hh = t.horizontalHeader()
        def col(c):
            return x0 + hh.sectionViewportPosition(c), hh.sectionSize(c)
        # tečka: plynule pulzuje (průhlednost i velikost)
        k = 0.5 + 0.5 * math.sin(self.phase * 2 * math.pi)
        p.setRenderHint(QPainter.Antialiasing)
        import time
        cx, cw = col(0)
        p.setPen(pal.color(QPalette.Text))
        fm = p.fontMetrics()
        p.drawText(QRect(cx + 5, 0, cw - 10, H), Qt.AlignVCenter | Qt.AlignLeft,
                   fm.elidedText(self.title, Qt.ElideRight, cw - 14))
        dx, dw = col(1)                              # délka roste, jak se skladba nahrává
        sec = int(time.monotonic() - getattr(self, "since", time.monotonic()))
        p.drawText(QRect(dx + 4, 0, dw - 9, H), Qt.AlignVCenter | Qt.AlignRight, f"{sec // 60}:{sec % 60:02d}")
        fx, fw = col(4)
        r = 3.2 + 1.3 * k
        c = QColor(self.RED); c.setAlphaF(0.45 + 0.55 * k)
        p.setPen(Qt.NoPen); p.setBrush(c); p.drawEllipse(QPointF(fx + 4 + 6, H / 2), r, r)
        f = p.font(); f.setItalic(True); p.setFont(f); p.setPen(QColor(self.RED))
        p.drawText(QRect(fx + 22, 0, fw - 26, H), Qt.AlignVCenter | Qt.AlignLeft, tr("Nahrává se…"))
        p.end()


class FileTable(QTableWidget):
    """Seznam souborů vzhledem stejný jako tabulky na záložkách Tagy a Vypalování
    (záhlaví sloupců, mřížka, nízké řádky). Navenek se chová jako dřívější QListWidget."""
    itemDoubleClicked2 = Signal(object)

    extra_bottom = 0          # místo pod poslední skladbou (řádek právě nahrávané skladby na záložce Záznam)

    def updateGeometries(self):
        super().updateGeometries()
        if self.extra_bottom:
            # posuvník o řádek delší: poslední skladba se dá odrolovat nad řádek nahrávané skladby
            if self.verticalScrollMode() != QAbstractItemView.ScrollPerPixel:
                self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
            need = self.verticalHeader().length() + self.extra_bottom - self.viewport().height()
            sb = self.verticalScrollBar()
            if sb.maximum() != max(0, need):
                sb.setRange(0, max(0, need))

    def __init__(self, name_tip=""):
        super().__init__(0, 5)
        self.setHorizontalHeaderLabels([tr("Název"), tr("Délka"), "LUFS", tr("Špička"), tr("Soubor")])
        if name_tip:
            self.horizontalHeaderItem(0).setToolTip(bubble(name_tip))
        self.horizontalHeaderItem(2).setToolTip(bubble(tr("Vnímaná hlasitost skladby v LUFS. Čím vyšší číslo (blíž k nule), tím hlasitější skladba. Streamovací služby používají −14 LUFS.")))
        self.horizontalHeaderItem(3).setToolTip(bubble(tr("Nejvyšší špička skladby v dBFS. Hodnota 0,0 znamená, že skladba naráží na maximum a může být přebuzená – takovou hodnotu aplikace zvýrazní.")))
        hh = self.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.Stretch)
        fit_small_columns(self, {1: "88:88", 2: "−88,8", 3: "−88,8"})
        Levels.get().done.connect(self._levels)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setIconSize(QSize(12, 12))           # malá ikonka výsledku kontroly ticha – řádek zůstane nízký
        compact_rows(self)
        self.cellDoubleClicked.connect(lambda r, c: self.itemDoubleClicked2.emit(self.item(r)))
        enable_header_sort(self, {0: "text", 1: "time", 2: "num", 3: "num", 4: "text"})

    # --- rozhraní jako QListWidget (položka = buňka s názvem, text() = cesta)
    def count(self):
        return self.rowCount()

    def item(self, row, col=None):
        return super().item(row, 0 if col is None else col)

    def addItem(self, path):
        import soundfile as sf
        r = self.rowCount(); self.insertRow(r)
        self.setItem(r, 0, _PathItem(path))
        try:
            dur = sf.info(path).duration
        except Exception:
            try:
                from mutagen import File
                dur = File(path).info.length
            except Exception:
                dur = None
        d = QTableWidgetItem("" if dur is None else f"{int(dur // 60)}:{int(dur % 60):02d}")
        d.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setItem(r, 1, d)
        for c in (2, 3):
            it = QTableWidgetItem("…"); it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter); self.setItem(r, c, it)
        self.setItem(r, 4, QTableWidgetItem(path))
        Levels.get().measure(path)

    def _levels(self, path, lufs, peak):
        """Výsledek měření hlasitosti (z vlákna na pozadí) – doplní řádky s touto skladbou."""
        key = path_key(path)
        num = lambda v: "" if v is None else f"{0.0 if abs(v) < 0.05 else v:.1f}".replace("-", "−").replace(".", ",")
        for r in range(self.rowCount()):
            if path_key(self.item(r).text()) != key or self.item(r, 2).data(KEEP_LEVELS):
                continue
            self.item(r, 2).setText(num(lufs)); self.item(r, 3).setText(num(peak))
            hot = peak is not None and peak > -0.05
            self.item(r, 3).setForeground(QColor(ABORT_RED) if hot else self.palette().color(QPalette.Text))   # přebuzená špička červeně
            self.item(r, 3).setToolTip(tr("Skladba naráží na maximum – může být přebuzená.") if hot else "")

    def currentItem(self):
        r = self.currentRow()
        return self.item(r) if r >= 0 else None

    def selectedItems(self):
        return [self.item(r) for r in sorted({i.row() for i in self.selectedIndexes()})]

    def row(self, it):
        return it.row()

    def takeItem(self, row):
        self.removeRow(row)

    def clear(self):
        self.setRowCount(0)


class MovableTable(QTableWidget):
    """Tabulka, ve které jde měnit pořadí řádků přetažením myší."""

    def __init__(self, rows, cols):
        super().__init__(rows, cols)
        self.setDragEnabled(True); self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropOverwriteMode(False)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.on_moved = None

    def dragEnterEvent(self, e):
        if e.source() is not self:
            return e.ignore()          # soubory z Průzkumníka převezme záložka (enable_file_drops)
        super().dragEnterEvent(e)

    def dropEvent(self, e):
        if e.source() is not self or getattr(self, "_locked", False):
            return e.ignore()
        rows = sorted({i.row() for i in self.selectedIndexes()})
        if not rows:
            return
        pos = e.position().toPoint() if hasattr(e, "position") else e.pos()
        idx = self.indexAt(pos)
        target = self.rowCount() if not idx.isValid() else idx.row()
        if idx.isValid() and self.dropIndicatorPosition() == QAbstractItemView.BelowItem:
            target += 1
        if getattr(self, "_undo", None):
            self._undo.save_order()
        blocked = self.blockSignals(True)          # během přesunu nejsou řádky úplné – nevolat itemChanged
        taken = [[self.takeItem(r, c) for c in range(self.columnCount())] for r in rows]
        for r in reversed(rows):
            self.removeRow(r)
        target -= sum(1 for r in rows if r < target)
        for k, items in enumerate(taken):
            self.insertRow(target + k)
            for c, it in enumerate(items):
                self.setItem(target + k, c, it)
        self.blockSignals(blocked)
        e.setDropAction(Qt.IgnoreAction); e.accept()
        self.clearSelection()
        from PySide6.QtCore import QItemSelectionModel
        for k in range(len(rows)):
            self.selectionModel().select(self.model().index(target + k, 0),
                                         QItemSelectionModel.Select | QItemSelectionModel.Rows)
        if getattr(self, "_sort_reset", None):
            self._sort_reset()
        if self.on_moved:
            self.on_moved()


_DUR = {}


def escape_html(t):
    from html import escape
    return escape(t)


def track_seconds(path):
    """Délka skladby v sekundách (z hlavičky souboru, pamatuje se); None, když ji nejde zjistit."""
    try:
        key = (path_key(path), os.path.getmtime(path))
    except (OSError, TypeError, AttributeError):       # řádek se ještě plní
        return None
    if key not in _DUR:
        try:
            import soundfile as sf
            _DUR[key] = sf.info(path).duration
        except Exception:
            try:
                from mutagen import File
                _DUR[key] = File(path).info.length
            except Exception:
                _DUR[key] = None
    return _DUR[key]


def list_total(table, path_of):
    """Popisek pod tlačítky vedle seznamu: počet skladeb a jejich celková délka, u více označených i jejich součet.
    Nezabírá místo seznamu a obnoví se sám po přidání, odebrání i označení skladeb."""
    from core.audio_utils import fmt_time
    lab = QLabel()
    lab.setObjectName("listTotal")
    lab.setStyleSheet("QLabel#listTotal { color: palette(placeholder-text); }")
    lab.setToolTip(bubble(tr("Počet skladeb v seznamu a jejich celková délka. Pokud označíte víc skladeb, "
                             "ukáže se i jejich počet a délka.")))
    pending = []

    def sums(rows):
        secs = [track_seconds(path_of(r)) for r in rows]
        return len(rows), sum(x for x in secs if x)

    def update():
        pending.clear()
        try:
            n, t = sums(range(table.rowCount()))
        except RuntimeError:
            return
        lines = [tr("Skladeb: {n}", n=n), tr("Celkem: {t}", t=fmt_time(t))]
        sel = sorted({i.row() for i in table.selectedIndexes()})
        if len(sel) > 1:
            k, ts = sums(sel)
            lines.append(tr("Označeno: {n} · {t}", n=k, t=fmt_time(ts)))
        lab.setText("\n".join(lines) if n else "")

    def later(*_):
        if not pending:
            pending.append(1)
            QTimer.singleShot(0, update)

    m = table.model()
    m.rowsInserted.connect(later); m.rowsRemoved.connect(later); m.modelReset.connect(later)
    table.itemSelectionChanged.connect(later)
    later()
    return lab


class ListUndo:
    """Vrátit zpět (výchozí Ctrl + Z): vrátí do seznamu naposledy odebrané skladby nebo předchozí pořadí
    (posun, přetažení, seřazení podle sloupce). Úpravy tagů napsané mezitím zůstanou. Skladby smazané
    z disku se nevracejí (jsou v Koši)."""

    def __init__(self, table, page, path_of, after=None):
        self.t, self.page, self.path_of, self.after = table, page, path_of, after
        self.stack = []
        self._last = 0.0
        table._undo = self
        _InsertKey.register(page, self.undo, "undo")

    def _log(self, text):
        log = getattr(self.page, "log", None)
        if log is not None:
            log.appendPlainText(text)

    def _key(self, r):
        return path_key(self.path_of(r))

    def _push(self, entry):
        self.stack.append(entry)
        del self.stack[:-30]

    def save_removed(self, rows):
        """Volat před odebráním řádků `rows` ze seznamu."""
        rows = sorted(set(rows))
        if not rows:
            return
        cols = self.t.columnCount()
        cl = _copy_item
        self._push(("remove", [(r, [cl(QTableWidget.item(self.t, r, c)) for c in range(cols)]) for r in rows]))
        self._log(tr("Odebráno ze seznamu – skladby: {n}.", n=len(rows)))   # o vrácení zpět protokol nepíše (mátlo)

    def save_order(self, burst=False):
        """Volat před změnou pořadí. burst=True: držená klávesa posunu = jeden krok zpět."""
        import time
        now = time.monotonic()
        same = burst and self.stack and self.stack[-1][0] == "order" and now - self._last < 1.5
        self._last = now
        if not same and self.t.rowCount() > 1:
            self._push(("order", [self._key(r) for r in range(self.t.rowCount())]))

    def undo(self):
        if not self.stack or getattr(self.t, "_locked", False):
            return
        from PySide6.QtCore import QItemSelectionModel
        kind, data = self.stack.pop()
        t, cols = self.t, self.t.columnCount()
        back = []
        blocked = t.blockSignals(True)
        if kind == "remove":
            have = {self._key(r) for r in range(t.rowCount())}
            for r, items in data:                 # vzestupně: každá skladba na své původní místo
                row = min(r, t.rowCount())
                t.insertRow(row)
                for c, it in enumerate(items):
                    if it is not None:
                        t.setItem(row, c, it)
                p = self.path_of(row)
                if path_key(p) in have or not os.path.exists(p):    # mezitím smazaná z disku nebo znovu přidaná
                    t.removeRow(row)
                    continue
                have.add(path_key(p)); back.append(row)
        else:
            pos = {k: i for i, k in enumerate(data)}
            n = t.rowCount()
            keys = [self._key(r) for r in range(n)]
            cur = t.currentRow()
            order = sorted(range(n), key=lambda r: pos.get(keys[r], len(data) + r))   # nově přidané zůstanou na konci
            rows = [[QTableWidget.takeItem(t, r, c) for c in range(cols)] for r in range(n)]
            for new, old in enumerate(order):
                for c, it in enumerate(rows[old]):
                    t.setItem(new, c, it)
                if old == cur:
                    back = [new]
        t.blockSignals(blocked)
        t.clearSelection()
        for k, r in enumerate(back):
            t.selectionModel().select(t.model().index(r, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)
            if k == 0:
                t.selectionModel().setCurrentIndex(t.model().index(r, 0), QItemSelectionModel.NoUpdate)
                t.scrollTo(t.model().index(r, 0))
        if getattr(t, "_sort_reset", None):
            t._sort_reset()
        if isinstance(t, FileTable):              # hlasitost změřená až po odebrání se doplní
            for r in back:
                if kind == "remove" and t.item(r, 2) is not None and t.item(r, 2).text() == "…":
                    Levels.get().measure(self.path_of(r))
        if self.after:
            self.after(kind, [self.path_of(r) for r in back] if kind == "remove" else [])
        t.setFocus()


LIST_SEP = "─" * 12          # oddělovací čára v protokolu po vyprázdnění seznamu
WARN_COLOR = "#F0A04B"     # oranžová pro varování (špička 0,0 v seznamu, zprávy v protokolu)
ERROR_COLOR = "#D85A30"    # červená pro chyby (Nevejde se na CD, vypálit nejde)


class LogBox(QPlainTextEdit):
    """Protokol záložky: zabírá zbylé místo a zmenšuje se s velikostí okna."""

    def __init__(self, key, *_):
        super().__init__()
        from PySide6.QtWidgets import QSizePolicy
        self.setReadOnly(True)
        self.key = key
        # vždy jsou vidět přesně alespoň 3 poslední zprávy
        margin = int(self.document().documentMargin())
        self.setMinimumHeight(self.fontMetrics().lineSpacing() * 3 + 2 * margin + 2 * self.frameWidth())
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    MAX_KEPT = 300                       # kolik posledních zpráv se pamatuje po zavření programu

    def appendPlainText(self, text):
        from html import escape
        if not hasattr(self, "raw"):
            self.raw = []
        self.raw.append(text); del self.raw[:-self.MAX_KEPT]
        warn = text.startswith(WARN)       # varování (přebuzení, už nahraná skladba) – oranžově jako špička 0,0 v seznamu
        body = escape(text[len(WARN):] if warn else text).replace("\n", "<br>")
        color = f"color:{WARN_COLOR};" if warn else ""
        self.appendHtml(f"<span style='{color}white-space:pre-wrap'>{body}</span>")
        sb = self.verticalScrollBar(); sb.setValue(sb.maximum())     # vždy ukázat novou zprávu, i když uživatel odroloval jinam

    cleared = None                       # funkce volaná po smazání protokolu (Main vrátí záhlaví do výchozího stavu)
    NAMES = {"rec": "Záznam", "rm": "Remastering", "tag": "Tagy", "cd": "Vypalování"}

    def contextMenuEvent(self, e):
        """Nabídka pravým tlačítkem: kopírování, uložení protokolu do souboru .md a smazání."""
        m = self.createStandardContextMenu()
        m.addSeparator()
        has = bool(self.toPlainText().strip())
        m.addAction(tr("Uložit do souboru…"), self.save_to_file).setEnabled(has)
        m.addAction(tr("Smazat vše"), self.clear_all).setEnabled(has)
        self._menu = m
        m.exec(e.globalPos())

    def save_to_file(self):
        import datetime
        name = tr(self.NAMES.get(self.key, ""))
        start = os.path.join(last_dir("log"), f"{tr('Protokol')} {name} {datetime.datetime.now():%Y-%m-%d %H-%M}.md")
        path, _ = QFileDialog.getSaveFileName(self, tr("Uložit protokol"), start, tr("Markdown (*.md)"))
        if not path:
            return
        if not path.lower().endswith(".md"):
            path += ".md"
        remember_dir("log", path)
        lines = self.toPlainText().splitlines()
        with open(path, "w", encoding="utf-8") as f:
            # titulek jen tučně (bez nadpisu, který mění velikost písma); řádky se escapují, aby z nich Markdown
            # neudělal nadpis (řádek z pomlček nebo „=“ pod textem), odrážku ani číslovaný seznam
            f.write(f"**{tr('Protokol')} – {name}**\n\n" + "".join(md_line(line) + "  \n" for line in lines))

    def clear_all(self):
        self.clear(); self.raw = []
        if callable(self.cleared):
            self.cleared(self.key)


def md_line(line):
    """Řádek protokolu jako obyčejný text v Markdownu: na začátku řádku se escapují znaky, ze kterých by
    Markdown udělal nadpis (i řádek z pomlček nebo „=“ pod textem), citaci, odrážku nebo číslovaný seznam –
    všechny řádky pak mají stejnou velikost písma. Jinak text zůstává beze změny."""
    import re
    line = re.sub(r"^(\s*)([#>+*=-])", r"\1\\\2", line)
    return re.sub(r"^(\s*\d+)([.)])(\s|$)", r"\1\\\2\3", line)


def change_case(text, mode):
    """Velikost písmen: sentence = Velké první písmeno, title = Velká Písmena Slov, lower, upper."""
    import re
    if not text or not mode:
        return text
    if mode == "upper":
        return text.upper()
    if mode == "lower":
        return text.lower()
    if mode == "sentence":
        t = text.lower()
        return re.sub(r"^(\W*)(\w)", lambda m: m.group(1) + m.group(2).upper(), t)
    # title: první písmeno každého slova (i po pomlčce, závorce, lomítku); apostrof slovo nerozděluje
    return re.sub(r"(^|[\s\-(\[/\"„“.&+])(\w)", lambda m: m.group(1) + m.group(2).upper(), text.lower())


def num1(x):
    """Číslo na jedno desetinné místo s desetinnou čárkou v češtině."""
    from core import i18n
    t = f"{x:.1f}"
    return t.replace(".", ",") if i18n.LANG == "cs" else t


ICON_KIND = Qt.UserRole + 40      # druh ikony v seznamu, která je v barvě motivu (přebarví se po změně vzhledu)
MARK = Qt.UserRole + 41           # značka skladby v seznamu Remasteringu (done / silence_ok / silence_warn) – pamatuje se
MISSING = Qt.UserRole + 43        # soubor na disku chybí (hodnota = původní bublina, vrátí se, až soubor zase bude)
IDENT = Qt.UserRole + 44          # která skladba to je (viz backup.origin_of) – aby v seznamu nebyla dvakrát
KEEP_LEVELS = Qt.UserRole + 42    # LUFS a špička po remasteringu – měření původní skladby je nepřepíše


def done_tip(dst):
    """Bublina u hotové skladby: kam se uložila a jak ji vrátit."""
    return bubble(tr("Hotovo – remasterováno do {path}.", path=dst) + "\n"
                  + tr("Když se vám výsledek nelíbí, vrátíte ji pravým tlačítkem myši → Vrátit do původní podoby."))


def apply_mark(it, mark, tip=""):
    """Ikona a bublina skladby podle uložené značky."""
    icons = {"done": done_icon, "silence_ok": ok_icon, "silence_warn": warn_icon, "remastered": restore_icon,
             "earlier": done_icon}
    if mark not in icons:
        return
    it.setIcon(icons[mark]()); it.setToolTip(tip or "")
    it.setData(ICON_KIND, "ok" if mark == "silence_ok" else None)
    it.setData(MARK, mark)


def recolor_list_icons(root):
    """Po změně vzhledu nebo barvy: ikony v seznamech v barvě motivu se vykreslí znovu v nové barvě."""
    makers = {"ok": ok_icon, "restore": restore_icon}
    for t in root.findChildren(QTableWidget):
        for r in range(t.rowCount()):
            for c in range(t.columnCount()):
                it = t.item(r, c)
                kind = it.data(ICON_KIND) if it is not None else None
                if kind in makers:
                    it.setIcon(makers[kind]())


def ok_icon():
    """Malá zelená fajfka – skladba je v pořádku."""
    from PySide6.QtGui import QPixmap, QPainter, QPen
    from PySide6.QtCore import QPointF
    pm = QPixmap(32, 32); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen); p.setBrush(QColor(accent())); p.drawEllipse(3, 3, 26, 26)
    pen = QPen(QColor("#FFFFFF"), 3.2); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin); p.setPen(pen)
    p.drawPolyline([QPointF(10, 16.5), QPointF(14.5, 21), QPointF(22, 12)])
    p.end(); pm.setDevicePixelRatio(2)
    return QIcon(pm)


ABORT_RED = "#D93B2B"    # přerušení zápisu – červený vykřičník ve všech vzhledech


def warn_icon(color="#EF9F27"):
    """Malý oranžový vykřičník pro skladby s nalezeným problémem."""
    return glyph_icon(color, "!")


def glyph_icon(color, glyph):
    """Plné kolečko v dané barvě s bílým znakem (!, ?, i, ×) – i ikony dialogů v barvě vzhledu."""
    from PySide6.QtGui import QPixmap, QPainter, QIcon, QFont
    icon = QIcon()
    for size in (32, 64, 96):
        k = size / 32
        pm = QPixmap(size, size); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(color)); p.drawEllipse(3 * k, 3 * k, 26 * k, 26 * k)
        if glyph in ("×", "x"):
            # křížek kreslený čarami – přesně uprostřed kolečka (znak písma seděl níž)
            from PySide6.QtGui import QPen
            from PySide6.QtCore import QPointF
            pen = QPen(QColor("#FFFFFF"), 3.2 * k); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
            a = 5.2 * k
            p.drawLine(QPointF(16 * k - a, 16 * k - a), QPointF(16 * k + a, 16 * k + a))
            p.drawLine(QPointF(16 * k - a, 16 * k + a), QPointF(16 * k + a, 16 * k - a))
        else:
            # znak (!, ?, i) jako obrys písma, vystředěný podle skutečného tvaru znaku – ne podle řádku písma,
            # který má nahoře a dole jinak velké okraje (znak pak seděl mimo střed kolečka)
            from PySide6.QtGui import QPainterPath
            from PySide6.QtCore import QPointF
            f = QFont(); f.setPixelSize(int(20 * k)); f.setBold(True)
            path = QPainterPath(); path.addText(QPointF(0, 0), f, glyph)
            b = path.boundingRect()
            path.translate(16 * k - b.center().x(), 16 * k - b.center().y())
            p.setPen(Qt.NoPen); p.setBrush(QColor("#FFFFFF")); p.drawPath(path)
        p.end()
        icon.addPixmap(pm)
    return icon


def work_icon(frac):
    """Právě zpracovávaná skladba: kroužek v barvě motivu, výseč se plní podle průběhu."""
    from PySide6.QtGui import QPixmap, QPainter, QPen
    from PySide6.QtCore import QPointF, QRectF
    icon = QIcon()
    for size in (32, 96):
        k = size / 32
        pm = QPixmap(size, size); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        col = QColor(accent())
        p.setPen(QPen(col, 2.4 * k)); p.setBrush(Qt.NoBrush); p.drawEllipse(QPointF(16 * k, 16 * k), 12 * k, 12 * k)
        p.setPen(Qt.NoPen); p.setBrush(col)
        p.drawPie(QRectF(7.5 * k, 7.5 * k, 17 * k, 17 * k), 90 * 16, int(-360 * 16 * max(0.04, min(1.0, frac))))
        p.end()
        icon.addPixmap(pm)
    return icon


def restore_icon():
    """Skladba už byla remasterována a jde vrátit do původní podoby: kolečko v barvě motivu s šipkou zpět."""
    import math
    from PySide6.QtGui import QPixmap, QPainter, QPen, QPolygonF
    from PySide6.QtCore import QPointF, QRectF
    icon = QIcon()
    for size in (32, 96):
        k = size / 32
        pm = QPixmap(size, size); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(accent())); p.drawEllipse(QPointF(16 * k, 16 * k), 13.5 * k, 13.5 * k)
        R, c, a0, span = 6.5 * k, 16 * k, -60, 250
        pen = QPen(QColor("white"), 2.8 * k); pen.setCapStyle(Qt.RoundCap); p.setPen(pen); p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(c - R, c - R, 2 * R, 2 * R), a0 * 16, span * 16)
        e = math.radians(a0 + span); ex, ey = c + R * math.cos(e), c - R * math.sin(e)
        tx, ty = -math.sin(e), -math.cos(e); nx, ny = -ty, tx; L = 5.2 * k
        p.setPen(Qt.NoPen); p.setBrush(QColor("white"))
        p.drawPolygon(QPolygonF([QPointF(ex + tx * L * 0.9, ey + ty * L * 0.9), QPointF(ex + nx * L * 0.7, ey + ny * L * 0.7),
                                 QPointF(ex - nx * L * 0.7, ey - ny * L * 0.7)]))
        p.end()
        icon.addPixmap(pm)
    return icon


def fmt_date(iso):
    """2026-12-19 → 19.12.2026"""
    try:
        y, m, d = str(iso)[:10].split("-")
        return f"{int(d)}.{int(m)}.{y}"
    except ValueError:
        return str(iso)


def parse_time(t):
    """„3:42“ nebo „1:02:03“ → sekundy (None, když to není čas)."""
    try:
        parts = [int(x) for x in str(t).strip().split(":")]
    except ValueError:
        return None
    if not parts or len(parts) > 3:
        return None
    s_ = 0
    for x in parts:
        s_ = s_ * 60 + x
    return s_


def done_icon():
    """Zelená fajfka – skladba je hotová (remasterovaná, tagy uložené). Zelená ve všech vzhledech."""
    from PySide6.QtGui import QPixmap, QPainter, QPen
    from PySide6.QtCore import QPointF
    icon = QIcon()
    for size in (32, 96):
        k = size / 32
        pm = QPixmap(size, size); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(DONE_GREEN)); p.drawEllipse(QPointF(16 * k, 16 * k), 13 * k, 13 * k)
        pen = QPen(QColor("#FFFFFF"), 3.4 * k); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin); p.setPen(pen)
        p.drawPolyline([QPointF(10 * k, 16.5 * k), QPointF(14.5 * k, 21 * k), QPointF(22 * k, 12 * k)])
        p.end()
        icon.addPixmap(pm)
    return icon


DONE_GREEN = "#2EA44F"


def pending_icon(color="#EF9F27"):
    """Malá oranžová tužka – tag skladby je změněný a čeká na uložení."""
    from PySide6.QtGui import QPixmap, QPainter, QPen
    from PySide6.QtCore import QPointF
    icon = QIcon()
    for size in (32, 96):
        k = size / 32
        pm = QPixmap(size, size); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(color)); p.drawEllipse(QPointF(16 * k, 16 * k), 13 * k, 13 * k)
        pen = QPen(QColor("#FFFFFF"), 3.6 * k); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        p.drawLine(QPointF(11 * k, 21 * k), QPointF(20.5 * k, 11.5 * k))       # tužka
        p.setPen(Qt.NoPen); p.setBrush(QColor("#FFFFFF"))
        p.drawPolygon([QPointF(8.6 * k, 23.4 * k), QPointF(9.6 * k, 19.6 * k), QPointF(12.4 * k, 22.4 * k)])
        p.end()
        icon.addPixmap(pm)
    return icon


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
class CoverSearchDialog(QWidget):
    """Najít obal na internetu: hledá album v MusicBrainz, náhledy z Cover Art Archive. Vybraný obal se použije
    stejně jako obrázek ze souboru (uloží se do skladeb až tlačítkem Uložit tagy)."""
    found = Signal(object, object)        # (výsledky, chyba)
    thumb = Signal(str, object)           # (id, bytes)

    def __init__(self, parent, album, artist):
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QListWidget, QListView
        super().__init__()
        self.dlg = d = QDialog(parent)
        d.setWindowTitle(tr("Najít obal alba na internetu"))
        d.resize(760, 560)
        lay = QVBoxLayout(d)
        self.album = QLineEdit(album); self.artist = QLineEdit(artist)
        self.album.setPlaceholderText(tr("Album")); self.artist.setPlaceholderText(tr("Interpret"))
        bsearch = QPushButton(tr("Hledat")); bsearch.clicked.connect(self.search)
        for e in (self.album, self.artist):
            e.returnPressed.connect(self.search)
        lay.addLayout(hrow(tr("Album:"), (self.album, 3), tr("Interpret:"), (self.artist, 2), bsearch, help_button("cover_search")))
        self.view = QListWidget()
        self.view.setViewMode(QListView.IconMode); self.view.setResizeMode(QListView.Adjust)
        self.view.setMovement(QListView.Static); self.view.setWordWrap(True)
        self.view.setIconSize(QSize(150, 150)); self.view.setGridSize(QSize(176, 214)); self.view.setSpacing(4)
        self.view.itemDoubleClicked.connect(lambda *_: self.accept())
        self.view.currentItemChanged.connect(lambda *_: self.ok.setEnabled(self.view.currentItem() is not None))
        lay.addWidget(self.view, 1)
        self.status = QLabel(); self.status.setStyleSheet("color: palette(placeholder-text);")
        lay.addWidget(self.status)
        bb = QDialogButtonBox()
        self.ok = bb.addButton(tr("Použít obal"), QDialogButtonBox.AcceptRole); self.ok.setEnabled(False)
        bb.addButton(tr("Zrušit"), QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept); bb.rejected.connect(d.reject)
        lay.addWidget(bb)
        self.found.connect(self._found); self.thumb.connect(self._thumb)
        self.items, self.data, self.gen = {}, None, 0
        if album.strip() or artist.strip():
            QTimer.singleShot(0, self.search)
        else:
            self.status.setText(tr("Zadejte název alba (případně i interpreta) a klikněte na Hledat."))

    def search(self):
        from core import coverart
        self.gen += 1; gen = self.gen
        self.view.clear(); self.items.clear(); self.ok.setEnabled(False)
        album, artist = self.album.text(), self.artist.text()
        if not (album.strip() or artist.strip()):
            return
        self.status.setText(tr("Hledám obaly na internetu…"))

        def work():
            try:
                res, err = coverart.search(album, artist), None
            except Exception as e:
                res, err = [], e
            if gen == self.gen:
                self.found.emit(res, err)
                for r in res:
                    if gen != self.gen:
                        return
                    self.thumb.emit(r["id"], coverart.image(r["id"]))
        threading.Thread(target=work, daemon=True).start()

    def _found(self, res, err):
        from PySide6.QtWidgets import QListWidgetItem
        if err is not None:
            self.status.setText(tr("Hledání se nepovedlo – zkontrolujte připojení k internetu."))
            return
        if not res:
            self.status.setText(tr("Nic nenalezeno. Zkuste kratší název alba nebo jen interpreta."))
            return
        self.waiting = len(res)
        self.status.setText(tr("Načítám náhledy obalů…"))
        for r in res:
            sub = " · ".join(x for x in (r["artist"], r["year"]) if x)
            it = QListWidgetItem(f"{r['title']}\n{sub}")
            it.setData(Qt.UserRole, r["id"]); it.setToolTip(f"{r['title']}\n{sub}")
            it.setFlags(it.flags() & ~Qt.ItemIsEnabled)          # bez náhledu zatím nejde vybrat
            it.setHidden(True)
            self.view.addItem(it); self.items[r["id"]] = it

    def _thumb(self, gid, data):
        from PySide6.QtGui import QPixmap, QIcon
        it = self.items.get(gid)
        if it is None:
            return
        self.waiting -= 1
        pm = QPixmap()
        if data and pm.loadFromData(data):
            it.setIcon(QIcon(pm)); it.setHidden(False)
            it.setFlags(it.flags() | Qt.ItemIsEnabled)
        shown = sum(1 for i in self.items.values() if not i.isHidden())
        if self.waiting <= 0:
            self.status.setText(tr("Nalezené obaly: {n}. Vyberte obal a klikněte na Použít obal. "
                                   "Obaly poskytuje Cover Art Archive.", n=shown) if shown else
                                tr("Alba se našla, ale žádné nemá obal v archivu. Zkuste jiný název."))

    def accept(self):
        from core import coverart
        it = self.view.currentItem()
        if it is None or not (it.flags() & Qt.ItemIsEnabled):
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            gid = it.data(Qt.UserRole)
            self.data = coverart.image(gid, "1200") or coverart.image(gid, "500")
        finally:
            QApplication.restoreOverrideCursor()
        if not self.data:
            QMessageBox.warning(self.dlg, tr("Obal alba"), tr("Obal se nepodařilo stáhnout. Zkuste to prosím znovu."))
            return
        self.dlg.accept()

    def exec(self):
        r = self.dlg.exec()
        self.gen += 1                    # rozběhnuté stahování náhledů už nic nezobrazí
        return r


def _tag_names():
    """Popisky tagů v dialogu Smazat tagy (texty pro tr())."""
    tr("Číslo"), tr("Název"), tr("Interpret"), tr("Album"), tr("Interpret alba"), tr("Rok"), tr("Žánr"), tr("Obal")


class ClearTagsDialog(QDialog):
    """Smazat tagy…: zaškrtávátka, které tagy ze souborů smazat (třeba jen interpret alba)."""
    NAMES = {"tracknumber": "Číslo", "title": "Název", "artist": "Interpret", "album": "Album",
             "albumartist": "Interpret alba", "date": "Rok", "genre": "Žánr", "cover": "Obal"}

    def __init__(self, parent, n, everything):
        from PySide6.QtWidgets import QGridLayout
        super().__init__(parent)
        self.setWindowTitle(tr("Smazat tagy"))
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 16, 18, 14); lay.setSpacing(10)
        head = QHBoxLayout(); head.setSpacing(6)
        head.addWidget(QLabel("<b>" + tr("Které tagy chcete smazat?") + "</b>"))
        head.addWidget(help_button("clear_tags")); head.addStretch(1)
        lay.addLayout(head)
        lay.addWidget(QLabel(tr("Platí pro všechny skladby v seznamu: {n}", n=n) if everything
                             else tr("Platí pro vybrané skladby: {n}", n=n)))
        grid = QGridLayout(); grid.setHorizontalSpacing(28); grid.setVerticalSpacing(8)
        self.boxes = {}
        for i, (k, name) in enumerate(self.NAMES.items()):
            self.boxes[k] = QCheckBox(tr(name)); self.boxes[k].toggled.connect(self._ui)
            grid.addWidget(self.boxes[k], i % 4, i // 4)
        lay.addSpacing(2); lay.addLayout(grid); lay.addSpacing(2)
        self.all = QCheckBox(tr("Vybrat vše")); self.all.clicked.connect(self._all)
        lay.addWidget(self.all)
        note = QLabel(tr("Tagy se ze souborů smažou hned a nejde to vrátit zpět.")); note.setStyleSheet("color: #888780;")
        lay.addWidget(note)
        row = QHBoxLayout(); row.addStretch(1)
        self.bok = QPushButton(tr("Smazat")); self.bok.clicked.connect(self.accept)
        no = QPushButton(tr("Zrušit")); no.clicked.connect(self.reject); no.setDefault(True)
        for b in (self.bok, no):
            b.setMinimumWidth(100); row.addWidget(b)
        lay.addLayout(row)
        lay.setSizeConstraint(QVBoxLayout.SetFixedSize)
        self._ui()

    def _all(self, on):
        for b in self.boxes.values():
            b.setChecked(on)

    def _ui(self, *_):
        on = [b.isChecked() for b in self.boxes.values()]
        self.all.setChecked(all(on)); self.bok.setEnabled(any(on))

    @classmethod
    def ask(cls, parent, n, everything):
        """Vybrané tagy (klíče core.tags.PARTS), nebo prázdný seznam při zrušení."""
        d = cls(parent, n, everything)
        return [k for k, b in d.boxes.items() if b.isChecked()] if d.exec() == QDialog.Accepted else []


class TagTab(QWidget):
    """Editor tagů: každá skladba má vlastní tagy (i z různých alb), hromadné úpravy pro vybrané
    nebo všechny skladby. Hotové skladby z Remasteringu přibývají sem, po uložení jdou do Vypalování."""
    COLS = ["Číslo", "Název", "Interpret", "Album", "Rok", "Žánr", "Obal", "Soubor"]
    C_NO, C_TITLE, C_ARTIST, C_ALBUM, C_YEAR, C_GENRE, C_COVER, C_FILE = range(8)

    def __init__(self, bus, settings):
        super().__init__()
        self.bus, self.s = bus, settings
        self.cover = None          # obrázek obalu pro hromadnou úpravu
        self.cover_remove = False  # hromadně odebrat obal
        self.cover_dirty = False   # obal vybral / odebral uživatel (jinak jen ukázka obalu vybrané skladby)
        self._shown = {}           # hodnoty polí převzaté z vybrané skladby
        self.to_cd = None          # funkce z hlavního okna: předání skladeb k vypálení
        self.chain = None          # funkce z hlavního okna: je zapnuté předávání do další záložky?
        self.meta = {}             # cesta -> dict(albumartist, cover: None=beze změny / bytes / b"" = odebrat, has_cover)
        self.orig = {}             # cesta -> tagy uložené v souboru (pro ikonu „čeká na uložení“ a Neukládat tag)
        self.saved = set()         # cesty skladeb, jejichž tagy se v této relaci uložily (zelená fajfka)
        self._pending_busy = False
        self.result = None
        lay = QVBoxLayout(self)
        grp, g = group(tr("Hromadné úpravy"))
        self.album = QLineEdit(); self.artist = QLineEdit(); self.track_artist = QLineEdit()
        self.year = QLineEdit(); self.year.setMaximumWidth(80)
        self.track_no = QLineEdit(); self.track_no.setMaximumWidth(110)      # pořadí (číslo skladby)
        from PySide6.QtGui import QIntValidator
        self.track_no.setValidator(QIntValidator(1, 999, self.track_no))
        self.genre = QLineEdit()
        for e in (self.album, self.artist, self.track_artist, self.genre, self.year, self.track_no):
            e.setPlaceholderText(tr("beze změny"))
        from PySide6.QtWidgets import QGridLayout
        grid = QGridLayout(); grid.setHorizontalSpacing(8); grid.setVerticalSpacing(8)
        grid.addWidget(QLabel(tr("Album:")), 0, 0); grid.addWidget(self.album, 0, 1)
        grid.addWidget(QLabel(tr("Interpret alba:")), 0, 2); grid.addWidget(self.artist, 0, 3)
        grid.addWidget(QLabel(tr("Interpret:")), 1, 0); grid.addWidget(self.track_artist, 1, 1)
        grid.addWidget(QLabel(tr("Žánr:")), 1, 2); grid.addWidget(self.genre, 1, 3)
        grid.addWidget(QLabel(tr("Rok:")), 2, 0)
        yr = QHBoxLayout(); yr.setSpacing(8); yr.addWidget(self.year); yr.addSpacing(10)
        yr.addWidget(QLabel(tr("Pořadí:"))); yr.addWidget(self.track_no); yr.addStretch(1)
        grid.addLayout(yr, 2, 1)
        self.case = QComboBox()
        for text, key in ((tr("neměnit"), ""), (tr("Velké první písmeno"), "sentence"),
                          (tr("Velká Písmena Slov"), "title"), (tr("malá písmena"), "lower"), (tr("VELKÁ PÍSMENA"), "upper")):
            self.case.addItem(text, key)
        grid.addWidget(QLabel(tr("Velikost písmen:")), 2, 2); grid.addWidget(self.case, 2, 3)
        grid.setColumnStretch(1, 3); grid.setColumnStretch(3, 2)
        form = QVBoxLayout(); form.setSpacing(8)
        form.addLayout(grid)
        ab = QHBoxLayout()
        b = QPushButton(tr("Použít na vybrané")); b.clicked.connect(lambda: self.apply_bulk(False)); ab.addWidget(b)
        b = QPushButton(tr("Použít na vše")); b.clicked.connect(lambda: self.apply_bulk(True)); ab.addWidget(b)
        ab.addWidget(help_button("bulk")); ab.addStretch(1)
        form.addLayout(ab)
        top = QHBoxLayout(); top.setSpacing(14)
        top.addLayout(form, 1)
        cov = QVBoxLayout(); cov.setSpacing(4)
        self.cover_lbl = CoverBox(); self.cover_lbl.setFixedSize(96, 96)
        self.cover_lbl.on_double_click = lambda: self.cover_source()
        cov.addWidget(self.cover_lbl, 0, Qt.AlignHCenter)
        cb = QHBoxLayout(); cb.setSpacing(4)
        b = QPushButton(tr("Obal…")); b.clicked.connect(self.cover_source); cb.addWidget(b)
        b = QPushButton("✕"); b.setFixedWidth(28); b.setToolTip(tr("Odebrat obal")); b.clicked.connect(self.clear_cover); cb.addWidget(b)
        self.bclear_cover = b
        cov.addLayout(cb)
        top.addLayout(cov)
        g.addRow(top)
        lay.addWidget(grp)
        h = QHBoxLayout()
        self.table = MovableTable(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels([tr(c) for c in self.COLS])
        self.table.horizontalHeaderItem(self.C_TITLE).setToolTip(bubble(tr("Zelená fajfka u názvu znamená, že jsou tagy skladby uložené. Oranžová tužka znamená, že změněné tagy ještě čekají na uložení tlačítkem *Uložit tagy*.")))
        compact_rows(self.table)   # kompaktní řádky
        order_tip(self.table)
        hh = self.table.horizontalHeader()
        fit_small_columns(self.table, {self.C_NO: "999", self.C_YEAR: "8888", self.C_COVER: "✓"})
        hh.setSectionResizeMode(self.C_TITLE, QHeaderView.Stretch)
        hh.setSectionResizeMode(self.C_FILE, QHeaderView.Stretch)
        for c, w in ((self.C_ARTIST, 110), (self.C_ALBUM, 110), (self.C_GENRE, 70)):
            self.table.setColumnWidth(c, w)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        list_keys(self.table, lambda: self.remove(), lambda: self.add_files(), self, self.move)
        ListUndo(self.table, self, self._path, lambda kind, paths: self.show_selected())
        # dvojklik na sloupec Soubor přehraje skladbu ve vestavěném přehrávači (ostatní sloupce se upravují)
        self.table.cellDoubleClicked.connect(
            lambda r, c: dbl_play(self._path(r), self) if c == self.C_FILE and self.table.item(r, c) else None)
        from core import tags as _t
        enable_file_drops(self, lambda ps: add_checked(self, ps, self.add_paths, self.paths, _t.TAG_EXT),
                          self.table, _t.TAG_EXT, self.set_cover_file)
        enable_header_sort(self.table, {self.C_NO: "num", self.C_TITLE: "text", self.C_ARTIST: "text", self.C_ALBUM: "text",
                                        self.C_YEAR: "num", self.C_GENRE: "text", self.C_COVER: "text", self.C_FILE: "text"})
        enable_files_menu(self.table, self._files_menu, self.delete_files)
        self.table.setIconSize(QSize(14, 14))
        self.table.itemChanged.connect(self._item_changed)
        h.addWidget(with_search(self.table, self), 1)
        side = QVBoxLayout()
        for text, fn in ((tr("Přidat soubory…"), self.add_files), (tr("Přidat složku…"), self.add_folder),
                         (tr("▲ Nahoru"), lambda: self.move(-1)), (tr("▼ Dolů"), lambda: self.move(1)),
                         ("", None), (tr("Očíslovat dle pořadí"), self.renumber)):
            if fn is None:
                for b in list_buttons(self, self.table, self.remove, self.delete_files):
                    side.addWidget(b)
                continue
            if fn == self.renumber:
                side.addSpacing(10)          # mírně odsazené od tlačítek pro práci se seznamem
            b = QPushButton(text); b.clicked.connect(fn); side.addWidget(b)
            act = {tr("▲ Nahoru"): "up", tr("▼ Dolů"): "down", tr("Přidat soubory…"): "add"}.get(text)
            if act:
                key_tip(b, act)
            if fn is not None and text == tr("Očíslovat dle pořadí"):
                order_tip(b, tr("Očísluje skladby od 1 podle pořadí v seznamu (zvlášť pro každé album)."))
        side.addStretch(1)
        side.addWidget(list_total(self.table, self._path))
        side_w = QWidget(); side_w.setLayout(side); side.setContentsMargins(0, 0, 0, 0)
        self.side_w = side_w                         # šířku sjednotí Main pro všechny záložky
        h.addWidget(side_w)
        lay.addLayout(h, 3)
        from core import tags as _tags
        from PySide6.QtWidgets import QToolButton, QMenu
        self.rename = QCheckBox(tr("Přejmenovat soubory podle tagů:"))
        self.rename.setChecked(self.s.value("tag/rename", "true") == "true")
        self.pattern = QLineEdit(self.s.value("tag/pattern", tr(_tags.DEFAULT_PATTERN)))
        self.pattern.setMinimumWidth(260)
        ins = QToolButton(); ins.setText(tr("Vložit tag") + "  "); ins.setPopupMode(QToolButton.InstantPopup)
        ins.setObjectName("insertBtn")
        menu = QMenu(ins)
        for tok in ("číslo", "název", "interpret", "album", "interpret alba", "rok", "žánr"):
            menu.addAction(f"<{tr(tok)}>", lambda t=tok: self.insert_token(t))
        ins.setMenu(menu)
        self.preview = QLabel(); self.preview.setStyleSheet("color: #888780;")
        # pole vzoru končí u pravého okraje seznamu, tlačítko Vložit tag má šířku bočních tlačítek
        ins.setToolButtonStyle(Qt.ToolButtonTextOnly)
        match_width(ins, side_w)                              # stejně široké jako sloupec tlačítek nad ním
        left = QHBoxLayout(); left.setSpacing(6)
        left.addWidget(self.rename); left.addWidget(self.pattern, 1); left.addWidget(help_button("rename"))
        rrow = QHBoxLayout(); rrow.setSpacing(h.spacing() if h.spacing() >= 0 else 6)
        rrow.addLayout(left, 1); rrow.addWidget(ins)
        lay.addLayout(rrow)
        lay.addWidget(self.preview)
        self.pattern.textChanged.connect(self.update_preview)
        self.rename.toggled.connect(self.update_preview)
        self.rename.toggled.connect(lambda on: (self.pattern.setEnabled(on), ins.setEnabled(on)))
        self.pattern.setEnabled(self.rename.isChecked()); ins.setEnabled(self.rename.isChecked())
        self.table.itemChanged.connect(lambda *_: self.update_preview())
        self.table.itemSelectionChanged.connect(self.update_preview)
        self.table.itemSelectionChanged.connect(self.show_selected)
        btns = QHBoxLayout()
        self.bsave = QPushButton(tr("Uložit tagy")); self.bsave.clicked.connect(self.run)
        # se zapnutým přejmenováním tlačítko rovnou říká, že se soubory i přejmenují
        self.rename.toggled.connect(lambda on: self.bsave.setText(tr("Uložit tagy a přejmenovat") if on else tr("Uložit tagy")))
        self.rename.toggled.emit(self.rename.isChecked())
        self.bclear = QPushButton(tr("Smazat tagy…")); self.bclear.clicked.connect(self.clear_tags)
        btns.addWidget(self.bsave, 1); btns.addWidget(self.bclear, 1)   # obě stejně široká jako na záložce Záznam
        lay.addLayout(btns)
        self.bar = ProgressBar(); lay.addWidget(self.bar)
        self.log = LogBox("tag")
        lay.addWidget(self.log, 1)
        bus.progress.connect(self.on_progress)
        self._show_cover()
        self.update_preview()

    # --- vzor názvu souboru
    def insert_token(self, tok):
        self.pattern.insert(f"<{tr(tok)}>")
        self.pattern.setFocus()

    def _row_dict(self, r):
        no, title, artist, album, year, genre, _, p = self._row(r)
        m = self.meta.get(p, {})
        try:
            no = int(no)
        except ValueError:
            no = None
        return dict(tracknumber=no, title=title.strip(), artist=artist.strip(), album=album.strip(),
                    albumartist=m.get("albumartist") or artist.strip(), date=year.strip(), genre=genre.strip())

    def update_preview(self):
        from core import tags
        if not hasattr(self, "preview"):
            return
        if not self.rename.isChecked():
            self.preview.setText(tr("Soubory si ponechají své názvy."))
            return
        r = self.table.currentRow()
        if r < 0 and self.table.rowCount():
            r = 0
        if r >= 0 and self.table.item(r, self.C_FILE):
            d = self._row_dict(r); ext = os.path.splitext(self._path(r))[1]
        else:
            d = dict(tracknumber=1, title=tr("Název skladby"), artist=tr("Interpret"), album=tr("Album"),
                     albumartist=tr("Interpret"), date="2026", genre="Pop"); ext = ".flac"
        self.preview.setText(tr("Ukázka: {name}", name=tags.render_name(self.pattern.text(), d) + ext))

    # --- obal pro hromadnou úpravu
    def _cover_btn(self):
        """✕ (odebrat obal) je aktivní, jen když je co odebrat: zobrazený obal nebo obal u některé vybrané skladby."""
        if not hasattr(self, "bclear_cover"):
            return
        on = bool(self.cover)
        if not on and not self.cover_remove:
            for r in sorted({i.row() for i in self.table.selectedIndexes()}):
                if self.table.item(r, self.C_FILE) is None:
                    continue
                m = self.meta.get(self._path(r), {}); c = m.get("cover")
                if (bool(c) if c is not None else m.get("has_cover")):
                    on = True; break
        self.bclear_cover.setEnabled(on)

    def _show_cover(self):
        from PySide6.QtGui import QPixmap
        self._cover_btn()
        if self.cover:
            pm = QPixmap(); pm.loadFromData(self.cover)
            if not pm.isNull():
                dpr = self.devicePixelRatioF()
                sp = pm.scaled(int(96 * dpr), int(96 * dpr), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                sp.setDevicePixelRatio(dpr)
                self.cover_lbl.cover = True
                self.cover_lbl.setPixmap(sp)
                self.cover_lbl.setToolTip("")
                return
        self.cover_lbl.setText("")
        self.cover_lbl.cover = False
        self.cover_lbl.setPixmap(note_pixmap(self.palette().color(self.palette().ColorRole.PlaceholderText)))
        self.cover_lbl.setToolTip(tr("Obal odebrat") if self.cover_remove else tr("beze změny"))

    def pick_cover(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("Obal alba"), last_dir("tag_cover"), tr("Obrázky (*.jpg *.jpeg *.png)"))
        if f:
            remember_dir("tag_cover", f)
            self.set_cover_file(f)

    def cover_source(self):
        """Tlačítko Obal…: zeptá se, odkud obal vzít – z disku, nebo z internetu."""
        box = QMessageBox(QMessageBox.NoIcon, tr("Obal alba"), tr('Odkud chcete obal alba vybrat?'), parent=self)
        box.setIconPixmap(glyph_icon(accent(), "?").pixmap(40, 40))
        disk = box.addButton(tr("Z disku…"), QMessageBox.AcceptRole)
        web = box.addButton(tr("Z internetu…"), QMessageBox.AcceptRole)
        box.addButton(tr("Zrušit"), QMessageBox.RejectRole)
        box.setDefaultButton(disk)
        self._src_box = box
        box.exec()
        if box.clickedButton() is disk:
            self.pick_cover()
        elif box.clickedButton() is web:
            self.find_cover()

    def find_cover(self):
        """Obal z internetu – hledá podle Alba a Interpreta alba v polích nahoře, jinak podle vybrané skladby."""
        rows = sorted({i.row() for i in self.table.selectedIndexes()}) or list(range(min(1, self.table.rowCount())))
        album = self.album.text().strip() or (self.table.item(rows[0], self.C_ALBUM).text() if rows else "")
        artist = (self.artist.text().strip() or self.track_artist.text().strip()
                  or (self.table.item(rows[0], self.C_ARTIST).text() if rows else ""))
        d = CoverSearchDialog(self, album, artist)
        self._cover_dlg = d
        from PySide6.QtWidgets import QDialog
        if d.exec() == QDialog.Accepted and d.data:
            self.cover = d.data
            self.cover_remove = False
            self.cover_dirty = True
            self._show_cover()

    def set_cover_file(self, f):
        """Obal z obrázku (tlačítko nebo přetažení obrázku na záložku)."""
        with open(f, "rb") as fh:
            self.cover = fh.read()
        self.cover_remove = False
        self.cover_dirty = True
        self._show_cover()

    def clear_cover(self):
        self.cover = None
        self.cover_remove = True
        self.cover_dirty = True
        self._show_cover()

    def _fields(self):
        return {"album": self.album, "albumartist": self.artist, "artist": self.track_artist,
                "genre": self.genre, "year": self.year, "no": self.track_no}

    def show_selected(self):
        """Jedna vybraná skladba: pole a obal ukážou její tagy. Víc skladeb: pole prázdná (beze změny)."""
        from core import tags
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if len(rows) == 1 and self.table.item(rows[0], self.C_FILE):
            r = rows[0]; p = self._path(r); m = self.meta.get(p, {})
            vals = dict(album=self.table.item(r, self.C_ALBUM).text(), albumartist=m.get("albumartist", ""),
                        artist=self.table.item(r, self.C_ARTIST).text(), genre=self.table.item(r, self.C_GENRE).text(),
                        year=self.table.item(r, self.C_YEAR).text(), no=self.table.item(r, self.C_NO).text())
            for k, w in self._fields().items():
                w.setText(vals[k])
            self._shown = vals
            c = m.get("cover")
            self.cover = c if c else (None if c == b"" else tags.read_cover(p))
            self.cover_remove, self.cover_dirty = False, False
        else:
            for w in self._fields().values():
                w.clear()
            self._shown = {}
            if not self.cover_dirty:
                self.cover, self.cover_remove = None, False
        self._show_cover()

    # --- hromadné úpravy
    def apply_bulk(self, all_rows):
        rows = (list(range(self.table.rowCount())) if all_rows
                else sorted({i.row() for i in self.table.selectedIndexes()}))
        if not rows:
            QMessageBox.information(self, tr("Tagy"), tr("Vyberte v seznamu skladby, kterým chcete tagy změnit."))
            return
        def changed(key, w):
            """Hodnota pole, jen když ji uživatel vyplnil nebo změnil (ne převzatá z vybrané skladby)."""
            t = w.text().strip()
            return t if t and t != self._shown.get(key, "").strip() else ""
        vals = {self.C_ALBUM: changed("album", self.album), self.C_ARTIST: changed("artist", self.track_artist),
                self.C_YEAR: changed("year", self.year), self.C_GENRE: changed("genre", self.genre)}
        aa = changed("albumartist", self.artist)
        no = changed("no", self.track_no)
        case = self.case.currentData()
        for k, r in enumerate(rows):
            if no:
                self.table.item(r, self.C_NO).setText(str(int(no) + k))    # více skladeb: číslování od zadaného čísla
            for c, v in vals.items():
                if v:
                    self.table.item(r, c).setText(v)
            m = self.meta[self._path(r)]
            if aa:
                m["albumartist"] = aa
            if case:
                for c in (self.C_TITLE, self.C_ARTIST, self.C_ALBUM, self.C_GENRE):
                    it = self.table.item(r, c); it.setText(change_case(it.text(), case))
                if m.get("albumartist"):
                    m["albumartist"] = change_case(m["albumartist"], case)
            if self.cover_dirty and self.cover:
                m["cover"] = self.cover
            elif self.cover_dirty and self.cover_remove:
                m["cover"] = b""
            self._cover_cell(r)
            self._mark_pending(r)
        self.log.appendPlainText(tr("Hromadná úprava použita na {n} skladeb – změny se zapíšou po uložení tagů.", n=len(rows)))
        self.cover_dirty = False
        self.show_selected()

    # --- seznam skladeb
    def add_files(self):
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), last_dir("tag_src", last_dir("tag_files")), tr("Zvuk (*.flac *.mp3 *.m4a *.ogg)"))
        if fs:
            remember_dir("tag_src", fs[0])
        add_checked(self, fs, self.add_paths, self.paths, _tag_ext())

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"), folder_start("tag"))
        if d:
            remember_dir("tag_src", d)
            add_checked(self, sorted(os.path.join(d, f) for f in os.listdir(d)), self.add_paths, self.paths, _tag_ext())

    def _path(self, r):
        return self.table.item(r, self.C_FILE).data(Qt.UserRole)

    def paths(self):
        return [self._path(r) for r in range(self.table.rowCount())]

    def add_paths(self, paths):
        from core import tags
        have = {os.path.normcase(p) for p in self.paths()}
        rows = []
        for p in paths:
            if not p.lower().endswith(tags.TAG_EXT) or os.path.normcase(p) in have:
                continue
            d = tags.read(p)
            rows.append((d["album"], d["tracknumber"] or 9999, os.path.basename(p), d, p))
        rows.sort(key=lambda x: (x[0], x[1], x[2]))
        for _, _, _, d, p in rows:
            self.meta[p] = dict(albumartist=d["albumartist"], cover=None, has_cover=bool(d["cover"]))
            r = self.table.rowCount(); self.table.insertRow(r)
            no = str(d["tracknumber"] or r + 1)
            self._set_row(r, [no, d["title"], d["artist"], d["album"], (d["date"] or "")[:4], d["genre"], "", p])
            # chybí-li číslo skladby v souboru, doplněné číslo je změna, která čeká na uložení
            self.orig[p] = dict(row=[str(d["tracknumber"] or ""), d["title"], d["artist"], d["album"],
                                     (d["date"] or "")[:4], d["genre"]], albumartist=d["albumartist"])
            self._cover_cell(r)
            self._mark_pending(r)

    def reload(self, path):
        """Soubor se změnil na disku (vrácen do původní podoby): řádek ukáže tagy, které jsou v něm teď."""
        from core import tags
        for r in range(self.table.rowCount()):
            p = self._path(r)
            if path_key(p) != path_key(path):
                continue
            d = tags.read(p)
            row = [str(d["tracknumber"] or ""), d["title"], d["artist"], d["album"], (d["date"] or "")[:4], d["genre"]]
            self.meta[p] = dict(albumartist=d["albumartist"], cover=None, has_cover=bool(d["cover"]))
            self.orig[p] = dict(row=row, albumartist=d["albumartist"])
            self.saved.discard(p)
            self.table.blockSignals(True)
            for c, v in enumerate(row):
                self.table.item(r, c).setText(v or (str(r + 1) if c == self.C_NO else ""))
            self.table.blockSignals(False)
            self._cover_cell(r); self._mark_pending(r)
        self.show_selected(); self.update_preview()

    def replace_paths(self, moved):
        """Skladby {původní cesta: nová}: řádek zůstane na místě i s rozepsanými tagy, jen míří na nový soubor."""
        from core import tags
        new = {path_key(a): b for a, b in moved.items() if path_key(a) != path_key(b)}
        there = {path_key(self._path(r)) for r in range(self.table.rowCount())}
        for r in reversed(range(self.table.rowCount())):
            old = self._path(r); p = new.get(path_key(old))
            if p is None or not p.lower().endswith(tags.TAG_EXT):
                continue
            if path_key(p) in there:                # remasterovaná verze už v seznamu je
                self.table.removeRow(r); continue
            d = tags.read(p)
            it = self.table.item(r, self.C_FILE)
            it.setData(Qt.UserRole, p); it.setText(os.path.basename(p)); it.setToolTip(p)
            self.meta[p] = dict(self.meta.pop(old, {}), has_cover=bool(d["cover"]))
            self.orig.pop(old, None); self.saved.discard(old)
            self.orig[p] = dict(row=[str(d["tracknumber"] or ""), d["title"], d["artist"], d["album"],
                                     (d["date"] or "")[:4], d["genre"]], albumartist=d["albumartist"])
            self._cover_cell(r); self._mark_pending(r)
        self.show_selected(); self.update_preview()

    def add_remastered(self, paths):
        """Hotové skladby ze záložky Remastering."""
        self.add_paths(paths)

    def _set_row(self, r, vals):
        for c, v in enumerate(vals):
            it = QTableWidgetItem(os.path.basename(v) if c == self.C_FILE else str(v))
            if c == self.C_FILE:
                it.setData(Qt.UserRole, v); it.setToolTip(v)
            if c in (self.C_FILE, self.C_COVER):
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            if c in (self.C_NO, self.C_YEAR, self.C_COVER):
                it.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, c, it)

    def _cover_cell(self, r):
        m = self.meta.get(self._path(r), {})
        c = m.get("cover")
        has = bool(c) if c is not None else m.get("has_cover")
        it = self.table.item(r, self.C_COVER)
        it.setText("✓" if has else "–")
        it.setToolTip(tr("obal se změní") if c else tr("obal se odebere") if c == b"" else "")

    def _row(self, r):
        return [self.table.item(r, c).text() for c in range(self.C_FILE)] + [self._path(r)]

    # --- změny čekající na uložení
    def is_pending(self, r):
        p = self._path(r); o = self.orig.get(p); m = self.meta.get(p, {})
        if o is None:
            return False
        items = [self.table.item(r, c) for c in range(self.C_COVER)]
        if None in items:
            return False                       # řádek se právě plní
        row = [it.text() for it in items]
        return (row != o["row"] or (m.get("albumartist") or "") != (o["albumartist"] or "")
                or m.get("cover") is not None)

    def _mark_pending(self, r):
        it = self.table.item(r, self.C_TITLE)
        if it is None or self.table.item(r, self.C_FILE) is None:
            return
        self._pending_busy = True                  # setIcon vyvolá itemChanged
        try:
            on = self.is_pending(r)
            done = not on and self._path(r) in self.saved
            it.setIcon(pending_icon() if on else done_icon() if done else QIcon())
            it.setToolTip(tr("Změněné tagy čekají na uložení.") if on
                          else tr("Hotovo – tagy jsou uložené.") if done else "")
        finally:
            self._pending_busy = False

    def _item_changed(self, it):
        if not self._pending_busy and it is not None:
            self._mark_pending(it.row())

    def revert_tags(self):
        """Neukládat tag: vrátí řádek na tagy uložené v souboru a zruší změny obalu i interpreta alba."""
        rows = [r for r in sel_rows(self.table) if self.is_pending(r)]
        for r in rows:
            p = self._path(r); o = self.orig[p]
            self.table.blockSignals(True)
            for c, v in enumerate(o["row"]):
                self.table.item(r, c).setText(v or (str(r + 1) if c == self.C_NO else ""))
            self.table.blockSignals(False)
            m = self.meta.setdefault(p, {})
            m["albumartist"] = o["albumartist"]; m["cover"] = None
            self._cover_cell(r); self._mark_pending(r)
        if rows:
            self.log.appendPlainText(tr("Změny tagů zrušeny u {n} skladeb.", n=len(rows)))
            self.show_selected(); self.update_preview()

    def _files_menu(self, pos):
        rows = sel_rows(self.table)
        paths = [self._path(r) for r in rows]
        pending = any(self.is_pending(r) for r in rows)
        files_menu(self, self.table, pos, paths, self.remove, self.delete_files,
                   extra=[(tr("Neukládat tagy"), self.revert_tags, pending)])

    def delete_files(self):
        res = trash_files(self, [self._path(r) for r in sel_rows(self.table)])
        if res and res[0]:
            self.forget(res[0])
            self.log.appendPlainText(tr("Smazáno do Koše: {n} skladeb", n=len(res[0])))
            self.bus.deleted.emit(res[0])

    def forget(self, paths):
        gone = {path_key(p) for p in paths}
        for r in reversed(range(self.table.rowCount())):
            if path_key(self._path(r)) in gone:
                self.table.removeRow(r)

    def move(self, step):
        self.table._sort_reset()          # ruční posun: seznam už není seřazený podle sloupce
        r = self.table.currentRow(); t = r + step
        if r < 0 or not 0 <= t < self.table.rowCount():
            return
        self.table._undo.save_order(burst=True)
        a, b = self._row(r), self._row(t)
        self._set_row(r, b); self._set_row(t, a)
        self._cover_cell(r); self._cover_cell(t)
        self._mark_pending(r); self._mark_pending(t)
        self.table.selectRow(t)

    def remove(self):
        self.table._undo.save_removed(i.row() for i in self.table.selectedIndexes())
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)

    def renumber(self):
        """Čísluje od 1 v rámci každého alba, v pořadí seznamu."""
        count = {}
        for r in range(self.table.rowCount()):
            a = self.table.item(r, self.C_ALBUM).text().strip()
            count[a] = count.get(a, 0) + 1
            self.table.item(r, self.C_NO).setText(str(count[a]))
        if self.table.rowCount():
            QMessageBox.information(self, tr("Tagy"), tr("Skladby byly úspěšně očíslované dle pořadí."))

    def clear_tags(self):
        """Smaže zaškrtnuté tagy z vybraných skladeb (bez výběru ze všech). Ostatní tagy v souborech zůstanou."""
        from core import tags
        rows = sorted({i.row() for i in self.table.selectedIndexes()}) or list(range(self.table.rowCount()))
        if not rows:
            return
        parts = ClearTagsDialog.ask(self, len(rows), len(rows) == self.table.rowCount())
        if not parts:
            return
        everything = len(parts) == len(tags.PARTS)
        cols = {"tracknumber": self.C_NO, "title": self.C_TITLE, "artist": self.C_ARTIST, "album": self.C_ALBUM,
                "date": self.C_YEAR, "genre": self.C_GENRE}
        ok = 0
        for r in rows:
            p = self._path(r)
            try:
                if everything:
                    tags.clear(p)
                else:
                    tags.remove(p, parts)
                # nic nečeká na uložení; název je po smazání jen pro přehled z názvu souboru bez čísla,
                # takže další přejmenování nepřidá do názvu číslo podruhé
                o = self.orig.setdefault(p, dict(row=[self.table.item(r, c).text() for c in range(self.C_COVER)], albumartist=""))
                m = self.meta.setdefault(p, {})
                blocked = self.table.blockSignals(True)
                for k, c in cols.items():
                    if k in parts:
                        o["row"][c] = tags.title_from_name(p) if k == "title" else ""
                        self.table.item(r, c).setText(o["row"][c])
                self.table.blockSignals(blocked)
                if "albumartist" in parts:
                    m["albumartist"] = o["albumartist"] = ""
                if "cover" in parts:
                    m["cover"], m["has_cover"] = None, False
                self._cover_cell(r)
                self._mark_pending(r)
                ok += 1
            except ValueError:
                self.log.appendPlainText(tr("{name}: formát WAV tagy nepodporuje – přeskočeno", name=os.path.basename(p)))
            except Exception as e:
                self.log.appendPlainText(tr("{name}: CHYBA – {e}", name=os.path.basename(p), e=e))
        self.cover, self.cover_remove, self.cover_dirty = None, False, False
        self.show_selected(); self.update_preview()
        if everything:
            self.log.appendPlainText(tr("Tagy smazány: {ok} z {n} skladeb", ok=ok, n=len(rows)))
        else:
            names = ", ".join(tr(ClearTagsDialog.NAMES[k]) for k in tags.PARTS if k in parts)
            self.log.appendPlainText(tr("Smazané tagy ({tags}): {ok} z {n} skladeb", tags=names, ok=ok, n=len(rows)))

    # --- uložení
    def run(self):
        n = self.table.rowCount()
        if not n:
            QMessageBox.warning(self, tr("Tagy"), tr("Přidejte skladby."))
            return
        # obal vybraný (z disku, z internetu nebo přetažený), ale ještě nepoužitý tlačítkem Použít na…:
        # uloží se k vybraným skladbám, bez výběru ke všem – jinak by se při uložení ztratil
        if self.cover_dirty and (self.cover or self.cover_remove):
            rows = sorted({i.row() for i in self.table.selectedIndexes()}) or list(range(n))
            for r in rows:
                if self.table.item(r, self.C_FILE) is None:
                    continue
                self.meta.setdefault(self._path(r), {})["cover"] = self.cover or b""
                self._cover_cell(r)
            self.cover_dirty = False
        self.s.setValue("tag/rename", "true" if self.rename.isChecked() else "false")
        self.s.setValue("tag/pattern", self.pattern.text())
        pattern = self.pattern.text()
        totals = {}
        for r in range(n):
            a = self.table.item(r, self.C_ALBUM).text().strip()
            totals[a] = totals.get(a, 0) + 1
        items = []
        for r in range(n):
            no, title, artist, album, year, genre, _, p = self._row(r)
            try:
                no = int(no)
            except ValueError:
                no = None                        # smazané číslo skladby
            m = self.meta.get(p, {})
            # interpret a interpret alba se navzájem doplní jen u souboru, který neměl ani jeden
            # (jinak by se smazaný tag při dalším uložení vrátil)
            o = self.orig.get(p); bare = not (o and (o["row"][2] or o["albumartist"]))
            artist = artist.strip(); aa = (m.get("albumartist") or "").strip()
            if bare:
                artist, aa = artist or aa, aa or artist
            items.append((r, dict(tracknumber=no, title=title.strip(), artist=artist, album=album.strip(),
                                  albumartist=aa, date=year.strip(), genre=genre.strip()),
                          p, m.get("cover"), totals[album.strip()]))
        rename = self.rename.isChecked()
        self.bsave.setEnabled(False); self.bclear.setEnabled(False)
        self.bar.setRange(0, n); self.bar.setValue(0)
        bus = self.bus
        self.result = dict(ok=0, n=n, paths={}, saved=set(), old={r: p for r, _, p, _, _ in items})

        def job():
            from core import tags
            for i, (r, d, p, cover, total) in enumerate(items, 1):
                name = os.path.basename(p)
                bus.progress.emit("tag", i, n, name)
                try:
                    tags.write(p, d, total=total, cover=cover or None, remove_cover=(cover == b""))
                    if rename:
                        p = tags.rename(p, dict(d, albumartist=d["albumartist"] or d["artist"]), pattern)
                    self.result["paths"][r] = p
                    self.result["ok"] += 1
                    self.result["saved"].add(p)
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
        # řádky se mohly během ukládání odebrat – párujeme podle původní cesty, ne podle čísla řádku
        row_of = {self._path(r): r for r in range(self.table.rowCount())}
        live = {}
        for i, p in res.get("paths", {}).items():
            old = res["old"][i]
            r = row_of.get(old)
            if r is not None:
                live[i] = p
                self.saved.discard(old)
                if p in res.get("saved", ()):
                    self.saved.add(p)
                m = self.meta.pop(old, {})
                if m.get("cover") is not None:
                    m["has_cover"] = bool(m["cover"]); m["cover"] = None
                self.meta[p] = m
                it = self.table.item(r, self.C_FILE); it.setData(Qt.UserRole, p); it.setText(os.path.basename(p)); it.setToolTip(p)
                self.orig.pop(old, None)
                self.orig[p] = dict(row=[self.table.item(r, c).text() for c in range(self.C_COVER)],
                                    albumartist=m.get("albumartist", ""))
                self._cover_cell(r)
                self._mark_pending(r)
        pairs_renamed({res["old"][i]: p for i, p in res.get("paths", {}).items() if p != res["old"][i]})
        self.cover, self.cover_remove, self.cover_dirty = None, False, False
        self.show_selected()
        ok, n = res.get("ok", 0), res.get("n", 0)
        txt = tr("Tagy uloženy: {ok} z {n} skladeb", ok=ok, n=n)
        self.bar.setValue(n)
        self.bus.status.emit("tag", txt, None, "done" if ok == n else "error")
        self.bus.log.emit("tag", txt)
        if self.to_cd and live and (self.chain is None or self.chain()):
            pairs = [(res["old"][i], p) for i, p in sorted(live.items())]   # odebrané skladby se nepředají
            # CD-TEXT: album a interpret jen když jsou všechny skladby z jednoho alba
            albums = {self.table.item(r, self.C_ALBUM).text().strip() for r in range(self.table.rowCount())}
            aas = {self.meta.get(self._path(r), {}).get("albumartist", "") for r in range(self.table.rowCount())}
            album = albums.pop() if len(albums) == 1 else ""
            artist = aas.pop() if len(aas) == 1 else ""
            self.to_cd(pairs, album, artist)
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
        self.disc = QComboBox(); self.disc.addItem(tr("Audio CD"), "audio"); self.disc.addItem(tr("MP3 disk (CD nebo DVD)"), "mp3")
        self.disc.setFixedWidth(220)
        drow = QHBoxLayout(); drow.addWidget(QLabel(tr("Typ média:"))); drow.addWidget(self.disc)
        drow.addWidget(help_button("disc")); drow.addStretch(1)
        lay.addLayout(drow)
        grp, g = group(tr("CD-TEXT"))
        self.cdtext_grp = grp
        self.album = QLineEdit(); self.performer = QLineEdit()
        g.addRow(tr("Album:"), hrow((self.album, 3), tr("Interpret:"), (self.performer, 2)))
        # Zapsat CD-TEXT: vypnuté = disk bez CD-TEXTu (starší přehrávače); pamatuje se
        self.cdtext = QCheckBox(tr("Zapsat CD-TEXT"))
        self.cdtext.setChecked(self.s.value("cd/cdtext", "true") == "true")
        self.ascii = QCheckBox(tr("Zapsat bez diakritiky"))
        self.ascii.setChecked(True)
        gap = QWidget(); gap.setFixedWidth(18)
        crow = hrow(self.cdtext, help_button("cdtext"), gap, self.ascii, help_button("ascii")); crow.addStretch(1)
        g.addRow("", crow)
        lay.addWidget(grp)
        mgrp, mg = group(tr("MP3 disk"))
        self.mp3_grp = mgrp
        self.label = QLineEdit(); self.label.setMaxLength(16); self.label.setPlaceholderText(tr("např. Hudba do auta"))
        self.mp3q = QComboBox(); self.mp3q.addItems(["320 kb/s", "256 kb/s", "192 kb/s"]); self.mp3q.setFixedWidth(110)
        mg.addRow(tr("Název disku:"), hrow((self.label, 1), tr("Kvalita MP3:"), self.mp3q))
        self.folders = QCheckBox(tr("Ukládat do složek podle alb (Interpret – Album)")); self.folders.setChecked(True)
        mg.addRow("", self.folders)
        lay.addWidget(mgrp)
        h = QHBoxLayout()
        self.table = MovableTable(0, len(self.COLS))   # pořadí skladeb jde měnit přetažením myší
        self.table.setHorizontalHeaderLabels([tr(c) for c in self.COLS])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.on_moved = self.update_total
        order_tip(self.table)
        fit_small_columns(self.table, {2: "88:88", 3: "10"})
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        compact_rows(self.table)   # kompaktní řádky
        self.table.itemChanged.connect(lambda *_: self.update_total())
        list_keys(self.table, lambda: self.remove(), lambda: self.add_files(), self, self.move)
        ListUndo(self.table, self, lambda r: self.table.item(r, 4).text(), lambda kind, paths: self.update_total())
        # dvojklik na Délku nebo Soubor přehraje skladbu ve vestavěném přehrávači (Název a Interpret se upravují)
        self.table.cellDoubleClicked.connect(
            lambda r, c: dbl_play(self.table.item(r, 4).text(), self) if c in (2, 4) and self.table.item(r, 4) else None)
        enable_file_drops(self, lambda ps: add_checked(self, ps, self.add_paths, self._cd_paths), self.table)
        enable_header_sort(self.table, {0: "text", 1: "text", 2: "time", 3: "num", 4: "text"}, self.update_total)
        enable_files_menu(self.table, self._files_menu, self.delete_files)
        h.addWidget(with_search(self.table, self), 1)
        side = QVBoxLayout()
        for text, fn in ((tr("Přidat soubory…"), self.add_files), (tr("Přidat složku…"), self.add_folder),
                         (tr("▲ Nahoru"), lambda: self.move(-1)), (tr("▼ Dolů"), lambda: self.move(1)),
                         ):
            b = QPushButton(text); b.clicked.connect(fn); side.addWidget(b)
            act = {tr("▲ Nahoru"): "up", tr("▼ Dolů"): "down", tr("Přidat soubory…"): "add"}.get(text)
            if act:
                key_tip(b, act)
            if fn is not None and text == tr("Očíslovat dle pořadí"):
                order_tip(b, tr("Očísluje skladby od 1 podle pořadí v seznamu (zvlášť pro každé album)."))
        for b in list_buttons(self, self.table, self.remove, self.delete_files):
            side.addWidget(b)
        side.addSpacing(10)
        self.gap_all = QDoubleSpinBox(); self.gap_all.setRange(0, 10); self.gap_all.setValue(2); self.gap_all.setSuffix(" s")
        gl = QLabel(tr("Mezera pro všechny:")); side.addWidget(gl)
        b = QPushButton(tr("Nastavit")); b.clicked.connect(self.set_all_gaps)
        grow = QHBoxLayout(); grow.setSpacing(6); grow.addWidget(self.gap_all, 1); grow.addWidget(b, 1)   # pole a tlačítko na jednom řádku
        side.addLayout(grow)
        self.gap_widgets = (gl, self.gap_all, b)
        side.addSpacing(10)
        self.bm3u = QPushButton(tr("Uložit seznam…")); self.bm3u.clicked.connect(self.save_m3u)
        side.addLayout(side_help(self.bm3u, "m3u"))
        side.addStretch(1)
        side_w = QWidget(); side_w.setLayout(side); side.setContentsMargins(0, 0, 0, 0)
        self.side_w = side_w                         # šířku sjednotí Main pro všechny záložky
        h.addWidget(side_w)
        lay.addLayout(h, 3)

        grp2, g2 = group(tr("Zápis"))
        self.total = QLabel()
        # mechaniku vybírá Nastavení → Vypalování; tady se jen ukazuje – na stejném řádku jako souhrn skladeb
        self.drive = QComboBox(self); self.drive.hide()
        self.drive_lbl = QLabel()
        from PySide6.QtWidgets import QToolButton
        self.drive_refresh = QToolButton(); self.drive_refresh.setText("⟳"); self.drive_refresh.setObjectName("refreshBtn")
        self.drive_refresh.setFixedSize(28, 26)
        self.drive_refresh.setToolTip(bubble(tr("Znovu načte mechaniky a stav vloženého média (např. po připojení externí vypalovačky).")))
        self.drive_refresh.clicked.connect(self.load_drives)
        drow = hrow(QLabel(tr("Mechanika:")), self.drive_lbl, self.drive_refresh, help_button("drive"), (QWidget(), 1), self.total)
        g2.addRow(drow)
        self.speed = QComboBox(); self.speed.addItems(["4x", "8x", "16x", "24x", "MAX"]); self.speed.setCurrentText("16x")
        self.speed.setFixedWidth(90)
        self.simulate = QCheckBox(tr("Test zápisu bez vypálení"))
        self.verify = QCheckBox(tr("Po vypálení zkontrolovat"))
        self.sim_row = with_help(self.simulate, "simulate")
        self.ver_row = with_help(self.verify, "verify")
        g2.addRow(tr("Rychlost:"), hrow(self.speed, self.sim_row, self.ver_row, (QWidget(), 1)))
        self._burner_changed()
        lay.addWidget(grp2)
        btns = QHBoxLayout()
        self.bimg = QPushButton(tr("Jen připravit obraz (CUE + WAV)")); self.bimg.clicked.connect(lambda: self.run(False))
        self.bburn = QPushButton(tr("Vypálit Audio CD")); self.bburn.clicked.connect(self.burn_clicked)
        from PySide6.QtCore import QSize
        self.bburn.setIconSize(QSize(16, 16))
        btns.addWidget(self.bimg); btns.addWidget(self.bburn)
        lay.addLayout(btns)
        self.bar = ProgressBar(); lay.addWidget(self.bar)
        self.log = LogBox("cd")
        lay.addWidget(self.log, 1)
        bus.status.connect(self._status_bar)
        bus.progress.connect(self.on_progress)
        bus.media.connect(self.on_media)
        self.drive.currentIndexChanged.connect(lambda *_: self.request_media())
        self.disc.currentIndexChanged.connect(self._disc_changed)
        self.cdtext.toggled.connect(self._cdtext_changed)
        self._cdtext_changed()
        self.mp3q.currentIndexChanged.connect(lambda *_: self.update_total())
        self.load_drives()
        self._disc_changed()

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
        self.simulate.setEnabled(cdr); self.verify.setEnabled(cdr)
        self._drive_text()

    def _drive_text(self):
        """Vybraná mechanika a čím se vypaluje (změna v Nastavení)."""
        name = self.drive.currentText() if self.drive.count() else tr("(mechanika nenalezena)")
        how = (tr("vypaluje vestavěný modul (CDRDAO)") if self.burner() == "cdrdao" else tr("vypaluje ImgBurn"))
        if self.is_mp3():
            how = tr("vypaluje Windows (IMAPI2)")
        self.drive_lbl.setText(f"{name}   <span style='color:#888780;'>· {how}</span>")

    def work_dir(self):
        """Pracovní složka pro přípravu souborů před vypálením (Nastavení → Vypalování)."""
        return self.s.value("cd/work", os.path.join(os.environ.get("TEMP", os.path.expanduser("~")), "ReMaster_CD"))

    def _status_bar(self, tab, text, frac, state):
        if tab == "cd" and frac is not None:
            self.bar.setRange(0, 1000); self.bar.setValue(int(frac * 1000))

    def burn_clicked(self):
        if self.burning:
            self.abort()
            return
        say = lambda t: self.bus.log.emit("cd", t)
        self.checking = True
        self.bus.capacity.emit(None)          # zaplnění média se během kontroly neukazuje
        try:
            go = self.check_before_burn()
        finally:
            self.checking = False
        if go == "remaster":
            say(tr("Skladby přidány na záložku Remastering: {n}", n=len(self._hot)))
        if go == "burn" or (go is True and self.confirm_burn()):
            say(tr("Zahajuji vypalování…"))
            self.bus.status.emit("cd", tr("Zahajuji vypalování…"), None, "normal")
            QApplication.processEvents()
            self.run(True)
            if not self.burning:            # vypalování se nespustilo (chybí disk ap.) – lišta zpět na stav mechaniky
                self._media_text()
        else:
            self._media_text()

    def _media_text(self):
        """Text lišty podle média v mechanice (po zrušené kontrole nebo vypalování)."""
        self.bar.setValue(0)
        st = self.media_state
        if st:
            self.media_state = None
            self.on_media(st)
        else:
            self.bus.status.emit("cd", tr("Vložte prázdné médium CD-R."), None, "normal")

    def burn_problems(self):
        """Kontrola skladeb před vypálením: [(úroveň, text)]. 2 = chyba (vypálit nejde), 1 = upozornění, 0 = informace."""
        from core.cdburn import total_seconds
        from core.audio_utils import fmt_time
        tracks = self.tracks()
        if not tracks:
            return []
        out = []
        name = lambda x: os.path.splitext(os.path.basename(x["path"]))[0]
        listing = lambda xs: "".join(f"<br>&nbsp;&nbsp;• {escape_html(name(x))}" for x in xs[:6]) + \
            (f"<br>&nbsp;&nbsp;• {tr('a další: {n}', n=len(xs) - 6)}" if len(xs) > 6 else "")
        missing = [x for x in tracks if not os.path.exists(x["path"])]
        if missing:
            out.append((2, tr("Soubor už na disku není, je smazaný nebo přesunutý:") + listing(missing)))
        if not self.is_mp3():
            t, cap = total_seconds(tracks), self.capacity()
            if t > cap:
                out.append((2, tr("Skladby se nevejdou na CD: trvají {t}, vejde se {cap}. Odeberte některé skladby.",
                                     t=fmt_time(t), cap=fmt_time(cap))))
            short = [x for x in tracks if x["duration"] < 4]
            if short:
                out.append((1, tr("Skladba kratší než 4 sekundy – některé přehrávače ji přeskočí:") + listing(short)))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            # měření špiček trvá – průběh je vidět v liště (skladba x z n)
            peaks, todo = {}, [x for x in tracks if x not in missing]
            for i, x in enumerate(todo, 1):
                self.bus.status.emit("cd", tr("Kontroluji skladby před vypálením – {i} z {n}…", i=i, n=len(todo)),
                                     (i - 1) / max(len(todo), 1), "normal")
                QApplication.processEvents()
                peaks[x["path"]] = Levels.get().now(x["path"])[1]
            if todo:
                self.bus.status.emit("cd", tr("Kontroluji skladby před vypálením – {i} z {n}…", i=len(todo), n=len(todo)), 1.0, "normal")
                QApplication.processEvents()
            hot = [x for x in tracks if peaks.get(x["path"]) is not None and peaks[x["path"]] > -0.05]
        finally:
            QApplication.restoreOverrideCursor()
        self._hot = [x["path"] for x in hot]
        if hot:
            out.append((1, tr("Skladba naráží na maximum (špička 0,0 dBFS) a může znít přebuzeně – "
                                  "pomůže ji nejdřív remasterovat:") + listing(hot)))
        if not self.is_mp3() and self.cdtext.isChecked() and not self.album.text().strip() and not self.performer.text().strip():
            out.append((0, tr("CD-TEXT není vyplněný (Album, Interpret). Přehrávač tak ukáže jen čísla a čas jednotlivých stop.")))
        return out

    def check_before_burn(self):
        """Vrátí "burn" (vypálit hned – uživatel potvrdil v kontrole), True (pokračovat k potvrzení), nebo False."""
        if self.s.value("cd/check", "true") != "true":
            return True
        say = lambda t: self.bus.log.emit("cd", t)
        say(tr("Kontroluji skladby před vypálením…"))
        self.bus.status.emit("cd", tr("Kontroluji skladby před vypálením…"), None, "normal")
        QApplication.processEvents()
        self._hot = []
        problems = self.burn_problems()
        if not problems:
            say(tr("Kontrola skladeb: vše v pořádku."))
            return True
        top = max(lv for lv, _ in problems)
        say(tr("Kontrola skladeb: některé skladby vyžadují pozornost."))
        top = max(lv for lv, _ in problems)
        errors = top == 2
        color = {2: ABORT_RED, 1: WARN_COLOR, 0: accent()}      # chyba červeně, upozornění oranžově, informace barvou vzhledu
        mark = {2: "✕", 1: "⚠", 0: "ⓘ"}
        items = ""
        for title, lvls in ((tr("Tohle vypálit nepůjde:"), (2,)), (tr("Tohle vypálit půjde:"), (1, 0))):
            part = [(v, t) for v, t in problems if v in lvls]
            if part:
                hc = color[max(v for v, _ in part)]          # nadpis v barvě nejvážnější položky (jako ikona)
                gap = "margin-top:14px" if items else "margin-top:0"
                items += f"<p style='{gap}'><b style='color:{hc}'>{title}</b></p>" + "".join(
                    f"<p style='margin-top:6px'><span style='color:{color[v]}'>{mark[v]}</span>&nbsp; {t}</p>" for v, t in part)
        from PySide6.QtWidgets import QDialog, QDialogButtonBox
        box = QDialog(self); box.setWindowTitle(tr("Kontrola před vypálením"))
        lay = QHBoxLayout(box); lay.setContentsMargins(18, 18, 18, 14); lay.setSpacing(16)
        ic = QLabel(); ic.setPixmap(glyph_icon(color[top], "i" if top == 0 else "!").pixmap(40, 40))   # barvy jako v protokolu
        ic.setAlignment(Qt.AlignTop)
        lay.addWidget(ic)
        col = QVBoxLayout(); lay.addLayout(col, 1)
        lab = QLabel(items); lab.setWordWrap(True); lab.setFixedWidth(520)
        lab.setTextFormat(Qt.RichText)
        from PySide6.QtGui import QTextDocument
        doc = QTextDocument(); doc.setDefaultFont(lab.font()); doc.setHtml(items); doc.setTextWidth(520)
        lab.setMinimumHeight(int(doc.size().height()) + 4)       # celý seznam, nic se neusekne
        col.addWidget(lab)
        bb = QDialogButtonBox()
        go = None if errors else bb.addButton(tr("Vypálit"), QDialogButtonBox.AcceptRole)
        # Remasterovat: jen když je co doporučit – skladby přidá na záložku Remastering
        rm = bb.addButton(tr("Remasterovat"), QDialogButtonBox.ActionRole) if self._hot else None
        back = bb.addButton(tr("Zavřít"), QDialogButtonBox.RejectRole)
        back.setDefault(True); back.setFocus()
        bb.accepted.connect(box.accept); bb.rejected.connect(box.reject)
        if rm is not None:
            rm.clicked.connect(lambda: box.done(2))
        col.addSpacing(6); col.addWidget(bb)
        self._check_box = box
        res = box.exec()
        if res == 2:
            self.bus.to_remaster.emit(list(self._hot))
            return "remaster"
        if res == QDialog.Accepted and go is not None:
            return "burn"
        say(tr("Vypalování zrušeno."))
        return False

    def confirm_burn(self):
        """Potvrzení před vypálením (vypnout jde v Nastavení → Vypalování)."""
        if self.s.value("cd/confirm", "true") != "true":
            return True
        tracks = self.tracks()
        if not tracks:
            return True            # chybějící skladby ohlásí samotné vypalování
        from core.cdburn import total_seconds
        from PySide6.QtWidgets import QCheckBox
        from banner import tab_icon
        t = int(total_seconds(tracks))
        mp3 = self.is_mp3()
        sim = self.simulate.isChecked() and self.burner() == "cdrdao" and not mp3
        what = tr("MP3 disk") if mp3 else tr("Audio CD")
        msg = tr("Vypálit {n} skladeb ({t}) jako {what}?", n=len(tracks), t=f"{t // 60}:{t % 60:02d}", what=what)
        info = [tr("Mechanika: {d}", d=self.drive.currentText() or "–"), tr("Rychlost: {s}", s=self.speed.currentText())]
        if sim:
            info.append(tr("Zkušební zápis – na disk se nic nezapíše."))
        box = QMessageBox(QMessageBox.NoIcon, tr("Vypálit {what}", what=what), f"<b>{msg}</b>", parent=self)
        box.setInformativeText("<br>".join(info))
        box.setIconPixmap(tab_icon("cd", accent(), size=40).pixmap(40, 40))
        yes = box.addButton(tr("Vypálit"), QMessageBox.AcceptRole)
        box.addButton(tr("Zrušit"), QMessageBox.RejectRole)
        box.setDefaultButton(yes)
        cb = QCheckBox(tr("Příště se neptat")); box.setCheckBox(cb)
        box.exec()
        if box.clickedButton() is not yes:
            return False
        if cb.isChecked():
            self.s.setValue("cd/confirm", "false")
        return True

    def abort(self):
        """Přerušení zápisu (i zkušebního) – po potvrzení."""
        sim = self.simulate.isChecked() and self.burner() == "cdrdao" and not self.is_mp3()
        msg = (tr("Přerušit zkušební zápis?") if sim else
               tr("Opravdu chcete přerušit zápis?\nNedokončené médium CD-R/DVD±R bude nejspíš nepoužitelné."))
        box = QMessageBox(QMessageBox.NoIcon, tr("Přerušit zápis"), msg, QMessageBox.Yes | QMessageBox.No, self)
        box.setIconPixmap(glyph_icon(WARN_COLOR, "!").pixmap(40, 40))      # upozornění oranžově
        box.button(QMessageBox.Yes).setText(tr("Přerušit")); box.button(QMessageBox.No).setText(tr("Pokračovat"))
        box.setDefaultButton(QMessageBox.No)
        if box.exec() != QMessageBox.Yes:
            return
        from core import cdburn
        cdburn.abort()
        self.bus.log.emit("cd", tr("Zápis přerušen uživatelem."))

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
        want = self.s.value("cd/drive", "") or cur
        i = self.drive.findData(want) if want else -1
        self.drive.setCurrentIndex(max(i, 0))
        self.drive.blockSignals(False)
        self._drive_text()
        self.request_media()

    def request_media(self):
        self.media_state = None
        self._media_wanted = self.drive.currentData() or ""

    def on_media(self, st):
        if self.burning or st.get("letter") != (self.drive.currentData() or ""):
            return
        if bool(st.get("data")) != self.is_mp3():
            return
        self.media_state = st
        if getattr(self, "checking", False):
            return          # během kontroly před vypálením lišta ukazuje jen kontrolu; stav média se ukáže potom
        d = st.get("letter", "")
        state = st["state"]
        self.bus.loading.emit(state == "loading")
        if state == "loading":
            self.bus.status.emit("cd", tr("Načítám médium v mechanice {d}…", d=d), None, "normal")
            self.bus.capacity.emit(None)
            return
        if state == "upsidedown":
            self.bus.status.emit("cd", tr("Disk v mechanice {d} je vložen obráceně.", d=d), None, "error")
            self.bus.capacity.emit(None)
            return
        if state == "open":
            self.bus.status.emit("cd", tr("Mechanika {d} je otevřená – vložte prázdné médium a zavřete ji.", d=d), None, "normal")
            self.bus.capacity.emit(None)
            return
        if self.is_mp3():
            self.media_kind = st.get("kind", "CD")
            if state == "blank":
                mb = f"{st.get('bytes', 0) / 1e6:,.0f}".replace(",", " ")
                self.bus.status.emit("cd", tr("V mechanice {d} je prázdné {m} – {mb} MB volného místa", d=d, m=st["media"], mb=mb), None, "ready")
            elif state == "none":
                self.bus.status.emit("cd", tr("Vložte prázdné CD-R nebo DVD±R do mechaniky {d}.", d=d), None, "normal")
            elif state == "notblank":
                self.bus.status.emit("cd", tr("Disk v mechanice {d} není prázdný.", d=d), None, "error")
            elif state == "unsupported":
                self.bus.status.emit("cd", tr("V mechanice {d} je {m} – pro MP3 disk vložte prázdné CD-R nebo DVD±R.", d=d, m=st["media"]), None, "error")
            elif not d:
                self.bus.status.emit("cd", tr("Vypalovací mechanika nebyla nalezena."), None, "error")
            else:
                self.bus.status.emit("cd", tr("Vložte prázdné CD-R nebo DVD±R."), None, "normal")
            self.update_total()
            return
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
    def _cd_paths(self):
        return [self.table.item(r, 4).text() for r in range(self.table.rowCount()) if self.table.item(r, 4)]

    def replace_paths(self, moved):
        """Skladby {původní cesta: nová}: řádek zůstane na místě i s názvem a mezerou, změní se soubor a délka."""
        import soundfile as sf
        new = {path_key(a): b for a, b in moved.items() if path_key(a) != path_key(b)}
        there = {path_key(p) for p in self._cd_paths()}
        for r in reversed(range(self.table.rowCount())):
            vals, dur = self._row(r)
            p = new.get(path_key(vals[4]))
            if p is None:
                continue
            if path_key(p) in there:
                self.table.removeRow(r); continue
            try:
                dur = sf.info(p).duration
            except Exception:
                pass
            blocked = self.table.blockSignals(True)
            self._set_row(r, [vals[0], vals[1], fmt_time(dur), vals[3], p], dur)
            self.table.blockSignals(blocked)
            Levels.get().measure(p)
        self.update_total()

    def add_paths(self, paths):
        import soundfile as sf
        from mutagen import File
        rows = []
        have = {path_key(p) for p in self._cd_paths()}       # skladba, která už v seznamu je, se nepřidá podruhé
        for p in paths:
            if not p.lower().endswith(AUDIO_EXT) or path_key(p) in have:
                continue
            have.add(path_key(p))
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
            Levels.get().measure(p)          # špička na pozadí – kontrola před vypálením pak nečeká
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
        fs, _ = QFileDialog.getOpenFileNames(self, tr("Skladby"), last_dir("cd_src", last_dir("cd_files")), tr("Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)"))
        if fs:
            remember_dir("cd_src", fs[0])
        add_checked(self, fs, self.add_paths, self._cd_paths)

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Složka se skladbami"), folder_start("cd"))
        if d:
            remember_dir("cd_src", d)
            add_checked(self, [os.path.join(d, f) for f in os.listdir(d)], self.add_paths, self._cd_paths)

    def move(self, step):
        self.table._sort_reset()          # ruční posun: seznam už není seřazený podle sloupce
        r = self.table.currentRow(); t = r + step
        if r < 0 or not 0 <= t < self.table.rowCount():
            return
        self.table._undo.save_order(burst=True)
        self.table.blockSignals(True)
        a, da = self._row(r); b, db_ = self._row(t)
        self._set_row(r, b, db_); self._set_row(t, a, da)
        self.table.blockSignals(False)
        self.table.selectRow(t)
        self.update_total()

    def remove(self):
        self.table._undo.save_removed(i.row() for i in self.table.selectedIndexes())
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)
        self.update_total()

    def _files_menu(self, pos):
        files_menu(self, self.table, pos, [self.table.item(r, 4).text() for r in sel_rows(self.table)],
                   self.remove, self.delete_files)

    def save_m3u(self):
        """Seznam skladeb v aktuálním pořadí jako playlist M3U (UTF-8) – přehraje ho běžný přehrávač i autorádio."""
        rows = [r for r in range(self.table.rowCount()) if self.table.item(r, 4)]
        if not rows:
            QMessageBox.information(self, tr("Playlist"), tr("Seznam je prázdný. Nejprve přidejte nějaké skladby."))
            return
        first = self.table.item(rows[0], 4).text()
        from core.audio_utils import safe_filename
        name = safe_filename(self.album.text().strip() or tr("Playlist"))
        start = os.path.join(os.path.dirname(first), name + ".m3u8")
        path, _ = QFileDialog.getSaveFileName(self, tr("Uložit seznam"), start, tr("Playlist M3U (*.m3u8 *.m3u)"))
        if not path:
            return
        if not path.lower().endswith((".m3u", ".m3u8")):
            path += ".m3u8"
        base = os.path.dirname(path)
        lines = ["#EXTM3U"]
        for r in rows:
            f = self.table.item(r, 4).text()
            mins = self.table.item(r, 2).text() if self.table.item(r, 2) else ""
            try:
                m, sec = mins.split(":"); secs = int(m) * 60 + int(sec)
            except ValueError:
                secs = -1
            artist = self.table.item(r, 1).text() if self.table.item(r, 1) else ""
            title = self.table.item(r, 0).text() if self.table.item(r, 0) else os.path.basename(f)
            lines.append(f"#EXTINF:{secs},{artist + ' - ' if artist else ''}{title}")
            try:
                rel = os.path.relpath(f, base)       # relativní cesta: playlist funguje i po přesunu celé složky
            except ValueError:
                rel = f                              # jiný disk ve Windows
            lines.append(rel if not rel.startswith("..") else f)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        self.bus.log.emit("cd", tr("Seznam uložen: {name} ({n} skladeb)", name=os.path.basename(path), n=len(rows)))

    def delete_files(self):
        res = trash_files(self, [self.table.item(r, 4).text() for r in sel_rows(self.table)])
        if res and res[0]:
            self.forget(res[0])
            self.bus.deleted.emit(res[0])

    def forget(self, paths):
        gone = {path_key(p) for p in paths}
        for r in reversed(range(self.table.rowCount())):
            if self.table.item(r, 4) and path_key(self.table.item(r, 4).text()) in gone:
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

    def is_mp3(self):
        return self.disc.currentData() == "mp3"

    def _cdtext_changed(self, *_):
        """Bez CD-TEXTu: Album, Interpret a Bez diakritiky nejsou aktivní a názvy skladeb (Název, Interpret)
        se v seznamu skryjí – na disk se nezapíší."""
        on = self.cdtext.isChecked()
        self.s.setValue("cd/cdtext", "true" if on else "false")
        for w in (self.album, self.performer, self.ascii):
            w.setEnabled(on)
        mp3 = self.is_mp3() if hasattr(self, "disc") else False
        for c in (0, 1):
            self.table.setColumnHidden(c, not on and not mp3)

    def _disc_changed(self, *_):
        """Přepnutí Audio CD / MP3 disk: skryje, co pro daný typ nedává smysl."""
        mp3 = self.is_mp3()
        self.cdtext_grp.setVisible(not mp3)
        self.mp3_grp.setVisible(mp3)
        self._cdtext_changed()
        self.table.setColumnHidden(3, mp3)
        for w in self.gap_widgets:
            w.setVisible(not mp3)
        for row in (self.sim_row, self.ver_row):
            for i in range(row.count()):
                it = row.itemAt(i).widget()
                if it:
                    it.setVisible(not mp3)
        self.media_state = None
        self.request_media()
        self.bimg.setText(tr("Jen připravit soubory (MP3)") if mp3 else tr("Jen připravit obraz (CUE + WAV)"))
        self._burn_ui(False)
        self._drive_text()
        self.update_total()

    def _cap(self, cap):
        """Zaplnění média do záhlaví – ne během kontroly před vypálením (lišta ukazuje průběh kontroly)."""
        if not getattr(self, "checking", False):
            self.bus.capacity.emit(cap)

    def update_total(self):
        from core.cdburn import total_seconds
        tracks = self.tracks()
        if self.is_mp3():
            kbps = int(self.mp3q.currentText().split()[0])
            t = total_seconds(tracks) if tracks else 0
            mb = t * kbps / 8 / 1000 + len(tracks) * 0.2   # data + tagy/obal
            st = self.media_state or {}
            name = st.get("kind") or getattr(self, "media_kind", "CD")
            if st.get("state") == "blank" and st.get("bytes"):
                cap_mb = int(st["bytes"] / 1e6)
            else:
                cap_mb = {"DVD": 4700, "BD": 25000}.get(name, 700)
            ok = mb <= cap_mb
            if st.get("state") == "blank" and cap_mb:
                parts = [(tr_["duration"] * kbps / 8 / 1000 + 0.2) / cap_mb for tr_ in tracks]
                self._cap(dict(parts=parts, over=not ok, label=tr(
                    "Skladby zaberou {mb} MB z {cap} MB volného místa na {name} ({pct} %)", name=st.get("media", name),
                    mb=f"{mb:,.0f}".replace(",", " "), cap=f"{cap_mb:,}".replace(",", " "), pct=int(round(mb / cap_mb * 100)))))
            else:
                self._cap(None)
            self.total.setText(tr("Skladeb: {n}   Celkem: {t} · {mb} MB z {cap} MB ({name})", n=len(tracks), t=fmt_time(t),
                                  mb=f"{mb:,.0f}".replace(",", " "), cap=f"{cap_mb:,}".replace(",", " "), name=name)
                               + ("" if ok else tr("   ⚠ Nevejde se na disk!")))
            self.total.setStyleSheet("" if ok else "color: #D85A30; font-weight: bold;")
            return
        t = total_seconds(tracks) if tracks else 0
        cap = self.capacity()
        ok = t <= cap
        st = self.media_state or {}
        if st.get("state") == "blank" and st.get("seconds"):
            parts = [(x["duration"] + x["gap"]) / cap for x in tracks]
            self._cap(dict(parts=parts, over=not ok, label=tr(
                "Skladby zaberou {t} z {cap} volného místa na {name} ({pct} %)", name=st.get("media", "CD-R"), t=fmt_time(t), cap=fmt_time(cap),
                pct=int(round(t / cap * 100)))))
        elif tracks and cap:
            # bez vloženého disku: zaplnění podle zvoleného typu média už při skládání seznamu
            parts = [(x["duration"] + x["gap"]) / cap for x in tracks]
            lab = (tr("Seznam zabere {t} z {cap} ({pct} %) – vejde se na CD", t=fmt_time(t), cap=fmt_time(cap), pct=int(round(t / cap * 100)))
                   if ok else tr("Seznam zabere {t} z {cap} – nevejde se na CD o {over}", t=fmt_time(t), cap=fmt_time(cap), over=fmt_time(t - cap)))
            self._cap(dict(parts=parts, over=not ok, label=lab))
        else:
            self._cap(None)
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
            return tr("Chybí disk."), tr("V mechanice {d} není disk.\nVložte prázdné médium CD-R a spusťte vypalování znovu.", d=drive)
        if state == "notblank":
            return tr("Disk není prázdný."), tr("Disk v mechanice {d} už obsahuje data.\nVložte prázdné médium CD-R nebo smazané CD-RW.", d=drive)
        if state == "unsupported":
            return tr("Nevhodný disk"), tr("V mechanice {d} je médium {m}.\nAudio CD lze vypálit jen na disk CD-R nebo CD-RW.", d=drive, m=st["media"])
        if state == "blank" and st.get("seconds") and need > st["seconds"]:
            return tr("Nedostatek místa na disku."), tr("Celkový čas skladeb je {t}. Na vložený disk se však vejde jen {cap}. Odeberte některé skladby, nebo použijte 80minutové médium.",
                                              t=fmt_time(need), cap=fmt_time(st["seconds"]))
        return None

    def run(self, do_burn):
        from core.cdburn import build_image, burn, total_seconds, CD_MAX_SECONDS, find_imgburn, find_cdrdao
        tracks = self.tracks()
        if not tracks:
            QMessageBox.information(self, tr("Vypalování"), tr("Seznam je prázdný. Nejprve přidejte nějaké skladby."))
            return
        if self.is_mp3():
            return self.run_mp3(tracks, do_burn)
        need = total_seconds(tracks)
        if need > CD_MAX_SECONDS:
            QMessageBox.warning(self, tr("Nedostatek místa na disku."), tr("Skladby nelze na CD vypálit, jelikož přesahují kapacitu média.\nKlasické CD má celkový čas 79:57."))
            return
        drive = self.drive.currentData() or ""
        burner = self.burner()
        ok_burner = find_cdrdao() if burner == "cdrdao" else find_imgburn()
        if do_burn:
            if not drive:
                QMessageBox.warning(self, tr("Mechanika nebyla nalezena."), tr("Nebyla nalezena žádná vypalovací mechanika.\nPřipojte ji a v nastavení programu klikněte na tlačítko ⟳ vedle výběru mechaniky pro její načtení."))
                return
            if not ok_burner:
                QMessageBox.warning(self, tr("Vypalování"), tr("Vybraný vypalovací modul nebo aplikace není k dispozici."))
                return
            self.bus.status.emit("cd", tr("Kontroluji disk v mechanice {d}…", d=drive), None, "normal")
            QApplication.processEvents()
            problem = self._precheck(drive, need)
            if problem:
                QMessageBox.warning(self, *problem)
                self.request_media()
                return
        if do_burn:
            work = self.work_dir()
        else:
            work = self._ask_folder()
            if not work:
                return
        album, perf, asc = self.album.text(), self.performer.text(), self.ascii.isChecked()
        cdtext = self.cdtext.isChecked()
        speed = self.speed.currentText()
        cdr = burner == "cdrdao"
        verify, simulate = self.verify.isChecked() and cdr, self.simulate.isChecked() and cdr
        self.burning = True
        self._burning_disc = do_burn
        from core import cdburn
        cdburn.ABORT["cancel"] = False
        self._burn_ui(True)
        bus, say = self.bus, (lambda t: self.bus.log.emit("cd", t))
        self.result = ("normal", "")

        def job():
            from core.cdburn import BurnError, burn_cdrdao
            if os.path.isdir(work):
                for f in os.listdir(work):
                    if (f.startswith("track") and f.endswith(".wav")) or f in ("disc.cue", "disc.toc", "verify.toc"):
                        os.remove(os.path.join(work, f))
            say(tr("Připravuji skladby k vypálení…"))
            bus.status.emit("cd", tr("Připravuji skladby k vypálení…"), 0.0, "normal")
            if not cdtext:
                say(tr("CD-TEXT je vypnutý – disk bude vypálen bez CD-TEXTu."))
            cue = build_image(tracks, album, perf, work, ascii_only=asc, log=say, cdtext=cdtext,
                              progress=lambda i, n, t: bus.progress.emit("cd", i, n, t))
            if not do_burn:
                self.result = ("done", tr("Obraz CD připraven: {cue}", cue=work))
                return
            try:
                if cdr:
                    bus.status.emit("cd", tr("Zkušební zápis…") if simulate else tr("Vypaluji CD…"), 0.15, "normal")
                    eta_w, eta_v = Eta(), []          # odhad zbývajícího času zápisu a kontroly
                    with_eta = lambda txt, e, f: txt + (" · " + eta_text(e.left(f)) if e.left(f) is not None else "")

                    def ver(f):
                        if not eta_v:
                            eta_v.append(Eta())
                        bus.status.emit("cd", with_eta(tr("Kontroluji vypálené CD – {p} %").format(p=int(f * 100)), eta_v[0], f),
                                        f, "verify")
                    burn_cdrdao(work, drive, speed=speed, simulate=simulate, verify=verify, log=say,
                                progress=lambda f, line: bus.status.emit(
                                    "cd", with_eta((tr("Zkušební zápis – {p} %") if simulate else tr("Vypaluji CD – {p} %")).format(p=int(f * 100)),
                                                   eta_w, f),
                                    0.15 + 0.85 * f, "normal"),
                                # kontrola po vypálení: v záhlaví vlastní text a zelený laser
                                verify_progress=ver)
                    self.result = ("done", tr("Zkušební zápis proběhl bez chyb") if simulate
                                   else tr("Vypáleno bez chyb – vložte další prázdné CD-R"))
                else:
                    say(tr("Vypalování probíhá v okně aplikace ImgBurn."))
                    bus.status.emit("cd", tr("Vypaluji CD v programu ImgBurn…"), None, "normal")
                    rc = burn(cue, drive, speed=speed, verify=False, log=say)
                    self.result = ("done", tr("Vypáleno bez chyb – vložte další prázdné CD-R")) if rc == 0 else \
                        ("error", tr("Vypalování se nezdařilo."))
            except BurnError as e:
                from core import cdburn
                if cdburn.ABORT["cancel"]:
                    self.result = ("error", tr("Zápis přerušen"))
                else:
                    self.result = ("error", e.title)
                    bus.alert.emit(e.title, e.message)
        run_bg(job, bus, "cd")

    def _burn_ui(self, busy):
        """Během práce: tlačítko Vypálit se změní na Přerušit zápis (s vykřičníkem)."""
        from banner import tab_icon
        self.bimg.setEnabled(not busy)
        # během vypalování nejde měnit test zápisu ani kontrolu po vypálení (na běžící zápis by neměly vliv)
        cdr = self.burner() == "cdrdao"
        self.simulate.setEnabled(cdr and not busy); self.verify.setEnabled(cdr and not busy)
        self.cdtext.setEnabled(not busy)
        self.ascii.setEnabled(not busy and self.cdtext.isChecked())      # ani Bez diakritiky během vypalování
        if busy:
            self.bar.setRange(0, 1000); self.bar.setValue(0)
        if busy and getattr(self, "_burning_disc", False):
            self.bburn.setText(tr("Přerušit zápis")); self.bburn.setIcon(warn_icon(ABORT_RED)); self.bburn.setEnabled(True)
        else:
            self.bburn.setEnabled(not busy)
            self.bburn.setText(tr("Vypálit MP3 disk") if self.is_mp3() else tr("Vypálit Audio CD"))
            self.bburn.setIcon(tab_icon("cd", icon_color()))

    def _ask_folder(self):
        """Složka pro uložení obrazu / MP3 souborů (pamatuje si poslední)."""
        d = QFileDialog.getExistingDirectory(self, tr("Kam uložit připravené soubory"), last_dir("cd_image"))
        if d:
            remember_dir("cd_image", d)
        return d

    def run_mp3(self, tracks, do_burn):
        """MP3 disk: skladby převést do MP3 a vypálit jako datové CD/DVD."""
        from core.cdburn import total_seconds
        drive = self.drive.currentData() or ""
        kbps = int(self.mp3q.currentText().split()[0])
        need = total_seconds(tracks) * kbps / 8 + len(tracks) * 200_000
        if do_burn:
            if not drive:
                QMessageBox.warning(self, tr("Mechanika nebyla nalezena."), tr("Nebyla nalezena žádná vypalovací mechanika.\nPřipojte ji a v nastavení programu klikněte na tlačítko ⟳ vedle výběru mechaniky pro její načtení."))
                return
            from core.drives import media_status
            st = media_status(drive, data=True)
            problem = None
            if st["state"] == "none":
                problem = (tr("Chybí disk."), tr("V mechanice {d} není disk.\nVložte prázdné médium CD-R nebo DVD±R a spusťte vypalování znovu.", d=drive))
            elif st["state"] == "notblank":
                problem = (tr("Disk není prázdný."), tr("Disk v mechanice {d} už obsahuje data.\nVložte prázdné médium CD-R nebo DVD±R a spusťte vypalování znovu.", d=drive))
            elif st["state"] == "unsupported":
                problem = (tr("Nevhodný disk"), tr("V mechanice {d} je médium {m}.\nMP3 disk lze vypálit na disk CD-R/RW, DVD±R/RW nebo BD-R/RE.", d=drive, m=st["media"]))
            elif st["state"] == "blank" and st.get("bytes") and need > st["bytes"]:
                problem = (tr("Nedostatek místa na disku."), tr("Skladby zaberou asi {mb} MB, ale na vložený disk se vejde jen {cap} MB. Odeberte některé skladby, snižte kvalitu MP3, nebo použijte médium DVD.",
                                                               mb=int(need / 1e6), cap=int(st["bytes"] / 1e6)))
            if problem:
                QMessageBox.warning(self, *problem)
                self.request_media()
                return
        label, folders, speed = self.label.text().strip(), self.folders.isChecked(), self.speed.currentText()
        if do_burn:
            stage = os.path.join(self.work_dir(), "MP3")
        else:
            base = self._ask_folder()
            if not base:
                return
            from core.tags import safe_name
            root = os.path.join(base, safe_name(label) if label else "MP3")
            stage, k = root, 2
            while os.path.exists(stage) and not (os.path.isdir(stage) and not os.listdir(stage)):
                stage, k = f"{root} ({k})", k + 1     # příprava složku nejdřív smaže – cizí obsah nepřepisovat
        self.burning = True
        self._burning_disc = do_burn
        from core import cdburn
        cdburn.ABORT["cancel"] = False
        self._burn_ui(True)
        bus, say = self.bus, (lambda t: self.bus.log.emit("cd", t))
        self.result = ("normal", "")

        def job():
            from core import databurn
            from core.cdburn import BurnError
            size = databurn.prepare(tracks, stage, kbps=kbps, folders=folders, log=say,
                                    progress=lambda i, n, t: bus.status.emit(
                                        "cd", tr("Převádím do MP3 {i}/{n}: {name}", i=i, n=n, name=t), (i - 1) / n * (0.5 if do_burn else 1), "normal"))
            if not do_burn:
                self.result = ("done", tr("MP3 soubory připraveny ({mb} MB): {path}", mb=int(size / 1e6), path=stage))
                return
            try:
                bus.status.emit("cd", tr("Vypaluji MP3 disk…"), 0.5, "normal")
                databurn.burn(stage, drive, label=label, speed=speed, log=say)
                self.result = ("done", tr("MP3 disk vypálen bez chyb – vložte další prázdný disk"))
            except Exception as e:
                from core import cdburn
                if cdburn.ABORT["cancel"]:
                    self.result = ("error", tr("Zápis přerušen"))
                elif isinstance(e, BurnError):
                    self.result = ("error", e.title)
                    bus.alert.emit(e.title, e.message)
                else:
                    self.result = ("error", tr("Vypalování se nezdařilo."))
                    bus.alert.emit(tr("Vypalování se nezdařilo."), str(e))
        run_bg(job, bus, "cd")

    def finished(self):
        self.burning = False
        self._burn_ui(False)
        st = getattr(self, "result", ("normal", ""))[0]
        self.bar.setRange(0, 1000); self.bar.setValue(1000 if st == "done" else 0)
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
        self.shown = None           # naposledy ukázaný stav mechaniky
        self.IDLE_STOP = 30         # po kolika sekundách bez práce zastavit otáčení disku
        self.stop_evt = threading.Event()

    def run(self):
        try:
            import comtypes
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except Exception:
            pass
        from core.drives import media_status, parked, spin_down
        import time as _t
        last = None
        steady = None           # (písmeno, stav, od kdy) – disk ve stejném stavu bez práce s mechanikou
        stopped = False         # mechanice byl poslán pokyn k zastavení otáčení
        while not self.stop_evt.wait(0.3):
            letter = getattr(self.cd, "_media_wanted", "")
            if not self.active or self.cd.burning:
                steady, stopped = None, False
                continue
            if stopped:
                # zastavený disk se nesmí dotazem přes Windows znovu roztočit – stačí rychlá kontrola,
                # jestli je disk pořád vložený
                if int(_t.time()) == (last or (0, 0, 0))[2]:
                    continue
                last = (letter, self.cd.is_mp3(), int(_t.time()))
                if letter == steady[0] and parked(letter) is not False:
                    continue
                steady, stopped = None, False
            data = self.cd.is_mp3()
            key = (letter, data, int(__import__("time").time()))     # každou sekundu
            if key == last:
                continue
            last = key
            if not letter:
                self.bus.media.emit(dict(state="unknown", media="", seconds=0, letter=letter, data=data))
                continue
            # dotaz běží zvlášť: po zavření mechaniky ho Windows často podrží, dokud se disk nenačte.
            # Když se do chvilky neozve, ukáže se hned „Načítám médium…“ místo staré „Mechanika je otevřená“.
            box = []
            q = threading.Thread(target=lambda: box.append(media_status(letter, data=data)), daemon=True)
            q.start(); q.join(1.2)
            if q.is_alive():
                if self.shown in ("open", "none", "loading"):
                    self._emit(dict(state="loading", media="", seconds=0), letter, data)
                while q.is_alive() and not self.stop_evt.is_set():
                    q.join(0.5)
            if box:
                self._emit(box[0], letter, data)
                st = box[0]["state"]
                if st in ("blank", "notblank", "unsupported"):
                    if not steady or steady[:2] != (letter, st):
                        steady = (letter, st, _t.monotonic())
                    elif _t.monotonic() - steady[2] >= self.IDLE_STOP:
                        stopped = True                  # 30 s žádná operace – disk se přestane točit
                        spin_down(letter)
                else:
                    steady = None

    def _emit(self, st, letter, data):
        st = dict(st); st["letter"] = letter; st["data"] = data
        self.shown = st["state"]
        self.bus.media.emit(st)


# =================================================================== vzhled
def mix(a, b, t):
    """Barva mezi a a b (t = podíl b), např. jemně zelený nádech pozadí."""
    a, b = QColor(a), QColor(b)
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t)).name()


TAB_DIM = {"dark": "#8E8C85", "gray": "#5F5E5A", "light": "#888780"}


CURRENT_ACCENT = ["#1D9E75"]


def accent():
    """Aktuální barva zvýraznění (podle vzhledu a barevného motivu)."""
    return CURRENT_ACCENT[0]


CURRENT_ICON = ["#1D9E75"]


def icon_color():
    """Barva ikon na tlačítkách a aktivní záložce – barva motivu, v tmavém vzhledu světlejší odstín."""
    return CURRENT_ICON[0]


def dialog_style():
    """Fusion, jen ikony v dialozích (otazník, informace, upozornění, chyba) jsou v barvě vzhledu."""
    from PySide6.QtWidgets import QProxyStyle, QStyle

    class DialogIconStyle(QProxyStyle):
        GLYPHS = {QStyle.SP_MessageBoxQuestion: "?", QStyle.SP_MessageBoxInformation: "i",
                  QStyle.SP_MessageBoxWarning: "!", QStyle.SP_MessageBoxCritical: "×"}

        def drawPrimitive(self, pe, opt, p, widget=None):
            # aktivní pole v označeném řádku seznamu: místo slabého rámečku o kousek tmavší podklad pole
            from PySide6.QtWidgets import QAbstractItemView
            sel = bool(opt.state & QStyle.State_Selected) and isinstance(widget, QAbstractItemView)
            if sel and pe == QStyle.PE_FrameFocusRect:
                return
            super().drawPrimitive(pe, opt, p, widget)
            if sel and pe == QStyle.PE_PanelItemViewItem and opt.state & QStyle.State_HasFocus:
                p.fillRect(opt.rect, QColor(0, 0, 0, 45))     # jen aktivní pole, ne celý řádek

        def standardIcon(self, sp, opt=None, widget=None):
            if sp in self.GLYPHS:
                # chyby (×) a věci, které nejdou (!), červeně; informace a otázky v barvě vzhledu
                red = sp in (QStyle.SP_MessageBoxCritical, QStyle.SP_MessageBoxWarning)
                return glyph_icon(ABORT_RED if red else accent(), self.GLYPHS[sp])
            return super().standardIcon(sp, opt, widget)
    return DialogIconStyle("Fusion")


def apply_theme(app, theme, accent_name="green"):
    app.setStyle(dialog_style())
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
    from banner import ui_accent
    hl = ui_accent(theme, accent_name)
    CURRENT_ACCENT[0] = hl
    from banner import accent_colors
    CURRENT_ICON[0] = accent_colors(theme, accent_name)[0]     # ikony tlačítek a aktivní záložky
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
    from PySide6.QtWidgets import QToolTip
    QToolTip.setPalette(pal)
    sub = "#888780"
    app.setStyleSheet(f"QToolButton#helpBtn {{ border: 1px solid {mid}; border-radius: 10px; font-weight: bold; "
                      f"color: {hl}; padding: 0; }}"
                      f"QToolButton#helpBtn:hover {{ background: {hl}; color: white; border-color: {hl}; }}"
                      f"QGroupBox {{ border: 1px solid {mid}; border-radius: 6px; margin-top: 10px; padding: 8px 8px 4px 8px; }}"
                      f"QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; font-weight: bold; }}"
                      f"QToolButton#guideBtn {{ border: 1px solid {mid}; border-radius: 6px; padding: 4px 12px; color: {hl}; font-weight: bold; }}"
                      f"QToolButton#guideBtn:hover {{ background: {hl}; color: white; border-color: {hl}; }}"
                      f"QToolButton#refreshBtn {{ border: 1px solid {mid}; border-radius: 6px; font-size: 15px; }}"
                      f"QToolTip {{ padding: 6px; border: 1px solid {mid}; background-color: {base}; color: {text}; }}"
                      # kontextové nabídky orámované stejně jako bubliny nápovědy u otazníků
                      f"QMenu {{ padding: 6px; border: 1px solid {mid}; background-color: {base}; color: {text}; }}"
                      f"QMenu::item {{ padding: 4px 18px 4px 14px; border-radius: 3px; }}"
                      f"QMenu::item:selected {{ background: {hl}; color: white; }}"
                      f"QMenu::item:disabled {{ color: {mid}; }}"
                      f"QMenu::separator {{ height: 1px; background: {mid}; margin: 5px 6px; }}"

                      f"QToolButton#settingsBtn {{ padding: 7px; border: 1px solid {mid}; border-radius: 6px; }}"
                      f"QToolButton#powerBtn {{ padding: 7px; border: none; background: transparent; }}"
                      f"QToolButton#settingsBtn::menu-indicator {{ image: none; width: 0; }}"
                      f"QToolButton#settingsBtn:hover {{ border-color: {hl}; background: {mix(win, hl, 0.10)}; }}"
                      f"QToolButton#settingsBtn:pressed {{ border: 2px solid {hl}; background: {mix(win, hl, 0.22)}; padding: 6px; }}"
                      f"QTabWidget::pane {{ background: {win}; border: 1px solid {mid}; border-radius: 0; top: -1px; }}"
                      f"QTabWidget[west=\"true\"]::pane {{ top: 0; left: -1px; }}"
                      f"QTabWidget[south=\"true\"]::pane {{ top: 0; bottom: -1px; }}"
                      f"QTabWidget > QWidget > QWidget {{ background: {win}; }}"
                      # záložky nahoře
                      f"QTabBar::tab:top {{ padding: 3px 12px; background: {btn}; border: 1px solid {mid}; border-bottom: none; "
                      f"border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; margin-top: 2px; }}"
                      f"QTabBar::tab:!selected {{ color: {TAB_DIM.get(theme, sub)}; }}"
                      f"QTabBar::tab:top:selected {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {hl}, stop:0.1 {hl}, "
                      f"stop:0.101 {win}, stop:1 {win}); border-bottom: none; "
                      f"margin-top: 0; padding-top: 5px; padding-bottom: 4px; margin-bottom: -1px; font-weight: bold; }}"
                      # záložky dole (zrcadlově k záložkám nahoře)
                      f"QTabBar::tab:bottom {{ padding: 3px 12px; background: {btn}; border: 1px solid {mid}; border-top: none; "
                      f"border-bottom-left-radius: 6px; border-bottom-right-radius: 6px; margin-right: 2px; margin-bottom: 2px; }}"
                      f"QTabBar::tab:bottom:selected {{ background: qlineargradient(x1:0, y1:1, x2:0, y2:0, stop:0 {hl}, stop:0.1 {hl}, "
                      f"stop:0.101 {win}, stop:1 {win}); border-top: none; "
                      f"margin-bottom: 0; padding-bottom: 5px; padding-top: 4px; margin-top: -1px; font-weight: bold; }}"
                      # záložky vlevo (svisle pod sebou, text vodorovně)
                      f"QTabBar::tab:left {{ background: {btn}; border: 1px solid {mid}; border-right: none; "
                      f"border-top-left-radius: 6px; border-bottom-left-radius: 6px; margin-bottom: 2px; margin-left: 2px; }}"
                      f"QTabBar::tab:left:selected {{ background: {win}; margin-left: 0; margin-right: -1px; font-weight: bold; }}"
                      f"QTabBar::tab:!selected:hover {{ color: {text}; border-color: {hl}; }}"
                      # podzáložky v Nastavení: zaoblená „tlačítka“ v barvě motivu (jako tlačítko Menu při stisku)
                      f"QTabWidget[sub=\"true\"]::pane {{ background: {win}; border: 1px solid {mid}; border-radius: 6px; top: 6px; }}"
                      f"QTabWidget[sub=\"true\"] > QStackedWidget, QTabWidget[sub=\"true\"] > QStackedWidget > QWidget {{ background: transparent; }}"
                      f"QTabWidget[sub=\"true\"] > QTabBar::tab:top {{ padding: 4px 16px; background: {btn}; border: 1px solid {mid}; "
                      f"border-radius: 12px; margin: 2px 6px 1px 0; min-height: 16px; }}"
                      f"QTabWidget[sub=\"true\"] > QTabBar::tab:top:selected {{ background: {mix(win, hl, 0.22)}; color: {text}; border: 1px solid {hl}; "
                      f"margin: 2px 6px 1px 0; padding: 4px 16px; font-weight: bold; }}"
                      f"QTabWidget[sub=\"true\"] > QTabBar::tab:top:!selected:hover {{ background: {mix(win, hl, 0.10)}; }}"
                      f"QProgressBar {{ border: 1px solid {mid}; border-radius: 4px; text-align: center; height: 16px; }}"
                      f"QProgressBar::chunk {{ background: {hl}; border-radius: 3px; }}")


# =================================================================== O aplikaci
TECH = [
    ("Python 3.11", "programovací jazyk", "PSF License"),
    ("Qt 6 / PySide6", "uživatelské rozhraní", "LGPL-3.0"),
    ("NumPy, SciPy", "výpočty se zvukem", "BSD-3-Clause"),
    ("soundfile / libsndfile", "čtení a zápis FLAC/WAV/MP3", "BSD-3-Clause / LGPL-2.1"),
    ("LAME (v libsndfile)", "kódování MP3", "LGPL-2.0+"),
    ("mpg123 (v libsndfile)", "dekódování MP3", "LGPL-2.1"),
    ("python-soxr / libsoxr", "převzorkování", "LGPL-2.1+"),
    ("Matchering 2", "remastering podle reference", "GPL-3.0"),
    ("pyloudnorm", "měření hlasitosti (EBU R128)", "MIT"),
    ("mutagen", "tagy a obaly", "GPL-2.0+"),
    ("pycaw, psutil", "zjištění procesu přehrávající aplikace", "MIT / BSD-3-Clause"),
    ("PyAudioWPatch / PortAudio", "záznam zvuku systému (WASAPI)", "MIT"),
    ("comtypes + Windows Application Loopback API", "záznam zvuku jedné aplikace", "MIT"),
    ("PyWinRT (Windows Media Control)", "název a průběh přehrávané skladby", "MIT"),
    ("CDRDAO 1.2.6", "vypalování CD s CD-TEXTem", "GPL-2.0+"),
    ("Windows IMAPI2", "vypalování MP3 disků (CD/DVD)", "součást Windows"),
    ("Cygwin (cygwin1.dll)", "běhové prostředí pro vestavěný modul (CDRDAO)", "LGPL-3.0+"),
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
    info = QLabel("Copyright © 2026 Martin Jonáš" + "<br>" + tr("Webové stránky:") +
                  f' <a style="color:{accent()};" href="https://remasteraudio.com">remasteraudio.com</a>'
                  + "<br>" + '<a style="color:#D85A30;" href="https://remasteraudio.com/podpora">♥ '
                  + tr("Podpořit autora") + '</a>')
    info.setOpenExternalLinks(True)
    info.setTextFormat(Qt.RichText)
    lay.addWidget(info)
    lay.addSpacing(12)
    desc = QLabel(tr("Re-Master audio umožňuje pohodlný záznam hudby z přehrávačů, streamovacích služeb a ostatních aplikací, remastering zvukových souborů podle referenční skladby a úpravu tagů. Soubory pak jednoduše vypálíte jako audio CD nebo CD/DVD s MP3."))
    desc.setWordWrap(True)
    lay.addWidget(desc)
    note = QLabel(tr("Záznam ze streamovacích služeb používejte jen pro soukromou potřebu. Podmínky většiny streamovacích služeb nahrávání nepovolují. Vytvořené záznamy nebo média prosím nešiřte dále."))
    note.setWordWrap(True)
    lay.addWidget(note)
    lay.addSpacing(6)
    h = QLabel(tr("Použité technologie a licence")); h.setStyleSheet("font-weight: bold;")
    lay.addWidget(h)
    t = QTableWidget(len(TECH), 3)
    t.setHorizontalHeaderLabels([tr("Technologie"), tr("Účel"), tr("Licence")])
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.NoSelection)
    for r, (name, purpose, lic) in enumerate(TECH):
        for c, v in enumerate((name, tr(purpose), tr(lic))):
            t.setItem(r, c, QTableWidgetItem(v))
    t.verticalHeader().setDefaultSectionSize(22)
    hh = t.horizontalHeader()
    hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
    hh.setSectionResizeMode(1, QHeaderView.Stretch)
    hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
    t.setFixedHeight(22 * 8 + hh.sizeHint().height() + 4)      # 8 řádků, zbytek se posouvá
    t.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lay.addWidget(t)
    for text in (tr("Aplikace je šířena pod licencí GNU GPL v3, jelikož používá Matchering (GPL-3.0), mutagen a CDRDAO (GPL-2.0+). Zdrojové kódy najdete ve složce source v místě instalace aplikace."),):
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
        _NoTips.apply()
        _DialogText.apply()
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
        install_qt_translation(self.lang)
        self.accent_name = self.settings.value("ui/accent", "green")
        apply_theme(QApplication.instance(), self.theme, self.accent_name)
        load_meter_prefs(self.settings)
        self.bus = Bus()
        self.header = Header(lambda: self.show_settings(), lambda: self.check_updates(manual=True), self.show_about, self.show_widget, self.show_report)
        self.header.set_icons_only(self.settings.value("ui/icons_only", "false") == "true")
        self.header.set_theme(self.theme, self.accent_name)
        self.banner = Banner(self.theme, self.accent_name)
        self.tabs = tabs = QTabWidget()
        tabs.setTabBar(SideTabBar())
        self.rec, self.rm, self.cd = RecordTab(self.bus, self.settings), RemasterTab(self.bus, self.settings), CdTab(self.bus, self.settings)
        self.tag = TagTab(self.bus, self.settings)
        self.tag.to_cd = self.send_to_cd
        self.tag.chain = lambda: self.chain_on() or self.sync_on()
        tabs.addTab(self.rec, tr("Záznam"))
        tabs.addTab(self.rm, tr("Remastering"))
        tabs.addTab(self.tag, tr("Tagy"))
        tabs.addTab(self.cd, tr("Vypalování"))
        _InsertKey.bind(self)        # klávesa Insert (přidat skladby) jako zkratka hlavního okna
        self.bus.busy.connect(self._lock_tab)
        for tab, view in ((self.rec, self.rec.files), (self.rm, self.rm.files), (self.tag, self.tag.table), (self.cd, self.cd.table)):
            view.model().rowsAboutToBeRemoved.connect(lambda _p, a, b, t=tab, v=view: self._sync_removing(t, v, a, b))
        for key, tab in (("rec", self.rec), ("rm", self.rm), ("tag", self.tag), ("cd", self.cd)):
            view = getattr(tab, "files", None) or tab.table
            view.model().rowsRemoved.connect(lambda *_a, k=key, v=view, t=tab: self._list_emptied(k, v, t))
        tabs.currentChanged.connect(self.tab_changed)
        tabs.setIconSize(QSize(18, 18))
        self._tab_busy = {"rec": False, "rm": False, "tag": False, "cd": False}
        self.update_tab_icons()
        self.apply_tab_layout()
        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.header)
        self.banner_box = QWidget()
        bl = QHBoxLayout(self.banner_box); bl.setContentsMargins(8, 0, 8, 0); bl.addWidget(self.banner)
        lay.addWidget(self.banner_box)
        self.banner_box.setVisible(self.settings.value("ui/hide_banner", "false") != "true")
        body = QVBoxLayout(); body.setContentsMargins(8, 8, 8, 8); body.addWidget(tabs)
        lay.addLayout(body, 1)
        self.setCentralWidget(central)
        self.bus.log.connect(self.on_log)
        self.bus.done.connect(self.on_done)
        self.bus.busy.connect(self.banner.set_busy)
        self.bus.busy.connect(self.tab_busy)
        self.bus.status.connect(self.banner.set_status)
        # tlačítka vedle seznamů mají na všech záložkách stejnou šířku – podle nejširšího sloupce
        sw = max(t.side_w.sizeHint().width() for t in (self.rec, self.rm, self.tag, self.cd))
        for t in (self.rec, self.rm, self.tag, self.cd):
            t.side_w.setFixedWidth(sw)
        self.bus.shutdown.connect(self.header.set_shutdown)
        self.header.power.clicked.connect(lambda: self.rec.shutdown.setChecked(False))
        for t in (self.rec, self.rm, self.tag, self.cd):
            t.log.cleared = self._log_cleared
        self.bus.capacity.connect(self.banner.set_capacity)
        self.bus.loading.connect(self.banner.set_loading)
        self.bus.to_remaster.connect(self._to_remaster)
        self.setup_tray()
        self.bus.busy.connect(lambda *_: self.update_tray())
        self.bus.busy.connect(lambda *_: self.update_pulse())
        self.update_bars()
        self.bus.status.connect(lambda *_: self.update_tray())
        self.desk = None
        self.bus.busy.connect(lambda *_: self.update_widget())
        self.bus.status.connect(lambda *_: self.update_widget())
        # se skrytým záhlavím se jeho stavové zprávy zapisují do protokolu záložky
        self._last_status = {}
        self.bus.status.connect(self.status_to_log)
        self.bus.saved.connect(self._recorded)
        for t in (self.rec, self.rm, self.tag, self.cd):
            self.bus.deleted.connect(t.forget)
        for t in (self.rm, self.tag, self.cd):      # odebrané v Záznamu se nikam dál nepředávají
            self.bus.dropped.connect(t.forget)
        self.bus.remastered.connect(lambda ps: self.chain_on() and self.tag.add_remastered(ps))
        self.bus.alert.connect(self.on_alert)
        self.bus.notify.connect(self.notify)
        self.bus.update.connect(self.on_update)
        from PySide6.QtCore import QTimer
        from update_dialog import Updater
        QTimer.singleShot(800, Updater.get().after_start)
        QTimer.singleShot(3000, self.check_updates)
        self.register_hotkeys()
        self.watcher = MediaWatcher(self.cd, self.bus)
        self.watcher.start()
        self.restore_files()
        if self.settings.value("rm/backup_auto", "true") == "true":
            # staré zálohy původních skladeb smazat na pozadí (jen ty, které vytvořila aplikace)
            from core import backup as _bk
            folder, days = self.rm.backup_dir(), int(self.settings.value("rm/backup_days", 30))
            threading.Thread(target=lambda: _bk.delete_backups(folder, days), daemon=True).start()
        self.tab_changed(self.tabs.currentIndex())
        # stav (seznamy skladeb a protokoly) se ukládá průběžně i při vypnutí Windows – ne až při zavření okna,
        # které při vypnutí počítače nemusí proběhnout
        self._autosave = QTimer(self); self._autosave.setSingleShot(True); self._autosave.setInterval(1500)
        self._autosave.timeout.connect(self.save_state)
        for t in (self.rec.files, self.rm.files, self.tag.table, self.cd.table):
            for sig in (t.model().rowsInserted, t.model().rowsRemoved, t.model().layoutChanged):
                sig.connect(lambda *_: self._autosave.start())
        self.bus.log.connect(lambda *_: self._autosave.start())
        QApplication.instance().commitDataRequest.connect(lambda *_: self.save_state())
        QApplication.instance().aboutToQuit.connect(self.save_state)

    LOCK_KEEP = {"rec": ("bstop", "bplay", "shutdown"), "rm": ("bstop", "bplay"), "tag": (), "cd": ("bburn", "bm3u")}

    def _lock_tab(self, key, busy):
        """Během záznamu, remasteringu, ukládání tagů a vypalování jsou ovládací prvky záložky neaktivní –
        zůstane jen zastavení / přerušení, Přehrát (a na Vypalování Uložit seznam). Seznam jde dál prohlížet,
        ale nejde měnit (přidat, odebrat, přesunout, upravit)."""
        from PySide6.QtWidgets import QToolButton, QAbstractButton
        tab = {"rec": self.rec, "rm": self.rm, "tag": self.tag, "cd": self.cd}.get(key)
        if tab is None or bool(getattr(tab, "_locked", False)) == bool(busy):
            return
        view = getattr(tab, "files", None) or tab.table
        keep = {id(getattr(tab, n)) for n in self.LOCK_KEEP[key] if getattr(tab, n, None) is not None}
        if busy:
            saved = {}
            for w in [y for T in (QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QToolButton) for y in tab.findChildren(T)]:
                if id(w) in keep or id(w) in saved or w.objectName() == "helpBtn" or view.isAncestorOf(w):
                    continue                     # otazníky a hledání v seznamu zůstanou
                saved[id(w)] = (w, w.isEnabled())
                w.setEnabled(False)
            tab._lock_saved = saved
            tab._lock_edit = view.editTriggers()
            view.setEditTriggers(QAbstractItemView.NoEditTriggers)
            tab._locked = view._locked = True
        else:
            tab._locked = view._locked = False
            for w, en in getattr(tab, "_lock_saved", {}).values():
                try:
                    w.setEnabled(en)
                except RuntimeError:
                    pass
            tab._lock_saved = {}
            view.setEditTriggers(getattr(tab, "_lock_edit", view.editTriggers()))

    def _list_emptied(self, key, view, tab):
        """Seznam skladeb se vyprázdnil: protokol se nemaže, jen dostane oddělovací čáru s časem,
        aby bylo vidět, kde začíná nová práce."""
        if view.rowCount() or getattr(self, "_restoring", False):
            return
        log = getattr(tab, "log", None)
        raw = getattr(log, "raw", None) if log is not None else None
        if not raw or raw[-1].startswith(LIST_SEP):
            return                       # prázdný protokol nebo čára už je
        import time
        self.bus.log.emit(key, f"{LIST_SEP}  " + tr("Seznam skladeb smazán · {d}", d=time.strftime("%d.%m.%Y %H:%M"))
                          + f"  {LIST_SEP}")

    def check_missing(self):
        """Skladby, které z disku zmizely (smazané nebo přesunuté mimo program), jsou v seznamech červeně."""
        red = QColor(ABORT_RED)
        for tab, view in ((self.rec, self.rec.files), (self.rm, self.rm.files), (self.tag, self.tag.table), (self.cd, self.cd.table)):
            cells = {self.tag: (self.tag.C_TITLE, self.tag.C_FILE), self.cd: (0, 4)}.get(tab, (0, 4))
            blocked = view.blockSignals(True)
            for r in range(view.rowCount()):
                p = self._view_path(tab, view, r)
                its = [QTableWidget.item(view, r, c) for c in cells if c < view.columnCount()]
                its = [it for it in its if it is not None]
                if not p or not its:
                    continue
                gone, was = not os.path.exists(p), its[0].data(MISSING) is not None
                if gone == was:
                    continue
                for it in its:
                    if gone:
                        it.setData(MISSING, it.toolTip() or " "); it.setForeground(red)
                        it.setToolTip(tr("Soubor na disku chybí.") + "\n" + p)
                    else:
                        it.setToolTip((it.data(MISSING) or "").strip()); it.setData(MISSING, None)
                        it.setData(Qt.ForegroundRole, None)
            view.blockSignals(blocked); view.viewport().update()

    def tab_changed(self, i):
        from banner import Banner
        self.check_missing()
        self.update_tab_icons()
        self.banner.set_mode(Banner.MODES[i])
        self.place_side_meter()
        self.watcher.active = (i == 3)
        if i == 3:
            self.cd.request_media()

    TAB_ICON_COLOR = {"dark": "#D3D1C7", "gray": "#2C2C2A", "light": "#444441"}

    def update_tab_icons(self):
        """Ikony záložek podle motivu; při probíhající práci s oranžovou tečkou."""
        from banner import tab_icon
        color = icon_color()
        cur = self.tabs.currentIndex()
        for i, kind in enumerate(("rec", "rm", "tag", "cd")):
            self.tabs.setTabIcon(i, tab_icon(kind, color if i == cur else TAB_DIM.get(self.theme, "#888780"), self._tab_busy[kind]))
        # jednobarevná ikona disku u tlačítka vypalování (stejný styl jako ikony záložek)
        if not (self.cd.burning and getattr(self.cd, "_burning_disc", False)):
            self.cd.bburn.setIcon(tab_icon("cd", color))
        # ikony hlavních tlačítek – barva podle vzhledu (nečinné tlačítko ji Qt samo ztlumí)
        for btn, kind in ((self.rec.bstart, "record"), (self.rm.go, "rm"), (self.rm.gosel, "rmsel"), (self.tag.bsave, "save"),
                          (self.tag.bclear, "trash"), (self.cd.bimg, "image")):
            btn.setIcon(tab_icon(kind, color))
        # zastavení – červená ikona ve všech vzhledech (jako Přerušit zápis)
        for btn in (self.rec.bstop, self.rm.bstop):
            btn.setIcon(tab_icon("stopfill", ABORT_RED))
        self.rm._play_ui(); self.rec._play_ui()

    def tab_busy(self, tab, busy):
        """Probíhající proces: oranžová tečka u ikony záložky."""
        self._tab_busy[tab] = bool(busy)
        # Přehrát není dostupné během záznamu ani remasteringu; záznam navíc přehrávač zastaví,
        # aby se přehrávaná skladba nenahrála
        locked = self._tab_busy.get("rec") or self._tab_busy.get("rm")
        self.rec.bplay.setEnabled(not locked); self.rm.bplay.setEnabled(not locked)
        if tab == "rec" and busy and PlayerDialog._inst is not None:
            PlayerDialog._inst.player.pause()
        self.update_tab_icons()

    version = VERSION

    def check_updates(self, manual=False):
        """Kontrola nové verze na pozadí; automaticky jen jednou za zvolený interval."""
        import time
        from update_dialog import Updater
        if Updater.get().running:               # nová verze se už stahuje nebo čeká na instalaci
            if manual:
                Updater.get().show()
            return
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

    def _badge_canvas(self):
        """Ostré plátno (2×) s logem pro dialog aktualizace; vrací (pixmapa, malíř)."""
        from PySide6.QtGui import QPixmap, QPainter
        dpr = 2
        pm = QPixmap(80 * dpr, 72 * dpr); pm.fill(Qt.transparent); pm.setDevicePixelRatio(dpr)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        from PySide6.QtCore import QRectF
        logo = self.app_pixmap(64 * dpr)
        p.drawPixmap(QRectF(0, 2, 64, 64), logo, QRectF(logo.rect()))   # vždy 64 × 64 bodů bez ohledu na škálování Windows
        return pm, p

    def new_badge_pixmap(self):
        """Logo s oranžovým štítkem NEW – označuje nalezenou novou verzi."""
        from PySide6.QtGui import QFont, QPen
        from PySide6.QtCore import QRectF
        pm, p = self._badge_canvas()
        badge = QRectF(38, 46, 40, 21)
        p.setPen(QPen(self.palette().color(self.palette().ColorRole.Window), 2.5)); p.setBrush(QColor("#D85A30"))
        p.drawRoundedRect(badge, 10.5, 10.5)
        f = QFont(p.font()); f.setPixelSize(11); f.setBold(True); p.setFont(f)
        p.setPen(QColor("#FFFFFF")); p.drawText(badge, Qt.AlignCenter, "NEW")
        p.end()
        return pm

    def ok_badge_pixmap(self):
        """Logo se zelenou fajfkou – nainstalovaná verze je nejnovější."""
        from PySide6.QtGui import QPen
        from PySide6.QtCore import QPointF
        pm, p = self._badge_canvas()
        c = QPointF(62, 54)
        p.setPen(QPen(self.palette().color(self.palette().ColorRole.Window), 3)); p.setBrush(QColor(accent()))
        p.drawEllipse(c, 12.5, 12.5)
        pen = QPen(QColor("#FFFFFF"), 2.6); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline([QPointF(56.5, 54.5), QPointF(60.5, 58.5), QPointF(67.5, 50.5)])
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
            from update_dialog import Updater
            if Updater.get().running:
                return
            auto = bool(r.get("sha256")) and sys.platform == "win32"     # jinak jen odkaz ke stažení
            box = QMessageBox(self)
            box.setIconPixmap(self.new_badge_pixmap())
            box.setWindowTitle(tr("Aktualizace"))
            text = tr("Ke stažení je k dispozici nová verze aplikace Re-Master {v}.\nVaše nainstalovaná verze je {cur}.", v=r["latest"], cur=VERSION)
            if auto:
                text += "\n\n" + tr("Chcete ji stáhnout a nainstalovat?\nNastavení a seznamy skladeb zůstanou zachované.")
            box.setText(text)
            dl = box.addButton(tr("Stáhnout a nainstalovat") if auto else tr("Stáhnout"), QMessageBox.AcceptRole)
            box.addButton(tr("Později"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not dl:
                return
            if auto:
                Updater.get().start(r)
            else:
                QDesktopServices.openUrl(QUrl(r["url"]))
        elif r.get("manual"):
            box = QMessageBox(self)
            box.setIconPixmap(self.ok_badge_pixmap())
            box.setWindowTitle(tr("Aktualizace"))
            box.setText(tr("Máte aktuální verzi aplikace Re-Master {v}.", v=VERSION))
            box.addButton("OK", QMessageBox.AcceptRole)
            box.exec()

    def show_settings(self, page=None):
        """Nastavení; page = český název záložky, která se má rovnou otevřít."""
        from settings_dialog import SettingsDialog
        d = SettingsDialog(self)
        if page:
            for i in range(d.tabs.count()):
                if d.tabs.tabText(i) == tr(page):
                    d.tabs.setCurrentIndex(i)
        d.exec()
        self.register_hotkeys()

    def show_report(self):
        from report_dialog import ReportDialog
        ReportDialog(self).exec()

    def register_hotkeys(self):
        """Globální zkratky záznamu (Nastavení → Klávesové zkratky → Záznam) – fungují i mimo okno aplikace."""
        from core import shortcuts as sc
        from core.hotkeys import GlobalHotkeys
        if not hasattr(self, "hotkeys"):
            self.hotkeys = GlobalHotkeys(self)
            self.hotkeys.pressed.connect(self._hotkey)
        keys = {a: sc.key(a) for a, g, _, _ in sc.ACTIONS if g == sc.REC}
        if keys == getattr(self, "_hotkeys_set", None):
            return
        self._hotkeys_set = keys
        for a, k in self.hotkeys.set(keys):
            self.bus.log.emit("rec", tr("Klávesovou zkratku {k} ({a}) nejde použít – nejspíš ji už používá jiná aplikace. "
                                        "Nastavte jinou v Nastavení → Klávesové zkratky.", k=sc.pretty(k), a=sc.label(a)))

    def _hotkey(self, action):
        if action == "rec_start" and self.rec.bstart.isEnabled():
            self.rec.start()
        elif action == "rec_stop" and self.rec.bstop.isEnabled():
            self.rec.stop()

    def show_about(self):
        about_dialog(self, self.theme)

    def status_to_log(self, tab, text, frac, state):
        """Zpráva ze záhlaví do protokolu záložky – jen když je záhlaví skryté a jen při změně textu
        (průběh v procentech se nevypisuje, aby protokol nezahltil)."""
        if self.settings.value("ui/hide_banner", "false") != "true" or tab not in ("rec", "tag", "cd"):
            return
        if self._last_status.get(tab) == text:
            return
        if "%" in text:            # průběh v procentech do protokolu nepatří (ukazuje ho pruh / záhlaví)
            return
        self._last_status[tab] = text
        {"rec": self.rec, "tag": self.tag, "cd": self.cd}[tab].log.appendPlainText(text)

    # --- zapamatované soubory v záložkách
    def remember_on(self):
        return self.settings.value("ui/remember_files", "true") == "true"

    def save_files(self):
        import json
        if not self.remember_on():
            self.settings.remove("files")
            return
        rm = [self.rm.files.item(i).text() for i in range(self.rm.files.count())]
        cd = [dict(path=t["path"], gap=t["gap"]) for t in self.cd.tracks()]
        rec = [self.rec.files.item(i).text() for i in range(self.rec.files.count())]
        self.settings.setValue("files/rec", json.dumps(rec))
        for key, tab in (("rec", self.rec), ("rm", self.rm), ("tag", self.tag), ("cd", self.cd)):
            self.settings.setValue(f"logs/{key}", json.dumps(getattr(tab.log, "raw", [])))
        self.settings.setValue("files/rm", json.dumps(rm))
        # značky (remasterováno, kontrola ticha) a nové hodnoty LUFS / špičky – zůstanou i po zavření nebo pádu
        marks = {}
        for i in range(self.rm.files.count()):
            it = self.rm.files.item(i)
            m = it.data(MARK)
            if m:
                lu, pk = self.rm.files.item(i, 2), self.rm.files.item(i, 3)
                marks[it.text()] = dict(mark=m, tip=it.toolTip(),
                                        lufs=lu.text() if lu is not None and lu.data(KEEP_LEVELS) else None,
                                        peak=pk.text() if pk is not None and pk.data(KEEP_LEVELS) else None,
                                        lufs_tip=lu.toolTip() if lu is not None else "", peak_tip=pk.toolTip() if pk is not None else "")
        self.settings.setValue("marks/rm", json.dumps(marks))
        self.settings.setValue("marks/tag", json.dumps(sorted(p for p in self.tag.saved if p in set(self.tag.paths()))))
        self.settings.setValue("files/tag", json.dumps(self.tag.paths()))
        self.settings.setValue("files/cd", json.dumps(cd))

    def save_state(self):
        """Uloží seznamy a protokoly hned na disk (i před vypnutím počítače)."""
        try:
            self.save_files(); self.settings.sync()
        except Exception:
            pass

    def restore_files(self):
        self._restoring = True
        try:
            self._restore_files()
        finally:
            self._restoring = False

    def _restore_files(self):
        import json
        if not self.remember_on():
            return
        def load(key):
            try:
                return json.loads(self.settings.value(f"files/{key}", "[]") or "[]")
            except Exception:
                return []
        for p in load("rec"):
            if os.path.isfile(p):
                self.rec.files.addItem(p)
        for key, tab in (("rec", self.rec), ("rm", self.rm), ("tag", self.tag), ("cd", self.cd)):
            try:
                lines = json.loads(self.settings.value(f"logs/{key}", "[]") or "[]")
            except Exception:
                lines = []
            for t in lines:
                tab.log.appendPlainText(t)
        rm = [p for p in load("rm") if os.path.isfile(p)]
        if rm:
            self.rm.add_paths(rm, unique=False)
        try:
            marks = json.loads(self.settings.value("marks/rm", "{}") or "{}")
        except Exception:
            marks = {}
        for i in range(self.rm.files.count()):
            it = self.rm.files.item(i)
            m = marks.get(it.text())
            if not isinstance(m, dict):
                continue
            if m.get("mark") in ("done", "earlier") and it.data(MARK) not in ("earlier", "remastered"):
                continue                      # remasterovaný soubor mezitím z disku zmizel
            apply_mark(it, m.get("mark"), m.get("tip", ""))
            for c, k in ((2, "lufs"), (3, "peak")):
                x = self.rm.files.item(i, c)
                if x is not None and m.get(k):
                    x.setText(m[k]); x.setData(KEEP_LEVELS, True); x.setToolTip(m.get(k + "_tip", ""))
        tg = [p for p in load("tag") if os.path.isfile(p)]
        if tg:
            self.tag.add_paths(tg)
            try:
                saved = set(json.loads(self.settings.value("marks/tag", "[]") or "[]"))
            except Exception:
                saved = set()
            self.tag.saved.update(p for p in tg if p in saved)
            for r in range(self.tag.table.rowCount()):
                self.tag._mark_pending(r)
        for t in load("cd"):
            if isinstance(t, dict) and os.path.isfile(t.get("path", "")):
                self.cd.add_paths([t["path"]])          # po jedné, aby zůstalo pořadí
                r = self.cd.table.rowCount() - 1
                if r >= 0 and self.cd.table.item(r, 3):
                    self.cd.table.item(r, 3).setText(f"{t.get('gap', 2.0):g}")
        self.cd.update_total()

    def _to_remaster(self, paths):
        """Tlačítko Remasterovat v kontrole před vypálením: skladby na záložku Remastering."""
        self.rm._drop_paths(paths)
        self.tabs.setCurrentWidget(self.rm)

    def _recorded(self, path):
        """Nově nahraná skladba: podle Nastavení hned do všech záložek, nebo jen do Remasteringu."""
        if self.settings.value("flow/rec_all", "false") == "true" or self.sync_on():
            self._syncing = True
            try:
                self.rm.add_recorded(path)
                self.tag.add_paths([path])
                self.cd.add_paths([path])
            finally:
                self._syncing = False
            if self.sync_on():
                self.sync_order()
        elif self.chain_on():
            self.rm.add_recorded(path)

    # --- Synchronizovat záložky (Nastavení → Vzhled a chování → Záložky)
    def sync_on(self):
        return self.settings.value("flow/sync", "false") == "true"

    def sync_add(self, src, paths):
        """Skladby přidané uživatelem na jedné záložce se přidají i na ostatní (Remastering, Tagy, Vypalování)."""
        if not paths or not self.sync_on() or getattr(self, "_syncing", False):
            return
        self._syncing = True
        try:
            for t in (self.rm, self.tag, self.cd):
                if t is not src:
                    t.add_paths(paths)
        finally:
            self._syncing = False
        self.sync_order()

    def _sync_removing(self, tab, view, first, last):
        """Řádky se odebírají: zapamatovat cesty; po odebrání zmizí i z ostatních záložek
        (jen ty, které v seznamu opravdu nezůstaly – přesun řádku přetažením se nepočítá)."""
        if not self.sync_on() or getattr(self, "_syncing", False) or getattr(self, "_restoring", False):
            return
        paths = []
        for r in range(first, last + 1):
            p = self._view_path(tab, view, r)
            if p:
                paths.append(p)
        if paths:
            QTimer.singleShot(0, lambda: self._sync_removed(tab, view, paths))

    def _view_path(self, tab, view, r):
        if tab is self.tag:
            it = view.item(r, tab.C_FILE)
            return it.data(Qt.UserRole) if it is not None else None
        if tab is self.cd:
            it = view.item(r, 4)
            return it.text() if it is not None else None
        it = view.item(r)
        return it.text() if it is not None else None

    def sync_replace(self, moved):
        """Po remasteringu: na Tagách a Vypalování nahradí původní skladby jejich remasterovanou verzí."""
        if not self.sync_on():
            return
        self._syncing = True
        try:
            self.tag.replace_paths(moved); self.cd.replace_paths(moved)
        finally:
            self._syncing = False

    def _sync_removed(self, tab, view, paths):
        # v Remasteringu je původní skladba, na dalších záložkách její remasterovaná verze – patří k sobě
        for p in list(paths):
            pair = pair_of(p)
            if pair:
                paths += [pair["src"], pair["dst"]]
        have = {path_key(self._view_path(tab, view, r)) for r in range(view.rowCount())}
        gone = [p for p in paths if path_key(p) not in have]
        if not gone or getattr(self, "_syncing", False):
            return
        self._syncing = True
        try:
            for t in (self.rec, self.rm, self.tag, self.cd):
                if t is not tab:
                    t.forget(gone)
        finally:
            self._syncing = False

    def sync_order(self):
        """Pořadí na Vypalování podle čísel skladeb na záložce Tagy – jen když jsou všechny skladby očíslované."""
        if not self.sync_on():
            return
        nums = {}
        for r in range(self.tag.table.rowCount()):
            t = self.tag.table.item(r, self.tag.C_NO).text().strip()
            nums[path_key(self.tag._path(r))] = (self.tag.table.item(r, self.tag.C_ALBUM).text().strip(), int(t)) if t.isdigit() else None
        cd = self.cd.table
        rows = [self.cd._row(r) for r in range(cd.rowCount())]
        keys = [nums.get(path_key(vals[4])) for vals, _ in rows]
        if not rows or any(k is None for k in keys):
            return                       # skladby nejsou očíslované – pořadí zůstane podle seznamu
        order = sorted(range(len(rows)), key=lambda i: keys[i])
        if order == list(range(len(rows))):
            return
        blocked = cd.blockSignals(True)
        for new, old in enumerate(order):
            self.cd._set_row(new, *rows[old])
        cd.blockSignals(blocked)
        self.cd.update_total()

    def chain_on(self):
        """Mají se hotové soubory samy přidávat do další záložky?"""
        return self.settings.value("flow/chain", "true") == "true"

    def apply_settings(self, theme, lang, accent_name=None):
        load_meter_prefs(self.settings)
        self.rec.set_meter_mode()
        for m in (self.rec.meter, self.rec.hmeter, self.rec.side_meter):
            m.update()
        if PlayerDialog._inst is not None:
            PlayerDialog._inst.clip_changed()
        self.update_tray()
        self.update_pulse()
        self.update_bars()
        self.apply_tab_layout()
        self.banner_box.setVisible(self.settings.value("ui/hide_banner", "false") != "true")
        if theme != self.theme or (accent_name and accent_name != self.accent_name):
            self.set_theme(theme, accent_name)
        self.cd._burner_changed()
        self.cd.load_drives()
        if lang != self.lang:
            self.set_language(lang)

    def notify(self, event):
        from core import sounds
        sounds.play(sounds.resolve(self.settings.value(f"notify/{event}", sounds.DEFAULTS[event])))

    def on_alert(self, title, text):
        self.notify("error")
        QMessageBox.warning(self, title, text)

    def set_theme(self, theme, accent_name=None):
        self.theme = theme
        if accent_name:
            self.accent_name = accent_name
            self.settings.setValue("ui/accent", accent_name)
        self.settings.setValue("ui/theme", theme)
        apply_theme(QApplication.instance(), theme, self.accent_name)
        self.banner.set_theme(theme, self.accent_name)
        self.header.set_theme(theme, self.accent_name)
        self.update_tab_icons()
        recolor_list_icons(self)
        if PlayerDialog._inst is not None:
            PlayerDialog._inst._style(); PlayerDialog._inst._volume(); PlayerDialog._inst._step_ui()
        if getattr(self, "desk", None) is not None:
            self.desk.set_theme(theme, self.accent_name)

    def set_language(self, lang):
        if lang == self.lang:
            return
        if self.rec.rec or any(self.banner.busy.values()):
            QMessageBox.information(self, tr("Jazyk"), tr("Jazyk nelze změnit během záznamu. Nejdřív záznam zastavte."))
            return
        self.settings.setValue("ui/lang", lang)
        self.settings.setValue("ui/geometry", self.saveGeometry())
        self.save_files()
        # okno se znovu sestaví v novém jazyce
        app = QApplication.instance()
        app._main = Main()
        app._main.tabs.setCurrentIndex(self.tabs.currentIndex())
        app._main.show()
        self._closing_for_rebuild = True
        self.close()

    def _log_cleared(self, tab):
        """Smazaný protokol: záhlaví se vrátí na výchozí „Připraveno k…“."""
        getattr(self, "_last_status", {}).pop(tab, None)
        self.banner.reset_status(tab)

    def on_log(self, tab, text):
        {"rec": self.rec, "rm": self.rm, "tag": self.tag, "cd": self.cd}[tab].log.appendPlainText(text)

    def on_done(self, tab):
        {"rec": self.rec, "rm": self.rm, "tag": self.tag, "cd": self.cd}[tab].finished()

    def send_to_cd(self, pairs, album, artist):
        """Skladby s uloženými tagy na záložku Vypalování; přejmenované soubory nahradí své původní řádky."""
        self._syncing = True             # přejmenované soubory jen nahradí své řádky, nikde se nic neodebírá
        try:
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
            if self.sync_on():
                # Remastering: přejmenovaná skladba zůstane na svém místě s novou cestou
                ren = {path_key(o): n for o, n in pairs if path_key(o) != path_key(n)}
                for r in range(self.rm.files.count()):
                    it = self.rm.files.item(r)
                    n = ren.get(path_key(it.text()))
                    if n and isinstance(it, _PathItem):
                        it.path = n
                        QTableWidgetItem.setText(it, os.path.splitext(os.path.basename(n))[0]); it.setToolTip(n)
                        if self.rm.files.item(r, 4) is not None:
                            self.rm.files.item(r, 4).setText(n)
        finally:
            self._syncing = False
        self.sync_order()

    # --- ikona v oznamovací oblasti (vedle hodin)
    def tray_on(self):
        return self.settings.value("ui/tray", "false") == "true"

    def setup_tray(self):
        from PySide6.QtWidgets import QSystemTrayIcon, QMenu
        from PySide6.QtGui import QAction
        self.tray = QSystemTrayIcon(self)
        menu = QMenu(self)
        a = QAction(tr("Otevřít Re-Master"), menu); a.triggered.connect(self.restore_from_tray); menu.addAction(a)
        menu.addSeparator()
        a = QAction(tr("Ukončit"), menu); a.triggered.connect(self.quit_from_tray); menu.addAction(a)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick)
                                    and self.restore_from_tray())
        self.update_tray()

    def tray_pixmap(self, busy):
        """Ikona programu; při probíhající práci s oranžovou tečkou vpravo dole."""
        from PySide6.QtGui import QPixmap, QPainter, QPen
        from PySide6.QtCore import QRectF
        base = self.app_pixmap(64)
        pm = QPixmap(64, 64); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(QRectF(0, 0, 64, 64), base, QRectF(base.rect()))
        if busy:
            p.setPen(QPen(QColor("#FFFFFF"), 4)); p.setBrush(QColor("#EF9F27"))
            p.drawEllipse(QRectF(34, 34, 28, 28))   # vpravo dole – logo má vlastní tečku vpravo nahoře
        p.end()
        return pm

    TAB_NAMES = ("Záznam", "Remastering", "Tagy", "Vypalování")

    def apply_tab_layout(self):
        """Zobrazení záložek (nahoře / vlevo) a režim Jen ikony (záložky hlavního okna a tlačítko Nastavení)."""
        west = self.settings.value("ui/tabs_pos", "top")
        icons = self.settings.value("ui/icons_only", "false") == "true"
        for i, name in enumerate(self.TAB_NAMES):
            self.tabs.setTabText(i, "" if icons else tr(name))
            self.tabs.setTabToolTip(i, tr(name) if icons else "")
        tab_layout(self.tabs, west, self.theme)
        if hasattr(self, "header"):
            self.header.set_icons_only(icons)
        self.rec.set_meter_mode()
        self.rec.side_meter.set_wide(not icons)
        self.place_side_meter()

    def place_side_meter(self):
        """Se záložkami vlevo je ukazatel úrovně Záznamu v prázdném místě pod nimi."""
        m, tabs = self.rec.side_meter, self.tabs
        if m.parent() is not tabs:
            m.setParent(tabs)
            tabs.installEventFilter(self); tabs.tabBar().installEventFilter(self)
        west = tabs.tabPosition() == QTabWidget.West
        if not west or tabs.currentIndex() != 0:
            m.hide(); return
        g = tabs.tabBar().geometry()
        y = g.bottom() + 18
        if m.wide:
            x, w = g.left() + 10, g.width() - 22
        else:
            w = 12; x = g.left() + (g.width() - w) // 2
        m.setGeometry(x, y, max(w, 8), max(40, tabs.height() - y - 12))
        m.show(); m.raise_()

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        tabs = getattr(self, "tabs", None)
        if tabs is not None and (obj is tabs or obj is tabs.tabBar()) and e.type() in (QEvent.Resize, QEvent.Move):
            self.place_side_meter()
        return super().eventFilter(obj, e)

    def update_bars(self):
        """Pruhy průběhu: jen při skrytém záhlaví (jinak průběh ukazuje animace), nebo když jsou skryté protokoly.
        Volba Nezobrazovat protokoly skryje protokoly na všech záložkách."""
        hidden = self.settings.value("ui/hide_banner", "false") == "true"
        no_logs = self.settings.value("ui/hide_logs", "false") == "true"
        for tab in (self.rm, self.tag, self.cd):
            tab.bar.setVisible(hidden or no_logs)
        for tab in (self.rec, self.rm, self.tag, self.cd):
            tab.log.setVisible(not no_logs)

    def update_pulse(self):
        """Se skrytým záhlavím pulzuje při probíhající činnosti tečka v logu."""
        hidden = self.settings.value("ui/hide_banner", "false") == "true"
        self.header.logo.set_pulse(hidden and any(self.banner.busy.values()))

    def update_tray(self):
        from PySide6.QtGui import QIcon
        if not hasattr(self, "tray"):
            return
        names = {"rec": tr("Záznam"), "rm": tr("Remastering"), "tag": tr("Tagy"), "cd": tr("Vypalování")}
        busy = [m for m in ("rec", "rm", "tag", "cd") if self.banner.busy.get(m)]
        key = bool(busy)
        if getattr(self, "_tray_busy", None) != key:
            self._tray_busy = key
            self.tray.setIcon(QIcon(self.tray_pixmap(key)))
        lines = ["Re-Master"]
        for m in busy:
            txt = self.banner.text.get(m, "")
            fr = self.banner.frac.get(m)
            txt = " ".join(txt.split()).replace(" · ", " · ")
            lines.append(f"{names[m]}: {txt}" + (f" ({int(fr * 100)} %)" if fr is not None and "%" not in txt else ""))
        if not busy:
            lines.append(tr("Nic neprobíhá"))
        tip = "\n".join(lines)
        self.tray.setToolTip(tip if len(tip) < 127 else tip[:124] + "…")   # Windows zkrátí delší popisek
        self.tray.setVisible(self.tray_on() or (getattr(self, "desk", None) is not None and self.desk.isVisible()))

    # --- miniaplikace na ploše
    def show_widget(self):
        """Schová okno do oznamovací oblasti a na ploše ukáže miniaplikaci s průběhem práce."""
        from desk_widget import DeskWidget
        from PySide6.QtCore import QPoint
        st = self.settings
        compact = st.value("widget/compact", "false") == "true"
        top = st.value("widget/top", "true") == "true"
        if self.desk is None or self.desk.compact != compact or getattr(self.desk, "_top", None) != top:
            if self.desk is not None:
                self.desk.close(); self.desk.deleteLater()
            self.desk = DeskWidget(self.theme, self.accent_name, compact)
            if not top:
                self.desk.setWindowFlag(Qt.WindowStaysOnTopHint, False)
            self.desk._top = top
            self.desk.closed.connect(self.restore_from_tray)
            self.desk.moved.connect(lambda p: self.settings.setValue("widget/pos", f"{p.x()},{p.y()}"))
        self.desk.set_theme(self.theme, self.accent_name)
        self.desk.setWindowOpacity(1.0 - int(st.value("widget/transparency", 0)) / 100.0)
        self.update_widget()
        # umístění: zapamatované, jinak vpravo dole nad hodinami; vždy celé na některé obrazovce
        scr = QApplication.primaryScreen().availableGeometry()
        pos = None
        try:
            x, y = (int(v) for v in str(st.value("widget/pos", "")).split(","))
            pos = QPoint(x, y)
        except ValueError:
            pass
        if pos is None or not any(s.availableGeometry().contains(pos) for s in QApplication.screens()):
            pos = QPoint(scr.right() - self.desk.width() - 24, scr.bottom() - self.desk.height() - 24)
        self.desk.move(pos)
        self.settings.setValue("ui/geometry", self.saveGeometry())
        self.hide()
        self.tray.setVisible(True)
        self.desk.show()

    WIDGET_TITLES = {"rec": "Nahrávám", "rm": "Remastering", "tag": "Ukládám tagy", "cd": "Vypalování"}

    def update_widget(self):
        if self.desk is None:
            return
        busy = [m for m in ("rec", "rm", "tag", "cd") if self.banner.busy.get(m)]
        if not busy:
            self.desk.set_state(False, "Re-Master", tr("Nic neprobíhá"))
            return
        m = busy[0]
        txt = " ".join(self.banner.text.get(m, "").split())
        fr = self.banner.frac.get(m)
        detail = f"{int(fr * 100)} %" if fr is not None and "%" not in txt else ""
        if m == "rec":
            txt = getattr(self.rec, "now_text", "") or txt
            detail = tr("Uloženo skladeb: {n}", n=getattr(self.rec, "saved", 0))
        self.desk.set_state(True, tr(self.WIDGET_TITLES[m]), txt, detail, fr)

    def changeEvent(self, e):
        from PySide6.QtCore import QEvent, QTimer
        super().changeEvent(e)
        if (e.type() == QEvent.WindowStateChange and self.isMinimized()
                and self.settings.value("widget/on_min", "false") == "true"):
            QTimer.singleShot(0, self.show_widget)
        if e.type() == QEvent.ActivationChange and self.isActiveWindow() and hasattr(self, "cd"):
            QTimer.singleShot(0, self.check_missing)

    def restore_from_tray(self):
        if self.desk is not None:
            self.desk.hide()
        self.show()
        if self.isMinimized():
            self.showNormal()
        self.raise_(); self.activateWindow()
        self.update_tray()

    def _after_restore(self):
        self.update_tray()

    def quit_from_tray(self):
        self._quitting = True
        self.restore_from_tray()
        self.close()

    def closeEvent(self, e):
        if self.tray_on() and not getattr(self, "_quitting", False) and not getattr(self, "_closing_for_rebuild", False):
            # zavření okna jen schová program do oznamovací oblasti; práce běží dál
            e.ignore()
            self.settings.setValue("ui/geometry", self.saveGeometry())
            self.hide()
            if self.settings.value("widget/on_close", "false") == "true":
                QTimer.singleShot(0, self.show_widget)        # na ploše zůstane miniaplikace
            if self.settings.value("ui/tray_told", "false") != "true":   # upozornění jen poprvé, ne při každém zavření
                self.settings.setValue("ui/tray_told", "true")
                self.tray.showMessage("Re-Master", tr("Program běží dál v oznamovací oblasti. Ukončíte ho pravým tlačítkem na ikoně."),
                                      QIcon_from(self.tray_pixmap(False)), 4000)
            return
        burning = self.cd.burning and getattr(self.cd, "_burning_disc", False)
        if burning:
            box = QMessageBox(QMessageBox.NoIcon, tr("Vypalování"), tr(
                "Program nelze ukončit, jelikož vypalování stále běží.\nChcete vypalování přerušit? Po přerušení vypalování "
                "a zavření programu bude médium nejspíš nepoužitelné."), QMessageBox.Yes | QMessageBox.No, self)
            box.setIconPixmap(glyph_icon(WARN_COLOR, "!").pixmap(40, 40))      # upozornění oranžově
            box.button(QMessageBox.Yes).setText(tr("Přerušit")); box.button(QMessageBox.No).setText(tr("Pokračovat"))
            box.setDefaultButton(QMessageBox.No)
            if box.exec() != QMessageBox.Yes:
                e.ignore(); return
        if self.rec.rec:
            if QMessageBox.question(self, tr("Záznam"), tr("Program nelze ukončit, jelikož záznam stále běží.\nChcete nahrávání zastavit a uložit nahrané skladby?")) != QMessageBox.Yes:
                e.ignore(); return
            self.rec.rec.stop()
        if burning:
            from core import cdburn
            cdburn.abort()                      # ukončit cdrdao / ImgBurn a uvolnit zamčenou mechaniku
            drive = self.cd.drive.currentData() or ""
            if drive:
                cdburn.release_drive(drive, log=lambda *_: None)
        self.save_files()
        if not getattr(self, "_closing_for_rebuild", False):
            self.settings.setValue("ui/geometry", self.saveGeometry())
        self.watcher.stop_evt.set()
        if hasattr(self, "tray"):
            self.tray.hide()
        if getattr(self, "desk", None) is not None:
            self.desk.close()
        e.accept()
        if not getattr(self, "_closing_for_rebuild", False):
            QApplication.instance().quit()   # aplikace se nekončí sama (kvůli ikoně v oznamovací oblasti)


def QIcon_from(pm):
    from PySide6.QtGui import QIcon
    return QIcon(pm)


def install_qt_translation(lang):
    """Překlad standardních tlačítek Qt (Ano/Ne/OK/Storno…) do jazyka aplikace."""
    from PySide6.QtCore import QTranslator, QLibraryInfo
    app = QApplication.instance()
    old = getattr(app, "_qt_tr", None)
    if old is not None:
        app.removeTranslator(old); app._qt_tr = None
    if lang == "en":
        return
    dirs = [os.path.join(getattr(sys, "_MEIPASS", ""), "translations"),
            QLibraryInfo.path(QLibraryInfo.TranslationsPath)]
    t = QTranslator(app)
    for d in dirs:
        if d and t.load(f"qtbase_{lang}", d):
            app.installTranslator(t); app._qt_tr = t
            return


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
    app.setQuitOnLastWindowClosed(False)
    from core import crashlog          # při pádu záznam do složky logs (podrobnosti pro hledání chyby)

    def _ctx():
        m = getattr(app, "_main", None)
        if m is None:
            return ""
        out = []
        for key, tab in (("rec", m.rec), ("rm", m.rm), ("tag", m.tag), ("cd", m.cd)):
            raw = getattr(tab.log, "raw", [])[-15:]
            if raw:
                out.append(f"[{key}]\n" + "\n".join(raw))
        return "\n\n".join(out)
    crashlog.install(VERSION, _ctx)
    app.aboutToQuit.connect(crashlog.shutdown)
    for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__))):
        for ico in (os.path.join(base, "remaster.ico"), os.path.join(base, "packaging", "remaster.ico")):
            if base and os.path.exists(ico):
                app.setWindowIcon(QIcon(ico))
                break
    app._main = Main(); app._main.show()
    sys.exit(app.exec())
