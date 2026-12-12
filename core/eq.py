"""Sedmipásmový ekvalizér pro remastering (filtry podle RBJ Audio EQ Cookbook)."""
import numpy as np

BANDS = (60, 150, 400, 1000, 2400, 6000, 15000)     # Hz; krajní pásma jsou šelfy, ostatní zvony
Q = 1.0
MAX_DB = 12.0

# předvolby: název (k překladu) -> zisky pásem v dB
PRESETS = (
    ("Rovně", (0, 0, 0, 0, 0, 0, 0)),
    ("Více basů", (4, 2.5, 0, 0, 0, 0, 0)),
    ("Jasnější", (0, 0, 0, 0, 1, 3, 4)),
    ("Zvýraznit zpěv", (-2, -1, 0, 2, 3, 1, 0)),
    ("Méně ostré", (0, 0, 0, 0, -2, -3, -2)),
    ("Vinyl / kazeta", (2, 1, -1, 0, 1, 2, 3)),
)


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
    sos = []
    for i, (f, g) in enumerate(zip(BANDS, gains)):
        if abs(g) < 0.05 or f >= sr / 2:
            continue
        kind = "low" if i == 0 else "high" if i == len(BANDS) - 1 else "peak"
        sos.append(_biquad(kind, f, float(g), sr))
    if not sos:
        return x
    return sosfilt(np.array(sos), x, axis=0).astype(np.float32)


def response_db(gains, sr=44100, freqs=None):
    """Výsledná křivka (dB) pro zobrazení v programu."""
    from scipy.signal import sosfreqz
    freqs = np.geomspace(20, 20000, 200) if freqs is None else freqs
    if is_flat(gains):
        return freqs, np.zeros_like(freqs)
    sos = [_biquad("low" if i == 0 else "high" if i == len(BANDS) - 1 else "peak", f, float(g), sr)
           for i, (f, g) in enumerate(zip(BANDS, gains)) if abs(g) >= 0.05]
    _, h = sosfreqz(np.array(sos), worN=freqs, fs=sr)
    return freqs, 20 * np.log10(np.maximum(np.abs(h), 1e-9))
