# SPDX-License-Identifier: GPL-3.0-or-later
"""Hlavička aplikace Re-Master s animovaným pruhem (záznam / mastering / vypalování)."""
import math
import time
import random

from PySide6.QtCore import QRectF, Qt, QTimer, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from core.i18n import tr

THEMES = {
    "dark": dict(bg="#1f1f1f", track="#2C2C2A", teal="#5DCAA5", tealD="#1D9E75", coral="#F0997B",
                 coralD="#D85A30", purple="#AFA9EC", dim="#5F5E5A", txt="#D3D1C7", disc="#444441",
                 ok="#5DCAA5", err="#F0997B", sheen=QColor(255, 255, 255, 64)),
    "gray": dict(bg="#C9C7C0", track="#B1AFA7", teal="#0F6E56", tealD="#085041", coral="#C2491F",
                 coralD="#993C1D", purple="#534AB7", dim="#8E8C85", txt="#2C2C2A", disc="#ADABA3",
                 ok="#085041", err="#993C1D", sheen=QColor(255, 255, 255, 150)),
    "light": dict(bg="#F1EFE8", track="#D3D1C7", teal="#1D9E75", tealD="#0F6E56", coral="#D85A30",
                  coralD="#993C1D", purple="#534AB7", dim="#B4B2A9", txt="#444441", disc="#D3D1C7",
                  ok="#0F6E56", err="#993C1D", sheen=QColor(255, 255, 255, 204)),
}

# barevné motivy: (hlavní, tmavší) odstín pro tmavý / šedý / světlý vzhled
ACCENTS = {
    "green":  dict(dark=("#5DCAA5", "#1D9E75"), gray=("#0F6E56", "#085041"), light=("#1D9E75", "#0F6E56")),
    "orange": dict(dark=("#F2A65A", "#D9822B"), gray=("#A8560F", "#7E3F08"), light=("#D9822B", "#A8560F")),
    "blue":   dict(dark=("#6FA8F0", "#2F7FD8"), gray=("#1F5FA8", "#164580"), light=("#2F7FD8", "#1F5FA8")),
    "purple": dict(dark=("#B39BF0", "#7A5AD8"), gray=("#5A3FB0", "#432E88"), light=("#7A5AD8", "#5A3FB0")),
    "salmon": dict(dark=("#F4A08A", "#E07A64"), gray=("#B5503A", "#8A3A28"), light=("#E0705A", "#B5503A")),
    "brown":  dict(dark=("#C9A07A", "#9A6B45"), gray=("#6B4429", "#4F311D"), light=("#8B5E3C", "#6B4429")),
}


def accent_colors(theme, accent):
    """(hlavní, tmavší) barva motivu pro daný vzhled."""
    return ACCENTS.get(accent, ACCENTS["green"])[theme]


def ui_accent(theme, accent):
    """Barva zvýraznění ovládacích prvků (výběr, záložky, otazníky…)."""
    main, dark = accent_colors(theme, accent)
    return dark if theme == "dark" else main


TEXT_H = 22  # řádek se stavovým textem nad animací
LASER_RED = "#E24B4A"      # laser při vypalování (stejná červená jako tečka nahrávání)
LASER_GREEN = "#2EA44F"    # laser při kontrole vypáleného média (stejná zelená jako fajfka hotových skladeb)
MIN_ANIM = {"tag": 1.0}    # minimální délka animace v sekundách (ukládání tagů je tak rychlé, že by animace nebyla vidět)


