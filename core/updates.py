# SPDX-License-Identifier: GPL-3.0-or-later
"""Kontrola nové verze aplikace (vydání na GitHubu majo-gh/re-master)."""
import json
import re
import urllib.error
import urllib.request

API = "https://api.github.com/repos/majo-gh/re-master/releases/latest"
RELEASES = "https://github.com/majo-gh/re-master/releases/latest"


def _ver(s):
    """Číslo verze jako trojice čísel; chybějící části jsou 0 (1.15 == 1.15.0)."""
    nums = [int(x) for x in re.findall(r"\d+", s or "")[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def check(current, timeout=8):
    """Vrátí dict(latest, url, newer) nebo vyvolá výjimku, když se nepodaří spojit."""
    req = urllib.request.Request(API, headers={"User-Agent": "Re-Master", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # zatím není zveřejněné žádné vydání -> nainstalovaná verze je nejnovější
            return dict(latest=current, url=RELEASES, newer=False)
        raise
    latest = (data.get("tag_name") or "").lstrip("vV")
    url = data.get("html_url") or RELEASES
    for a in data.get("assets", []):
        if a.get("name", "").lower().endswith(".exe"):
            url = a.get("browser_download_url") or url
            break
    return dict(latest=latest, url=url, newer=_ver(latest) > _ver(current))
