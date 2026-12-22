# SPDX-License-Identifier: GPL-3.0-or-later
"""Klávesové zkratky aplikace: výchozí klávesy + vlastní klávesy uživatele (Nastavení → Klávesové zkratky).

Každá akce má id, skupinu (přehrávač / seznamy skladeb), popis a výchozí klávesu.
Vlastní klávesa se ukládá do nastavení jako "keys/<id>" (text ve tvaru Qt, např. "Shift+Left").
"""
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence

from .i18n import tr

PLAYER, LISTS, REC = "player", "lists", "rec"

# (id, skupina, popis – český zdroj pro tr(), výchozí klávesa)
ACTIONS = (
    ("play", PLAYER, "Přehrát / pozastavit", "Space"),
    ("back", PLAYER, "O 5 sekund zpět", "Left"),
    ("fwd", PLAYER, "O 5 sekund vpřed", "Right"),
    ("back_long", PLAYER, "O 30 sekund zpět", "Shift+Left"),
    ("fwd_long", PLAYER, "O 30 sekund vpřed", "Shift+Right"),
    ("first", PLAYER, "Prvních 6 sekund (ticho na začátku)", "Home"),
    ("last", PLAYER, "Posledních 6 sekund (ticho na konci)", "End"),
    ("compare", PLAYER, "Přepnout Původní / Remasterovaná", "O"),
    ("prev", PLAYER, "Předchozí skladba v seznamu", "Up"),
    ("next", PLAYER, "Další skladba v seznamu", "Down"),
    ("vol_up", PLAYER, "Zesílit", "PgUp"),
    ("vol_down", PLAYER, "Zeslabit", "PgDown"),
    ("mute", PLAYER, "Ztlumit / zrušit ztlumení", "M"),
    ("repeat", PLAYER, "Opakovat skladbu", "R"),
    ("close", PLAYER, "Zavřít přehrávač", "Esc"),
    ("add", LISTS, "Přidat skladby do seznamu", "Ins"),
    ("remove", LISTS, "Odebrat označené skladby ze seznamu", "Del"),
    ("delete", LISTS, "Smazat označené skladby z disku (do Koše)", "Shift+Del"),
    ("undo", LISTS, "Vrátit zpět odebrání skladeb nebo změnu pořadí", "Ctrl+Z"),
    ("find", LISTS, "Hledat v seznamu", "Ctrl+F"),
    ("up", LISTS, "Posunout označenou skladbu nahoru", "Ctrl+Up"),
    ("down", LISTS, "Posunout označenou skladbu dolů", "Ctrl+Down"),
    # záznam: fungují všude ve Windows, i když je aktivní jiná aplikace
    ("rec_start", REC, "Začít nahrávat", "Ctrl+Alt+R"),
    ("rec_stop", REC, "Zastavit nahrávání", "Ctrl+Alt+S"),
)
GROUPS = ((PLAYER, "Přehrávač"), (LISTS, "Seznamy skladeb"), (REC, "Záznam"))
DEFAULTS = {a[0]: a[3] for a in ACTIONS}
_cache = {}


def _settings():
    return QSettings("Hudebnik", "Hudebnik")


def key(action):
    """Aktuální klávesa akce jako text ve tvaru Qt ("Shift+Left"); prázdný text = zkratka vypnutá."""
    if action not in _cache:
        _cache[action] = str(_settings().value(f"keys/{action}", DEFAULTS[action]))
    return _cache[action]


def set_keys(values):
    """Uloží klávesy {id: text}; výchozí klávesa se do nastavení nezapisuje (zůstane i po budoucích změnách)."""
    s = _settings()
    for a, v in values.items():
        if v == DEFAULTS[a]:
            s.remove(f"keys/{a}")
        else:
            s.setValue(f"keys/{a}", v)
    _cache.clear()


def from_event(e):
    """Klávesa ze stisku jako text ve tvaru Qt; klávesy numerické klávesnice se berou jako běžné."""
    mods = e.modifiers() & ~Qt.KeypadModifier
    if e.key() in (Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_unknown, 0):
        return ""
    if e.key() == Qt.Key_Backtab:        # Shift+Tab hlásí Qt jako zvláštní klávesu
        return "Shift+Tab"
    return QKeySequence(e.key() | mods.value).toString(QKeySequence.PortableText)


def action(e, group):
    """Která akce skupiny patří ke stisknuté klávese (nebo None)."""
    k = from_event(e)
    if not k:
        return None
    for a, g, _, _ in ACTIONS:
        if g == group and key(a) == k:
            return a
    return None


_NAMES = {"Space": "Mezerník", "Left": "←", "Right": "→", "Up": "↑", "Down": "↓", "Ins": "Insert", "Del": "Delete",
          "PgUp": "Page Up", "PgDown": "Page Down", "Return": "Enter", "Backspace": "Backspace"}


def pretty(k):
    """Klávesa pro lidi: "Shift + ←", "Mezerník", "Ctrl + ↑"."""
    if not k:
        return tr("(vypnuto)")
    parts = k.split("+") if k != "+" else ["+"]
    if k.endswith("++"):
        parts = k[:-2].split("+") + ["+"]
    return "\u00a0+\u00a0".join(tr(_NAMES[p]) if p in _NAMES else p for p in parts if p)   # nezalomí se uprostřed


def label(action):
    return tr(next(a[2] for a in ACTIONS if a[0] == action))


def help_lines(group):
    """Seznam zkratek skupiny do nápovědy s otazníkem (aktuální klávesy, i vlastní)."""
    return "\n".join(f"{pretty(key(a))} – {tr(d)}" for a, g, d, _ in ACTIONS if g == group)
