# SPDX-License-Identifier: GPL-3.0-or-later
"""Kontrola, stažení a spuštění nové verze aplikace (vydání na GitHubu majo-gh/re-master).

Instalátor není podepsaný, proto se před spuštěním ověří jeho kontrolní součet (SHA-256), který uvádí GitHub.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

API = "https://api.github.com/repos/majo-gh/re-master/releases/latest"
RELEASES = "https://github.com/majo-gh/re-master/releases/latest"
DOWNLOADS = "https://github.com/majo-gh/re-master/releases/download/"


def _ver(s):
    """Číslo verze jako trojice čísel; chybějící části jsou 0 (1.15 == 1.15.0)."""
    nums = [int(x) for x in re.findall(r"\d+", s or "")[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def check(current, timeout=8):
    """Vrátí dict(latest, url, newer, size, sha256) nebo vyvolá výjimku, když se nepodaří spojit.
    Bez kontrolního součtu je sha256 prázdné a url vede jen na stránku ke stažení v prohlížeči."""
    req = urllib.request.Request(API, headers={"User-Agent": "Re-Master", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # zatím není zveřejněné žádné vydání -> nainstalovaná verze je nejnovější
            return dict(latest=current, url=RELEASES, newer=False)
        raise
    latest = (data.get("tag_name") or "").lstrip("vV")
    url, size, sha = data.get("html_url") or RELEASES, 0, ""
    for a in data.get("assets", []):
        if a.get("name", "").lower().endswith(".exe"):
            url = a.get("browser_download_url") or url
            size = int(a.get("size") or 0)
            m = re.fullmatch(r"sha256:([0-9a-f]{64})", (a.get("digest") or "").lower())
            if m and url.startswith(DOWNLOADS):
                sha = m.group(1)
            break
    return dict(latest=latest, url=url, newer=_ver(latest) > _ver(current), size=size, sha256=sha)


class Cancelled(Exception):
    """Uživatel stahování zrušil."""


def folder():
    """Složka pro stažený instalátor – jen v profilu uživatele."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "Re-Master", "update")


def clean():
    """Smaže zbytky předchozí aktualizace (jen vlastní složku programu)."""
    shutil.rmtree(folder(), ignore_errors=True)


def download(info, progress=None, cancelled=None, timeout=30):
    """Stáhne instalátor, ověří velikost i kontrolní součet a vrátí cestu k němu.
    progress(staženo, celkem, zbývá sekund nebo None); cancelled() -> True stahování ukončí."""
    if not info.get("sha256"):
        raise ValueError("chybí kontrolní součet")
    clean()
    os.makedirs(folder(), exist_ok=True)
    d = tempfile.mkdtemp(dir=folder())
    path = os.path.join(d, "ReMaster-Setup.exe")
    req = urllib.request.Request(info["url"], headers={"User-Agent": "Re-Master"})
    h, got, t0, last = hashlib.sha256(), 0, time.monotonic(), 0.0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r, open(path + ".part", "wb") as f:
            total = info.get("size") or int(r.headers.get("Content-Length") or 0)
            while True:
                if cancelled and cancelled():
                    raise Cancelled()
                block = r.read(1 << 17)
                if not block:
                    break
                f.write(block); h.update(block); got += len(block)
                now = time.monotonic()
                if progress and (now - last >= 0.2 or got == total):
                    last = now
                    speed = got / max(now - t0, 0.001)
                    progress(got, total, (total - got) / speed if total and now - t0 >= 1 else None)
        if (total and got != total) or h.hexdigest() != info["sha256"]:
            raise ValueError("stažený soubor není v pořádku")
        os.replace(path + ".part", path)
        return path
    except BaseException:
        clean()
        raise


def install(path, lang, log=None):
    """Spustí stažený instalátor (jen okno s průběhem) a vrátí jeho proces.
    O oprávnění požádá Windows až sám instalátor; když ho dostane, vytvoří vedle sebe soubor „.started“
    a počká, než se program zavře. Bez oprávnění proces skončí a program běží dál."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}   # jinak by je zdědila nová verze
    args = [path, "/SILENT", "/NORESTART", "/NOCLOSEAPPLICATIONS", "/UPDATE=1", "/LANG=" + ("czech" if lang in ("cs", "sk") else "english")]
    if log:
        args.append("/LOG=" + log)               # podrobný průběh instalace pro hledání chyb
    return subprocess.Popen(args, cwd=os.path.dirname(path), env=env)


def install_started(path):
    return os.path.exists(path + ".started")
