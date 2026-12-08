"""Jednoduchý překlad rozhraní (čeština = zdrojový jazyk, angličtina = překlad)."""

LANG = "cs"


def set_lang(lang):
    global LANG
    LANG = lang if lang in ("cs", "en") else "cs"


def tr(text, **kw):
    s = EN.get(text, text) if LANG == "en" else text
    return s.format(**kw) if kw else s


EN = {
    # obecné
    "CHYBA: {e}": "ERROR: {e}",
    "záznam": "recording", "remastering": "remastering", "vypálení": "burning",
    "Záznam": "Recording", "Remastering": "Remastering", "Vypalování": "Burning",
    "Nastavení": "Settings", "Tmavý režim": "Dark mode", "Jazyk": "Language",
    "O aplikaci": "About", "Čeština": "Czech", "English": "English",
    "Jazyk nelze změnit během záznamu. Nejdřív záznam zastavte.":
        "The language can't be changed while recording. Stop the recording first.",
    "Přidat soubory…": "Add files…", "Přidat složku…": "Add folder…",
    "Vyprázdnit": "Clear", "Skladby": "Tracks", "Složka se skladbami": "Folder with tracks",
    "Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)": "Audio (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)",
    # záznam
    "Cílová složka:": "Output folder:", "Cílová složka": "Output folder",
    "Album (tag):": "Album (tag):", "Rok:": "Year:", "Žánr (tag):": "Genre (tag):",
    "Číslovat od:": "Number from:", "Nejkratší skladba:": "Shortest track:",
    "Formát FLAC:": "FLAC format:", "Zdroj zvuku:": "Audio source:",
    "Jen Spotify – jiné zvuky se nenahrají (Windows 11)": "Spotify only – no other sounds are recorded (Windows 11)",
    "Vše, co hraje v počítači": "Everything playing on the computer",
    "Záznam jedné aplikace vyžaduje Windows 11 (build 20348 nebo novější).":
        "Recording a single app requires Windows 11 (build 20348 or later).",
    "Ukládat i neúplné skladby (záznam spuštěn uprostřed / zastaven před koncem)":
        "Also save incomplete tracks (recording started mid-track / stopped before the end)",
    "Nehraje": "Not playing", "● Začít nahrávat": "● Start recording", "■ Zastavit": "■ Stop",
    "Postup: ve Spotify vypněte Prolínání skladeb, Automix a Normalizaci hlasitosti, "
    "kvalitu nastavte na Velmi vysoká. Hlasitost Spotify i Windows na 100 %. "
    "Klikněte na Začít nahrávat, pak ve Spotify spusťte album od první skladby. "
    "Se zdrojem „Jen Spotify“ se nenahraje nic jiného (video, upozornění). "
    "Se zdrojem „Vše, co hraje“ během záznamu nepouštějte jiné zvuky.":
        "How to: in Spotify turn off Crossfade, Automix and Normalize volume and set quality to "
        "Very high. Set Spotify and Windows volume to 100 %. Click Start recording, then play the "
        "album in Spotify from the first track. With the “Spotify only” source nothing else is "
        "recorded (videos, notifications). With “Everything playing” don't play other sounds while recording.",
    "Záznam nelze spustit:\n{e}": "Recording can't start:\n{e}",
    "Nahrávám: {now}   ·   uloženo skladeb: {n}": "Recording: {now}   ·   tracks saved: {n}",
    "Ukládám poslední skladbu…": "Saving the last track…",
    "Záznam ukončen – uloženo skladeb: {n}": "Recording finished – tracks saved: {n}",
    "(pozastaveno / nehraje hudba)": "(paused / no music playing)",
    "Připraveno k záznamu": "Ready to record",
    # remaster
    "Odebrat vybrané": "Remove selected", "Použít vybranou ze seznamu": "Use selected from list",
    "Referenční skladba:": "Reference track:", "Referenční skladba": "Reference track",
    "Přizpůsobit zvuk (ekvalizaci, šířku sterea) referenci":
        "Match the sound (EQ, stereo width) to the reference",
    "Společná hlasitost:": "Common loudness:",
    "CD-TEXT": "CD-TEXT", "Album:": "Album:", "Interpret:": "Artist:",
    "CD-TEXT bez diakritiky": "CD-TEXT without accents",
    "Ukládat i neúplné skladby": "Also save incomplete tracks",
    "HELP_ASCII": "HELP_ASCII", "HELP_PARTIAL": "HELP_PARTIAL",
    "Max. špička:": "Max. peak:",
    "Oříznout ticho na začátku a konci": "Trim silence at start and end",
    "Výstup:": "Output:", "Výstupní složka:": "Output folder:", "Výstupní složka": "Output folder",
    "Remasterovat": "Remaster",
    "Zpracovávám {i}/{n}: {name} (zbývá {left})": "Processing {i}/{n}: {name} ({left} left)",
    "Hotovo: {n} skladeb": "Done: {n} tracks",
    "Přidejte skladby a vyberte výstupní složku.": "Add tracks and choose an output folder.",
    "Vyberte referenční skladbu (nebo vypněte přizpůsobení zvuku).": "Choose a reference track (or turn off sound matching).",
    "{name}: {lufs} LUFS, špička {peak} dBFS, ticho −{lead} s / −{tail} s":
        "{name}: {lufs} LUFS, peak {peak} dBFS, silence −{lead} s / −{tail} s",
    " – ztišeno o {db} dB kvůli špičkám": " – lowered by {db} dB because of peaks",
    "{name}: CHYBA – {e}": "{name}: ERROR – {e}",
    "Připraveno k remasteru": "Ready to remaster",
    # CD
    "Název": "Title", "Interpret": "Artist", "Délka": "Length", "Mezera před (s)": "Gap before (s)",
    "Soubor": "File", "Album (CD-TEXT):": "Album (CD-TEXT):", "Interpret (CD-TEXT):": "Artist (CD-TEXT):",
    "▲ Nahoru": "▲ Up", "▼ Dolů": "▼ Down", "Odebrat": "Remove",
    "Mezera pro všechny:": "Gap for all:", "Nastavit všem": "Apply to all",
    "CD-TEXT bez diakritiky (doporučeno – většina přehrávačů umí jen ASCII)":
        "CD-TEXT without accents (recommended – most players only support ASCII)",
    "(mechanika nenalezena)": "(no drive found)", "Mechanika:": "Drive:", "Rychlost:": "Speed:",
    "Po vypálení zkontrolovat": "Verify after burning", "Pracovní složka:": "Work folder:",
    "Pracovní složka pro obraz CD": "Work folder for the CD image",
    "Jen připravit obraz (CUE + WAV)": "Only prepare image (CUE + WAV)", "💿 Vypálit CD": "💿 Burn CD",
    "Skladeb: {n}   Celkem: {t} z 79:57": "Tracks: {n}   Total: {t} of 79:57",
    "   ⚠ Nevejde se na 80min CD!": "   ⚠ Doesn't fit on an 80-min CD!",
    "Připravuji stopu {i}/{n}: {name} (zbývá {left})": "Preparing track {i}/{n}: {name} ({left} left)",
    "Skladby se nevejdou na CD (max. 79:57).": "The tracks don't fit on a CD (max. 79:57).",
    "K vypálení je potřeba vypalovací mechanika a vybraný vypalovací program. "
    "Obraz CD můžete připravit i bez něj.":
        "Burning needs a CD writer and the selected burning program. "
        "You can prepare the CD image without it.",
    "Vložte prázdné CD-R. Vypalování probíhá v okně ImgBurn.": "Insert a blank CD-R. Burning runs in the ImgBurn window.",
    "Vypaluji CD v programu ImgBurn…": "Burning the CD in ImgBurn…",
    "Hotovo – vložte další prázdné CD-R": "Done – insert another blank CD-R",
    "Vložte prázdné CD-R": "Insert a blank CD-R",
    "Záznam stále běží. Zastavit a uložit?": "Recording is still running. Stop and save?",
    # O aplikaci
    "Verze {v}": "Version {v}",
    "Záznam ze streamovacích služeb, remastering podle referenční skladby a vypalování audio CD s CD-TEXTem.":
        "Recording from streaming services, remastering to a reference track and burning audio CDs with CD-TEXT.",
    "Použité technologie a licence": "Technologies and licenses",
    "Technologie": "Technology", "Účel": "Purpose", "Licence": "License",
    "programovací jazyk": "programming language", "uživatelské rozhraní": "user interface",
    "výpočty se zvukem": "audio math", "čtení a zápis FLAC/WAV": "FLAC/WAV reading and writing",
    "převzorkování": "resampling", "remastering podle reference": "reference mastering",
    "měření hlasitosti (EBU R128)": "loudness metering (EBU R128)", "tagy a obaly": "tags and cover art",
    "zjištění procesu Spotify": "finding the Spotify process", "záznam zvuku systému (WASAPI)": "system audio capture (WASAPI)",
    "záznam zvuku jedné aplikace": "single-app audio capture", "vypalování CD (externí program)": "CD burning (external program)",
    "Windows Application Loopback API": "Windows Application Loopback API",
    "Celá aplikace se šíří pod licencí GNU GPL v3, protože používá Matchering (GPL-3.0), mutagen a cdrdao (GPL-2.0+). Zdrojové kódy jsou ve složce source v instalaci.":
        "The application as a whole is distributed under the GNU GPL v3 because it uses Matchering (GPL-3.0), mutagen and cdrdao (GPL-2.0+). Source code is in the source folder of the installation.",
    "Záznam ze streamovacích služeb je určen jen pro soukromou potřebu. Podmínky služeb nahrávání obvykle nepovolují.":
        "Recording from streaming services is for private use only. Service terms usually don't allow recording.",
    "Zavřít": "Close",
    "vypalování CD s CD-TEXTem": "CD burning with CD-TEXT",
    "běhové prostředí pro cdrdao": "runtime for cdrdao", "instalátor": "installer",
    "vypalování CD (volitelný externí program)": "CD burning (optional external program)",
    "Vestavěný (cdrdao) – CD-TEXT, libovolné mezery": "Built-in (cdrdao) – CD-TEXT, any gaps",
    "ImgBurn (externí program)": "ImgBurn (external program)",
    "Vypalovat pomocí:": "Burn with:",
    "Po vypálení zkontrolovat (ImgBurn)": "Verify after burning (ImgBurn)",
    "Jen zkušební vypálení – laser nezapisuje (cdrdao)": "Test run only – laser doesn't write (cdrdao)",
    "Vypaluji CD…": "Burning the CD…", "Vypaluji CD – {p} %": "Burning the CD – {p} %",
    "Vypaluji CD pomocí cdrdao…": "Burning the CD with cdrdao…",
    "Vestavěný vypalovací modul cdrdao nebyl nalezen.": "The built-in cdrdao burning module wasn't found.",
    "Spouštím cdrdao: {cmd}": "Starting cdrdao: {cmd}",
    "cdrdao skončil s chybou (kód {code}).": "cdrdao finished with an error (code {code}).",
    # recorder (protokol)
    "Zaznamenávám z: {name} ({rate} Hz, {ch} kan.)": "Recording from: {name} ({rate} Hz, {ch} ch.)",
    "Záznam jen ze Spotify vyžaduje Windows 11. Zvolte zdroj „Vše, co hraje v počítači“.":
        "Spotify-only recording requires Windows 11. Choose the “Everything playing on the computer” source.",
    "Spotify neběží. Nejdřív spusťte aplikaci Spotify.": "Spotify isn't running. Start the Spotify app first.",
    "Nahrávám jen zvuk Spotify (proces {pid}). Ostatní zvuky se nenahrají.":
        "Recording Spotify audio only (process {pid}). Other sounds won't be recorded.",
    "Upozornění: Spotify neběží. Spusťte ho, jinak nebude známý název skladby.":
        "Warning: Spotify isn't running. Start it, otherwise track names will be unknown.",
    "Skladba už hraje – první záznam bude neúplný. Pro celé skladby spusťte záznam před stiskem Play.":
        "A track is already playing – the first recording will be incomplete. For full tracks start recording before pressing Play.",
    "Záznam ukončen.": "Recording stopped.",
    "Chyba při ukládání: {e}": "Error while saving: {e}",
    "Vynechávám neúplnou skladbu: {title} ({dur} s)": "Skipping incomplete track: {title} ({dur} s)",
    "Vynechávám krátký úsek ({dur} s): {title}": "Skipping short segment ({dur} s): {title}",
    "Uloženo: {name} ({dur})": "Saved: {name} ({dur})",
    "Záznam jen ze Spotify: {rate} Hz, {fmt}": "Spotify-only recording: {rate} Hz, {fmt}",
    "Chyba záznamu aplikace: {e}": "App capture error: {e}",
    # cdburn (protokol)
    "Obraz CD připraven: {cue}": "CD image ready: {cue}",
    "ImgBurn není nainstalovaný (https://www.imgburn.com).": "ImgBurn isn't installed (https://www.imgburn.com).",
    "Spouštím ImgBurn: {cmd}": "Starting ImgBurn: {cmd}",
    "Vypáleno bez chyb.": "Burned without errors.",
    "Vypalování nezačalo (mechanika není připravena?).": "Burning didn't start (drive not ready?).",
    "Vypalování selhalo.": "Burning failed.", "Kontrola (verify) selhala.": "Verification failed.",
    "ImgBurn skončil s kódem {code}.": "ImgBurn exited with code {code}.",
}


