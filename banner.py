"""Hlavička aplikace Re-Master s animovaným pruhem (záznam / mastering / vypalování)."""
import math
import random

from PySide6.QtCore import QRectF, Qt, QTimer, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from core.i18n import tr

THEMES = {
    "dark": dict(bg="#1f1f1f", track="#2C2C2A", teal="#5DCAA5", tealD="#1D9E75", coral="#F0997B",
                 purple="#AFA9EC", dim="#5F5E5A", txt="#D3D1C7", burn="#3C3489", disc="#444441",
                 sheen=QColor(255, 255, 255, 64)),
    "light": dict(bg="#F1EFE8", track="#D3D1C7", teal="#1D9E75", tealD="#0F6E56", coral="#D85A30",
                  purple="#534AB7", dim="#B4B2A9", txt="#444441", burn="#AFA9EC", disc="#D3D1C7",
                  sheen=QColor(255, 255, 255, 204)),
}


class Banner(QWidget):
    MODES = ("rec", "rm", "cd")

    def __init__(self, theme="dark"):
        super().__init__()
        self.setFixedHeight(64)
        self.mode = "rec"
        self.busy = {m: False for m in self.MODES}
        self.text = {"rec": tr("Připraveno k záznamu"), "rm": tr("Připraveno k remasteru"), "cd": tr("Vložte prázdné CD-R")}
        self.frac = {m: None for m in self.MODES}  # skutečný průběh 0..1, None = animovaný
        self.set_theme(theme)
        self.t = 0.0
        self.prog = 0.0
        self.burn_p = 0.0
        self.parts = []
        n = 40
        self.eq, self.eq_t, self.peaks = [0.2] * n, [0.2] * n, [0.0] * n
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    # ------------------------------------------------------------ API
    def set_theme(self, theme):
        self.c = {k: (v if isinstance(v, QColor) else QColor(v)) for k, v in THEMES[theme].items()}
        self.update()

    def set_mode(self, mode):
        self.mode = mode
        self.update()

    def set_busy(self, mode, busy):
        self.busy[mode] = busy
        if not busy:
            self.frac[mode] = None

    def set_status(self, mode, text, frac=None):
        self.text[mode] = text
        self.frac[mode] = frac

    # ------------------------------------------------------------ kreslení
    def _tick(self):
        self.t += 1 / 60
        if self.isVisible():
            self.update()

    def _rr(self, p, x, y, w, h, r, color):
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, max(w, 0), h), r, r)
        p.fillPath(path, color)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), self.c["bg"])
        busy = self.busy[self.mode]
        {"rec": self._rec, "rm": self._eq, "cd": self._cd}[self.mode](p, busy)
        p.end()

    def _font(self, p):
        f = QFont(self.font()); f.setPixelSize(11); p.setFont(f)

    def _rec(self, p, busy):
        c, W, t = self.c, self.width(), self.t
        sp = 1.0 if busy else 0.25
        wx = 110
        pen = QPen(c["teal"] if busy else c["dim"], 2); p.setPen(pen)
        path = QPainterPath()
        for x in range(wx):
            a = 14 if busy else 5
            y = 26 + math.sin(x * 0.18 - t * 4 * sp) * a * math.sin(x * 0.03 + t) * (x / wx)
            (path.lineTo if x else path.moveTo)(x + 12, y)
        p.drawPath(path)
        if random.random() < (0.7 if busy else 0.12):
            self.parts.append([wx + 14, 26 + (random.random() - 0.5) * 16, 2 + random.random() * 2])
        bx = wx + 30
        bw = W - bx - 70
        self._rr(p, bx, 20, bw, 12, 6, c["track"])
        frac = self.frac["rec"]
        self.prog = frac if frac is not None else (self.prog + 0.0025 * sp * 3) % 1
        fw = max(12, bw * self.prog)
        self._rr(p, bx, 20, fw, 12, 6, c["teal"] if busy else c["dim"])
        p.save()
        clip = QPainterPath(); clip.addRoundedRect(QRectF(bx, 20, fw, 12), 6, 6); p.setClipPath(clip)
        p.setPen(QPen(c["tealD"] if busy else c["track"], 4))
        o = (t * 30 * sp) % 14
        s = -20
        while s < bw:
            p.drawLine(QPointF(bx + s + o, 34), QPointF(bx + s + o + 10, 18)); s += 14
        p.restore()
        p.setPen(Qt.NoPen); p.setBrush(c["teal"] if busy else c["dim"])
        for part in list(self.parts):
            part[0] += part[2] * (1.5 if busy else 0.6)
            part[1] += (26 - part[1]) * 0.05
            p.drawEllipse(QPointF(part[0], part[1]), 2, 2)
            if part[0] > bx + fw:
                self.parts.remove(part)
        ax = W - 46
        bob = math.sin(t * 6 * sp) * 3
        pen = QPen(c["teal"] if busy else c["dim"], 2.5); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        p.drawLine(QPointF(ax, 14 + bob), QPointF(ax, 34 + bob))
        p.drawLine(QPointF(ax - 7, 27 + bob), QPointF(ax, 34 + bob))
        p.drawLine(QPointF(ax, 34 + bob), QPointF(ax + 7, 27 + bob))
        p.drawLine(QPointF(ax - 11, 40), QPointF(ax + 11, 40))
        self._font(p); p.setPen(c["txt"])
        p.drawText(QPointF(bx, 52), self.text["rec"])

    def _eq(self, p, busy):
        c, W, H = self.c, self.width(), self.height()
        n, gap = len(self.eq), 4
        bw = (W - 24 - gap * (n - 1)) / n
        p.setPen(Qt.NoPen)
        for i in range(n):
            if random.random() < (0.25 if busy else 0.05):
                base = math.exp(-((i - n * 0.3) / (n * 0.35)) ** 2)
                self.eq_t[i] = (min(1, 0.15 + base * 0.7 + random.random() * 0.35) if busy
                                else 0.08 + base * 0.25 + random.random() * 0.1)
            self.eq[i] += (self.eq_t[i] - self.eq[i]) * (0.25 if busy else 0.08)
            self.peaks[i] = max(self.peaks[i] - 0.006, self.eq[i])
            h = self.eq[i] * (H - 14)
            x = 12 + i * (bw + gap)
            for s in range(int(h / 5)):
                f = s * 5 / (H - 14)
                col = c["coral"] if f > 0.75 else c["purple"] if f > 0.5 else (c["teal"] if busy else c["dim"])
                p.fillRect(QRectF(x, H - 6 - s * 5 - 4, bw, 3.5), col)
            p.fillRect(QRectF(x, H - 6 - self.peaks[i] * (H - 14) - 2, bw, 2), c["coral"] if busy else c["dim"])
        if self.text["rm"]:
            self._font(p)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(self.text["rm"]) + 12
            self._rr(p, W - tw - 10, 6, tw, 18, 4, c["bg"])
            p.setPen(c["txt"])
            p.drawText(QPointF(W - tw - 4, 19), self.text["rm"])

    def _cd(self, p, busy):
        c, W, t = self.c, self.width(), self.t
        sp = 1.0 if busy else 0.2
        cx, cy, R, r0 = 44, 32, 27, 7
        frac = self.frac["cd"]
        self.burn_p = frac if frac is not None else (self.burn_p + 0.0012 * sp * 3) % 1
        rb = r0 + 3 + (R - r0 - 3) * self.burn_p
        p.setPen(Qt.NoPen)
        p.setBrush(c["disc"]); p.drawEllipse(QPointF(cx, cy), R, R)
        p.setBrush(c["burn"] if busy else c["track"]); p.drawEllipse(QPointF(cx, cy), rb, rb)
        p.save(); p.translate(cx, cy); p.rotate(math.degrees(t * 8 * sp))
        pen = QPen(c["sheen"], 3); p.setPen(pen); p.setBrush(Qt.NoBrush)
        for rad, a0, a1 in ((R - 6, -0.4, 0.4), (R - 12, 2.7, 3.4)):
            p.drawArc(QRectF(-rad, -rad, 2 * rad, 2 * rad), int(-math.degrees(a1) * 16), int(math.degrees(a1 - a0) * 16))
        p.restore()
        p.setPen(Qt.NoPen); p.setBrush(c["bg"]); p.drawEllipse(QPointF(cx, cy), r0, r0)
        p.setPen(QPen(c["dim"], 1)); p.setBrush(Qt.NoBrush); p.drawEllipse(QPointF(cx, cy), R, R)
        lx = cx + rb
        lc = c["coral"] if busy else c["dim"]
        p.setPen(QPen(lc, 2 if busy else 1)); p.drawLine(QPointF(lx, cy), QPointF(lx + 40, cy - 16))
        p.setPen(Qt.NoPen); p.setBrush(lc)
        rad = 3 + math.sin(t * 20) if busy else 2
        p.drawEllipse(QPointF(lx, cy), rad, rad)
        p.drawRect(QRectF(lx + 38, cy - 22, 22, 10))
        bx, trk = 130, 10
        bw = W - bx - 20
        self._font(p); p.setPen(c["txt"]); p.drawText(QPointF(bx, 22), self.text["cd"])
        sw = (bw - (trk - 1) * 4) / trk
        for i in range(trk):
            x = bx + i * (sw + 4)
            f = max(0.0, min(1.0, self.burn_p * trk - i))
            self._rr(p, x, 32, sw, 10, 3, c["track"])
            if f > 0:
                self._rr(p, x, 32, sw * f, 10, 3, c["purple"] if busy else c["dim"])


