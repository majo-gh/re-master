# SPDX-License-Identifier: GPL-3.0-or-later
"""Kontrola, že se dají načíst všechny moduly programu.

app.py načítá většinu modulů až za běhu (při kliknutí), takže chybějící
knihovna nebo překlep v importu by se jinak projevil až u uživatele.
Spuštění: python tests/check_imports.py
"""
import importlib
import pathlib
import sys
import traceback

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def modules():
    for f in sorted(ROOT.glob("*.py")):
        yield f.stem
    for f in sorted((ROOT / "core").rglob("*.py")):
        rel = f.relative_to(ROOT).with_suffix("")
        parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
        yield ".".join(parts)


def main():
    failed = []
    for name in modules():
        try:
            importlib.import_module(name)
            print(f"  ok   {name}")
        except Exception:
            failed.append(name)
            print(f"  FAIL {name}\n{traceback.format_exc()}")
    if failed:
        sys.exit(f"Nepodařilo se načíst: {', '.join(failed)}")


if __name__ == "__main__":
    main()
