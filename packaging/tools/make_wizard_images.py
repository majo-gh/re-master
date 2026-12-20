# SPDX-License-Identifier: GPL-3.0-or-later
"""Vygeneruje obrázky pro průvodce instalací: ikona programu + jeden nápis (recording / mastering / burning)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon, QPainter, QColor, QFont, QFontMetrics, QImage
from PySide6.QtCore import Qt, QRectF

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
WORDS = {"rec": ("Recording", "#D85A30"), "rm": ("Remastering", "#1D9E75"), "cd": ("Burning", "#534AB7")}


def font(px, bold=True):
    f = QFont("Segoe UI"); f.setPixelSize(px); f.setBold(bold)
    return f


def small(kind, s=2):
    """Hlavička stránek průvodce: 150 × 55 bodů (kresleno 2×), bílé pozadí."""
    word, col = WORDS[kind]
    W, H = 150 * s, 55 * s
    img = QImage(W, H, QImage.Format_RGB32); img.fill(QColor("#FFFFFF"))
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
    ic = 46 * s
    p.drawPixmap(W - ic - 2 * s, (H - ic) // 2, QIcon(os.path.join(PKG, "remaster.ico")).pixmap(ic, ic))
    f = font(11 * s); p.setFont(f)
    tw = QFontMetrics(f).horizontalAdvance(word)
    pill = QRectF(W - ic - 6 * s - tw - 14 * s, H / 2 - 10 * s, tw + 14 * s, 20 * s)
    p.setPen(Qt.NoPen); p.setBrush(QColor(col)); p.drawRoundedRect(pill, 10 * s, 10 * s)
    p.setPen(QColor("#FFFFFF")); p.drawText(pill, Qt.AlignCenter, word)
    p.end()
    return img


def logotype(p, cx, top, s):
    """Nápis jako v záhlaví aplikace: malé „audio“ nad slovem Re-Master („Re“ zeleně, pomlčka oranžově)
    a jemná fialová vlnka pod ním."""
    import math
    from PySide6.QtGui import QPen, QPainterPath
    from PySide6.QtCore import QPointF
    f = font(22 * s); f.setLetterSpacing(QFont.AbsoluteSpacing, -0.3 * s)
    fm = QFontMetrics(f)
    parts = (("Re", "#1D9E75"), ("-", "#D85A30"), ("Master", "#2C2C2A"))
    tw = sum(fm.horizontalAdvance(t) for t, _ in parts)
    x0 = cx - tw / 2
    base = top + 12 * s + fm.ascent()
    fa = font(11 * s, bold=True); fa.setLetterSpacing(QFont.AbsoluteSpacing, 1.6 * s)
    p.setFont(fa); p.setPen(QColor("#5F5E5A"))
    p.drawText(QPointF(x0 + 2 * s, top + 5 * s + QFontMetrics(fa).capHeight()), "audio")
    p.setFont(f)
    x = x0
    for t, col in parts:
        p.setPen(QColor(col)); p.drawText(QPointF(x, base), t)
        x += fm.horizontalAdvance(t)
    pen = QPen(QColor("#534AB7"), 1.6 * s); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
    path = QPainterPath()
    n = int(tw - 4 * s)
    for i in range(n):
        y = base + 7 * s + math.sin(i / s * 0.28) * 2.2 * s * (0.4 + 0.6 * math.sin(i / s * 0.035) ** 2)
        (path.lineTo if i else path.moveTo)(x0 + 2 * s + i, y)
    p.drawPath(path)


def large(s=2):
    """Závěrečná stránka: 164 × 314 bodů (kresleno 2×), bílé pozadí jako dialog, ikona a všechny tři nápisy."""
    W, H = 164 * s, 314 * s
    img = QImage(W, H, QImage.Format_RGB32); img.fill(QColor("#FFFFFF"))
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
    ic = 92 * s
    p.drawPixmap((W - ic) // 2, 30 * s, QIcon(os.path.join(PKG, "remaster.ico")).pixmap(ic, ic))
    logotype(p, W / 2, 130 * s, s)
    f = font(14 * s); p.setFont(f)
    fm = QFontMetrics(f)
    pw = max(fm.horizontalAdvance(w) for w, _ in WORDS.values()) + 26 * s
    y = 196 * s
    for word, col in WORDS.values():
        pill = QRectF((W - pw) / 2, y, pw, 26 * s)
        p.setPen(Qt.NoPen); p.setBrush(QColor(col)); p.drawRoundedRect(pill, 13 * s, 13 * s)
        p.setPen(QColor("#FFFFFF")); p.drawText(pill, Qt.AlignCenter, word)
        y += 34 * s
    p.end()
    return img


if __name__ == "__main__":
    app = QApplication(sys.argv)
    out = os.path.join(PKG, "wizard")
    os.makedirs(out, exist_ok=True)
    for k in WORDS:
        small(k).save(os.path.join(out, f"small_{k}.bmp"))
    large().save(os.path.join(out, "large.bmp"))
    print("ok")
