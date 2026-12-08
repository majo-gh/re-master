"""Zvuková oznámení po dokončení procesů (soubory WAV ve složce notification)."""
import os
import sys

EVENTS = ("rec", "rm", "cd", "error")
DEFAULTS = {"rec": "hotovo.wav", "rm": "akord.wav", "cd": "zvonek.wav", "error": "chyba.wav"}
BUILTIN = {"hotovo.wav": "Hotovo", "akord.wav": "Akord", "zvonek.wav": "Zvonek",
           "jemny.wav": "Jemný tón", "chyba.wav": "Chyba"}


def sound_dir():
    bases = []
    if getattr(sys, "frozen", False):
        bases += [os.path.dirname(sys.executable), getattr(sys, "_MEIPASS", "")]
    bases.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for b in bases:
        d = os.path.join(b, "notification")
        if b and os.path.isdir(d):
            return d
    return ""


def resolve(value):
    """Hodnota z nastavení -> cesta k souboru (vestavěný název nebo vlastní cesta)."""
    if not value:
        return ""
    if os.path.isabs(value):
        return value if os.path.exists(value) else ""
    p = os.path.join(sound_dir(), value)
    return p if os.path.exists(p) else ""


def play(path):
    if not path:
        return
    try:
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        else:
            from PySide6.QtMultimedia import QSoundEffect
            from PySide6.QtCore import QUrl
            global _fx
            _fx = QSoundEffect(); _fx.setSource(QUrl.fromLocalFile(path)); _fx.play()
    except Exception:
        pass
