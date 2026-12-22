# SPDX-License-Identifier: GPL-3.0-or-later
"""Záznam o pádu programu: při neošetřené chybě nebo pádu se do podsložky logs uloží textový soubor
s podrobnostmi (verze, systém, výpis chyby, poslední zprávy z protokolů). Podle něj se pak chyba dohledá.

Složka logs je vedle programu; když tam nejde zapisovat (instalace v Program Files), použije se
%LOCALAPPDATA%\\Re-Master\\logs.
"""
import datetime
import faulthandler
import os
import platform
import sys
import threading
import traceback

KEEP = 30                 # kolik posledních záznamů si nechat
KEEP_REC = 10             # kolik posledních záznamů o průběhu nahrávání
_dir = None
_fatal = None
_version = "?"
_context = None           # funkce vracející poslední zprávy z protokolů (nastaví hlavní okno)


def _writable(d):
    try:
        os.makedirs(d, exist_ok=True)
        test = os.path.join(d, ".test")
        with open(test, "w") as f:
            f.write("")
        os.remove(test)
        return True
    except OSError:
        return False


def log_dir():
    """Složka logs (vytvoří se při prvním použití)."""
    global _dir
    if _dir:
        return _dir
    base = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else sys.argv[0] or __file__))
    cands = [os.path.join(base, "logs")]
    local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    cands.append(os.path.join(local, "Re-Master", "logs"))
    for d in cands:
        if _writable(d):
            _dir = d
            return d
    _dir = cands[-1]
    return _dir


def _header(kind):
    lines = [f"Re-Master audio {_version} – {kind}",
             f"Čas: {datetime.datetime.now():%d.%m.%Y %H:%M:%S}",
             f"Systém: {platform.platform()} · Python {platform.python_version()}"]
    try:
        import PySide6
        lines.append(f"PySide6: {PySide6.__version__}")
    except Exception:
        pass
    return "\n".join(lines) + "\n\n"


def _cleanup(d, prefixes=("pad-", "chyba-"), keep=KEEP):
    try:
        files = sorted((f for f in os.listdir(d) if f.startswith(prefixes)),
                       key=lambda f: os.path.getmtime(os.path.join(d, f)))
        for f in files[:-keep]:
            os.remove(os.path.join(d, f))
    except OSError:
        pass


class RecordingLog:
    """Podrobný průběh jednoho nahrávání (logs/nahravani-….txt) – z čeho se nahrávalo a co se s každou
    skladbou stalo. Když se záznam neuloží, podle něj se pozná proč. Nikdy nesmí záznam zastavit."""

    def __init__(self):
        self.path = None
        self.opened = False
        self.lock = threading.Lock()

    def _open(self):
        self.opened = True
        try:
            d = log_dir()
            _cleanup(d, ("nahravani-",), KEEP_REC - 1)
            path = os.path.join(d, f"nahravani-{datetime.datetime.now():%Y-%m-%d_%H-%M-%S}.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(_header("průběh nahrávání"))
            self.path = path
        except Exception:
            pass

    def add(self, text):
        line = f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3] + f"  {text}\n"
        try:
            with self.lock:
                if not self.opened:            # soubor vzniká až tady, v pracovním vlákně
                    self._open()
                if self.path:
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(line)
        except Exception:
            pass


def write(kind, text):
    """Uloží záznam do složky logs; vrací cestu k souboru (nebo None)."""
    d = log_dir()
    name = ("pad-" if kind == "pad" else "chyba-") + f"{datetime.datetime.now():%Y-%m-%d_%H-%M-%S}.txt"
    path = os.path.join(d, name)
    body = _header("pád programu" if kind == "pad" else "neošetřená chyba") + text
    if _context is not None:
        try:
            ctx = _context()
            if ctx:
                body += "\n\nPoslední zprávy v protokolech:\n" + ctx
        except Exception:
            pass
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(body.rstrip() + "\n")
        _cleanup(d)
        return path
    except OSError:
        return None


def _excepthook(etype, value, tb):
    write("chyba", "".join(traceback.format_exception(etype, value, tb)))
    sys.__excepthook__(etype, value, tb)


def _thread_hook(args):
    if args.exc_type is SystemExit:
        return
    write("chyba", f"Vlákno: {getattr(args.thread, 'name', '?')}\n" +
          "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))


def harmless(text):
    """V souboru jsou jen chyby 0x8001010e: ty Windows hlásily při otevření Nastavení, program běžel dál."""
    import re
    codes = re.findall(r"^Windows fatal exception: (.+)$", text, flags=re.M)
    return bool(codes) and all("0x8001010e" in c for c in codes) and "Fatal Python error" not in text


def install(version, context=None):
    """Zapne záznam chyb a pádů. Zbytek po pádu z minulého spuštění (fatal.txt) převede na záznam o pádu."""
    global _version, _fatal, _context
    _version, _context = version, context
    d = log_dir()
    fatal = os.path.join(d, "fatal.txt")
    try:
        if os.path.isfile(fatal) and os.path.getsize(fatal) > 0:
            with open(fatal, encoding="utf-8", errors="replace") as f:
                text = f.read()
            when = datetime.datetime.fromtimestamp(os.path.getmtime(fatal))
            if not harmless(text):
                with open(os.path.join(d, f"pad-{when:%Y-%m-%d_%H-%M-%S}.txt"), "w", encoding="utf-8") as f:
                    f.write(_header("pád programu (zjištěno při dalším spuštění, mohla tehdy běžet starší verze)").replace(
                        f"Čas: {datetime.datetime.now():%d.%m.%Y %H:%M:%S}", f"Čas pádu: {when:%d.%m.%Y %H:%M:%S}") + text)
            os.remove(fatal)
    except OSError:
        pass
    try:
        _fatal = open(fatal, "a", encoding="utf-8")
        faulthandler.enable(file=_fatal, all_threads=True)     # tvrdý pád (např. v knihovně Qt)
    except Exception:
        pass
    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook


def shutdown():
    """Při řádném ukončení soubor pro tvrdé pády smazat. Mohou v něm být i chyby Windows, které program
    zachytil a běžel dál – při dalším spuštění by se z nich stalo falešné hlášení o pádu."""
    global _fatal
    try:
        faulthandler.disable()
        if _fatal:
            _fatal.close()
            p = os.path.join(log_dir(), "fatal.txt")
            if os.path.isfile(p):
                os.remove(p)
    except Exception:
        pass
    _fatal = None