class Logo(QWidget):
    """Logo Re-Master: značka s ekvalizérem a disk + nápis."""

    def __init__(self):
        super().__init__()
        self.theme = "dark"
        self.setFixedHeight(46)
        from PySide6.QtGui import QFontMetrics
        f = QFont(self.font()); f.setPixelSize(27); f.setWeight(QFont.Bold)
        f.setLetterSpacing(QFont.AbsoluteSpacing, -0.3)
        self.setFixedWidth(54 + QFontMetrics(f).horizontalAdvance("Re-Master") + 6)

    def set_theme(self, theme):
        self.theme = theme
        self.update()

    def paintEvent(self, _):
        c = THEMES[self.theme]
        teal, coral, purple = QColor(c["teal"]), QColor(c["coral"]), QColor(c["purple"])
        text = QColor("#F1EFE8" if self.theme == "dark" else "#2C2C2A")
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # značka: disk s rýhami, přes něj sloupce ekvalizéru
        cx, cy, R = 23, 23, 20
        p.setPen(Qt.NoPen)
        p.setBrush(teal)
        p.drawEllipse(QPointF(cx, cy), R, R)
        ring = QColor(255, 255, 255, 70)
        p.setBrush(Qt.NoBrush)
        for r in (15, 11):
            p.setPen(QPen(ring, 1.2))
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.NoPen)
        bars = [0.45, 0.8, 1.0, 0.65, 0.35]
        bw, gap = 3.2, 2.2
        x0 = cx - (len(bars) * bw + (len(bars) - 1) * gap) / 2
        for i, h in enumerate(bars):
            hh = 22 * h
            path = QPainterPath()
            path.addRoundedRect(QRectF(x0 + i * (bw + gap), cy - hh / 2, bw, hh), 1.6, 1.6)
            p.fillPath(path, QColor("#FFFFFF"))
        p.setBrush(coral)
        p.drawEllipse(QPointF(cx + R * 0.7, cy - R * 0.7), 4, 4)
        # nápis
        f = QFont(self.font()); f.setPixelSize(27); f.setWeight(QFont.Bold)
        f.setLetterSpacing(QFont.AbsoluteSpacing, -0.3)
        p.setFont(f)
        fm = p.fontMetrics()
        x, base = 54, 32
        for part, col in (("Re", teal), ("-", coral), ("Master", text)):
            p.setPen(col)
            p.drawText(QPointF(x, base), part)
            x += fm.horizontalAdvance(part)
        # jemná vlnka pod nápisem
        pen = QPen(purple, 1.6); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        path = QPainterPath()
        for i in range(int(x - 56)):
            y = base + 7 + math.sin(i * 0.28) * 2.2 * (0.4 + 0.6 * math.sin(i * 0.035) ** 2)
            (path.lineTo if i else path.moveTo)(56 + i, y)
        p.drawPath(path)
        p.end()


