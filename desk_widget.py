# SPDX-License-Identifier: GPL-3.0-or-later
"""Plovoucí miniaplikace na ploše: logo s pulzující tečkou a kruhem průběhu.

Zobrazí se místo hlavního okna (program se schová do oznamovací oblasti).
Po najetí myší ukáže křížek – ten miniaplikaci zavře a vrátí okno programu.
"""
import math

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, Signal, QPoint
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QPainterPath, QFontMetrics
from PySide6.QtWidgets import QWidget

from banner import THEMES, accent_colors


class DeskWidget(QWidget):
    closed = Signal()          # křížek / dvojklik → obnovit okno programu
    moved = Signal(QPoint)     # přetažení skončilo → zapamatovat umístění

    D = 84                     # průměr kruhu
    PAD = 16                   # okraj kolem (místo pro křížek a stín)

    def __init__(self, theme="dark", accent="green", compact=False):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.theme, self.accent, self.compact = theme, accent, compact
        self.busy = False
        self.frac = None           # None = průběh neznámý (otáčející se oblouk)
        self.title = ""            # např. „Nahrávám“
        self.text = ""             # např. název skladby
        self.detail = ""           # např. „2:31 / 4:05“
        self.hover = False
        self.hover_x = False
        self.t = 0.0
        self._drag = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._resize()

    # ----------------------------------------------------------- stav
    def set_theme(self, theme, accent):
        self.theme, self.accent = theme, accent
        self.update()

    def set_state(self, busy, title="", text="", detail="", frac=None):
        self.busy, self.title, self.text, self.detail, self.frac = busy, title, text, detail, frac
        if busy and not self.timer.isActive():
            self.timer.start(33)
        elif not busy:
            self.timer.stop()
        self._resize()
        self.update()

    def _tick(self):
        self.t += 0.033
        self.update()

    def _label_w(self):
        if self.compact:
            return 0
        f1, f2 = self._fonts()
        w = max(QFontMetrics(f1).horizontalAdvance(self.title or "Re-Master"),
                QFontMetrics(f2).horizontalAdvance(self.text),
                QFontMetrics(f2).horizontalAdvance(self.detail))
        return min(220, w) + 34

    def _resize(self):
        self.setFixedSize(self.D + 2 * self.PAD + self._label_w(), self.D + 2 * self.PAD)

    def _fonts(self):
        f1 = QFont(self.font()); f1.setPixelSize(13); f1.setWeight(QFont.Bold)
        f2 = QFont(self.font()); f2.setPixelSize(12)
        return f1, f2

    def _x_rect(self):
        return QRectF(self.width() - self.PAD - 16, self.PAD - 12, 22, 22)

    # ----------------------------------------------------------- kreslení
    def paintEvent(self, _):
        c = THEMES[self.theme]
        dark = self.theme == "dark"
        acc = QColor(accent_colors(self.theme, self.accent)[0])
        panel = QColor("#1E1E1D" if dark else "#FBFAF7")
        edge = QColor("#4A4945" if dark else "#C9C7C0")
        fg = QColor("#F1EFE8" if dark else "#2C2C2A")
        sub = QColor("#B4B2A9" if dark else "#5F5E5A")
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        P, D = self.PAD, self.D
        cx, cy = P + D / 2, P + D / 2

        # podklad: kruh, případně „tobolka“ s textem vpravo
        def shape(grow=0.0):
            path = QPainterPath()
            if self.compact:
                path.addEllipse(QPointF(cx, cy), D / 2 + grow, D / 2 + grow)
            else:
                path.addRoundedRect(QRectF(P - grow, P - grow, self.width() - 2 * P + 2 * grow, D + 2 * grow),
                                    D / 2 + grow, D / 2 + grow)
            return path
        body = shape()
        # jemný rozmazaný stín: vrstvy od širokých a slabých po úzké, mírně posunuté dolů
        p.setPen(Qt.NoPen)
        for i in range(8, 0, -1):
            p.fillPath(shape(i * 0.9).translated(0, 2), QColor(0, 0, 0, 4))
        p.fillPath(body, panel)
        p.setPen(QPen(edge, 1)); p.setBrush(Qt.NoBrush); p.drawPath(body)

        # kruh průběhu
        rr = D / 2 - 6
        ring = QRectF(cx - rr, cy - rr, 2 * rr, 2 * rr)
        track = QColor(acc); track.setAlpha(45)
        p.setPen(QPen(track, 5, Qt.SolidLine, Qt.RoundCap)); p.drawEllipse(ring)
        if self.busy:
            pen = QPen(acc, 5, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            if self.frac is None:                              # neznámý průběh – otáčí se
                start = int((90 - (self.t * 200) % 360) * 16)
                p.drawArc(ring, start, -100 * 16)
            else:
                p.drawArc(ring, 90 * 16, int(-360 * 16 * max(0.0, min(1.0, self.frac))))

        # značka (stejná jako v logu)
        R = 24
        p.setPen(Qt.NoPen); p.setBrush(acc)
        p.drawEllipse(QPointF(cx, cy), R, R)
        p.setBrush(Qt.NoBrush)
        for r in (18, 13):
            p.setPen(QPen(QColor(255, 255, 255, 70), 1.2)); p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.NoPen)
        bars = [0.45, 0.8, 1.0, 0.65, 0.35]
        bw, gap = 3.8, 2.6
        x0 = cx - (len(bars) * bw + (len(bars) - 1) * gap) / 2
        for i, h in enumerate(bars):
            if self.busy:                                     # sloupce ekvalizéru se při práci hýbou
                h = h * (0.55 + 0.45 * abs(math.sin(self.t * 3.1 + i * 1.3)))
            hh = 27 * h
            path = QPainterPath()
            path.addRoundedRect(QRectF(x0 + i * (bw + gap), cy - hh / 2, bw, hh), 1.8, 1.8)
            p.fillPath(path, QColor("#FFFFFF"))

        # tečka: v klidu oranžová, při práci pulzuje červeně
        dot = QPointF(cx + R * 0.7, cy - R * 0.7)
        if self.busy:
            beat = 0.5 + 0.5 * math.cos((self.t % 2.0) / 2.0 * 2 * math.pi)
            p.setPen(QPen(QColor("#FFFFFF"), 1.4)); p.setBrush(QColor("#E8382C"))
            r = 3.8 + 3.0 * beat
            p.drawEllipse(dot, r, r)
        else:
            p.setPen(Qt.NoPen); p.setBrush(QColor(c["coral"]))
            p.drawEllipse(dot, 4.6, 4.6)

        # text vpravo
        if not self.compact:
            f1, f2 = self._fonts()
            x = P + D + 4
            w = self.width() - x - P - 18
            p.setFont(f1); p.setPen(fg)
            lines = [(self.title or "Re-Master", f1, fg)]
            if self.text:
                lines.append((self.text, f2, fg))
            if self.detail:
                lines.append((self.detail, f2, sub))
            total = sum(QFontMetrics(f).height() for _, f, _ in lines) + 2 * (len(lines) - 1)
            y = cy - total / 2
            for s, f, col in lines:
                fm = QFontMetrics(f)
                p.setFont(f); p.setPen(col)
                p.drawText(QPointF(x, y + fm.ascent()), fm.elidedText(s, Qt.ElideRight, int(w)))
                y += fm.height() + 2

        # křížek po najetí myší
        if self.hover:
            xr = self._x_rect()
            p.setPen(QPen(edge, 1))
            p.setBrush(QColor("#C42B1C") if self.hover_x else panel)
            p.drawEllipse(xr)
            p.setPen(QPen(QColor("#FFFFFF") if self.hover_x else fg, 1.8, Qt.SolidLine, Qt.RoundCap))
            m = 7
            p.drawLine(QPointF(xr.left() + m, xr.top() + m), QPointF(xr.right() - m, xr.bottom() - m))
            p.drawLine(QPointF(xr.right() - m, xr.top() + m), QPointF(xr.left() + m, xr.bottom() - m))
        p.end()

    # ----------------------------------------------------------- myš
    def enterEvent(self, e):
        self.hover = True; self.update()

    def leaveEvent(self, e):
        self.hover = self.hover_x = False; self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self._x_rect().contains(e.position()):
                self.hide(); self.closed.emit(); return
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        hx = self._x_rect().contains(e.position())
        if hx != self.hover_x:
            self.hover_x = hx; self.update()
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self.moved.emit(self.pos())
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        self.hide(); self.closed.emit()
