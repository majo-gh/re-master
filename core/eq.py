"""Sedmipásmový ekvalizér pro remastering (filtry podle RBJ Audio EQ Cookbook)."""
import numpy as np

# sady pásem podle Nastavení (3, 5 nebo 7): kmitočty v Hz a šířka zvonů (Q); krajní pásma jsou šelfy
SETS = {
    3: ((100, 1000, 10000), 0.7),
    5: ((60, 250, 1000, 4000, 12000), 0.9),
    7: ((60, 150, 400, 1000, 2400, 6000, 15000), 1.0),
}
BANDS = SETS[7][0]
Q = 1.0
MAX_DB = 12.0

# předvolby: název (k překladu) -> zisky pásem v dB pro 3 / 5 / 7 pásem
_PRESETS = (
    ("Rovně", (0, 0, 0), (0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 0, 0)),
    ("Více basů", (4, 0, 0), (4, 1.5, 0, 0, 0), (4, 2.5, 0, 0, 0, 0, 0)),
    ("Jasnější", (0, 0, 4), (0, 0, 0, 2, 4), (0, 0, 0, 0, 1, 3, 4)),
    ("Zvýraznit zpěv", (-1, 3, 0), (-2, 0, 2, 2, 0), (-2, -1, 0, 2, 3, 1, 0)),
    ("Méně ostré", (0, 0, -3), (0, 0, 0, -3, -2), (0, 0, 0, 0, -2, -3, -2)),
    ("Vinyl / kazeta", (2, 0, 3), (2, -1, 0, 1.5, 3), (2, 1, -1, 0, 1, 2, 3)),
)


def presets(n=7):
    """[(název, zisky)] pro daný počet pásem."""
    i = {3: 1, 5: 2, 7: 3}[n]
    return [(p[0], p[i]) for p in _PRESETS]


PRESETS = presets(7)


def bands(n):
    return SETS.get(n, SETS[7])[0]


def _sos(gains, sr):
    freqs, q = SETS.get(len(gains), SETS[7])
    out = []
    for i, (f, g) in enumerate(zip(freqs, gains)):
        if abs(g) < 0.05 or f >= sr / 2:
            continue
        kind = "low" if i == 0 else "high" if i == len(freqs) - 1 else "peak"
        out.append(_biquad(kind, f, float(g), sr, q))
    return out


def _biquad(kind, f0, gain_db, sr, q=Q):
    a = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / sr
    cw, sw = np.cos(w), np.sin(w)
    if kind == "peak":
        alpha = sw / (2 * q)
        b = (1 + alpha * a, -2 * cw, 1 - alpha * a)
        d = (1 + alpha / a, -2 * cw, 1 - alpha / a)
    else:   # šelf se strmostí S = 1
        alpha = sw / 2 * np.sqrt(2)
        sq = 2 * np.sqrt(a) * alpha
        if kind == "low":
            b = (a * ((a + 1) - (a - 1) * cw + sq), 2 * a * ((a - 1) - (a + 1) * cw), a * ((a + 1) - (a - 1) * cw - sq))
            d = ((a + 1) + (a - 1) * cw + sq, -2 * ((a - 1) + (a + 1) * cw), (a + 1) + (a - 1) * cw - sq)
        else:
            b = (a * ((a + 1) + (a - 1) * cw + sq), -2 * a * ((a - 1) + (a + 1) * cw), a * ((a + 1) + (a - 1) * cw - sq))
            d = ((a + 1) - (a - 1) * cw + sq, 2 * ((a - 1) - (a + 1) * cw), (a + 1) - (a - 1) * cw - sq)
    return np.array([b[0] / d[0], b[1] / d[0], b[2] / d[0], 1.0, d[1] / d[0], d[2] / d[0]])


def is_flat(gains):
    return not gains or all(abs(g) < 0.05 for g in gains)


def apply(x, sr, gains):
    """x: pole (vzorky × kanály) float32. Vrací upravený zvuk; při nulových ziscích beze změny."""
    if is_flat(gains):
        return x
    from scipy.signal import sosfilt
    sos = _sos(gains, sr)
    if not sos:
        return x
    return sosfilt(np.array(sos), x, axis=0).astype(np.float32)


def response_db(gains, sr=44100, freqs=None):
    """Výsledná křivka (dB) pro zobrazení v programu."""
    from scipy.signal import sosfreqz
    freqs = np.geomspace(20, 20000, 200) if freqs is None else freqs
    sos = _sos(gains, sr) if not is_flat(gains) else []
    if not sos:
        return freqs, np.zeros_like(freqs)
    _, h = sosfreqz(np.array(sos), worN=freqs, fs=sr)
    return freqs, 20 * np.log10(np.maximum(np.abs(h), 1e-9))