class Steps(QWidget):
    """Podtitul „recording → remastering → writing“ s kreslenými šipkami (ve všech jazycích stejný)."""

    def __init__(self):
        super().__init__()
        self.theme = "dark"
        self.setFixedHeight(46)

    def set_theme(self, theme):
        self.theme = theme
        self.updateGeometry(); self.update()

    def _words(self):
        return ["recording", "remastering", "writing"]  # stejně ve všech jazycích

    def sizeHint(self):
        from PySide6.QtCore import QSize
        f = QFont(self.font()); f.setPixelSize(13)
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(f)
        w = sum(fm.horizontalAdvance(t) for t in self._words()) + 2 * 34 + 4
        return QSize(w, 46)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, _):
        c = THEMES[self.theme]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont(self.font()); f.setPixelSize(13); p.setFont(f)
        fm = p.fontMetrics()
        txt = QColor("#B4B2A9" if self.theme == "dark" else "#5F5E5A")
        arrow = QColor(c["coral"])
        x, base, mid = 0.0, 27.0, 22.5
        words = self._words()
        for i, w in enumerate(words):
            p.setPen(txt)
            p.drawText(QPointF(x, base), w)
            x += fm.horizontalAdvance(w)
            if i < len(words) - 1:
                x0, x1 = x + 9, x + 25
                pen = QPen(arrow, 1.8); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
                p.setPen(pen)
                p.drawLine(QPointF(x0, mid), QPointF(x1, mid))
                path = QPainterPath()
                path.moveTo(x1 - 5, mid - 4); path.lineTo(x1, mid); path.lineTo(x1 - 5, mid + 4)
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
                x += 34
        p.end()


