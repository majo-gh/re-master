# SPDX-License-Identifier: GPL-3.0-or-later
"""Kontrola překladů rozhraní.

Projde všechna volání tr("...") v kódu a ověří, že:
  * každý text má anglický překlad a překlad do de a pl
    (slovenština smí chybět – spadne do češtiny),
  * překlad nepoužívá zástupné symboly {x}, které český text nemá
    (tr() by pak při formátování spadl s KeyError).
Spuštění: python tests/check_i18n.py
"""
import ast
import importlib
import pathlib
import string
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import i18n  # noqa: E402

REQUIRED = ("en", "de", "pl")   # sk může chybět, padá do češtiny


def fields(s):
    try:
        return {f for _, f, _, _ in string.Formatter().parse(s) if f}
    except ValueError:
        return None


def used_keys():
    keys = {}
    for f in [*ROOT.glob("*.py"), *(ROOT / "core").glob("*.py")]:
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"), str(f))):
            if (isinstance(n, ast.Call) and getattr(n.func, "id", None) == "tr" and n.args
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                keys.setdefault(n.args[0].value, f"{f.relative_to(ROOT)}:{n.lineno}")
    return keys


def main():
    tables = {"en": i18n.EN}
    for code, _ in i18n.LANGS:
        if code not in ("cs", "en"):
            tables[code] = importlib.import_module(f"core.lang.{code}").T
    keys = used_keys()
    errors = []
    for key, where in sorted(keys.items(), key=lambda kv: kv[1]):
        src = fields(key)
        for code, table in tables.items():
            val = table.get(key)
            if val is None:
                if code in REQUIRED:
                    errors.append(f"{where}: chybí překlad [{code}] pro {key!r}")
                continue
            got = fields(val)
            if got is None or src is None or not got <= src:
                errors.append(f"{where}: [{code}] zástupné symboly {sorted(got or [])} nesedí s {sorted(src or [])} u {key!r}")
    print(f"Zkontrolováno {len(keys)} textů v jazycích {', '.join(tables)}.")
    if errors:
        print("\n".join(errors))
        sys.exit(f"Chyb v překladech: {len(errors)}")


if __name__ == "__main__":
    main()