class Banner(QWidget):
    """Animovaný pruh pod hlavičkou. Animuje se jen při práci, jinak ukazuje statický obrázek."""
    MODES = ("rec", "rm", "tag", "cd")

    def __init__(self, theme="dark", accent="green"):
        super().__init__()
        self.setFixedHeight(84)
        self.accent = accent
        self.mode = "rec"
        self.busy = {m: False for m in self.MODES}
        self.text = {"rec": tr("Připraveno k záznamu"), "rm": tr("Připraveno k remasteru"),
                     "tag": tr("Připraveno k úpravě tagů"), "cd": tr("Vložte prázdné médium CD-R.")}
        self.ready = dict(self.text)       # výchozí texty pro návrat po smazání protokolu
        self.state = {m: "normal" for m in self.MODES}   # normal / done / error
        self.frac = {m: None for m in self.MODES}
        self.loading = False     # médium v mechanice se načítá: disk se točí a obdélníčky postupně pulzují
        self.cap = None          # obsazení vloženého média: dict(parts=[podíly skladeb], label=text, over=bool)
        self.started = {}        # začátek práce (time.monotonic) u záložek s minimální délkou animace
        self.hold = {}           # záložka dobíhá animaci: odložený konečný stav (text, frac, state) nebo None
        self.set_theme(theme)
        self.t = 0.0
        self.burn_p = 0.0
        self.parts = []
        n = 40
        self.eq, self.eq_t, self.peaks = [0.2] * n, [0.2] * n, [0.0] * n
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    # ------------------------------------------------------------ API
    def set_theme(self, theme, accent=None):
        if accent:
            self.accent = accent
        self.c = {k: (v if isinstance(v, QColor) else QColor(v)) for k, v in THEMES[theme].items()}
        main, dark = accent_colors(theme, self.accent)
        self.c["teal"], self.c["tealD"], self.c["ok"] = QColor(main), QColor(dark), QColor(dark if theme != "dark" else main)
        self.update()

    def set_mode(self, mode):
        self.mode = mode
        self._update_timer()
        self.update()

    def _elapsed(self, mode):
        return time.monotonic() - self.started.get(mode, 0.0)

    def set_busy(self, mode, busy):
        if mode in MIN_ANIM:
            if busy:
                self.started[mode] = time.monotonic()
                self.hold.pop(mode, None)
            elif self.busy[mode] and self._elapsed(mode) < MIN_ANIM[mode]:
                # práce skončila dřív – animace ještě doběhne, konečný stav se ukáže až potom
                self.busy[mode] = False   # aplikace už je volná, jen záhlaví ještě dokreslí animaci
                self.hold[mode] = None
                QTimer.singleShot(int((MIN_ANIM[mode] - self._elapsed(mode)) * 1000) + 1,
                                  lambda m=mode: self._release(m))
                return
        self.busy[mode] = busy
        if busy:
            self.state[mode] = "normal"
            if mode == "cd":
                self.loading = False     # při vypalování se ukazuje průběh, ne načítání
        else:
            self.frac[mode] = None
            self.parts.clear()
        self._update_timer()
        self.update()

    def set_loading(self, on):
        """Načítání média v mechanice: disk se točí, dokud se médium nenačte."""
        self.loading = bool(on)
        self._update_timer()
        self.update()

    def set_capacity(self, cap):
        """Zaplnění vloženého disku skladbami (jen v klidu; při vypalování se ukazuje průběh)."""
        self.cap = cap
        self.update()

    def reset_status(self, mode):
        """Výchozí text záhlaví (např. po smazání protokolu); během probíhající práce se nemění."""
        if not self.busy.get(mode):
            self.set_status(mode, self.ready[mode])

    def _release(self, mode):
        """Konec minimální doby animace: teprve teď se záložka uvolní a ukáže konečný stav."""
        if mode not in self.hold:
            return
        last = self.hold.pop(mode)
        if self.busy[mode]:
            return               # mezitím začala nová práce
        self.frac[mode] = None
        self.parts.clear()
        if last:
            self.text[mode], self.frac[mode], self.state[mode] = last
        self._update_timer()
        self.update()

    def set_status(self, mode, text, frac=None, state="normal"):
        if mode in self.hold:
            self.hold[mode] = (text, frac, state)
            return
        self.text[mode] = text
        self.frac[mode] = frac
        self.state[mode] = state
        self.update()

    def _update_timer(self):
        if self.busy[self.mode] or self.mode in self.hold or (self.mode == "cd" and self.loading):
            if not self.timer.isActive():
                self.timer.start(16)
        else:
            self.timer.stop()

    # ------------------------------------------------------------ kreslení
    def _tick(self):
        self.t += 1 / 60
        self.update()

    def _rr(self, p, x, y, w, h, r, color):
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, max(w, 0), h), r, r)
        p.fillPath(path, color)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # panel s lehce zaoblenými rohy; obsah se do něj ořízne
        frame = QPainterPath(); frame.addRoundedRect(QRectF(self.rect()), 8, 8)
        p.fillPath(frame, self.c["bg"])
        p.setClipPath(frame)
        busy = self.busy[self.mode] or self.mode in self.hold
        {"rec": self._rec, "rm": self._eq, "tag": self._tag, "cd": self._cd}[self.mode](p, busy)
        self._status(p)
        p.end()

    def _status(self, p):
        """Stavový text vpravo nahoře – stejně na všech záložkách."""
        st = self.state[self.mode]
        f = QFont(self.font()); f.setPixelSize(12)
        f.setBold(st in ("done", "ready", "error"))
        p.setFont(f)
        col = self.c["ok"] if st in ("done", "ready") else self.c["err"] if st == "error" else self.c["txt"]
        p.setPen(col)
        p.drawText(QRectF(10, 3, self.width() - 22, TEXT_H - 3), Qt.AlignRight | Qt.AlignVCenter,
                   self.text[self.mode])

    def _rec(self, p, busy):
        """Zvuková vlna a šipka stahování.
        Vlna se zleva doprava vybarvuje podle průběhu skladby."""
        c, W, t = self.c, self.width(), self.t
        top, H = TEXT_H, self.height() - TEXT_H
        mid = top + H / 2
        frac = self.frac["rec"] if busy else None
        col = c["teal"] if busy else c["dim"]
        ax = W - 46
        wx = max(40, ax - 12 - 44)  # vlna končí s odstupem před šipkou
        split = wx if frac is None else int(wx * max(0.0, min(1.0, frac)))
        pts = []
        for x in range(wx):
            if busy:
                y = mid + math.sin(x * 0.18 - t * 4) * 14 * math.sin(x * 0.03 + t) * (x / wx)
            else:
                y = mid + math.sin(x * 0.18) * 9 * math.sin(x * 0.03 + 1.2) * (x / wx)
            pts.append(QPointF(x + 12, y))
        for a, b, cl in ((0, split, col), (max(split - 1, 0), wx, c["dim"])):
            if b - a > 1:
                path = QPainterPath(pts[a])
                for pt in pts[a + 1:b]:
                    path.lineTo(pt)
                p.setPen(QPen(cl, 2)); p.drawPath(path)
        bob = math.sin(t * 6) * 3 if busy else 0
        pen = QPen(col, 2.5); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        y0, y1 = mid - 12 + bob, mid + 6 + bob
        p.drawLine(QPointF(ax, y0), QPointF(ax, y1))
        p.drawLine(QPointF(ax - 7, y1 - 7), QPointF(ax, y1))
        p.drawLine(QPointF(ax, y1), QPointF(ax + 7, y1 - 7))
        p.drawLine(QPointF(ax - 11, mid + 13), QPointF(ax + 11, mid + 13))

    def _eq(self, p, busy):
        """Ekvalizér; sloupce se zleva doprava vybarvují podle průběhu remasteru."""
        c, W = self.c, self.width()
        top, H = TEXT_H + 2, self.height() - TEXT_H - 2
        n, gap = len(self.eq), 4
        bw = (W - 24 - gap * (n - 1)) / n
        frac = self.frac["rm"] if busy else None
        lit = n if frac is None else frac * n
        p.setPen(Qt.NoPen)
        span = H - 8
        for i in range(n):
            base = math.exp(-((i - n * 0.3) / (n * 0.35)) ** 2)
            if busy:
                if random.random() < 0.25:
                    self.eq_t[i] = min(1, 0.15 + base * 0.7 + random.random() * 0.35)
                self.eq[i] += (self.eq_t[i] - self.eq[i]) * 0.25
                self.peaks[i] = max(self.peaks[i] - 0.006, self.eq[i])
                lvl, pk = self.eq[i], self.peaks[i]
            else:
                lvl = 0.12 + base * 0.45
                pk = lvl + 0.06
            on = busy and i < lit
            h = lvl * span
            x = 12 + i * (bw + gap)
            bottom = top + H - 4
            for s_ in range(int(h / 5)):
                f = s_ * 5 / span
                cl = (c["coral"] if f > 0.75 else c["purple"] if f > 0.5 else c["teal"]) if on else c["dim"]
                p.fillRect(QRectF(x, bottom - s_ * 5 - 4, bw, 3.5), cl)
            p.fillRect(QRectF(x, bottom - pk * span - 2, bw, 2), c["coral"] if on else c["dim"])

    def _tag(self, p, busy):
        """Deset menších poházených cedulek (tagů); při ukládání se zleva doprava vybarvují."""
        c, W, t = self.c, self.width(), self.t
        top, H = TEXT_H, self.height() - TEXT_H
        rnd = random.Random(11)
        n = 10
        frac = self.frac["tag"] if busy else None
        if busy and "tag" in self.hold:
            frac = 1.0     # práce je hotová, animace jen dobíhá
        if frac is not None:
            frac = min(frac, self._elapsed("tag") / MIN_ANIM["tag"])   # cedulky se vybarvují plynule aspoň 1 s
        lit = 0 if frac is None else frac * n
        cw = (W - 40) / n
        for i in range(n):
            w, h = rnd.uniform(40, 52), 16
            x = 20 + i * cw + (cw - w) / 2 + rnd.uniform(-cw * 0.2, cw * 0.2)
            y = top + 6 + rnd.uniform(0, H - h - 14)
            ang = rnd.uniform(-22, 22)
            if busy:
                ang += math.sin(t * 3 + i) * 3
            col = c["teal"] if busy and i < lit else c["dim"]
            p.save()
            p.translate(x + w / 2, y + h / 2); p.rotate(ang); p.translate(-w / 2, -h / 2)
            path = QPainterPath(QPointF(7, 0))
            path.lineTo(w - 3, 0); path.quadTo(w, 0, w, 3)
            path.lineTo(w, h - 3); path.quadTo(w, h, w - 3, h)
            path.lineTo(7, h); path.lineTo(0, h / 2); path.closeSubpath()
            pen = QPen(col, 1.6); pen.setJoinStyle(Qt.RoundJoin); pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen); p.setBrush(c["bg"]); p.drawPath(path)
            p.drawEllipse(QPointF(7, h / 2), 1.7, 1.7)
            p.drawLine(QPointF(14, 5.5), QPointF(w - 6, 5.5))
            p.drawLine(QPointF(14, 10.5), QPointF(w - 6 - (w - 20) * 0.35, 10.5))
            p.restore()

    def _cd(self, p, busy):
        """Disk, laser zapisuje od středu k okraji; vpravo ukazatel po stopách. Oranžová jako šipky v hlavičce."""
        c, W, t = self.c, self.width(), self.t
        cy = TEXT_H + (self.height() - TEXT_H) / 2
        cx, R, r0 = 44, 26, 7
        frac = self.frac["cd"]
        verify = busy and self.state["cd"] == "verify"        # kontrola po vypálení: disk je celý vypálený
        if verify:
            self.burn_p = 1.0
        elif busy:
            self.burn_p = frac if frac is not None else (self.burn_p + 0.0036) % 1
        done = (not busy) and self.state["cd"] == "done"
        prog = self.burn_p if busy else (1.0 if done else 0.0)
        # kontrola skladeb před vypálením (ještě se nevypaluje): průběh vyplňuje obdélníčky barvou motivu
        check = frac if not busy and not done and frac is not None else None
        loading = self.loading and not busy
        cap = self.cap if not busy and not done and check is None and not loading else None
        used = min(1.0, sum(cap["parts"])) if cap else 0.0
        rb = r0 + (R - r0) * prog
        p.setPen(Qt.NoPen)
        p.setBrush(c["disc"]); p.drawEllipse(QPointF(cx, cy), R, R)
        if cap and used > 0:
            # vložený disk: zelená ukazuje, kolik místa skladby zaberou
            ru = r0 + (R - r0) * used
            p.setBrush(c["err"] if cap.get("over") else c["teal"]); p.drawEllipse(QPointF(cx, cy), ru, ru)
        if prog > 0:
            # šedý disk se od středu zaplňuje barvou podle průběhu vypalování
            p.setBrush(c["teal"]); p.drawEllipse(QPointF(cx, cy), rb, rb)
        p.save(); p.translate(cx, cy); p.rotate(math.degrees(t * 8) if busy or loading else 25)
        p.setPen(QPen(c["sheen"], 3)); p.setBrush(Qt.NoBrush)
        for rad, a0, a1 in ((R - 6, -0.4, 0.4), (R - 12, 2.7, 3.4)):
            p.drawArc(QRectF(-rad, -rad, 2 * rad, 2 * rad), int(-math.degrees(a1) * 16), int(math.degrees(a1 - a0) * 16))
        p.restore()
        p.setPen(Qt.NoPen); p.setBrush(c["bg"]); p.drawEllipse(QPointF(cx, cy), r0, r0)
        p.setPen(QPen(c["dim"], 1)); p.setBrush(Qt.NoBrush); p.drawEllipse(QPointF(cx, cy), R, R)
        # krátký laser: paprsek + hlavička, v krajní poloze nezasahuje do ukazatele
        # při kontrole po vypálení laser čte disk od středu k okraji podle průběhu
        lx = cx + (r0 + 3 + (R - r0 - 3) * (frac or 0.0) if verify else max(rb, r0 + 3))
        lc = c["dim"]   # hlavička a paprsek laseru vždy šedé, barvu mění jen kolečko
        p.setPen(QPen(lc, 2 if busy else 1)); p.drawLine(QPointF(lx, cy), QPointF(lx + 9, cy - 8))
        p.setPen(Qt.NoPen); p.setBrush(lc)
        p.drawRoundedRect(QRectF(lx + 7, cy - 13, 10, 6), 1.5, 1.5)
        # kolečko laseru bez animace, stejnou barvou jako hlavička
        p.setBrush(lc)
        p.drawEllipse(QPointF(lx, cy), 2.5 if busy else 2, 2.5 if busy else 2)
        bx, trk = 110, 10
        bw = W - bx - 16
        if cap:
            # kapacita média: jeden pruh, skladby jako úseky ve dvou odstínech zelené
            by, bh = cy - 9, 14
            self._rr(p, bx, by, bw, bh, 4, c["track"])
            x = bx
            p.save()
            path = QPainterPath(); path.addRoundedRect(QRectF(bx, by, bw, bh), 4, 4); p.setClipPath(path)
            for i, f in enumerate(cap["parts"]):
                w = bw * f
                if x >= bx + bw:
                    break
                col = c["err"] if cap.get("over") else (c["teal"] if i % 2 == 0 else c["tealD"])
                p.fillRect(QRectF(x, by, min(w, bx + bw - x), bh), col)
                x += w
            p.restore()
            f = QFont(self.font()); f.setPixelSize(11); p.setFont(f)
            p.setPen(c["err"] if cap.get("over") else c["dim"])
            p.drawText(QRectF(bx, by + bh + 3, bw, 14), Qt.AlignLeft | Qt.AlignVCenter, cap.get("label", ""))
            return
        sw = (bw - (trk - 1) * 4) / trk
        for i in range(trk):
            x = bx + i * (sw + 4)
            f = max(0.0, min(1.0, prog * trk - i))
            self._rr(p, x, cy - 5, sw, 10, 3, c["track"])
            if f > 0 and (busy or done):
                if verify:
                    # kontrola po vypálení: vypálené stopy bledší barvou motivu, přečtené plnou barvou motivu
                    pale = QColor(c["teal"]); pale.setAlphaF(0.4)
                    self._rr(p, x, cy - 5, sw * f, 10, 3, pale)
                    fv = max(0.0, min(1.0, (frac or 0.0) * trk - i))
                    if fv > 0:
                        self._rr(p, x, cy - 5, sw * fv, 10, 3, c["teal"])
                else:
                    self._rr(p, x, cy - 5, sw * f, 10, 3, c["teal"])
            elif check is not None:
                fc = max(0.0, min(1.0, check * trk - i))
                if fc > 0:
                    self._rr(p, x, cy - 5, sw * fc, 10, 3, c["teal"])
            elif loading:
                # načítání média: obdélníčky postupně pulzují od prvního k poslednímu
                a = max(0.0, math.sin(t * 5 - i * 0.55)) ** 2
                col = QColor(c["teal"]); col.setAlphaF(0.85 * a)
                self._rr(p, x, cy - 5, sw, 10, 3, col)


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
        self.pulse_t = 0.0
        self.pulse = QTimer(self)
        self.pulse.timeout.connect(self._tick)

    def set_pulse(self, on):
        """Pulzující tečka v logu – ukazuje probíhající činnost, když je záhlaví s animací skryté."""
        if on and not self.pulse.isActive():
            self.pulse_t = 0.0
            self.pulse.start(33)
        elif not on and self.pulse.isActive():
            self.pulse.stop()
            self.update()

    def _tick(self):
        self.pulse_t += 0.033
        self.update()

    def set_theme(self, theme, accent=None):
        self.theme = theme
        if accent:
            self.accent = accent
        self.update()

    def paintEvent(self, _):
        c = THEMES[self.theme]
        # značka a „Re“ v barvě motivu; tečka a pomlčka zůstávají oranžové
        teal = QColor(accent_colors(self.theme, getattr(self, "accent", "green"))[0])
        coral, purple = QColor(c["coral"]), QColor(c["purple"])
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
        dot = QPointF(cx + R * 0.7, cy - R * 0.7)
        if self.pulse.isActive():
            # výrazný puls: červená tečka s bílým okrajem se zvětšuje a zmenšuje
            ph = (self.pulse_t % 2.0) / 2.0                       # jeden puls za 2 s
            beat = 0.5 + 0.5 * math.cos(ph * 2 * math.pi)         # 1 → 0 → 1
            red = QColor("#E8382C")
            p.setPen(Qt.NoPen)
            p.setPen(QPen(QColor("#FFFFFF"), 1.2)); p.setBrush(red)
            rr = 3.2 + 2.6 * beat
            p.drawEllipse(dot, rr, rr)
            p.setPen(Qt.NoPen)
        else:
            p.setBrush(coral)
            p.drawEllipse(dot, 4, 4)
        # malý nápis „audio“ zarovnaný s horní hranou značky
        fa = QFont(self.font()); fa.setPixelSize(11); fa.setWeight(QFont.DemiBold)
        fa.setLetterSpacing(QFont.AbsoluteSpacing, 1.6)
        p.setFont(fa)
        p.setPen(QColor("#B4B2A9") if self.theme == "dark" else QColor("#5F5E5A"))
        top = cy - R                                      # horní hrana značky
        p.drawText(QPointF(56, top + p.fontMetrics().capHeight()), "audio")
        # nápis
        f = QFont(self.font()); f.setPixelSize(27); f.setWeight(QFont.Bold)
        f.setLetterSpacing(QFont.AbsoluteSpacing, -0.3)
        p.setFont(f)
        fm = p.fontMetrics()
        x, base = 54, 35
        for part, col in (("Re", teal), ("-", coral), ("Master", text)):
            p.setPen(col)
            p.drawText(QPointF(x, base), part)
            x += fm.horizontalAdvance(part)
        # jemná vlnka pod nápisem
        pen = QPen(purple, 1.6); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        path = QPainterPath()
        for i in range(int(x - 56)):
            y = base + 6 + math.sin(i * 0.28) * 2.2 * (0.4 + 0.6 * math.sin(i * 0.035) ** 2)
            (path.lineTo if i else path.moveTo)(56 + i, y)
        p.drawPath(path)
        p.end()


