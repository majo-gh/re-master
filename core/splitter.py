# SPDX-License-Identifier: GPL-3.0-or-later
"""Dělení nepřetržitého záznamu na skladby.

Vstupem jsou úseky zvuku (stereo float32, 44,1 kHz) a změny názvu skladby
(z titulku okna Spotify). Titulek se mění s malým zpožděním vůči zvuku,
proto se skutečný předěl hledá v okolí změny: nejbližší ticho, jinak
nejtišší místo. Tím se předchází „úlomkům“ další skladby na konci souboru,
které vznikají při dělení přesně podle času změny titulku.
"""
import numpy as np

from .audio_utils import SR


class TrackSplitter:
    def __init__(self, on_track, search_before=2.5, search_after=3.0,
                 silence_db=-60.0, pause_max_audio=1.0):
        """on_track(audio, title, partial) se zavolá pro každý dokončený úsek.
        title je None pro úseky, které nejsou hudbou (reklama apod.)."""
        self.on_track = on_track
        self.before = int(search_before * SR)
        self.after = int(search_after * SR)
        self.silence = 10 ** (silence_db / 20)
        self.pause_max_audio = int(pause_max_audio * SR)
        self.chunks = []
        self.buf_start = 0      # absolutní index prvního vzorku v bufferu
        self.pos = 0            # absolutní počet přijatých vzorků
        self.cur_title = None
        self.cur_start = 0
        self.cur_partial = False
        self.pending = []       # [(pozice, titulek)]
        self.started = False
        self.damaged = set()    # skladby, ve kterých chybí kus zvuku

    # ------------------------------------------------------------ vstupy
    def set_initial_title(self, title):
        """Titulek v okamžiku spuštění záznamu. Hraje-li už skladba,
        bude první úsek neúplný."""
        self.cur_title = title
        self.cur_partial = title is not None
        self.started = True

    def mark_partial(self, title):
        """V této skladbě chybí kus zvuku – až skončí, vydá se jako neúplná."""
        self.damaged.add(title)

    def title_changed(self, title):
        self.pending.append((self.pos, title))
        self._process()

    def feed(self, chunk):
        if len(chunk) == 0:
            return
        self.chunks.append(np.asarray(chunk, dtype=np.float32))
        self.pos += len(chunk)
        self._process()

    def finish(self, last_complete=False):
        """Ukončení záznamu: zpracuje vše, co jde, a vydá poslední úsek
        (pokud v něm ještě hrála skladba, je označen jako neúplný – ledaže
        last_complete říká, že skladba dohrála a záznam skončil až po ní)."""
        while self.pending:
            p, t = self.pending.pop(0)
            if t == self.cur_title:
                continue
            s = self._find_split(p, self.pos)
            self._emit(s, partial=self.cur_partial)
            self.cur_title, self.cur_start, self.cur_partial = t, s, False
        if self.pos > self.cur_start:
            self._emit(self.pos, partial=self.cur_partial if last_complete else self.cur_title is not None)
        self.cur_start = self.pos

    # ------------------------------------------------------------ logika
    def _slice(self, a, b):
        a = max(a, self.buf_start)
        b = min(b, self.pos)
        if b <= a:
            return np.zeros((0, 2), np.float32)
        data = np.concatenate(self.chunks) if len(self.chunks) > 1 else self.chunks[0]
        self.chunks = [data]
        return data[a - self.buf_start:b - self.buf_start]

    def _drop_before(self, s):
        if s <= self.buf_start:
            return
        data = np.concatenate(self.chunks) if len(self.chunks) > 1 else self.chunks[0]
        self.chunks = [data[s - self.buf_start:]]
        self.buf_start = s

    def _process(self):
        while self.pending:
            p, t = self.pending[0]
            if t == self.cur_title:
                self.pending.pop(0)
                continue
            # Přechod na „ne-hudbu“ může být pauza: hudba -> pauza -> stejná hudba.
            # Během pauzy nepřichází zvuk, takže pos skoro neroste.
            if t is None and self.cur_title is not None:
                if len(self.pending) >= 2:
                    p2, t2 = self.pending[1]
                    if t2 == self.cur_title and (p2 - p) <= self.pause_max_audio:
                        del self.pending[:2]
                        continue
                elif self.pos - p <= self.pause_max_audio + self.after:
                    return  # čekáme, co bude dál
            if self.pos < p + self.after:
                return
            s = self._find_split(p, self.pos)
            self._emit(s, partial=self.cur_partial)
            self.pending.pop(0)
            self.cur_title, self.cur_start, self.cur_partial = t, s, False
            self._drop_before(s)

    def _find_split(self, p, limit):
        lo = max(p - self.before, self.cur_start + 1, self.buf_start)
        hi = min(p + self.after, limit)
        if hi - lo < int(0.02 * SR):
            return min(max(p, self.cur_start), limit)
        seg = self._slice(lo, hi)
        mono = np.abs(seg).max(axis=1)
        h = int(0.01 * SR)
        n = len(mono) // h
        if n == 0:
            return min(max(p, self.cur_start), limit)
        frames = mono[:n * h].reshape(n, h).max(axis=1)
        quiet = frames < self.silence
        centers = lo + np.arange(n) * h + h // 2
        if quiet.any():
            # souvislé úseky ticha; vybereme ten nejblíž změně titulku
            runs, start = [], None
            for i, q in enumerate(quiet):
                if q and start is None:
                    start = i
                if not q and start is not None:
                    runs.append((start, i)); start = None
            if start is not None:
                runs.append((start, n))

            def dist(r):
                a, b = lo + r[0] * h, lo + r[1] * h
                return 0 if a <= p <= b else min(abs(a - p), abs(b - p))
            r = min(runs, key=dist)
            return int(lo + (r[0] + r[1]) * h // 2)
        # bez ticha (plynule navazující skladby): nejtišší místo, blíž změně je lepší
        lv = 20 * np.log10(frames + 1e-9)
        score = lv + 6.0 * np.abs(centers - p) / SR
        return int(lo + int(np.argmin(score)) * h)

    def _emit(self, end, partial):
        if end <= self.cur_start:
            return
        audio = self._slice(self.cur_start, end).copy()
        damaged = self.cur_title in self.damaged
        self.damaged.discard(self.cur_title)
        self.on_track(audio, self.cur_title, partial or damaged)
