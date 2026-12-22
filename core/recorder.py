# SPDX-License-Identifier: GPL-3.0-or-later
"""Záznam zvuku přehrávaného ve Windows (WASAPI loopback) s dělením na skladby.

Funguje stejně jako Audials: zachytává to, co Spotify nebo jiná aplikace právě
přehrává, v reálném čase. Nic nestahuje a neobchází ochranu obsahu.
"""
import os
import queue
import threading
import time

import numpy as np

from .i18n import tr, WARN

from .audio_utils import SR, write_audio, trim_silence, safe_filename, peak_db, fmt_time
from .splitter import TrackSplitter
from . import spotify_title

SILENCE_DB = -60.0      # tišší zvuk se pro automatické zastavení počítá jako ticho
NO_SOUND_DB = -90.0     # pod touto úrovní nepřichází z aplikace žádný zvuk


class Recorder:
    def __init__(self, out_dir, album="", year="", genre="", bits=16,
                 save_partial=False, min_length=30.0, start_number=1, source="spotify", app="", fmt=None,
                 log=print, on_level=None, on_levels=None, on_now_playing=None, on_recording=None, on_saved=None, on_progress=None,
                 stop_after_silence=0, on_silence_stop=None, auto_quiet=False, skip_dupes=False, skip_ads=False,
                 stop_other_artist=False, on_artist_stop=None):
        self.out_dir = out_dir
        self.album, self.year, self.genre = album, year, genre
        self.bits = bits
        self.save_partial = save_partial
        self.auto_quiet = auto_quiet    # přebuzenou skladbu (špičky nad 0 dBFS) před uložením ztišit
        self.skip_ads = skip_ads        # reklamy neukládat (jen ohlásit v protokolu)
        self.ads = 0; self.ads_time = 0.0; self._ad_since = None
        self.premium_tip = False        # doporučení Spotify Premium jen jednou za záznam
        self.skip_dupes = skip_dupes    # skladbu, která už je v cílové složce nahraná, znovu neukládat
        self.min_length = min_length
        self.number = start_number
        self.source = source
        self.app = app
        self.fmt = fmt or ("flac24" if bits == 24 else "flac16")
        self.capture = None
        from .crashlog import RecordingLog
        self.diag = RecordingLog()
        self._say = log
        self.on_level = on_level or (lambda d: None)
        self.on_levels = on_levels or (lambda left, right: None)   # špička levého a pravého kanálu (dBFS)
        self.on_now_playing = on_now_playing or (lambda s: None)
        self.on_recording = on_recording or (lambda s: None)     # název právě nahrávané skladby pro seznam
        self.on_saved = on_saved or (lambda path: None)
        self.on_progress = on_progress or (lambda frac: None)
        # automatické zastavení: po kolika sekundách souvislého ticha (0 = vypnuto)
        self.stop_after_silence = float(stop_after_silence or 0)
        self.on_silence_stop = on_silence_stop or (lambda: None)
        # zastavit, když začne skladba jiného interpreta než první nahrávaná (např. doporučené skladby po albu)
        self.stop_other_artist = stop_other_artist
        self.on_artist_stop = on_artist_stop or (lambda: None)
        self.first_artist = None
        self._artist_fired = False
        self._heard = False           # ticho se počítá až od prvního zvuku (záznam se spouští před Play)
        self._last_sound = 0.0
        self._silence_fired = False
        # hlídání, jestli z aplikace opravdu přichází zvuk (viz _watch_sound)
        self.pid = None
        self._sound_at = None         # kdy naposledy přišel zvuk ze současného procesu (None = ještě ne)
        self._title_at = 0.0          # kdy začala hrát současná skladba
        self._playing_since = None    # od kdy aplikace hlásí hrající skladbu
        self._blocks = 0
        self._life = threading.Lock()  # spuštění a zastavení se nesmí překrývat
        self.q = queue.Queue()
        self.stop_evt = threading.Event()
        self.threads = []
        self.saver_q = queue.Queue()
        self.titles = {}

    # ------------------------------------------------------------ zvuk
    def log(self, text):
        self.diag.add("protokol: " + text.removeprefix(WARN))
        self._say(text)

    def _app_exe(self):
        return "spotify.exe" if self.source == "spotify" else self.app

    def _app_name(self):
        if self.source == "spotify":
            return "Spotify"
        from .audio_apps import pretty
        return pretty(self.app)

    def _capture_from(self, pid):
        """Začne nahrávat zvuk procesu pid; předchozí zdroj zvuku zastaví."""
        from .process_loopback import ProcessLoopbackCapture
        cap = ProcessLoopbackCapture(pid, self.q.put, log=self.log)
        cap.start()
        old, self.capture = self.capture, cap
        self._sound_at = None
        self.pid = pid
        if old:
            old.stop()

    def _open_stream(self):
        if self.source in ("app", "spotify"):
            from .process_loopback import supported
            from .winproc import find_app
            spotify = self.source == "spotify"
            if not supported():
                raise RuntimeError(
                    tr("Záznam nelze spustit.\nZáznam jen z aplikace Spotify vyžaduje Windows 11. V nastavení programu zvolte zdroj zvuku <b>Veškeré zvuky z počítače</b>.\n\nPři záznamu pamatujte na to, že jsou v tomto případě nahrávány zvuky ze všech spuštěných aplikací.")
                    if spotify else
                    tr("Záznam nelze spustit.\nZáznam jen z vybrané aplikace vyžaduje Windows 11. V nastavení programu zvolte zdroj zvuku <b>Veškeré zvuky z počítače</b>.\n\nPři záznamu pamatujte na to, že jsou v tomto případě nahrávány zvuky ze všech spuštěných aplikací."))
            roots, _, info = find_app(self._app_exe())
            self.diag.add(info)
            name = self._app_name()
            if not roots:
                raise RuntimeError(tr("Záznam nelze spustit, protože aplikace Spotify neběží.\nNejdřív ji prosím spusťte.") if spotify
                                   else tr("Záznam nelze spustit, protože aplikace {name} neběží.\nNejdřív ji prosím spusťte.", name=name))
            self.dev_rate, self.dev_ch = 44100, 2
            self._capture_from(roots[0])
            self.log(tr("Nahrávám jen zvuk Spotify (proces {pid}). Ostatní zvuky se nenahrají.", pid=self.pid) if spotify
                     else tr("Nahrávám jen zvuk aplikace {name} (proces {pid}). Ostatní zvuky se nenahrají.", name=name, pid=self.pid))
            return
        import pyaudiowpatch as pyaudio
        self.pa = pyaudio.PyAudio()
        try:
            dev = self.pa.get_default_wasapi_loopback()
        except Exception:
            wasapi = self.pa.get_host_api_info_by_type(pyaudio.paWASAPI)
            spk = self.pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
            dev = next(d for d in self.pa.get_loopback_device_info_generator()
                       if spk["name"] in d["name"])
        self.dev_rate = int(dev["defaultSampleRate"])
        self.dev_ch = int(dev["maxInputChannels"])
        self.log(tr("Zaznamenávám z: {name} ({rate} Hz, {ch} kan.)", name=dev['name'], rate=self.dev_rate, ch=self.dev_ch))

        def callback(in_data, frame_count, time_info, status):
            self.q.put(np.frombuffer(in_data, dtype=np.float32).reshape(-1, self.dev_ch).copy())
            return (None, pyaudio.paContinue)

        self.stream = self.pa.open(format=pyaudio.paFloat32, channels=self.dev_ch,
                                   rate=self.dev_rate, input=True,
                                   input_device_index=dev["index"],
                                   frames_per_buffer=int(self.dev_rate * 0.02),
                                   stream_callback=callback)
        self.stream.start_stream()

    def start(self):
        with self._life:
            if self.stop_evt.is_set():         # zastaveno dřív, než se záznam stihl rozběhnout
                return
            try:
                self._start()
            except Exception as e:
                self.diag.add(f"záznam se nespustil: {e}")
                self.stop_evt.set()
                raise

    def _start(self):
        self.diag.add(f"zdroj: {self.source} {self.app}, složka: {self.out_dir}, formát: {self.fmt}, "
                      f"nejkratší skladba: {self.min_length} s, neúplné: {self.save_partial}, "
                      f"přeskočit nahrané: {self.skip_dupes}")
        os.makedirs(self.out_dir, exist_ok=True)
        self.splitter = TrackSplitter(self._on_track)
        now = self._now()
        if now is False:
            if self.source == "spotify":
                self.log(tr("Upozornění: Aplikace Spotify neběží. Spusťte ji prosím, jinak nebude známý název skladby."))
            else:
                self.log(tr("Upozornění: Přehrávající aplikace zatím neposílá do Windows název skladby. Spusťte přehrávání, jinak nebude známý název skladby."))
            now = None
        self._set_current(now)
        self._ad_change(now)
        self._other_artist(now)                # interpret první skladby – podle něj se pozná jiný interpret
        self.splitter.set_initial_title(self._key(now))
        if now and now != spotify_title.AD:
            self.log(tr("Skladba už hraje – první záznam bude neúplný. Pro celé skladby spusťte záznam před stiskem Play."))
        self.on_now_playing(self._label(now))
        self.on_recording(self._row(now))
        self._open_stream()
        work = [self._consume, self._watch_title, self._saver]
        if self.source in ("app", "spotify"):
            work.append(self._watch_sound)
        for fn in work:
            t = threading.Thread(target=fn, daemon=True)
            t.start()
            self.threads.append(t)

    def stop(self, complete=False):
        """complete=True: záznam skončil sám (po tichu), poslední skladba dohrála celá."""
        self.stop_evt.set()
        with self._life:
            self._stop(complete)

    def _stop(self, complete):
        if not self.threads:                   # záznam se vůbec nerozběhl
            return
        for t in self.threads[3:]:             # hlídání zvuku nesmí po zastavení otevřít nový zdroj
            t.join(timeout=15)
        try:
            if self.capture:
                self.capture.stop()
            else:
                self.stream.stop_stream(); self.stream.close(); self.pa.terminate()
        except Exception:
            pass
        for t in self.threads[:2]:
            t.join(timeout=5)
        self.splitter.finish(last_complete=complete)
        self.saver_q.put(None)
        self.threads[2].join(timeout=120)
        self._ad_change(None)
        if self.ads:
            self.log(tr("Přeskočeno reklam: {n} (celkem {dur}).", n=self.ads, dur=fmt_time(self.ads_time)))
        self.log(tr("Záznam ukončen."))

    # ------------------------------------------------------------ vlákna
    def _now(self):
        """(interpret, název) | None (pozastaveno) | False (není známo) podle zdroje záznamu."""
        if self.source == "spotify":
            return spotify_title.current_track()
        from .media_session import now_playing
        return now_playing(self.app if self.source == "app" else None)

    def _set_current(self, now):
        self._title_at = time.monotonic()
        playing = bool(now) and now != spotify_title.AD
        if not playing:
            self._playing_since = None
        elif self._playing_since is None:
            self._playing_since = time.monotonic()
        self.current = now

    def _watch_sound(self):
        """Hlídá, jestli z nahrávaného procesu přichází zvuk. Když aplikace hraje a zvuk nejde (nahrává se jiný
        její proces, nebo se mezitím znovu spustila), přejde na správný proces; když to nepomůže, upozorní."""
        from .winproc import find_app
        tried, checked, warned = {self.pid}, 0.0, False
        elsewhere = False                      # aplikace na tomto počítači nic nepřehrává (hraje na jiném zařízení)
        while not self.stop_evt.wait(0.5):
            since, sound, now = self._playing_since, self._sound_at, time.monotonic()
            if since is None:
                continue
            if sound is not None and now - max(sound, since) < 5:
                tried, warned, elsewhere = {self.pid}, False, False
                continue
            if elsewhere and now - self._title_at > 1.5:
                self.q.put(("partial", self._key(self.current)))         # začátek skladby se nenahrál
            if now - since < 1.5 or now - checked < (30 if warned else 3):
                continue
            checked = now
            try:
                roots, playing, info = find_app(self._app_exe())
                elsewhere = playing is not None and not playing and self.pid in roots
                if sound is not None and self.pid in roots and not elsewhere:
                    continue                   # aplikace hraje dál, jen je v hudbě ticho
                self.diag.add(f"z procesu {self.pid} nejde zvuk (bloků: {self._blocks}); {info}")
                if elsewhere:                  # nejspíš Spotify Connect: jiný proces tu nepomůže
                    if now - since >= 6 and not warned:
                        warned = True
                        self.log(WARN + self._no_sound_text())
                    continue
                late = now - since >= 6        # tak dlouhé ticho na začátku skladby už není obvyklé
                new = next((p for p in playing or [] if p not in tried), None)
                if new is None and (late or self.pid not in roots):
                    new = next((p for p in roots if p not in tried), None)
                if new is None and late and "znovu" not in tried and self.pid in roots:
                    tried.add("znovu")         # stejný proces, jen znovu otevřený zdroj zvuku
                    new = self.pid
                if new is not None and not self.stop_evt.is_set():
                    tried.add(new)
                    self._capture_from(new)
                    self.q.put(("partial", self._key(self.current)))        # začátek hrající skladby chybí
                    self.log(tr("Z aplikace {name} nepřicházel zvuk, záznam přešel na proces {pid}.",
                                name=self._app_name(), pid=new))
                    continue
            except Exception as e:  # noqa: BLE001
                self.diag.add(f"hledání zdroje zvuku selhalo: {e}")
            if now - since >= 12 and not warned:
                warned = True
                self.log(WARN + self._no_sound_text())

    def _no_sound_text(self):
        if self.source == "spotify":
            return tr("Ze Spotify nepřichází žádný zvuk, skladby se proto neuloží. Spotify musí hrát na tomto počítači: v části Připojit k zařízení vyberte Tenhle počítač. Zkontrolujte také, že Spotify není ztlumené a nemá zapnutý výhradní režim (Exclusive Mode).")
        return tr("Z aplikace {name} nepřichází žádný zvuk, skladby se proto neuloží. Zkontrolujte, že není ztlumená. Pokud to nepomůže, zvolte v Nastavení → Záznam zdroj zvuku Veškeré zvuky z počítače.", name=self._app_name())

    def _hint(self):
        return "spotify" if self.source == "spotify" else (self.app if self.source == "app" else None)

    def _key(self, now):
        if now == spotify_title.AD:
            if not self.premium_tip:
                self.premium_tip = True
                self.log(WARN + (tr("Ve Spotify hraje reklama – přerušuje album. Pro nahrávání bez reklam a v nejvyšší kvalitě zvuku doporučujeme Spotify Premium.")
                                 if self.source == "spotify" else
                                 tr("Hraje reklama – přerušuje album. Pro nahrávání bez reklam doporučujeme placený tarif přehrávací služby.")))
            if self.skip_ads:
                return None
            now = (tr("Reklama"), tr("Reklama"))
        if not now:
            return None
        k = f"{now[0]} - {now[1]}"
        self.titles[k] = now
        return k

    def _row(self, now):
        """Název právě nahrávané skladby do seznamu (jako název souboru); u reklamy a pauzy prázdný."""
        if not now or now == spotify_title.AD or len(now) < 2:
            return ""
        return f"{now[1]} - {now[0]}"

    def _label(self, now):
        if now == spotify_title.AD:
            return tr("Reklama – nenahrává se") if self.skip_ads else tr("Reklama")
        return f"{now[0]} – {now[1]}" if now else tr("(pozastaveno / nehraje hudba)")

    def _ad_change(self, now):
        """Začátek a konec reklamy: délku každé přeskočené reklamy zapíše do protokolu."""
        if not self.skip_ads:
            return
        if now == spotify_title.AD and self._ad_since is None:
            self._ad_since = time.monotonic()
        elif now != spotify_title.AD and self._ad_since is not None:
            dur = time.monotonic() - self._ad_since; self._ad_since = None
            self.ads += 1; self.ads_time += dur
            self.log(tr("Reklama přeskočena ({dur}) – do záznamu se nedostala.", dur=fmt_time(dur)))

    def _watch_title(self):
        from .media_session import track_progress
        last_prog = 0.0
        while not self.stop_evt.is_set():
            if time.monotonic() - last_prog > 0.5:  # průběh skladby pro animaci
                last_prog = time.monotonic()
                pr = track_progress(self._hint()) if self.current else None
                self.on_progress(pr[0] / pr[1] if pr else None)
            now = self._now()
            if now is False:
                now = None
            if now != self.current:
                self._ad_change(now)
                if self._other_artist(now):
                    # skladba jiného interpreta se už nenahrává – předchozí skladba skončila změnou názvu celá
                    self._set_current(None)
                    self.q.put(("title", None))
                    self.on_now_playing(self._label(now))
                    self.on_recording("")
                    self.on_artist_stop()
                    time.sleep(0.25)
                    continue
                self._set_current(now)
                self.diag.add(f"hraje: {now}")
                self.q.put(("title", self._key(now)))
                self.on_now_playing(self._label(now))
                self.on_recording(self._row(now))
            time.sleep(0.1 if self.source == "spotify" else 0.25)

    def _other_artist(self, now):
        """True, když má záznam skončit: hraje skladba jiného interpreta než první (jen jednou za záznam)."""
        if not now or now == spotify_title.AD or len(now) < 2 or not now[0]:
            return False
        artist = now[0].strip().casefold()
        if self.first_artist is None:
            self.first_artist = artist
            return False
        if not self.stop_other_artist or self._artist_fired or artist == self.first_artist:
            return False
        self._artist_fired = True
        self.log(tr("Další skladba je od jiného interpreta ({artist}) – záznam se zastavuje.", artist=now[0]))
        return True

    def _consume(self):
        import soxr
        rs = soxr.ResampleStream(self.dev_rate, SR, 2, dtype="float32", quality="VHQ") \
            if self.dev_rate != SR else None
        last_data = time.monotonic()
        while not self.stop_evt.is_set() or not self.q.empty():
            self._check_silence()
            try:
                item = self.q.get(timeout=0.05)
            except queue.Empty:
                # Ve WASAPI loopbacku nechodí při tichu žádná data. Když hraje
                # hudba (titulek je skladba), ticho doplníme, aby sedělo časování.
                gap = time.monotonic() - last_data
                if gap > 0.15 and self.current:
                    self.splitter.feed(np.zeros((int(0.05 * SR), 2), np.float32))
                continue
            if isinstance(item, tuple):
                if item[0] == "partial":
                    self.splitter.mark_partial(item[1])
                else:
                    self.splitter.title_changed(item[1])
                continue
            last_data = time.monotonic()
            x = item
            if x.shape[1] == 1:
                x = np.repeat(x, 2, axis=1)
            x = x[:, :2]
            if rs is not None:
                x = rs.resample_chunk(x)
            lv = peak_db(x)
            self.on_level(lv)
            self.on_levels(peak_db(x[:, 0]), peak_db(x[:, 1]))
            self._blocks += 1
            if lv > NO_SOUND_DB:
                self._sound_at = time.monotonic()
            if lv > SILENCE_DB:
                self._heard, self._last_sound = True, time.monotonic()
            if not self.current and lv < NO_SOUND_DB:
                continue  # pozastaveno: ticho nezaznamenávat (jinak by pauza rozdělila skladbu)
            self.splitter.feed(x)

    def _check_silence(self):
        """Po nastavené délce souvislého ticha požádá o zastavení záznamu (jen jednou).
        Ve WASAPI loopbacku při tichu nechodí žádná data, proto se měří čas od posledního zvuku."""
        if (self.stop_after_silence <= 0 or not self._heard or self._silence_fired
                or self.stop_evt.is_set()):
            return
        if time.monotonic() - self._last_sound >= self.stop_after_silence:
            self._silence_fired = True
            self.log(tr("Ticho trvá {s} s – záznam se zastavuje.", s=f"{self.stop_after_silence:.0f}"))
            self.on_silence_stop()

    # ------------------------------------------------------------ ukládání
    def _on_track(self, audio, key, partial):
        self.saver_q.put((audio, key, partial))

    def _saver(self):
        while True:
            item = self.saver_q.get()
            if item is None:
                break
            audio, key, partial = item
            try:
                self._save(audio, key, partial)
            except Exception as e:
                self.log(WARN + tr("Chyba při ukládání: {e}", e=e))

    def _already(self, title, artist):
        """Název souboru, pod kterým je stejná skladba (název + interpret) už v cílové složce, jinak None.
        Číslo stopy na začátku názvu a velikost písmen se neberou v úvahu."""
        import re
        want = safe_filename(f"{title} - {artist}").casefold()
        try:
            names = os.listdir(self.out_dir)
        except OSError:
            return None
        for f in sorted(names):
            stem, ext = os.path.splitext(f)
            if ext.lower() in (".flac", ".mp3") and re.sub(r"^\d+\.\s*", "", stem).casefold() == want:
                return f
        return None

    def _save(self, audio, key, partial):
        if key is None:
            return  # reklama / ticho mezi skladbami
        artist, title = self.titles.get(key, ("", key))
        y, _, _ = trim_silence(audio)
        dur = len(y) / SR
        self.diag.add(f"konec skladby {key}: {len(audio) / SR:.1f} s, bez ticha {dur:.1f} s, "
                      f"špička {peak_db(audio):.1f} dBFS, neúplná: {partial}")
        if dur == 0:
            self.log(WARN + tr("Skladba „{title}“ se neuložila – nepřišel z ní žádný zvuk.", title=title))
            return
        if partial and not self.save_partial:
            self.log(tr("Vynechávám neúplnou skladbu: {title} ({dur} s)", title=title, dur=f"{dur:.0f}"))
            return
        if dur < self.min_length:
            self.log(tr("Vynechávám krátký úsek ({dur} s): {title}", dur=f"{dur:.1f}", title=title))
            return
        same = self._already(title, artist)
        if same:
            if self.skip_dupes:
                self.log(WARN + tr("Přeskakuji „{title}“ – už je nahraná jako {file}.", title=title, file=same))
                return
            self.log(WARN + tr("Pozor: „{title}“ už je nahraná jako {file} – ukládám znovu.", title=title, file=same))
        # přebuzení: zachycený zvuk je s plovoucí čárkou, takže špičky nad 0 dBFS se dají zachránit
        # rovnoměrným ztišením celé skladby (jinak by se při uložení uřízly)
        pk = float(np.abs(y).max()) if len(y) else 0.0
        if pk > 1.0:
            from . import i18n
            over = f"{20 * np.log10(pk):.1f}"
            if i18n.LANG != "en":
                over = over.replace(".", ",")
            if self.auto_quiet:
                y = y * (10 ** (-0.1 / 20) / pk)
                self.log(WARN + tr("Skladba „{title}“ byla přebuzená o {db} dB – automaticky ztišena, bez zkreslení.",
                            title=title, db=over))
            else:
                self.log(WARN + tr("Skladba „{title}“ je přebuzená o {db} dB – špičky nad 0 dBFS se při uložení uříznou.",
                            title=title, db=over))
        name = safe_filename(f"{self.number:02d}. {title} - {artist}" if self.number else f"{title} - {artist}")
        path = os.path.join(self.out_dir, name + (".mp3" if self.fmt == "mp3" else ".flac"))
        write_audio(path, y, self.fmt)
        from . import tags
        tags.write(path, dict(title=title, artist=artist, albumartist=artist, tracknumber=self.number or None,
                              album=self.album, date=self.year, genre=self.genre))
        if self.number:
            self.number += 1
        self.log(tr("Uloženo: {name} ({dur})", name=os.path.basename(path), dur=fmt_time(dur)))
        self.on_saved(path)