class Header(QWidget):
    """Logo, podtitul se šipkami a menu Nastavení."""

    def __init__(self, on_theme, on_lang, on_about, lang="cs"):
        super().__init__()
        from PySide6.QtGui import QAction, QActionGroup
        from PySide6.QtWidgets import QHBoxLayout, QMenu, QToolButton
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 12, 6)
        self.logo = Logo()
        lay.addWidget(self.logo)
        lay.addSpacing(16)
        self.steps = Steps()
        lay.addWidget(self.steps, 0, Qt.AlignVCenter)
        lay.addStretch(1)
        self.btn = QToolButton()
        self.btn.setText("⚙  " + tr("Nastavení"))
        self.btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.btn.setPopupMode(QToolButton.InstantPopup)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setObjectName("settingsBtn")
        menu = QMenu(self.btn)
        self.dark_act = QAction(tr("Tmavý režim"), menu, checkable=True)
        self.dark_act.toggled.connect(lambda on: on_theme("dark" if on else "light"))
        menu.addAction(self.dark_act)
        lang_menu = menu.addMenu(tr("Jazyk"))
        grp = QActionGroup(lang_menu)
        for code, label in (("cs", "Čeština"), ("en", "English")):
            a = QAction(label, lang_menu, checkable=True)
            a.setChecked(code == lang)
            a.triggered.connect(lambda _=False, c=code: on_lang(c))
            grp.addAction(a); lang_menu.addAction(a)
        menu.addSeparator()
        about = QAction(tr("O aplikaci"), menu)
        about.triggered.connect(on_about)
        menu.addAction(about)
        self.btn.setMenu(menu)
        lay.addWidget(self.btn)

    def set_theme(self, theme):
        self.logo.set_theme(theme)
        self.steps.set_theme(theme)
        self.dark_act.blockSignals(True)
        self.dark_act.setChecked(theme == "dark")
        self.dark_act.blockSignals(False)
