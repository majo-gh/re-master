# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška spuštění: otevře hlavní okno v každém jazyce a vzhledu a projde záložky.

Běží bez obrazovky (Qt platforma "offscreen") a s dočasným nastavením,
takže nesahá na nastavení nainstalovaného programu.
Spuštění: python tests/smoke_start.py
"""
import os
import pathlib
import sys
import tempfile
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QSettings, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import app  # noqa: E402
from core import i18n  # noqa: E402

INI = os.path.join(tempfile.mkdtemp(prefix="remaster-smoke-"), "settings.ini")


class TempSettings(QSettings):
    """Nastavení v dočasném souboru místo registru."""

    def __init__(self, *_):
        super().__init__(INI, QSettings.IniFormat)


app.QSettings = TempSettings

THEMES = ("dark", "gray", "light")

errors = []


def excepthook(*exc):
    errors.append(exc)
    sys.__excepthook__(*exc)


sys.excepthook = excepthook
threading.excepthook = lambda a: errors.append((a.exc_type, a.exc_value, a.exc_traceback))


def wait(qapp, ms):
    done = []
    QTimer.singleShot(ms, lambda: done.append(1))
    while not done:
        qapp.processEvents()


def run(qapp, lang, theme):
    s = TempSettings()
    s.setValue("ui/lang", lang)
    s.setValue("ui/theme", theme)
    s.setValue("upd/days", 0)          # žádná kontrola aktualizací přes síť
    s.sync()
    w = app.Main()
    w.show()
    wait(qapp, 300)
    for i in range(w.tabs.count()):
        w.tabs.setCurrentIndex(i)
        wait(qapp, 200)
    w.watcher.stop_evt.set()
    w._quitting = True
    w.close()
    wait(qapp, 100)
    w.deleteLater()
    wait(qapp, 100)
    print(f"  {'FAIL' if errors else 'ok  '} {lang}/{theme}")


def main():
    qapp = QApplication(sys.argv)
    qapp.setQuitOnLastWindowClosed(False)
    langs = [code for code, _ in i18n.LANGS]
    combos = [(lang, THEMES[i % len(THEMES)]) for i, lang in enumerate(langs)]
    combos += [("cs", t) for t in THEMES if ("cs", t) not in combos]
    for lang, theme in combos:
        run(qapp, lang, theme)
        if errors:
            break
    if errors:
        sys.exit(f"Při spuštění nastala chyba ({len(errors)}×), viz výpis výše.")


if __name__ == "__main__":
    main()
