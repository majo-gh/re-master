# SPDX-License-Identifier: GPL-3.0-or-later
"""Hlášení o chybě: sebere uložené protokoly, odstraní z nich osobní údaje a pošle je na web aplikace.

Program neposílá nic přímo na GitHub – k tomu by v sobě musel mít přístupový klíč, který by si z něj mohl
kdokoli vytáhnout. Klíč má jen web (web-api/app.php), který z hlášení založí záznam na GitHubu.
"""
import json
import os
import platform
import re
import urllib.error
import urllib.request

URL = "https://remasteraudio.com/report/app.php"
ISSUES = "https://github.com/majo-gh/re-master/issues"      # seznam odeslaných hlášení
MAX_LOG = 50_000            # znaků z jednoho protokolu
MAX_ALL = 200_000           # znaků ze všech protokolů dohromady
PICK = (("nahravani-", 3), ("chyba-", 2), ("pad-", 2))      # kolik nejnovějších souborů od každého druhu


class ReportError(Exception):
    """Hlášení se nepodařilo odeslat; .code: "limit" = příliš mnoho hlášení, jinak "failed"."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def anonymize(text, home=None, user=None, computer=None):
    """Místo osobní složky, jména uživatele a názvu počítače jen zástupné značky."""
    home = os.path.expanduser("~") if home is None else home
    user = os.path.basename(home.rstrip("\\/")) if user is None else user
    computer = platform.node() if computer is None else computer
    if len(home) > 3:
        parts = [re.escape(p) for p in re.split(r"[\\/]+", home)]
        text = re.sub(r"[\\/]+".join(parts) + r"(?![\w])", "~", text, flags=re.I)
    for name, mark in ((user, "<user>"), (computer, "<computer>")):
        if name and len(name) > 2:
            text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", mark, text, flags=re.I)
    return text


def shorten(text, limit=MAX_LOG):
    """Dlouhý protokol zkrátí uprostřed: začátek (verze, systém) a konec bývají nejdůležitější."""
    if len(text) <= limit:
        return text
    head = limit // 10
    return text[:head] + "\n\n[…]\n\n" + text[-(limit - head - 7):]


def collect(tabs=()):
    """[(název, text)] protokolů k odeslání. tabs: [(název, [zprávy])] protokolů ze záložek."""
    from . import crashlog
    from .i18n import WARN
    out = [(f"{name}.txt", "\n".join(m.replace(WARN, "") for m in lines)) for name, lines in tabs if lines]
    d = crashlog.log_dir()
    try:
        names = os.listdir(d)
    except OSError:
        names = []
    for prefix, count in PICK:
        left = count
        for f in sorted((n for n in names if n.startswith(prefix)), reverse=True):
            if not left:
                break
            try:
                with open(os.path.join(d, f), encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
                if crashlog.harmless(text):            # falešné hlášení o pádu z verze 2.06
                    continue
                out.append((f, text)); left -= 1
            except OSError:
                continue
    total, res = 0, []
    for name, text in out:
        text = shorten(anonymize(text))
        if text.strip() and total + len(text) <= MAX_ALL:
            total += len(text)
            res.append((name, text))
    return res


def system():
    return f"{platform.platform()} · Python {platform.python_version()}"


def send(description, steps="", email="", logs=(), version="", lang="", url=None, timeout=40):
    """Odešle hlášení; vrátí odkaz na založený záznam na GitHubu, nebo vyvolá ReportError."""
    data = json.dumps(dict(v=1, description=anonymize(description), steps=anonymize(steps), email=email.strip(),
                           app=version, system=system(), lang=lang,
                           logs=[dict(name=n, text=t) for n, t in logs])).encode("utf-8")
    req = urllib.request.Request(url or URL, data=data, headers={
        "User-Agent": f"Re-Master/{version}", "Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        raise ReportError("limit" if e.code == 429 else "failed") from e
    except (OSError, ValueError) as e:
        raise ReportError("failed") from e
    link = res.get("url") if isinstance(res, dict) else None
    if not isinstance(link, str) or not link.startswith("https://github.com/"):
        raise ReportError("failed")
    return link
