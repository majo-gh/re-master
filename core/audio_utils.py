# SPDX-License-Identifier: GPL-3.0-or-later
"""Společné pomocné funkce pro práci se zvukem."""
import os
import re
import unicodedata

import numpy as np
import soundfile as sf

SR = 44100  # vzorkovací frekvence audio CD


def db(x):
    """Efektivní hodnota (RMS) v dBFS."""
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return -200.0
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12))


def peak_db(x):
    x = np.asarray(x)
    if x.size == 0:
        return -200.0
    return float(20 * np.log10(np.abs(x).max() + 1e-12))


def to_stereo(x):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        return np.stack([x, x], axis=1)
    if x.shape[1] == 1:
        return np.repeat(x, 2, axis=1)
    return x[:, :2]


def resample(x, sr_in, sr_out=SR):
    """Kvalitní převzorkování (soxr, VHQ)."""
    if sr_in == sr_out:
        return x.astype(np.float32)
    import soxr
    return soxr.resample(x, sr_in, sr_out, quality="VHQ").astype(np.float32)


def load_audio(path):
    """Načte soubor jako stereo float32 44,1 kHz."""
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    return resample(to_stereo(x), sr, SR)


def trim_silence(x, lead_db=-60.0, tail_db=-65.0, keep_ms=10, fade_ms=10):
    """Ořízne ticho na začátku a konci.

    Začátek: první vzorek nad prahem minus `keep_ms` (aby se neuřízl nástup).
    Konec: poslední vzorek nad prahem, pak krátké doznění (fade)."""
    if len(x) == 0:
        return x, 0.0, 0.0
    m = np.abs(x).max(axis=1)
    above_lead = np.where(m > 10 ** (lead_db / 20))[0]
    above_tail = np.where(m > 10 ** (tail_db / 20))[0]
    if above_lead.size == 0 or above_tail.size == 0:
        return x[:0], len(x) / SR, 0.0
    s = max(int(above_lead[0]) - int(keep_ms / 1000 * SR), 0)
    e = min(int(above_tail[-1]) + 1 + int(keep_ms / 1000 * SR), len(x))
    y = x[s:e].copy()
    f = min(int(fade_ms / 1000 * SR), len(y))
    if f > 0:
        y[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
    if s > 0:
        g = min(int(0.003 * SR), len(y))
        y[:g] *= np.linspace(0, 1, g, dtype=np.float32)[:, None]
    return y, s / SR, (len(x) - e) / SR


def to_int16_dither(x, rng=None):
    """float -> 16 bit s TPDF ditherem."""
    if rng is None:
        rng = np.random.default_rng()   # vlastní generátor pro každé volání – sdílený není bezpečný mezi vlákny
    x = np.asarray(x, dtype=np.float64) * 32767.0
    noise = rng.random(x.shape) - rng.random(x.shape)
    return np.clip(np.round(x + noise), -32768, 32767).astype(np.int16)


def write_flac(path, x, bits=16):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if bits == 16:
        sf.write(path, to_int16_dither(x), SR, format="FLAC", subtype="PCM_16")
    else:
        sf.write(path, np.clip(x, -1, 1), SR, format="FLAC", subtype="PCM_24")


def write_mp3(path, x, kbps=320):
    """MP3 s konstantním datovým tokem (320 / 256 / 192 kb/s)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    level = max(0.0, min(1.0, (320 - kbps) / 288.0))
    x = np.nan_to_num(np.asarray(x, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    sf.write(path, np.clip(x, -1, 1), SR, format="MP3", subtype="MPEG_LAYER_III",
             compression_level=level, bitrate_mode="CONSTANT")


def write_audio(path, x, fmt="flac16"):
    """Uloží zvuk podle formátu: flac16 / flac24 / mp3 (přípona cesty musí odpovídat)."""
    if fmt == "mp3":
        write_mp3(path, x)
    else:
        write_flac(path, x, 24 if fmt == "flac24" else 16)


def write_wav16(path, x):
    sf.write(path, to_int16_dither(x), SR, format="WAV", subtype="PCM_16")


_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name, maxlen=150):
    name = _BAD.sub("_", name).strip().rstrip(".")
    return name[:maxlen] or "skladba"


def ascii_text(s):
    """Odstraní diakritiku (CD-TEXT umí spolehlivě jen ASCII)."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.encode("ascii", "ignore").decode("ascii").replace('"', "'")


def fmt_time(sec):
    sec = max(0, int(round(sec)))
    return f"{sec // 60}:{sec % 60:02d}"
