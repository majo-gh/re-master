"""Remaster podle referenční skladby + sjednocení hlasitosti (LUFS)."""
import os
import tempfile

import numpy as np
import soundfile as sf

from .audio_utils import SR, load_audio, trim_silence, write_flac, peak_db


def copy_tags(src, dst):
    """Zkopíruje tagy a obal z FLAC/MP3/… do výsledného FLAC."""
    from mutagen import File
    from mutagen.flac import FLAC, Picture
    d = FLAC(dst)
    s = File(src)
    if s is None:
        return
    if isinstance(s, FLAC):
        for k, v in (s.tags or {}).items():
            d[k] = v
        for p in s.pictures:
            d.add_picture(p)
    else:
        easy = File(src, easy=True)
        if easy is not None and easy.tags:
            for k, v in easy.tags.items():
                try:
                    d[k.upper()] = v
                except Exception:
                    pass
        for key in (s.tags or {}):
            if str(key).startswith("APIC"):
                a = s.tags[key]
                p = Picture(); p.type = 3; p.mime = a.mime; p.data = a.data
                d.add_picture(p)
    d.save()


def copy_tags_any(src, dst):
    """Tagy a obal do libovolného podporovaného formátu (MP3, FLAC…)."""
    from . import tags
    d = tags.read(src)
    tags.write(dst, d, cover=d.get("cover"))


def remaster_file(src, dst, reference=None, target_lufs=-14.0, ceiling_db=-0.5,
                  trim=True, bits=16, log=print, mp3_dst=None, eq=None):
    """Zpracuje jednu skladbu. dst je .flac nebo .mp3; mp3_dst = navíc kopie v MP3. Vrací slovník s výsledky."""
    import pyloudnorm as pyln
    x = load_audio(src)
    lead = tail = 0.0
    if trim:
        x, lead, tail = trim_silence(x)
    if len(x) < SR:
        raise ValueError("skladba je po oříznutí ticha kratší než 1 s")

    is_ref = reference and os.path.abspath(src) == os.path.abspath(reference)
    if reference and not is_ref:
        import matchering as mg
        mg.log(lambda *a: None)
        with tempfile.TemporaryDirectory() as td:
            tin, tout = os.path.join(td, "in.wav"), os.path.join(td, "out.wav")
            sf.write(tin, x, SR, subtype="FLOAT")
            mg.process(target=tin, reference=reference,
                       results=[mg.Result(tout, subtype="FLOAT", use_limiter=True, normalize=False)])
            y, sr = sf.read(tout, dtype="float32", always_2d=True)
            if sr != SR:
                from .audio_utils import resample
                y = resample(y, sr, SR)
    else:
        y = x
    if eq:   # ekvalizér: po přizpůsobení referenci, před nastavením hlasitosti (hlasitost i špička platí dál)
        from . import eq as _eq
        y = _eq.apply(y, SR, eq)

    meter = pyln.Meter(SR)
    src_loud = meter.integrated_loudness(x.astype(np.float64))     # původní hlasitost – pro porovnání před/po
    loud = meter.integrated_loudness(y.astype(np.float64))
    if target_lufs is not None and np.isfinite(loud):  # None = hlasitost neměnit; ticho nezesilovat
        y = (y * 10 ** ((target_lufs - loud) / 20)).astype(np.float32)
        loud = target_lufs
    pk = peak_db(y)
    limited = 0.0
    if pk > ceiling_db:
        # Bez limiteru: raději ztišit, než oříznout špičky (citlivá analogová technika).
        limited = pk - ceiling_db
        y *= 10 ** (-limited / 20)
        pk = ceiling_db
    from .audio_utils import write_mp3
    if dst.lower().endswith(".mp3"):
        write_mp3(dst, y)
        copy_tags_any(src, dst)
    else:
        write_flac(dst, y, bits)
        copy_tags(src, dst)
    if mp3_dst:
        write_mp3(mp3_dst, y)
        copy_tags_any(dst, mp3_dst)
    return dict(lufs=round(loud - limited, 1), peak=round(pk, 1), lead_trim=round(lead, 2),
                tail_trim=round(tail, 2), quieter_by=round(limited, 1), duration=len(y) / SR,
                matched=bool(reference and not is_ref), eq=bool(eq),
                src_lufs=round(src_loud, 1) if np.isfinite(src_loud) else None)
