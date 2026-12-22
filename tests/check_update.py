# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška aktualizace bez internetu: místní server místo GitHubu, náhradní „instalátor“ místo skutečného.

Spuštění: python tests/check_update.py
"""
import hashlib
import http.server
import json
import os
import pathlib
import sys
import tempfile
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = tempfile.mkdtemp(prefix="remaster-update-")
os.environ["LOCALAPPDATA"] = TMP
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QSettings, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import app  # noqa: E402
import update_dialog  # noqa: E402
from core import updates  # noqa: E402

DATA = os.urandom(3 * 1024 * 1024 + 17)
GOOD = hashlib.sha256(DATA).hexdigest()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = DATA
        if self.path == "/api":
            body = json.dumps(dict(tag_name="v99.0", html_url="https://example.com", assets=[
                dict(name="ReMaster-Setup-99.0.exe", size=len(DATA), digest="sha256:" + GOOD,
                     browser_download_url=BASE + "/setup.exe")])).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *_):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
BASE = f"http://127.0.0.1:{server.server_port}"
threading.Thread(target=server.serve_forever, daemon=True).start()
updates.API, updates.DOWNLOADS = BASE + "/api", BASE


class TempSettings(QSettings):
    def __init__(self, *_):
        super().__init__(os.path.join(TMP, "s.ini"), QSettings.IniFormat)


app.QSettings = TempSettings


class Proc:
    """Náhradní instalátor: code=None běží, jinak skončil."""
    code = None

    def poll(self):
        return self.code


def until(cond, what, ms=15000):
    left = [ms]
    t = QTimer(); t.setInterval(50); t.timeout.connect(lambda: left.__setitem__(0, left[0] - 50)); t.start()
    while not cond():
        QApplication.processEvents()
        assert left[0] > 0, "nestalo se: " + what
    t.stop()


def boxes():
    return [x for x in QApplication.topLevelWidgets() if isinstance(x, QMessageBox) and x.isVisible()]


def answer(text, button):
    """Až se objeví dialog s textem, stiskne tlačítko."""
    seen = []

    def look():
        for b in boxes():
            if text in b.text().replace("\u00a0", " "):
                seen.append(b.text())
                next(x for x in b.buttons() if x.text() == button).click()
                return
        QTimer.singleShot(50, look)
    QTimer.singleShot(50, look)
    return seen


def main():
    info = updates.check("2.0")
    assert info["newer"] and info["sha256"] == GOOD and info["size"] == len(DATA), info
    steps = []
    p = updates.download(info, lambda *a: steps.append(a))
    assert open(p, "rb").read() == DATA and steps[-1][:2] == (len(DATA), len(DATA))
    for bad in (dict(info, sha256="0" * 64), dict(info, size=5), dict(info, sha256="")):
        try:
            updates.download(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("poškozený soubor prošel")
        assert bad["sha256"] == "" or not os.path.exists(updates.folder())
    try:
        updates.download(info, cancelled=lambda: True)
        raise AssertionError("zrušení nefunguje")
    except updates.Cancelled:
        pass

    q = QApplication(sys.argv); q.setQuitOnLastWindowClosed(False)
    s = TempSettings(); s.setValue("upd/days", 0); s.setValue("ui/lang", "cs"); s.sync()
    w = q._main = app.Main(); w.show()
    up = update_dialog.Updater.get()
    started = []

    def fake_install(path, lang, log=None):
        started.append(path); Proc.code = None
        return Proc()
    updates.install = fake_install

    # dotaz z kontroly verze (jen na Windows) a chyba stahování
    if sys.platform == "win32":
        seen = answer("Chcete ji stáhnout", "Později")
        w.on_update(dict(info, manual=True)); assert seen and not up.running
    seen = answer("nepodařilo stáhnout", "Zavřít")
    up.start(dict(info, sha256="1" * 64)); until(lambda: seen and not up.running, "chyba stahování")

    # záznam odloží instalaci, po jeho skončení se spustí; zamítnutí nechá program běžet
    w._tab_busy["rec"] = True
    up.start(info); assert up.dlg.isVisible()
    until(lambda: up.state == "wait", "čekání na záznam")
    assert any("probíhá záznam" in b.text().replace("\u00a0", " ") for b in boxes()) and not started
    w._tab_busy["rec"] = False
    until(lambda: up.state == "install", "instalace po záznamu")
    seen = answer("Windows nepovolil", "Zavřít"); Proc.code = 2
    until(lambda: seen and not up.running, "zamítnutá instalace"); assert w.isVisible()

    # instalátor nejde spustit vůbec
    def blocked(*_):
        raise OSError("blocked")
    updates.install = blocked
    seen = answer("Windows nepovolil", "Zavřít"); up.start(info)
    until(lambda: seen and not up.running, "zablokovaný instalátor")

    # celé: stažení, oprávnění, zavření programu
    updates.install = fake_install
    up.start(info); up.dlg.close()                       # Pokračovat na pozadí
    until(lambda: up.state == "install", "instalace")
    assert w.isVisible()
    open(started[-1] + ".started", "w").close()
    until(lambda: not w.isVisible(), "zavření programu")
    assert TempSettings().value("upd/from") == app.VERSION

    # nová verze po spuštění potvrdí aktualizaci, jen jednou
    s = TempSettings(); s.setValue("upd/from", "1.0"); s.sync()
    q._updater = None
    w = q._main = app.Main(); w.show()
    seen = answer("byl aktualizován na verzi " + app.VERSION, "OK")
    until(lambda: seen, "potvrzení")
    assert not TempSettings().value("upd/from", "")
    print("Aktualizace v pořádku.")
    w.watcher.stop_evt.set()
    w._quitting = True
    w.close()
    until(lambda: not w.isVisible(), "zavření okna")
    server.shutdown()


if __name__ == "__main__":
    main()
