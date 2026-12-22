"""Zkušební verze: hlásí se jako 2.07 a místo GitHubu vezme přiloženou 2.08 ze složky v počítači."""
import hashlib, os, pathlib, sys
setup = pathlib.Path(sys.argv[1])
def sub(f, a, b):
    p = pathlib.Path(f); s = p.read_bytes().decode("utf-8")
    assert s.count(a) == 1, (f, a, s.count(a)); p.write_bytes(s.replace(a, b).encode("utf-8"))
sub("app.py", 'VERSION = "2.08"', 'VERSION = "2.07"')
sub("packaging/ReMaster.iss", '#define AppVersion "2.08"', '#define AppVersion "2.07"')
sub("packaging/ReMaster.iss", "OutputBaseFilename=ReMaster-Setup-{#AppVersion}", "OutputBaseFilename=ReMaster-ZKOUSKA-aktualizace")
sub("packaging/ReMaster.iss", "; zdrojové kódy se neinstalují", f'Source: "{setup.resolve()}"; DestDir: "{{localappdata}}\\Re-Master\\zkouska"; DestName: "nova.exe"; Flags: ignoreversion nocompression\n; zdrojové kódy se neinstalují')
data = setup.read_bytes()
pathlib.Path("core/updates.py").write_text(pathlib.Path("core/updates.py").read_text(encoding="utf-8") + f'''

SHA, SIZE = "{hashlib.sha256(data).hexdigest()}", {len(data)}
_download = download


def _source():
    return os.path.join(os.path.dirname(folder()), "zkouska", "nova.exe")


def check(current, timeout=8):
    return dict(latest="2.08", url=_source(), newer=True, size=SIZE, sha256=SHA)


def download(info, progress=None, cancelled=None, timeout=30):
    import pathlib

    def slow(*a):
        time.sleep(0.02)
        if progress:
            progress(*a)
    real = urllib.request.urlopen

    class Slow:
        def __init__(self, r): self.r, self.headers = r, r.headers
        def __enter__(self): return self
        def __exit__(self, *a): self.r.close()
        def read(self, n):
            time.sleep(0.01)
            return self.r.read(n)
    urllib.request.urlopen = lambda *a, **k: Slow(real(*a, **k))
    try:
        path = _download(dict(info, url=pathlib.Path(_source()).as_uri()), slow, cancelled, timeout)
    finally:
        urllib.request.urlopen = real
    return path
''', encoding="utf-8")