HELP = {
    "cs": {
        "ascii": "Doporučujeme nechat zapnuté.\n\nCD-TEXT podle normy spolehlivě podporuje jen znaky bez "
                 "diakritiky (ASCII). Většina CD přehrávačů a autorádií by české znaky jako č, ř, ž zobrazila "
                 "chybně nebo vůbec.\n\nNázvy se na CD zapíší bez háčků a čárek, např. „Druha tvar“. "
                 "Vaše soubory ani jejich tagy se nemění.",
        "partial": "Doporučujeme nechat vypnuté.\n\nNeúplná skladba vznikne, když záznam spustíte, až skladba "
                   "hraje, nebo ho zastavíte před jejím koncem. Takové skladby se standardně neukládají, aby se "
                   "vám na CD nedostaly useknuté písně.\n\nZapněte, jen pokud chcete zachovat i část skladby.",
    },
    "en": {
        "ascii": "We recommend keeping this on.\n\nBy the standard, CD-TEXT reliably supports only characters "
                 "without accents (ASCII). Most CD players and car stereos would show accented letters wrongly "
                 "or not at all.\n\nTitles are written to the CD without accents, e.g. “Druha tvar”. "
                 "Your files and their tags aren't changed.",
        "partial": "We recommend keeping this off.\n\nA track is incomplete when you start recording while it's "
                   "already playing or stop before it ends. Such tracks aren't saved by default so cut-off "
                   "songs don't end up on your CD.\n\nTurn it on only if you want to keep part of a track.",
    },
}


def help_text(key):
    return HELP["en" if LANG == "en" else "cs"][key]