class Steps(QWidget):
    """Podtitul „Recording → Remastering → Burning“ s kreslenými šipkami (ve všech jazycích stejný)."""

    def __init__(self):
        super().__init__()
        self.theme = "dark"
        self.setFixedHeight(46)

    def set_theme(self, theme):
        self.theme = theme
        self.updateGeometry(); self.update()

    def _words(self):
        return ["Recording", "Remastering", "Burning"]  # stejně ve všech jazycích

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

    def __init__(self, on_settings, on_check, on_about, on_widget=None, on_report=None):
        super().__init__()
        from PySide6.QtGui import QAction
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
        self.btn.setObjectName("settingsBtn")
        self.btn.setToolButtonStyle(Qt.ToolButtonIconOnly)      # jen ikona nabídky (☰), název v popisku
        self.btn.setToolTip(tr("Menu"))
        from PySide6.QtCore import QSize
        self.btn.setIconSize(QSize(18, 18))
        self.btn.setPopupMode(QToolButton.InstantPopup)
        self.btn.setCursor(Qt.PointingHandCursor)
        menu = QMenu(self.btn)
        for text, fn in ((tr("Nastavení…"), on_settings), (tr("Zkontrolovat novou verzi"), on_check)):
            a = QAction(text, menu); a.triggered.connect(fn); menu.addAction(a)
        if on_widget:
            a = QAction(tr("Zobrazit miniaplikaci"), menu); a.triggered.connect(on_widget); menu.addAction(a)
        menu.addSeparator()
        def open_help():
            from PySide6.QtGui import QDesktopServices
            from PySide6.QtCore import QUrl
            QDesktopServices.openUrl(QUrl("https://remasteraudio.com/help"))
        a = QAction(tr("Nápověda"), menu); a.triggered.connect(open_help); menu.addAction(a)
        if on_report:
            a = QAction(tr("Odeslat hlášení o chybě…"), menu); a.triggered.connect(on_report); menu.addAction(a)
        def open_support():
            from PySide6.QtGui import QDesktopServices
            from PySide6.QtCore import QUrl
            QDesktopServices.openUrl(QUrl("https://remasteraudio.com/podpora"))
        a = QAction(tr("Podpořit autora…"), menu); a.triggered.connect(open_support); menu.addAction(a)
        a = QAction(tr("O aplikaci"), menu); a.triggered.connect(on_about); menu.addAction(a)
        self.btn.setMenu(menu)
        # svítící ikona vypnutí: po skončení záznamu se vypne počítač (kliknutím se volba zruší)
        self.power = QToolButton(); self.power.setObjectName("powerBtn")
        self.power.setToolButtonStyle(Qt.ToolButtonIconOnly); self.power.setIconSize(QSize(18, 18))
        self.power.setToolTip(tr("Po skončení záznamu bude počítač automaticky vypnut."))
        self.power.setCursor(Qt.PointingHandCursor); self.power.hide()
        lay.addWidget(self.power); lay.addSpacing(6)
        lay.addWidget(self.btn)

    def set_shutdown(self, on):
        self.power.setVisible(bool(on))

    def set_icons_only(self, on):
        """Tlačítko nabídky má vždy jen ikonu – volba Jen ikony se týká záložek."""

    def set_theme(self, theme, accent=None):
        self.logo.set_theme(theme, accent)
        self.steps.set_theme(theme)
        self.btn.setIcon(tab_icon("menu", accent_colors(theme, accent or getattr(self, "_accent", "green"))[0]))
        self.power.setIcon(tab_icon("power", THEMES[theme]["coral"]))   # stejná barva jako šipky podtitulu
        if accent:
            self._accent = accent


