"""Vygeneruje obrázky pro průvodce instalací: ikona programu + jeden nápis (recording / mastering / burning)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QFontMetrics, QImage
from PySide6.QtCore import Qt, QRectF

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
WORDS = {"rec": ("recording", "#D85A30"), "rm": ("mastering", "#1D9E75"), "cd": ("burning", "#534AB7")}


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
    f = font(13 * s); p.setFont(f)
    tw = QFontMetrics(f).horizontalAdvance(word)
    pill = QRectF(W - ic - 8 * s - tw - 18 * s, H / 2 - 11 * s, tw + 18 * s, 22 * s)
    p.setPen(Qt.NoPen); p.setBrush(QColor(col)); p.drawRoundedRect(pill, 11 * s, 11 * s)
    p.setPen(QColor("#FFFFFF")); p.drawText(pill, Qt.AlignCenter, word)
    p.end()
    return img


def large(s=2):
    """Závěrečná stránka: 164 × 314 bodů (kresleno 2×), bílé pozadí jako dialog, ikona a všechny tři nápisy."""
    W, H = 164 * s, 314 * s
    img = QImage(W, H, QImage.Format_RGB32); img.fill(QColor("#FFFFFF"))
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
    ic = 92 * s
    p.drawPixmap((W - ic) // 2, 40 * s, QIcon(os.path.join(PKG, "remaster.ico")).pixmap(ic, ic))
    p.setFont(font(22 * s)); p.setPen(QColor("#2C2C2A"))
    p.drawText(QRectF(0, 140 * s, W, 30 * s), Qt.AlignCenter, "Re-Master")
    f = font(14 * s); p.setFont(f)
    fm = QFontMetrics(f)
    pw = max(fm.horizontalAdvance(w) for w, _ in WORDS.values()) + 26 * s
    y = 184 * s
    for word, col in WORDS.values():
        pill = QRectF((W - pw) / 2, y, pw, 26 * s)
        p.setPen(Qt.NoPen); p.setBrush(QColor(col)); p.drawRoundedRect(pill, 13 * s, 13 * s)
        p.setPen(QColor("#FFFFFF")); p.drawText(pill, Qt.AlignCenter, word)
        y += 36 * s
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
