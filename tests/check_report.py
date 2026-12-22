# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška hlášení o chybě bez internetu: odstranění osobních údajů, výběr a zkrácení protokolů.

Spuštění: python tests/check_report.py
"""
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import crashlog, report  # noqa: E402


def main():
    a = report.anonymize("C:\\Users\\Jana Nová\\Music a c:/users/jana nová/x, C:\\\\Users\\\\Jana Nová\\\\y; NTB-JANA; Janata",
                         home="C:\\Users\\Jana Nová", computer="NTB-JANA")
    assert "Nová" not in a and "NTB" not in a and "Janata" in a and a.startswith("~\\Music a ~/x"), a

    crashlog._dir = tempfile.mkdtemp()
    for n in ("nahravani-2026-01-01_10-00-00.txt", "nahravani-2026-01-02_10-00-00.txt", "nahravani-2026-01-03_10-00-00.txt",
              "nahravani-2026-01-04_10-00-00.txt", "pad-2026-01-01_10-00-00.txt", "jine.txt"):
        with open(os.path.join(crashlog._dir, n), "w", encoding="utf-8") as f:
            f.write(n + "\n" + "x" * (90_000 if "04" in n else 10))
    with open(os.path.join(crashlog._dir, "pad-2026-01-09_10-00-00.txt"), "w", encoding="utf-8") as f:
        f.write("Windows fatal exception: code 0x8001010e\n")        # planý poplach – nepřikládá se
    logs = dict(report.collect([("Záznam", ["\x01Pozor", "Uloženo"]), ("Tagy", [])]))
    assert list(logs) == ["Záznam.txt", "nahravani-2026-01-04_10-00-00.txt", "nahravani-2026-01-03_10-00-00.txt",
                          "nahravani-2026-01-02_10-00-00.txt", "pad-2026-01-01_10-00-00.txt"], list(logs)
    assert logs["Záznam.txt"] == "Pozor\nUloženo"
    assert len(logs["nahravani-2026-01-04_10-00-00.txt"]) <= report.MAX_LOG

    try:
        report.send("Popis chyby", url="http://127.0.0.1:9/", timeout=3)
    except report.ReportError as e:
        assert e.code == "failed"
    else:
        raise AssertionError("nedostupný web se musí ohlásit")
    print("Hlášení o chybě v pořádku.")


if __name__ == "__main__":
    main()