def tab_icon(kind, color, busy=False, size=18):
    """Ikony záložek kreslené v aplikaci: záznam (vlna + šipka), remastering (ekvalizér), vypalování (disk).
    Při probíhající práci je vpravo nahoře oranžová tečka."""
    from PySide6.QtGui import QIcon, QPixmap
    s = 2  # kreslíme dvojnásobně pro ostré hrany
    pm = QPixmap(size * s, size * s); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.scale(s * size / 18, s * size / 18)   # kresba je navržená pro 18 bodů
    col = QColor(color)
    pen = QPen(col, 1.6); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen); p.setBrush(Qt.NoBrush)
    if kind == "rec":
        path = QPainterPath(QPointF(1.5, 7))
        for x in range(2, 11):
            path.lineTo(1.5 + x - 2, 7 + math.sin(x * 1.25) * 3.2 * (x / 10))
        p.drawPath(path)
        p.drawLine(QPointF(13.5, 3), QPointF(13.5, 11))
        p.drawLine(QPointF(10.5, 8.5), QPointF(13.5, 11.5))
        p.drawLine(QPointF(13.5, 11.5), QPointF(16.5, 8.5))
        p.drawLine(QPointF(10, 15), QPointF(17, 15))
    elif kind == "rm":
        p.setPen(Qt.NoPen); p.setBrush(col)
        for i, h in enumerate((6, 11, 14, 9, 5)):
            p.drawRoundedRect(QRectF(1.5 + i * 3.2, 16 - h, 2.3, h), 1, 1)
    elif kind == "rmsel":                        # tři sloupky ekvalizéru + fajfka – remasterovat vybrané
        p.setPen(Qt.NoPen); p.setBrush(col)
        for i, h in enumerate((7, 12, 9)):
            p.drawRoundedRect(QRectF(1.5 + i * 3.2, 16 - h, 2.3, h), 1, 1)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        ck = QPainterPath(QPointF(11, 11)); ck.lineTo(13.3, 13.6); ck.lineTo(17, 7.5)
        p.drawPath(ck)
    elif kind == "tag":
        path = QPainterPath(QPointF(1.5, 9))
        path.lineTo(6, 3.5); path.lineTo(15, 3.5); path.quadTo(16.5, 3.5, 16.5, 5)
        path.lineTo(16.5, 13); path.quadTo(16.5, 14.5, 15, 14.5); path.lineTo(6, 14.5); path.closeSubpath()
        p.drawPath(path)
        p.drawEllipse(QPointF(6.2, 9), 1.3, 1.3)
        p.drawLine(QPointF(9.5, 7.2), QPointF(13.8, 7.2))
        p.drawLine(QPointF(9.5, 10.8), QPointF(12.5, 10.8))
    elif kind == "play":
        path = QPainterPath(QPointF(5, 3.5)); path.lineTo(15, 9); path.lineTo(5, 14.5); path.closeSubpath()
        p.drawPath(path)
    elif kind == "stop":
        p.drawRoundedRect(QRectF(4, 4, 10, 10), 1.5, 1.5)
    elif kind == "playstart":                    # |▷ – přehrát začátek
        p.drawLine(QPointF(3.5, 3.5), QPointF(3.5, 14.5))
        path = QPainterPath(QPointF(7, 3.5)); path.lineTo(15.5, 9); path.lineTo(7, 14.5); path.closeSubpath()
        p.drawPath(path)
    elif kind == "playend":                      # ▷| – přehrát konec
        path = QPainterPath(QPointF(3, 3.5)); path.lineTo(11.5, 9); path.lineTo(3, 14.5); path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(14.5, 3.5), QPointF(14.5, 14.5))
    elif kind in ("prev", "next"):               # |◀ ▶| – předchozí / další skladba (plné, aby se nepletly s úsekem)
        if kind == "prev":                       # zrcadlově k další skladbě
            p.translate(18, 0); p.scale(-1, 1)
        path = QPainterPath(QPointF(4, 4)); path.lineTo(11.5, 9); path.lineTo(4, 14); path.closeSubpath()
        p.setBrush(col); p.drawPath(path)
        p.drawLine(QPointF(14, 4), QPointF(14, 14))
    elif kind in ("volume", "mute"):             # reproduktor (+ vlny, nebo křížek při ztlumení)
        path = QPainterPath(QPointF(2.5, 7)); path.lineTo(5.5, 7); path.lineTo(9.5, 3.5); path.lineTo(9.5, 14.5)
        path.lineTo(5.5, 11); path.lineTo(2.5, 11); path.closeSubpath()
        p.drawPath(path)
        if kind == "volume":
            p.drawArc(QRectF(8, 6, 6, 6), -60 * 16, 120 * 16)
            p.drawArc(QRectF(7.5, 3.5, 9.5, 11), -60 * 16, 120 * 16)
        else:
            p.drawLine(QPointF(12, 6.5), QPointF(16.5, 11.5)); p.drawLine(QPointF(16.5, 6.5), QPointF(12, 11.5))
    elif kind == "repeat":                       # dvě šipky do kruhu – opakovat
        p.drawArc(QRectF(2.5, 3.5, 13, 11), 30 * 16, 150 * 16)
        p.drawArc(QRectF(2.5, 3.5, 13, 11), 210 * 16, 150 * 16)
        p.drawLine(QPointF(15.2, 6), QPointF(15.2, 3)); p.drawLine(QPointF(15.2, 6), QPointF(12.2, 6.2))
        p.drawLine(QPointF(2.8, 12), QPointF(2.8, 15)); p.drawLine(QPointF(2.8, 12), QPointF(5.8, 11.8))
    elif kind == "pause":                        # dva plné sloupky – pozastavení
        p.setBrush(col); p.drawRoundedRect(QRectF(4.5, 4, 3.4, 10), 1, 1); p.drawRoundedRect(QRectF(10.1, 4, 3.4, 10), 1, 1)
    elif kind == "record":                       # plné kolečko – nahrávání
        p.setBrush(col); p.drawEllipse(QPointF(9, 9), 5.2, 5.2)
    elif kind == "stopfill":                     # plný čtverec – zastavení
        p.setBrush(col); p.drawRoundedRect(QRectF(4.5, 4.5, 9, 9), 1.5, 1.5)
    elif kind == "save":                         # disketa
        path = QPainterPath(QPointF(3, 3)); path.lineTo(12.5, 3); path.lineTo(15, 5.5); path.lineTo(15, 15)
        path.lineTo(3, 15); path.closeSubpath(); p.drawPath(path)
        p.drawRect(QRectF(6, 3, 5.5, 3.8))
        p.drawRoundedRect(QRectF(5.5, 9.5, 7, 5.5), 0.8, 0.8)
    elif kind == "trash":                        # koš
        p.drawLine(QPointF(3, 5), QPointF(15, 5))
        p.drawLine(QPointF(7, 5), QPointF(7.5, 3)); p.drawLine(QPointF(7.5, 3), QPointF(10.5, 3))
        p.drawLine(QPointF(10.5, 3), QPointF(11, 5))
        path = QPainterPath(QPointF(4.5, 5)); path.lineTo(5.5, 15.5); path.lineTo(12.5, 15.5); path.lineTo(13.5, 5)
        p.drawPath(path)
        p.drawLine(QPointF(7.6, 8), QPointF(7.9, 13)); p.drawLine(QPointF(10.4, 8), QPointF(10.1, 13))
    elif kind == "image":                        # soubor obrazu CD: list s ohnutým rohem a malým diskem
        path = QPainterPath(QPointF(4, 2.5)); path.lineTo(11, 2.5); path.lineTo(14.5, 6); path.lineTo(14.5, 15.5)
        path.lineTo(4, 15.5); path.closeSubpath(); p.drawPath(path)
        p.drawLine(QPointF(11, 2.5), QPointF(11, 6)); p.drawLine(QPointF(11, 6), QPointF(14.5, 6))
        p.drawEllipse(QPointF(9.2, 10.7), 3, 3); p.setBrush(col); p.drawEllipse(QPointF(9.2, 10.7), 0.8, 0.8)
    elif kind == "power":                        # vypínač: přerušený kruh se svislou čárkou
        p.drawArc(QRectF(3, 3.5, 12, 12), 125 * 16, 290 * 16)
        p.drawLine(QPointF(9, 2), QPointF(9, 8.5))
    elif kind == "menu":                         # tři vodorovné čárky – nabídka
        for y in (4.5, 9, 13.5):
            p.drawLine(QPointF(3, y), QPointF(15, y))
    elif kind == "gear":
        n, ro, ri = 8, 7.6, 5.7
        path = QPainterPath()
        for i in range(n):
            a = 2 * math.pi * i / n
            pts = [(a - 0.24, ri), (a - 0.16, ro), (a + 0.16, ro), (a + 0.24, ri)]
            for j, (ang, r) in enumerate(pts):
                pt = QPointF(9 + r * math.cos(ang), 9 + r * math.sin(ang))
                if i == 0 and j == 0:
                    path.moveTo(pt)
                else:
                    path.lineTo(pt)
            a2 = 2 * math.pi * (i + 1) / n
            path.arcTo(QRectF(9 - ri, 9 - ri, 2 * ri, 2 * ri), -math.degrees(a + 0.24), -math.degrees(a2 - 0.24 - a - 0.24))
        path.closeSubpath()
        p.drawPath(path)
        p.drawEllipse(QPointF(9, 9), 2.4, 2.4)
    else:
        p.drawEllipse(QPointF(9, 9), 7.2, 7.2)
        p.drawEllipse(QPointF(9, 9), 2.2, 2.2)
        p.drawArc(QRectF(4, 4, 10, 10), 30 * 16, 60 * 16)
    if busy:
        p.setPen(QPen(QColor("#FFFFFF"), 1)); p.setBrush(QColor("#D85A30"))
        p.drawEllipse(QPointF(15, 3.2), 3, 3)
    p.end()
    return QIcon(pm)
