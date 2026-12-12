"""Jednoduchý překlad rozhraní (čeština = zdrojový jazyk, angličtina = překlad)."""

LANG = "cs"


LANGS = (("cs", "Čeština"), ("en", "English"), ("sk", "Slovenčina"), ("de", "Deutsch"), ("pl", "Polski"))
_EXTRA = {}          # sk / de / pl – načtou se až při výběru jazyka


WARN = "\x01"      # značka na začátku zprávy protokolu: zobrazí se oranžově jako varování

def _table(lang):
    if lang not in _EXTRA:
        import importlib
        _EXTRA[lang] = importlib.import_module(f"core.lang.{lang}")
    return _EXTRA[lang]


def set_lang(lang):
    global LANG
    LANG = lang if lang in dict(LANGS) else "cs"


def tr(text, **kw):
    if LANG == "cs":
        s = text
    elif LANG == "en":
        s = EN.get(text, text)
    else:
        # chybějící překlad: slovenština spadne do češtiny, ostatní do angličtiny
        s = _table(LANG).T.get(text) or (text if LANG == "sk" else EN.get(text, text))
    return s.format(**kw) if kw else s


EN = {
    # tagy
    "Tagy": "Tags", "Album": "Album", "Interpret alba:": "Album artist:",
    "Žánr:": "Genre:", "Přejmenovat soubory podle tagů (01. Název skladby)": "Rename files by tags (01. Track title)",
    "Obal…": "Cover…", "Odebrat obal": "Remove cover", "bez obalu": "no cover", "Obal alba": "Album cover",
    "Obrázky (*.jpg *.jpeg *.png)": "Images (*.jpg *.jpeg *.png)", "Zvuk (*.flac *.mp3 *.m4a *.ogg)": "Audio (*.flac *.mp3 *.m4a *.ogg)",
    "Číslo": "Number",
    "Očíslovat dle pořadí": "Number by order", "Uložit tagy": "Save tags", "Přidejte skladby.": "Add some tracks.",
    "{name}: formát WAV tagy nepodporuje – přeskočeno": "{name}: the WAV format doesn't support tags – skipped",
    "Ukládám tagy {i}/{n}: {name}": "Saving tags {i}/{n}: {name}",
    "Tagy uloženy: {ok} z {n} skladeb": "Tags saved: {ok} of {n} tracks",
    "Skladby jsou připravené na záložce Vypalování.": "The tracks are ready on the Burning tab.",
    "Připraveno k úpravě tagů": "Ready to edit tags",
    "Záložky": "Tabs", "Zobrazení:": "Layout:",
    "Zobrazení záložek:": "Tabs:", "Vodorovně": "Horizontal", "Svisle": "Vertical", "Jen ikony": "Icons only",
    "Nezobrazovat protokoly": "Hide logs",
    "Pracovní složka pro přípravu souborů k vypálení": "Working folder for preparing files to burn",
    "Sem se před vypálením dočasně ukládají připravené soubory (obraz CD nebo MP3). Potřebuje volné místo zhruba jako obsah disku.": "Prepared files (CD image or MP3s) are stored here temporarily before burning. It needs about as much free space as the disc content.",
    "Načítám médium v mechanice {d}…": "Loading the disc in drive {d}…", "Disk v mechanice {d} je vložen obráceně.": "The disc in drive {d} is inserted upside down.",
    "Přerušit zápis": "Abort writing", "Přerušit zkušební zápis?": "Abort the test write?",
    "Přerušit zápis? Rozpracované médium CD-R/DVD±R bude nejspíš nepoužitelné.": "Abort writing? The partly written CD-R/DVD±R will most likely be unusable.",
    "Zápis přerušen uživatelem.": "Writing aborted by the user.", "Zápis přerušen": "Writing aborted", "Zápis byl přerušen.": "Writing was aborted.",
    "Kam uložit připravené soubory": "Where to save the prepared files",
    "vypaluje vestavěný modul (CDRDAO)": "burned by the built-in module (CDRDAO)", "vypaluje ImgBurn": "burned by ImgBurn",
    "vypaluje Windows (IMAPI2)": "burned by Windows (IMAPI2)",
    "Pořadí skladeb změníte přetažením myší.": "Drag tracks with the mouse to change their order.",
    "Barva:": "Color:", "Zelená": "Green", "Oranžová": "Orange", "Modrá": "Blue", "Fialová": "Purple", "Hnědá": "Brown", "Lososová": "Salmon",
    "Zkontrolovat ticho": "Check silence", "Kontroluji ticho {i}/{n}: {name}": "Checking silence {i}/{n}: {name}", "Zastavit přehrávání": "Stop playback", "Přehrát": "Play",
    "Vyberte v seznamu skladbu, kterou chcete přehrát.": "Select the track you want to play.",
    "Skladbu nelze přehrát: {e}": "Can't play the track: {e}", "Přehrávám: {name}": "Playing: {name}",
    "na začátku {s} s": "{s} s at the start", "na konci {s} s": "{s} s at the end", "Ticho {where}": "Silence {where}",
    "Začátek i konec bez zbytečného ticha.": "No extra silence at the start or end.",
    "Kontrola ticha: {bad} z {n} skladeb má delší ticho – při remasteringu ho odstraní volba Automaticky oříznout ticho.": "Silence check: {bad} of {n} tracks have longer silence – the Trim silence automatically option removes it while remastering.",
    "Kontrola ticha: všech {n} skladeb je v pořádku.": "Silence check: all {n} tracks are fine.",
    "Pamatovat si přidané soubory v záložkách": "Remember the files added to the tabs",
    "Podpořit autora…": "Support the author…", "Podpořit autora": "Support the author",
    "Zvětšit protokol": "Enlarge log", "Zmenšit protokol na 3 řádky": "Shrink log to 3 lines",
    "Při zavření minimalizovat do oznamovací oblasti": "Minimize to the notification area on close",
    "Otevřít Re-Master": "Open Re-Master", "Ukončit": "Quit", "Nic neprobíhá": "Idle",
    "Program běží dál v oznamovací oblasti. Ukončíte ho pravým tlačítkem na ikoně.": "The program keeps running in the notification area. Right-click the icon to quit it.",
    "Velikost písmen:": "Letter case:", "Velké první písmeno": "Sentence case", "Velká Písmena Slov": "Title Case",
    "malá písmena": "lower case", "VELKÁ PÍSMENA": "UPPER CASE",
    "Skladby zaberou {mb} MB z {cap} MB volného místa na {name} ({pct} %)": "The tracks take {mb} MB of {cap} MB free on the {name} ({pct} %)",
    "Skladby zaberou {t} z {cap} volného místa na {name} ({pct} %)": "The tracks take {t} of {cap} free on the {name} ({pct} %)",
    '<b>Jen aplikace Spotify</b> - nahrává se pouze zvuk z aplikace Spotify, ostatní zvuky z počítače a ostatních aplikací se do záznamu nedostanou. Názvy skladeb se čtou přímo z aplikace Spotify.': "<b>Spotify app only</b> - only the Spotify app is recorded, other computer sounds and apps don't get into the recording. Track titles are read directly from Spotify.",
    '<b>Jen vybraná aplikace</b> - nahrává se pouze zvuk z vybrané aplikace (např. Deezer, Apple Music, Tidal nebo webový prohlížeč), ostatní zvuky z počítače se do záznamu nedostanou.': "<b>Selected app only</b> - only the selected app is recorded (e.g. Deezer, Apple Music, Tidal or a web browser), other computer sounds don't get into the recording.",
    'Aplikace {name} neběží. Nejdřív ji spusťte.': "{name} isn't running. Start it first.",
    'Aplikace:': 'App:',
    'Bez alba': 'No album',
    'Disk v mechanice {d} už obsahuje data. Vložte prázdné CD-R nebo DVD±R.': 'The disc in drive {d} already contains data. Insert a blank CD-R or DVD±R.',
    'Jen vybraná aplikace': 'Selected app only',
    'MP3 disk vypálen bez chyb – vložte další prázdný disk': 'MP3 disc burned without errors – insert another blank disc',
    'MP3 soubory připraveny ({mb} MB): {path}': 'MP3 files ready ({mb} MB): {path}',
    'Mechanika vrátila chybu: {e}': 'The drive reported an error: {e}',
    'Nahrávám jen zvuk aplikace {name} (proces {pid}). Ostatní zvuky se nenahrají.': "Recording only {name} (process {pid}). Other sounds won't be recorded.",
    'Obnoví seznam aplikací pro záznam.': 'Refresh the app list',
    'Převádím do MP3 {i}/{n}: {name}': 'Converting to MP3 {i}/{n}: {name}',
    'Připraveno: {name}': 'Ready: {name}',
    'Různí interpreti': 'Various artists',
    'Sestavuji souborový systém disku…': 'Building the disc file system…',
    'Skladby zaberou asi {mb} MB, ale na vložený disk se vejde jen {cap} MB. Odeberte některé skladby, snižte kvalitu MP3, nebo použijte DVD.': 'The tracks take about {mb} MB, but only {cap} MB fit on the inserted disc. Remove some tracks, lower the MP3 quality or use a DVD.',
    'Spusťte přehrávání v aplikaci, ze které chcete nahrávat, a seznam obnovte.': 'Start playback in the app you want to record from and refresh the list.',
    'U voleb <b>Jen vybraná aplikace</b> a <b>Veškeré zvuky z počítače</b> přebírá Re-Master názvy skladeb a rozdělení záznamu na skladby z informací, které přehrávající aplikace posílá do Windows (stejné, jaké vidíte u ovládání hlasitosti).': 'With <b>Selected app only</b> and <b>All sounds from the computer</b>, Re-Master takes track titles and splitting from the information the playing app sends to Windows (the same you see by the volume control).',
    'Upozornění: Přehrávající aplikace zatím neposílá do Windows název skladby. Spusťte přehrávání, jinak nebude známý název skladby.': "Note: the playing app isn't sending a track title to Windows yet. Start playback, otherwise the track title won't be known.",
    'V mechanice {d} je prázdné {m} – {mb} MB volného místa': 'Drive {d} has a blank {m} – {mb} MB free',
    'V mechanice {d} je {m} – pro MP3 disk vložte prázdné CD-R nebo DVD±R.': 'Drive {d} has a {m} – for an MP3 disc insert a blank CD-R or DVD±R.',
    'V mechanice {d} je {m}. MP3 disk lze vypálit na CD-R/RW, DVD±R/RW nebo BD-R/RE.': 'Drive {d} has a {m}. An MP3 disc can be burned to CD-R/RW, DVD±R/RW or BD-R/RE.',
    'V mechanice {d} není disk. Vložte prázdné CD-R nebo DVD±R a spusťte vypalování znovu.': "There's no disc in drive {d}. Insert a blank CD-R or DVD±R and start burning again.",
    'Vložte prázdné CD-R nebo DVD±R do mechaniky {d}.': 'Insert a blank CD-R or DVD±R into drive {d}.',
    'Vložte prázdné CD-R nebo DVD±R.': 'Insert a blank CD-R or DVD±R.',
    'Volby <b>Jen aplikace Spotify</b> a <b>Jen vybraná aplikace</b> jsou dostupné pouze pro operační systém Windows 11.': 'The <b>Spotify app only</b> and <b>Selected app only</b> options are available on Windows 11 only.',
    'Vypalovací mechanika {d} nebyla nalezena.': "Burner {d} wasn't found.",
    'Vypaluji MP3 disk…': 'Burning MP3 disc…',
    'Vypaluji – průběh hlásí mechanika až na konci, vyčkejte prosím…': 'Burning – the drive reports progress only at the end, please wait…',
    'Záznam jen z vybrané aplikace vyžaduje Windows 11. Zvolte zdroj „Veškeré zvuky z počítače“.': 'Recording a single app requires Windows 11. Choose the “All sounds from the computer” source.',
    '{name} (právě nehraje)': '{name} (not playing now)',
    "Přejmenovat soubory podle tagů:": "Rename files by tags:", "Vložit tag": "Insert tag",
    "<číslo>. <název>": "<number>. <title>", "číslo": "number", "název": "title", "interpret": "artist",
    "album": "album", "interpret alba": "album artist", "rok": "year", "žánr": "genre",
    "Soubory si ponechají své názvy.": "Files keep their names.", "Ukázka: {name}": "Example: {name}",
    "Název skladby": "Track title",
    "Hromadné úpravy": "Bulk edit", "beze změny": "unchanged", "Použít na vybrané": "Apply to selected",
    "Použít na vše": "Apply to all", "Obal odebrat": "Remove cover", "Rok": "Year", "Žánr": "Genre", "Obal": "Cover",
    "Vyberte v seznamu skladby, kterým chcete tagy změnit.": "Select the tracks whose tags you want to change.",
    "Hromadná úprava použita na {n} skladeb – změny se zapíšou po uložení tagů.": "Bulk edit applied to {n} tracks – the changes are written when you save the tags.",
    "obal se změní": "cover will change", "obal se odebere": "cover will be removed",
    "Formát:": "Format:", "Audio CD": "Audio CD", "MP3 disk (CD nebo DVD)": "MP3 disc (CD or DVD)", "Typ média:": "Media type:",
    "MP3 disk": "MP3 disc", "např. Hudba do auta": "e.g. Car music", "Název disku:": "Disc name:", "Kvalita MP3:": "MP3 quality:",
    "Ukládat do složek podle alb (Interpret – Album)": "Save into folders by album (Artist – Album)",
    "Jen připravit soubory (MP3)": "Prepare files only (MP3)", "Vypálit MP3 disk": "Burn MP3 disc",
    "Skladeb: {n}   Celkem: {t} · {mb} MB z {cap} MB ({name})": "Tracks: {n}   Total: {t} · {mb} MB of {cap} MB ({name})",
    "   ⚠ Nevejde se na disk!": "   ⚠ Doesn't fit on the disc!",
    "Skrýt záhlaví s animací": "Hide the animated header",
    "Přidávat zpracované soubory do dalších záložek": "Add processed files to the next tabs",
    "Smazat tagy…": "Delete tags…", "Smazat tagy": "Delete tags",
    "Smazat všechny tagy a obal ze všech {n} skladeb v seznamu?": "Delete all tags and the cover from all {n} tracks in the list?",
    "Smazat všechny tagy a obal z {n} vybraných skladeb?": "Delete all tags and the cover from the {n} selected tracks?",
    "Tagy smazány: {ok} z {n} skladeb": "Tags deleted: {ok} of {n} tracks",
    # obecné
    "CHYBA: {e}": "ERROR: {e}",
    "záznam": "recording", "remastering": "remastering", "vypálení": "burning",
    "Záznam": "Recording", "Remastering": "Remastering", "Vypalování": "Burning",
    "Nastavení": "Settings", "Tmavý režim": "Dark mode", "Jazyk": "Language",
    "O aplikaci": "About", "Čeština": "Czech", "English": "English",
    "Jazyk nelze změnit během záznamu. Nejdřív záznam zastavte.":
        "The language can't be changed while recording. Stop the recording first.",
    "Přidat soubory…": "Add files…", "Přidat složku…": "Add folder…",
    "Smazat vše": "Delete all", "Skladby": "Tracks", "Složka se skladbami": "Folder with tracks",
    "Zvuk (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)": "Audio (*.flac *.wav *.mp3 *.ogg *.m4a *.aiff)",
    # záznam
    "Cílová složka:": "Output folder:", "Cílová složka": "Output folder",
    "Album (tag):": "Album (tag):", "Rok:": "Year:", "Žánr (tag):": "Genre (tag):",
    "Číslovat od:": "Number from:", "Nejkratší skladba:": "Shortest track:",
    'Vodorovná': 'Horizontal', 'Svislá vlevo': 'Vertical left', 'Svislá vpravo': 'Vertical right', 'Pozice úrovně záznamu:': 'Recording level position:',
    'Menu': 'Menu',
    'neměnit': "don't change",
    'Přehrávač': 'Player', 'Prvních 6 s': 'First 6 s', 'Posledních 6 s': 'Last 6 s', 'Přehraje začátek skladby – kontrola ticha na začátku': 'Plays the start of the track – check for silence at the start', 'Přehraje konec skladby – kontrola ticha na konci': 'Plays the end of the track – check for silence at the end', 'Pozastavit': 'Pause',
    'Přidávat nahrané soubory do dalších záložek': 'Add recorded files to the other tabs',
    'Změněné tagy čekají na uložení.': 'Changed tags are waiting to be saved', 'Změny tagů zrušeny u {n} skladeb.': 'Tag changes discarded for {n} tracks.', 'Neukládat tagy': "Don't save tags",
    'Otevřít složku': 'Open folder', 'Odebrat ze seznamu': 'Remove from list', 'Smazat z disku…': 'Delete from disk…', 'Smazat z disku': 'Delete from disk', 'Smazat skladbu z disku?': 'Delete the track from disk?', 'Smazat {n} skladeb z disku?': 'Delete {n} tracks from disk?', 'Soubory se přesunou do Koše, odkud je lze obnovit.': 'The files will be moved to the Recycle Bin, where you can restore them.', 'Smazat': 'Delete', 'Některé soubory nelze smazat:\n{files}': "Some files couldn't be deleted:\n{files}", 'Smazáno do Koše: {n} skladeb': 'Moved to the Recycle Bin: {n} tracks',
    "Zastavit záznam po": "Stop recording after", "ticha": "of silence", "Ticho trvá {s} s – záznam se zastavuje.": "Silence has lasted {s} s – stopping the recording.",
    "Formát FLAC:": "FLAC format:", "Zdroj zvuku:": "Audio source:",
    "Jen Spotify – jiné zvuky se nenahrají (Windows 11)": "Spotify only – no other sounds are recorded (Windows 11)",
    "Vše, co hraje v počítači": "Everything playing on the computer",
    "Záznam jen z aplikace Spotify vyžaduje Windows 11. Ve Windows 10 použijte jako zdroj Veškeré zvuky z počítače.":
        "Recording from the Spotify app only requires Windows 11. On Windows 10, use All sounds from the computer as the source.",
    "Ukládat i neúplné skladby (záznam spuštěn uprostřed / zastaven před koncem)":
        "Also save incomplete tracks (recording started mid-track / stopped before the end)",
    "Nehraje": "Not playing", "● Začít nahrávat": "● Start recording", "■ Zastavit": "■ Stop",
    "Postup: ve Spotify vypněte Prolínání skladeb, Automix a Normalizaci hlasitosti, "
    "kvalitu nastavte na Velmi vysoká. Hlasitost Spotify i Windows na 100 %. "
    "Klikněte na <b>Začít nahrávat</b>, pak ve Spotify spusťte album od první skladby. "
    "Se zdrojem „Jen Spotify“ se nenahraje nic jiného (video, upozornění). "
    "Se zdrojem „Vše, co hraje“ během záznamu nepouštějte jiné zvuky.":
        "How to: in Spotify turn off Crossfade, Automix and Normalize volume and set quality to "
        "Very high. Set Spotify and Windows volume to 100 %. Click <b>Start recording</b>, then play the "
        "album in Spotify from the first track. With the “Spotify only” source nothing else is "
        "recorded (videos, notifications). With “Everything playing” don't play other sounds while recording.",
    "Záznam nelze spustit:\n{e}": "Recording can't start:\n{e}",
    "Nahrávám: {now}   ·   uloženo skladeb: {n}": "Recording: {now}   ·   tracks saved: {n}",
    "Ukládám poslední skladbu…": "Saving the last track…",
    "Záznam ukončen – uloženo skladeb: {n}": "Recording finished – tracks saved: {n}",
    "(pozastaveno / nehraje hudba)": "(paused / no music playing)",
    "Připraveno k záznamu": "Ready to record",
    # remaster
    "Smazat vybrané": "Delete selected", "Použít vybranou ze seznamu": "Use selected from list",
    "Referenční skladba:": "Reference track:", "Referenční skladba": "Reference track",
    "Přizpůsobit zvuk referenci (ekvalizace, šířka sterea)":
        "Match the sound to the reference (EQ, stereo width)",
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
    "Vyberte referenční skladbu (nebo vypněte úpravu zvuku).": "Choose a reference track (or turn off sound adjustment).",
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
    "Jen připravit obraz (CUE + WAV)": "Only prepare image (CUE + WAV)", "Vypálit CD": "Burn CD",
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
    "Vložte prázdné médium CD-R.": "Insert a blank CD-R disc.",
    "Záznam stále běží. Zastavit a uložit?": "Recording is still running. Stop and save?",
    # O aplikaci
    "Verze {v}": "Version {v}",
    "Re-Master audio umožňuje pohodlný záznam hudby z přehrávačů, streamovacích služeb a ostatních aplikací, remastering zvukových souborů podle referenční skladby a úpravu tagů. Soubory pak jednoduše vypálíte jako audio CD nebo CD/DVD s MP3.":
        "Re-Master audio makes it easy to record music from players, streaming services and other apps, remaster audio files to a reference track and edit tags. You then simply burn the files as an audio CD or as a CD/DVD with MP3s.",
    "Autor: {a}": "Author: {a}", "Webové stránky:": "Website:",
    "Použité technologie a licence": "Technologies and licenses",
    "Technologie": "Technology", "Účel": "Purpose", "Licence": "License",
    "programovací jazyk": "programming language", "uživatelské rozhraní": "user interface",
    "výpočty se zvukem": "audio math", "čtení a zápis FLAC/WAV": "FLAC/WAV reading and writing",
    "převzorkování": "resampling", "remastering podle reference": "reference mastering",
    "měření hlasitosti (EBU R128)": "loudness metering (EBU R128)", "tagy a obaly": "tags and cover art",
    "zjištění procesu přehrávající aplikace": "finding the playing app's process", "záznam zvuku systému (WASAPI)": "system audio capture (WASAPI)",
    "záznam zvuku jedné aplikace": "single-app audio capture", "vypalování CD (externí program)": "CD burning (external program)",
    "Windows Application Loopback API": "Windows Application Loopback API",
    "název a průběh přehrávané skladby": "title and progress of the playing track",
    "čtení a zápis FLAC/WAV/MP3": "FLAC/WAV/MP3 reading and writing", "kódování MP3": "MP3 encoding",
    "dekódování MP3": "MP3 decoding", "vypalování MP3 disků (CD/DVD)": "MP3 disc burning (CD/DVD)",
    "součást Windows": "part of Windows",
    "Aplikace je šířena pod licencí GNU GPL v3, jelikož používá Matchering (GPL-3.0), mutagen a CDRDAO (GPL-2.0+). Zdrojové kódy najdete ve složce source v místě instalace aplikace.":
        "The application is distributed under the GNU GPL v3 because it uses Matchering (GPL-3.0), mutagen and CDRDAO (GPL-2.0+). You'll find the source code in the source folder where the application is installed.",
    "Záznam ze streamovacích služeb používejte jen pro soukromou potřebu. Podmínky většiny streamovacích služeb nahrávání nepovolují. Vytvořené záznamy nebo média prosím nešiřte dále.":
        "Use recordings from streaming services for private purposes only. The terms of most streaming services don't allow recording. Please don't distribute the recordings or discs you create.",
    "Zavřít": "Close",
    "vypalování CD s CD-TEXTem": "CD burning with CD-TEXT",
    "běhové prostředí pro vestavěný modul (CDRDAO)": "runtime for the built-in module (CDRDAO)", "instalátor": "installer",
    "vypalování CD (volitelný externí program)": "CD burning (optional external program)",
    "Vestavěný (cdrdao) – CD-TEXT, libovolné mezery": "Built-in (cdrdao) – CD-TEXT, any gaps",
    "ImgBurn (externí program)": "ImgBurn (external program)",
    "Vypalovat pomocí:": "Burn with:",
    "Po vypálení zkontrolovat (ImgBurn)": "Verify after burning (ImgBurn)",
    "Jen zkušební vypálení – laser nezapisuje (cdrdao)": "Test run only – laser doesn't write (cdrdao)",
    "Vypaluji CD…": "Burning the CD…", "Vypaluji CD – {p} %": "Burning the CD – {p} %",
    "Vypaluji CD pomocí cdrdao…": "Burning the CD with cdrdao…",
    "Vestavěný modul (CDRDAO) nebyl nalezen.": "The built-in module (CDRDAO) wasn't found.",
    "Spouštím vestavěný modul (CDRDAO): {cmd}": "Starting the built-in module (CDRDAO): {cmd}",
    "cdrdao skončil s chybou (kód {code}).": "cdrdao finished with an error (code {code}).",
    # recorder (protokol)
    "Zaznamenávám z: {name} ({rate} Hz, {ch} kan.)": "Recording from: {name} ({rate} Hz, {ch} ch.)",
    "Záznam jen ze Spotify vyžaduje Windows 11. Zvolte zdroj „Vše, co hraje v počítači“.":
        "Spotify-only recording requires Windows 11. Choose the “Everything playing on the computer” source.",
    "Spotify neběží. Nejdřív spusťte aplikaci Spotify.": "Spotify isn't running. Start the Spotify app first.",
    "Nahrávám jen zvuk Spotify (proces {pid}). Ostatní zvuky se nenahrají.":
        "Recording Spotify audio only (process {pid}). Other sounds won't be recorded.",
    "Upozornění: Aplikace Spotify neběží. Spusťte ji prosím, jinak nebude známý název skladby.":
        "Warning: the Spotify app isn't running. Please start it, otherwise track names will be unknown.",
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
    "Vypalování proběhlo bez chyb.": "Burning finished without errors.",
    "Vypalování nezačalo (mechanika není připravena?).": "Burning didn't start (drive not ready?).",
    "Vypalování selhalo.": "Burning failed.", "Kontrola (verify) selhala.": "Verification failed.",
    "ImgBurn skončil s kódem {code}.": "ImgBurn exited with code {code}.",
}


EN.update({
    "Zastavuji po dokončení aktuální skladby…": "Stopping after the current track…",
    "Jen aplikace Spotify": "Spotify app only",
    "Veškeré zvuky z počítače": "All sounds from the computer",
    "Tagy": "Tags", "Nápověda": "Help", "Žánr:": "Genre:",
    "Doporučujeme placený tarif <b>Spotify Premium</b> – je bez reklam a jen v něm lze nastavit nejvyšší kvalitu zvuku. Ve Spotify vypněte <b>Prolínání skladeb</b>, <b>Automix</b> a <b>Normalizaci hlasitosti</b>, kvalitu nastavte na <b>Velmi vysoká</b>. Hlasitost Spotify nastavte na 100 %. Klikněte na <b>Začít nahrávat</b>, pak ve Spotify spusťte album od první skladby. S vybraným zdrojem <b>Jen aplikace Spotify</b> se nenahrají žádné zvuky z jiných aplikací a operačního systému. Se zdrojem <b>Veškeré zvuky z počítače</b> se nahrává vše, co slyšíte.":
        "We recommend the paid Spotify Premium plan – it has no ads and only it offers the highest sound quality. In Spotify turn off <b>Crossfade</b>, <b>Automix</b> and <b>Normalize volume</b> and set quality to <b>Very high</b>. Set Spotify volume to 100 %. Click <b>Start recording</b>, then play the album in Spotify from the first track. With the <b>Spotify app only</b> source, no sounds from other applications or the operating system are recorded. With <b>All sounds from the computer</b>, everything you hear is recorded.",
    "Automaticky oříznout ticho": "Trim silence automatically",
    "Zastaveno – zpracováno {d} z {n} skladeb": "Stopped – {d} of {n} tracks processed",
    "Zapsat bez diakritiky": "Write without accents",
    "Zápis": "Writing",
    "Vestavěný modul (CDRDAO)": "Built-in module (CDRDAO)",
    "Externí aplikace ImgBurn": "External application ImgBurn",
    " (není nainstalována)": " (not installed)",
    "Test zápisu bez vypálení": "Test write without burning",
    "Vypálit Audio CD": "Burn Audio CD",
    "V mechanice {d} je prázdné {m} – {t} volného místa": "Blank {m} in drive {d} – {t} free",
    "Znovu načte mechaniky (např. po připojení externí vypalovačky).": "Reload drives (e.g. after connecting an external burner).",
    "Skladeb: {n}   Celkem: {t} z {cap}": "Tracks: {n}   Total: {t} of {cap}",
    "   ⚠ Nevejde se na CD!": "   ⚠ Doesn't fit on the CD!",
    "Chybí disk.": "No disc.",
    "V mechanice {d} není disk. Vložte prázdné médium CD-R a spusťte vypalování znovu.": "There's no disc in drive {d}. Insert a blank CD-R disc and start burning again.",
    "Disk není prázdný.": "Disc isn't blank.",
    "Disk v mechanice {d} už obsahuje data. Vložte prázdné médium CD-R, nebo smazané CD-RW.": "The disc in drive {d} already contains data. Insert a blank CD-R disc or an erased CD-RW.",
    "Nevhodný disk": "Unsuitable disc",
    "V mechanice {d} je {m}. Audio CD lze vypálit jen na médium CD-R nebo CD-RW.": "Drive {d} contains a {m}. An audio CD can only be burned to a CD-R or CD-RW disc.",
    "Nedostatek místa na disku.": "Not enough space on the disc.",
    "Skladby trvají {t}, ale na vložený disk se vejde jen {cap}. Odeberte některé skladby, nebo použijte 80minutové médium.":
        "The tracks last {t} but the inserted disc only holds {cap}. Remove some tracks or use an 80-minute disc.",
    "Nejdřív přidejte skladby.": "Add tracks first.",
    "Vložte prázdné CD-R do mechaniky {d}.": "Insert a blank CD-R into drive {d}.",
    "Mechanika nebyla nalezena.": "No drive was found.",
    "Nebyla nalezena žádná vypalovací mechanika. Připojte ji a v Nastavení → Vypalování klikněte na tlačítko ⟳ vedle výběru mechaniky.":
        "No CD writer was found. Connect it and click the ⟳ button next to the drive list in Settings → Burning.",
    "Právě se vypaluje disk. Po ukončení programu bude médium nejspíš nepoužitelné. Přesto ukončit?": "A disc is being burned. If you quit now, the disc will most likely be unusable. Quit anyway?",
    "Vybraná vypalovací aplikace není k dispozici.": "The selected burning application isn't available.",
    "Disk v mechanice {d} není prázdný.": "The disc in drive {d} isn't blank.",
    "Vypalování probíhá v okně aplikace ImgBurn.": "Burning runs in the ImgBurn application window.",
    "V mechanice {d} je {m} – pro audio CD vložte médium CD-R.": "Drive {d} contains a {m} – insert a CD-R disc for an audio CD.",
    "Zkušební zápis…": "Test write…",
    "Zkušební zápis proběhl bez chyb": "Test write finished without errors",
    "Zkušební zápis proběhl bez chyb.": "Test write finished without errors.",
    "Vypáleno bez chyb – vložte další prázdné CD-R": "Burned without errors – insert another blank CD-R",
    "Vypalování se nezdařilo.": "Burning failed.",
    "Vypalovací mechanika nebyla nalezena.": "No CD writer was found.",
    "Zkušební zápis – {p} %": "Test write – {p} %",
    "Kontroluji vypálený disk…": "Verifying the burned disc…",
    "Kontrola v pořádku: {n} stop{cdtext}.": "Verification OK: {n} tracks{cdtext}.",
    ", CD-TEXT přečten": ", CD-TEXT read",
    "Skladby se na vložený disk nevejdou. Použijte 80minutové médium, nebo odeberte některé skladby.":
        "The tracks don't fit on the inserted disc. Use an 80-minute disc or remove some tracks.",
    "Do mechaniky {d} je vložený disk, na který nelze zapisovat. Použijte prázdné médium CD-R.":
        "The disc in drive {d} can't be written to. Use a blank CD-R disc.",
    "Zápis se nezdařil.": "Write failed.",
    "Při zápisu došlo k chybě. Zkuste nižší rychlost vypalování (např. 8x) a nové médium. Tento disk už nejspíš nepůjde použít.":
        "An error occurred while writing. Try a lower burning speed (e.g. 8x) and a new disc. This disc probably can't be used anymore.",
    "Mechanika není dostupná.": "Drive not available.",
    "Mechaniku {d} nelze otevřít. Zavřete ostatní programy, které s mechanikou pracují (přehrávač, jiný vypalovací program), případně spusťte Re-Master jako správce.":
        "Drive {d} can't be opened. Close other programs using the drive (player, another burning program) or run Re-Master as administrator.",
    "Vypalování se nezdařilo. Podrobnosti najdete v protokolu pod tlačítky.": "Burning failed. Details are in the log below the buttons.",
    "Kontrola se nezdařila.": "Verification failed.",
    "Vypálený disk se nepodařilo přečíst. Zkuste ho přehrát v přehrávači.": "The burned disc couldn't be read. Try playing it in a player.",
    "Na disku je {got} stop místo {want}.": "The disc has {got} tracks instead of {want}.",
})


EN.update({
    "Vzhled a chování": "Appearance and behavior", "Tmavý": "Dark", "Šedý": "Gray", "Světlý": "Light",
    "Režim zobrazení:": "Display mode:", "Jazyk:": "Language:",
    "Jen aplikace Spotify: nahrává se pouze zvuk Spotify, ostatní zvuky počítače se do záznamu nedostanou (Windows 11). Veškeré zvuky z počítače: nahrává se vše, co počítač přehrává, proto během záznamu nepouštějte jiné zvuky.":
        "Spotify app only: only Spotify's audio is recorded, other computer sounds don't get into the recording (Windows 11). All sounds from the computer: everything the computer plays is recorded, so don't play other sounds while recording.",
    "Zvuková oznámení": "Sound notifications",
    "Aktualizace": "Updates", "Každý týden": "Every week", "Každý měsíc": "Every month", "Nikdy": "Never",
    "Zkontrolovat nyní": "Check now", "Kontrolovat nové verze:": "Check for new versions:",
    "Nainstalovaná verze: {v}": "Installed version: {v}",
    "Naposledy zkontrolováno: {d}": "Last checked: {d}", "Zatím nezkontrolováno": "Not checked yet",
    "Novou verzi se nepodařilo zjistit. Zkontrolujte připojení k internetu.": "Couldn't check for a new version. Check your internet connection.",
    "Je k dispozici nová verze Re-Master {v}. Nainstalovaná verze je {cur}.": "A new version of Re-Master {v} is available. The installed version is {cur}.",
    "Stáhnout": "Download", "Později": "Later",
    "Nastavení…": "Settings…", "Zkontrolovat novou verzi": "Check for a new version",
    "Máte nejnovější verzi Re-Master {v}.": "You have the latest version of Re-Master {v}.",
    "<b>Jen aplikace Spotify</b> - nahrává se pouze zvuk z aplikace Spotify, ostatní zvuky z počítače a ostatních aplikací se do záznamu nedostanou.":
        "<b>Spotify app only</b> - records only the audio from the Spotify app; other sounds from the computer and other applications don't get into the recording.",
    "<b>Veškeré zvuky z počítače</b> - nahrává se vše, co v počítači přehrajete. Proto během záznamu nepouštějte jiné zvuky či aplikace.":
        "<b>All sounds from the computer</b> - records everything you play on the computer. So don't play other sounds or applications while recording.",
    "Volba <b>Jen aplikace Spotify</b> je dostupná pouze pro operační systém Windows 11.":
        "The <b>Spotify app only</b> option is only available on Windows 11.",
    "Záznam dokončen:": "Recording finished:", "Remastering dokončen:": "Remastering finished:",
    "Vypalování dokončeno:": "Burning finished:", "Chyba:": "Error:",
    "Vlastní zvuk musí být soubor ve formátu WAV.": "A custom sound must be a WAV file.",
    "Uložit": "Save", "Zrušit": "Cancel", "Vlastní zvuk…": "Custom sound…",
    "Zvuk WAV (*.wav)": "WAV audio (*.wav)", "(bez zvuku)": "(no sound)", "Přehrát": "Play",
    "Stáhnout ImgBurn": "Download ImgBurn",
    "samostatný program zdarma, který je potřeba nainstalovat. Vypaluje ve vlastním okně podle připraveného obrazu CD. Hodí se jako záloha, pokud by vestavěný modul s vaší mechanikou nefungoval.":
        "a separate free program that needs to be installed. It burns in its own window from the prepared CD image. Useful as a fallback if the built-in module doesn't work with your drive.",
    "je součástí aplikace. Vypaluje v režimu Disc-At-Once, zapisuje CD-TEXT, umí libovolné mezery mezi skladbami, test zápisu i kontrolu po vypálení. Průběh vidíte přímo v aplikaci.":
        "is part of the application. It burns in Disc-At-Once mode, writes CD-TEXT, supports any gaps between tracks, test writes and verification after burning. You see the progress right in the application.",
    "(změníte v Nastavení)": "(change it in Settings)",
    "Mechanika byla uvolněna.": "The drive has been released.",
    "Vypálit {n} skladeb ({t}) jako {what}?": "Burn {n} tracks ({t}) as {what}?", "Mechanika: {d}": "Drive: {d}",
    "Rychlost: {s}": "Speed: {s}", "Zkušební zápis – na disk se nic nezapíše.": "Test write – nothing will be written to the disc.",
    "Vypálit {what}": "Burn {what}", "Vypálit": "Burn", "Příště se neptat": "Don't ask again",
    "Před vypálením zobrazit potvrzení": "Ask for confirmation before burning", "Nahoře": "Top", "Dole": "Bottom", "Vlevo": "Left", "Použít vybranou": "Use selected", "Použije jako referenci skladbu vybranou v seznamu.": "Uses the track selected in the list as the reference.",
    "Miniaplikace": "Widget", "Při minimalizaci zobrazit miniaplikaci": "Show widget when minimized",
    "S popisem": "With details", "Kompaktní": "Compact", "Průhlednost:": "Transparency:", "Vzhled:": "Look:",
    "Zobrazit navrchu": "Always on top", "Zobrazit miniaplikaci": "Show widget", "Nahrávám": "Recording", "Ukládám tagy": "Saving tags", "Uloženo skladeb: {n}": "Tracks saved: {n}",
    "Hotovo": "Done", "Akord": "Chord", "Zvonek": "Bell", "Jemný tón": "Soft tone", "Chyba": "Error",
})


EN.update({   # klávesové zkratky (1.17)
    "Klávesové zkratky": "Keyboard shortcuts", "Přehrávač": "Player", "Seznamy skladeb": "Track lists",
    "Přehrát / pozastavit": "Play / pause", "O 5 sekund zpět": "5 seconds back", "O 5 sekund vpřed": "5 seconds forward",
    "O 30 sekund zpět": "30 seconds back", "O 30 sekund vpřed": "30 seconds forward",
    "Prvních 6 sekund (ticho na začátku)": "First 6 seconds (silence at the start)",
    "Posledních 6 sekund (ticho na konci)": "Last 6 seconds (silence at the end)",
    "Přepnout Původní / Remasterovaná": "Switch Original / Remastered", "Zavřít přehrávač": "Close the player",
    "Přidat skladby do seznamu": "Add tracks to the list", "Odebrat označené skladby ze seznamu": "Remove selected tracks from the list",
    "Smazat označené skladby z disku (do Koše)": "Delete selected tracks from disk (to Recycle Bin)",
    "Posunout označenou skladbu nahoru": "Move selected track up", "Posunout označenou skladbu dolů": "Move selected track down",
    "Mezerník": "Space", "(vypnuto)": "(off)", "Klávesové zkratky přehrávače": "Player keyboard shortcuts",
    "Klávesy si můžete změnit v Nastavení → Klávesové zkratky.": "You can change the keys in Settings → Keyboard shortcuts.",
    "Přehraje začátek skladby – kontrola ticha na začátku": "Plays the start of the track – check the silence at the start",
    "Přehraje konec skladby – kontrola ticha na konci": "Plays the end of the track – check the silence at the end",
    "Vrátí výchozí klávesovou zkratku: {k}": "Restore the default key: {k}", "Obnovit výchozí klávesy": "Restore default keys",
    "Klávesu {k} už používá: {a}. Nastavte jinou klávesu.": "The key {k} is already used by: {a}. Choose a different key.",
    "Klikněte a stiskněte novou klávesu.": "Click and press the new key.", "Stiskněte klávesu…": "Press a key…",
    "Pusťte – do seznamu se přidají skladby: {n}": "Drop – tracks to add to the list: {n}",
    "Pusťte – obrázek se použije jako obal alba": "Drop – the picture will be used as the album cover",
    "Přetáhněte sem skladby nebo celou složku z Průzkumníka.": "Drag tracks or a whole folder here from File Explorer.",
    "Kliknutím seřadíte seznam podle tohoto sloupce, dalším kliknutím obráceně.": "Click to sort the list by this column, click again for reverse order.",
    "Vypnout řazení sloupců": "Turn off column sorting",
    "Skladeb: {n}": "Tracks: {n}", "Celkem: {t}": "Total: {t}", "Označeno: {n} · {t}": "Selected: {n} · {t}",
    "Počet skladeb v seznamu a jejich celková délka. Pokud označíte víc skladeb, ukáže se i jejich počet a délka.": "Number of tracks in the list and their total length. When you select several tracks, their number and length are shown too.",
    "Kontrola před vypálením": "Check before burning", "Tohle vypálit nejde:": "This cannot be burned:",
    "Před vypálením zkontrolujte:": "Please check before burning:", "Tohle vypálit jde:": "This can be burned:", "Zpět k úpravám": "Back to editing",
    "a další: {n}": "and more: {n}", "Před vypálením zkontrolovat skladby": "Check tracks before burning",
    "Soubor už na disku není (smazaný nebo přesunutý):": "The file is no longer on disk (deleted or moved):",
    "Skladby se nevejdou na CD: trvají {t}, vejde se {cap}. Odeberte některé skladby.": "The tracks do not fit on the CD: they last {t}, only {cap} fits. Remove some tracks.",
    "Skladba kratší než 4 sekundy – některé přehrávače ji přeskočí:": "Track shorter than 4 seconds – some players skip it:",
    "Skladba naráží na maximum (špička 0,0 dBFS) a může znít přebuzeně – pomůže ji nejdřív remasterovat:": "The track hits the maximum (peak 0.0 dBFS) and may sound distorted – remastering it first helps:",
    "CD-TEXT není vyplněný (Album, Interpret) – přehrávač ukáže jen čísla stop.": "CD-TEXT is empty (Album, Artist) – the player will show only track numbers.",
    "Nezobrazovat kontextovou nápovědu": "Hide context help",
    "Najít obal alba na internetu": "Find album cover on the internet", "Odkud chcete obal alba vybrat?": "Where do you want to choose the album cover from?", "Z disku…": "From disk…", "Z internetu…": "From the internet…", "Hledat": "Search",
    "Použít obal": "Use cover", "Hledám obaly na internetu…": "Searching for covers on the internet…",
    "Načítám náhledy obalů…": "Loading cover previews…",
    "Zadejte název alba (případně i interpreta) a klikněte na Hledat.": "Enter the album title (and the artist if you like) and click Search.",
    "Hledání se nepovedlo – zkontrolujte připojení k internetu.": "The search failed – check your internet connection.",
    "Nic nenalezeno. Zkuste kratší název alba nebo jen interpreta.": "Nothing found. Try a shorter album title or just the artist.",
    "Nalezené obaly: {n}. Vyberte obal a klikněte na Použít obal. Obaly poskytuje Cover Art Archive.": "Covers found: {n}. Select a cover and click Use cover. Covers are provided by the Cover Art Archive.",
    "Alba se našla, ale žádné nemá obal v archivu. Zkuste jiný název.": "Albums were found, but none has a cover in the archive. Try another title.",
    "Obal se nepodařilo stáhnout. Zkuste to znovu.": "The cover could not be downloaded. Please try again.",
    "Hlasitost:": "Volume:", "Opakovat": "Repeat", "Zesílit": "Volume up", "Zeslabit": "Volume down",
    "Ztlumit / zrušit ztlumení": "Mute / unmute", "Opakovat skladbu": "Repeat track", "Hlasitost poslechu": "Playback volume",
    "Po skončení přehraje skladbu znovu od začátku": "Play the track again from the start when it ends",
    "*Hlasitost* a *Opakovat* si přehrávač pamatuje i po zavření.": "The player remembers *Volume* and *Repeat* even after closing.",
    "Vrátit zpět": "Undo", "Vrátit zpět odebrání skladeb nebo změnu pořadí": "Undo removing tracks or changing the order",
    "Odebráno ze seznamu – skladby: {n}. Vrátit zpět můžete klávesou {k}.": "Removed from the list – tracks: {n}. You can undo it with {k}.",
    "Vráceno zpět původní pořadí skladeb.": "The previous track order has been restored.",
    "Vráceno zpět do seznamu – skladby: {n}.": "Put back into the list – tracks: {n}.",
    "Skladby už nejde vrátit zpět – mezitím byly smazány z disku nebo jsou v seznamu.": "The tracks can no longer be put back – they were deleted from disk in the meantime or are already in the list.",
    "Hledat v seznamu": "Search the list", "Hledat v seznamu…": "Search the list…", "{a} z {n}": "{a} of {n}", "Zavře hledání (Esc)": "Close search (Esc)", "Přetažením okénko posunete kamkoli na obrazovku.": "Drag to move the box anywhere on the screen.",
    "Přetažený obrázek se použije jako obal alba.": "A dragged picture will be used as the album cover.",
    "Pořadí skladeb změníte přetažením myší nebo klávesami {u} / {d}.": "Change the order of tracks by dragging with the mouse or with the keys {u} / {d}.",
    "Očísluje skladby od 1 podle pořadí v seznamu (zvlášť pro každé album).": "Numbers the tracks from 1 in the order of the list (separately for each album).",
    "Nebo použijte tlačítko Přidat soubory… ({k}).": "Or use the Add files… button ({k}).",
    "Mechanika {d} je otevřená – vložte prázdné médium a zavřete ji.": "Drive {d} is open – insert a blank disc and close it.",
    "Zelená fajfka u názvu znamená, že je skladba hotová – remastering proběhl a upravený soubor je uložený ve výstupní složce. Místo uložení uvidíte po najetí myší na skladbu.": "A green check mark by the title means the track is done – it has been remastered and the result is saved in the output folder. Hover over the track to see where.",
    "Hotovo – remasterováno do {path}.": "Done – remastered to {path}.",
    "Zelená fajfka u názvu znamená, že jsou tagy skladby uložené. Oranžová tužka znamená, že změněné tagy ještě čekají na uložení tlačítkem *Uložit tagy*.": "A green check mark by the title means the track's tags are saved. An orange pencil means changed tags are still waiting for the *Save tags* button.",
    "Hotovo – tagy jsou uložené.": "Done – tags are saved.",
})



EN.update({   # doplněno pro verzi 2.00
    'Automaticky ztišit přebuzenou skladbu': 'Automatically lower an overdriven track',
    'Nenahrávat reklamy': 'Do not record ads',
    'Úpravy skladeb': 'Track adjustments',
    'Reklamy přerušují album a snižují kvalitu záznamu. Pro nahrávání bez reklam a v nejvyšší kvalitě zvuku doporučujeme {link}.': 'Ads interrupt the album and lower the recording quality. For recording without ads and in the best sound quality we recommend {link}.',
    'Vypnout počítač': 'Shut down the computer',
    'Záznam skončil. Všechny skladby jsou uložené.': 'Recording finished. All tracks are saved.',
    'Vypnout hned': 'Shut down now',
    'Zrušit vypnutí': 'Cancel shutdown',
    'Počítač se vypne za {n} s.': 'The computer will shut down in {n} s.',
    'Původní': 'Original',
    'Remasterovaná': 'Remastered',
    'Stejná hlasitost': 'Same loudness',
    'Přeskočit už nahrané skladby': 'Skip tracks already recorded',
    'Uložit protokol': 'Save log',
    'Markdown (*.md)': 'Markdown (*.md)',
    'Uložit seznam…': 'Save list…',
    'Uložit seznam': 'Save list',
    'Playlist M3U (*.m3u8 *.m3u)': 'M3U playlist (*.m3u8 *.m3u)',
    'Seznam uložen: {name} ({n} skladeb)': 'List saved: {name} ({n} tracks)',
    'Porovnat:': 'Compare:',
    'Žádná skladba': 'No track',
    'Nejprve vyberte v seznamu alespoň jednu skladbu.': 'First select at least one track in the list.',
    '%v dBFS – přebuzení': '%v dBFS – clipping',
    'Původní a remasterovanou verzi porovnáte v přehrávači – tlačítko Přehrát, pak přepínač Původní / Remasterovaná.': 'Compare the original and remastered version in the player – the Play button, then the Original / Remastered switch.',
    'Špička': 'Peak',
    'Vnímaná hlasitost skladby v LUFS. Čím vyšší číslo (blíž k nule), tím hlasitější skladba. Streamovací služby používají −14 LUFS.': 'Perceived loudness of the track in LUFS. The higher the number (closer to zero), the louder the track. Streaming services use −14 LUFS.',
    'Nejvyšší špička skladby v dBFS. Hodnota 0,0 znamená, že skladba naráží na maximum a může být přebuzená – takovou hodnotu aplikace zvýrazní.': 'Highest peak of the track in dBFS. A value of 0.0 means the track hits the maximum and may be clipped – the app highlights such a value.',
    'Playlist': 'Playlist',
    'Seznam je prázdný – nejprve přidejte skladby.': 'The list is empty – add tracks first.',
    'P': 'R',
    'Ve Spotify vypněte Normalizaci hlasitosti.': 'Turn off Loudness normalization in Spotify.',
    'Snižte hlasitost v přehrávající aplikaci.': 'Lower the volume in the playing app.',
    'Skladba naráží na maximum – může být přebuzená.': 'The track hits the maximum – it may be clipped.',
    'Uložit do souboru…': 'Save to file…',
    'Protokol': 'Log',
    'Pozor: přebuzení ve skladbě „{name}“ – úroveň překročila 0 dBFS.': 'Warning: clipping in the track “{name}” – the level exceeded 0 dBFS.',
    'Po skončení záznamu bude počítač automaticky vypnut.': 'The computer will shut down automatically when recording ends.',
    'Přeskočeno reklam: {n} (celkem {dur}).': 'Ads skipped: {n} (total {dur}).',
    'Reklama': 'Ad',
    'Reklama – nenahrává se': 'Ad – not recorded',
    'Reklama přeskočena ({dur}) – do záznamu se nedostala.': 'Ad skipped ({dur}) – it did not get into the recording.',
    'Pozor: „{title}“ už je nahraná jako {file} – ukládám znovu.': 'Warning: “{title}” is already recorded as {file} – saving again.',
    'Přeskakuji „{title}“ – už je nahraná jako {file}.': 'Skipping “{title}” – already recorded as {file}.',
    'Skladba „{title}“ byla přebuzená o {db} dB – automaticky ztišena, bez zkreslení.': 'The track “{title}” was overdriven by {db} dB – lowered automatically, without distortion.',
    'Skladba „{title}“ je přebuzená o {db} dB – špičky nad 0 dBFS se při uložení uříznou.': 'The track “{title}” is overdriven by {db} dB – peaks above 0 dBFS will be cut off when saving.',
    'Ve Spotify hraje reklama – přerušuje album. Pro nahrávání bez reklam a v nejvyšší kvalitě zvuku doporučujeme Spotify Premium.': 'An ad is playing in Spotify – it interrupts the album. For recording without ads and in the best sound quality we recommend Spotify Premium.',
    'Hraje reklama – přerušuje album. Pro nahrávání bez reklam doporučujeme placený tarif přehrávací služby.': 'An ad is playing – it interrupts the album. For recording without ads we recommend a paid plan of the streaming service.',
})


EN.update({   # smyčka začátku / konce v přehrávači (2.01)
    'Se zapnutým *Opakovat* zůstane tlačítko *Prvních 6 s* nebo *Posledních 6 s* rozsvícené a úsek se přehrává dokola, dokud tlačítko znovu nestisknete nebo nevypnete *Opakovat*.': 'With *Repeat* on, the *First 6 s* or *Last 6 s* button stays lit and the section plays over and over until you press the button again or turn *Repeat* off.',
})


EN.update({   # novinky verze (Nastavení → Aktualizace)
    'Přehrávač ukazuje průběh zvuku, porovná původní a remasterovanou verzi a má hlasitost a opakování.': 'The player shows the waveform, compares the original and remastered version and has volume and repeat.',
    'Seznamy ukazují hlasitost (LUFS) a špičku skladeb, záznam upozorní na přebuzení.': 'Lists show the loudness (LUFS) and peak of tracks, recording warns about clipping.',
    'Záznam umí nenahrávat reklamy, přeskočit už nahrané skladby a po skončení vypnout počítač.': 'Recording can skip ads, skip tracks already recorded and shut down the computer when it ends.',
    'Obal alba můžete vyhledat a stáhnout z internetu.': 'You can search for an album cover on the internet and download it.',
    'Skladby a složky přetáhnete do seznamu přímo z Průzkumníka.': 'Drag tracks and folders into a list straight from File Explorer.',
    'Hledání v seznamu, vrácení zpět a řazení podle sloupců.': 'Search in the list, undo and sorting by columns.',
    'Kontrola skladeb před vypálením a uložení seznamu jako playlist.': 'Track check before burning and saving the list as a playlist.',
    'Klávesové zkratky si můžete nastavit podle sebe.': 'You can set keyboard shortcuts to your liking.',
    'Novinky ve verzi {v}': "What's new in version {v}",
})


EN.update({   # odkaz na web (Nastavení → Aktualizace)
    'Kompletní seznam změn': 'Complete list of changes',
})

EN.update({
    'Ukazatel úrovně záznamu je složený z hranatých ledek.': 'The recording level meter is made of square LEDs.',
    'Přehrávač se zapnutým opakováním přehrává dokola prvních nebo posledních 6 sekund.': 'With repeat on, the player loops the first or last 6 seconds.',
    'Přetažený obal alba se uloží s tagy, dvojklikem na prázdný obal ho přidáte.': 'A dragged album cover is saved with the tags; double-click an empty cover to add one.',
    'Nastavení má pevnou velikost a přehlednější podzáložky.': 'Settings have a fixed size and clearer sub-tabs.',
    'Nastavení ukazuje novinky poslední verze.': "Settings show what's new in the latest version.",
    'Instalátor upozorní na nainstalovanou verzi a nabídne aktualizaci nebo odinstalování.': 'The installer detects an installed version and offers to update or uninstall it.',
})

EN.update({   # seznamy v samostatném okně
    'Seznamy v samostatném okně': 'Lists in a separate window',
    'Seznamy': 'Lists',
    'Ekvalizér': 'Equalizer',
    'Předvolba:': 'Preset:',
    'Vlastní': 'Custom',
    'Vynulovat': 'Reset',
    'Rovně': 'Flat',
    'Více basů': 'More bass',
    'Jasnější': 'Brighter',
    'Zvýraznit zpěv': 'Emphasize vocals',
    'Méně ostré': 'Less harsh',
    'Vinyl / kazeta': 'Vinyl / tape',
    'Dvojklikem nebo klávesou Home vrátíte pásmo na 0 dB. Po kliknutí na kolečko ho posunete i šipkami nahoru a dolů.': 'Double-click or press Home to return the band to 0 dB. After clicking the knob you can also move it with the Up and Down arrow keys.',
    'Odpojit okno se seznamy od hlavního okna': 'Detach the list window from the main window',
    'Připojit okno se seznamy k hlavnímu oknu': 'Attach the list window to the main window',
})

HELP = {
    "cs": {
        "icons_only": "Záložky hlavního okna budou mít pouze ikony bez názvu. Název se zobrazí po najetí myší. Záložky v *Nastavení* zůstávají s názvy.",
        "format": "*FLAC 16 bit (CD)* – bezztrátový formát v kvalitě audio CD (16 bit, 44,1 kHz). Zachytí vše, co Spotify přehraje v kvalitě *Velmi vysoká* (Ogg Vorbis 320 kb/s) i *Bezztrátová 16 bit*. Nejlepší a doporučená volba pro remastering a vypálení CD.\n\n*FLAC 24 bit* – bezztrátový, 24 bit, 44,1 kHz. Má smysl jen se *Spotify Premium* v kvalitě *Bezztrátová*, která nabízí FLAC až 24 bit / 44,1 kHz. Soubory jsou asi o polovinu větší, na audio CD se stejně zapíše jako 16 bit.\n\n*MP3 320 kb/s* – ztrátový formát, 44,1 kHz, pro přehrávače a telefony. Pro další remastering není doporučen, protože zvuk by byl komprimován dvakrát.",
        "hide_logs": "Skryje pole s protokolem na všech záložkách. Dole na záložkách pak zůstane jen pruh s průběhem. Upozornění na chyby se dál zobrazují v dialogovém okně.",
        "drive": "Vypalovací mechaniku, způsob vypalování a pracovní složku pro přípravu souborů změníte v *Nastavení* na záložce *Vypalování*. Stav mechaniky vidíte vpravo nahoře v záhlaví: zda je otevřená, zda se médium právě načítá a kolik místa je na prázdném médiu.",
        "compare": "Přepíná mezi původní nahrávkou a remasterovanou verzí na stejném místě skladby, takže hned slyšíte, co remastering změnil. Volba *Stejná hlasitost* ztiší hlasitější verzi na úroveň tišší – porovnáváte tak zvuk (barvu, prostor, dynamiku), ne jen hlasitost. Hlasitější verze totiž obvykle zní na první poslech „lépe“. Porovnání je dostupné u skladeb remasterovaných od spuštění aplikace.",
        "silence": "Najde ve vybraných skladbách (bez výběru ve všech) ticho na začátku (déle než 0,3 s) nebo na konci (déle než 1 s). Takové skladby označí vykřičníkem. Podrobnosti uvidíte po najetí myší a v protokolu. Skladbu si můžete přehrát dvojklikem.",
        "lists_window": "Volba *Seznamy v samostatném okně* přesune seznamy skladeb ze všech záložek do samostatného okna. To se přichytí k levému okraji hlavního okna (když se vlevo nevejde, tak k pravému) a obě okna se pak chovají jako jedno: posouvají se spolu a když změníte výšku jednoho, změní se stejně i výška druhého.\n\nNa spoji přichycených oken je zapnutá *sponka*. Okno se seznamy *odpojíte* jen kliknutím na ni – sponka se rozpojí a zůstane vpravo vedle okna se seznamy. Dokud jsou okna spojená, posunutím jednoho se posune i druhé. *Připojíte* ho tak, že ho myší přetáhnete k levému nebo pravému okraji hlavního okna – samo se přichytí a srovná se na výšku hlavního okna. Připojit ho jde i kliknutím na rozpojenou sponku.\n\nOkno vždy ukazuje seznam záložky, která je otevřená v hlavním okně. Vypnutím volby nebo zavřením okna se seznamy vrátí zpět na záložky. Umístění okna si program pamatuje i pro další spuštění.",
        "eq": "*Ekvalizér* upraví zvuk skladeb v sedmi pásmech od nejhlubších basů (*60 Hz*) po nejvyšší výšky (*15 kHz*). Každé pásmo zesílíte posunutím nahoru nebo zeslabíte posunutím dolů, nejvýš o 12 dB. Když kliknete na kolečko pásma, posunete ho i šipkami *nahoru* a *dolů* na klávesnici (po 0,5 dB). Dvojklikem na posuvník nebo klávesou *Home* vrátíte pásmo na 0 dB.\n\n*Předvolba* nastaví všechna pásma najednou: *Více basů*, *Jasnější*, *Zvýraznit zpěv*, *Méně ostré* nebo *Vinyl / kazeta* (oživí starší nahrávky). Když posuvníky upravíte sami, ukáže se *Vlastní*. Tlačítko *Vynulovat* vrátí všechna pásma na 0 dB.\n\nEkvalizér se použije po přizpůsobení zvuku referenci a před nastavením hlasitosti, takže *Společná hlasitost* i *Max. špička* platí dál. Výsledek si poslechnete v přehrávači tlačítky *Původní* / *Remasterovaná*. Stačí malé změny – obvykle do ±4 dB.",
        "search": "*Hledat v seznamu*\nZadejte část názvu, interpreta, alba nebo názvu souboru – v seznamu zůstanou jen skladby, které text obsahují. Na velikosti písmen ani na diakritice nezáleží. Pokud zadáte víc slov oddělených mezerou, najdou se jen skladby, které obsahují všechna slova.\n\nOstatní skladby se jen dočasně skryjí: zpracují se dál všechny a odebrat nebo smazat se dají jen ty, které vidíte.\n\nHledání otevřete klávesou {find} nebo pravým tlačítkem v seznamu. Šipka dolů nebo Enter přejde na první nalezenou skladbu, Esc nebo ✕ hledání zavře a zobrazí opět všechny skladby. Za úchyt ⠿ vlevo okénko přetáhnete kamkoli na obrazovku, třeba vedle seznamu, aby nezakrývalo skladby.",
        "header_sort": "Standardně můžete kliknutím na název sloupce (např. Název, Délka, LUFS) seřadit seznam skladeb podle tohoto sloupce, dalším kliknutím obráceně.\n\nKdyž volbu zaškrtnete, řazení bude vypnuté. To se hodí, když si pořadí skladeb skládáte ručně a nechcete ho omylem přeházet.",
        "remember": "Seznamy skladeb na záložkách *Remastering*, *Tagy* a *Vypalování* zůstanou zachované i po zavření aplikace. Po novém spuštění v nich najdete stejné soubory včetně pořadí a mezer na CD. Soubory, které mezitím smažete nebo přesunete, v seznamech nebudou. Doporučujeme ponechat zapnuté.",
        "tray": "Zavřením okna aplikaci neukončíte, ale schováte do oznamovací oblasti vpravo dole vedle hodin. Záznam, remastering i vypalování poběží dál. Oranžová tečka na ikoně ukazuje probíhající činnost, po najetí myší uvidíte podrobnosti. Kliknutím na ikonu aplikaci znovu otevřete, pravým tlačítkem ukončíte.",
        "bulk": "Vyplněné tagy a vybraný obal bude uložený ke skladbám. Prázdná pole nic nemění. *Velikost písmen* se změní u názvu, interpreta, alba a žánru. Když vyberete jednu skladbu, pole a obal ukážou její tagy. Každou skladbu můžete upravit také přímo v seznamu dvojklikem. Změny do souborů zapíšete tlačítkem *Uložit tagy*.",
        "disc": "*Audio CD* přehraje každý CD přehrávač – vejde se na něj asi 80 minut hudby. *MP3 disk* je datové CD nebo DVD se soubory MP3 – na CD se vejde asi 4,5 hodiny hudby, na DVD přes 30 hodin (při 320 kb/s). MP3 CD přehraje většina autorádií a přehrávačů, MP3 DVD jen DVD přehrávače a počítače.",
        "widget": "Při minimalizaci bude okno programu schované do oznamovací oblasti a na ploše se objeví malá miniaplikace. Ukazuje, co program právě dělá: nahrávanou skladbu, průběh remasteringu nebo vypalování. Kruh kolem loga ukazuje stav operací a tečka při práci pulzuje. Miniaplikaci přetáhnete myší kamkoli, příště se objeví na stejném místě. Po najetí myší se ukáže křížek, který miniaplikaci zavře a obnoví okno programu. Miniaplikaci zobrazíte kdykoli i z *Menu*.",
        "widget_top": "Miniaplikace se zobrazí nad ostatními okny. Když volbu vypnete, ostatní okna ji mohou překrýt.",
        "no_help": "Po najetí myší na tlačítka, volby a záhlaví sloupců se přestanou ukazovat vysvětlující popisky. Otazníky s nápovědou u tlačítek zůstanou.\n\nCelý text, který se v seznamu nevejde do sloupce (třeba dlouhá cesta k souboru), se po najetí myší ukáže vždy.",
        "cover_search": "Obaly jsou vyhledány podle názvu alba a interpreta. Hledá se ve volné hudební databázi *MusicBrainz*, obrázky poskytuje *Cover Art Archive*. Pro stažení klikněte 2x na obal v seznamu nebo ho uložte tlačítkem *Použít obal*. Obal se stáhne v nejvyšší dostupné kvalitě. Ke skladbám se uloží až tlačítkem *Uložit tagy*, stejně jako obrázek ze souboru. Při neúspěšném hledání zkuste kratší název alba nebo interpreta.\n\nDialog pro přidání se objeví i po dvojkliku na prázdný obrázek alba.",
        "burn_check": "Před vypálením budou soubory v seznamu zkontrolovány a zobrazeno upozornění, zdali je možné médium vypálit či nikoliv.",
        "confirm": "Před každým vypálením se zobrazí souhrn – počet a délka skladeb, mechanika a rychlost – a vypalování začne až po potvrzení. Chrání před omylem spuštěným zápisem na nové médium. Doporučujeme ponechat zapnuté.",
        "chain": "Hotové soubory budou automaticky přidány do další záložky až po zpracování v té předchozí: nahrané skladby do *Remasteringu*, remasterované do *Tagů* a skladby s uloženými tagy do *Vypalování*. Když volbu vypnete, přidáváte soubory na každé záložce ručně. Pokud chcete mít nahrané skladby hned ve všech záložkách, zapněte *Přidávat nahrané soubory do dalších záložek*. Doporučujeme ponechat zapnuté.",
        "rec_all": "Každá nově nahraná skladba se hned po uložení přidá do *Remasteringu*, *Tagů* i *Vypalování*, bez ohledu na to, zda už byla remasterovaná nebo má uložené tagy. Skladby, které v *Záznamu* odeberete ze seznamu nebo smažete z disku, se z ostatních záložek také odeberou. Hodí se, když chcete nahrávky rovnou otagovat nebo vypálit bez remasteringu.",
        "rename": "Po uložení tagů tlačítkem se soubory přejmenují podle vzoru. Mezi vloženými tagy lze použít libovolné oddělovače, např. „*<číslo>. <název> - <interpret>*“. Číslo skladby bude vždy doplněno na dvě číslice (01, 02…). Pod polem uvidíte ukázku výsledného názvu.",
        "ascii": "CD-TEXT podle normy podporuje jen znaky bez diakritiky, takže většina CD přehrávačů a autorádií by znaky s diakritikou zobrazovala chybně nebo vůbec. Názvy se na CD zapíší bez háčků a čárek. Doporučujeme ponechat zapnuté.",
        "nodupes": "Když Spotify nebo jiná aplikace zahraje skladbu, která už je v cílové složce nahraná (stejný název i interpret, na čísle stopy nezáleží), neuloží se a v protokolu uvidíte „Přeskakuji … už je nahraná“. Hodí se při náhodném přehrávání nebo když se playlist opakuje. S vypnutou volbou se skladba uloží znovu a protokol jen upozorní, že už byla nahraná. Funguje u všech aplikací, které sdělují název skladby a interpreta.",
        "m3u": "Uloží seznam skladeb v aktuálním pořadí jako playlist (soubor .m3u8). Otevře ho téměř každý přehrávač (Windows Media Player, VLC, foobar2000, Winamp), i mnohá autorádia a chytré televize. Playlist se standardně ukládá do složky se skladbami a odkazuje na ně relativně, takže funguje, i když celou složku přesunete nebo zkopírujete na flash disk. Pořadí skladeb změníte před uložením přetažením myší nebo klávesami {up} / {down}.",
        "shortcuts": "*Klávesové zkratky*\nKlikněte na klávesu u akce a stiskněte novou – můžete ji kombinovat se Shift, Ctrl nebo Alt. Tlačítko ↺ vrátí výchozí klávesovou zkratku.\n\n*Přehrávač* – klávesy fungují, když je okno přehrávače aktivní.\n*Seznamy skladeb* – přidání skladeb funguje kdekoli na záložce, ostatní klávesy v seznamu, když je v něm označená skladba. Posun nahoru / dolů funguje v seznamech, kde záleží na pořadí: Tagy a Vypalování.\n*Vrátit zpět* vrátí do seznamu naposledy odebrané skladby nebo předchozí pořadí (po posunu, přetažení nebo seřazení podle sloupce). Funguje kdekoli na záložce, opakovaným stiskem jde postupně zpět o víc kroků. Tagy, které jste mezitím upravili, zůstanou. Skladby smazané z disku se neobnovují – najdete je v Koši Windows.\n\nJedna klávesa může v každé části patřit jen jedné akci. Změny nezapomeňte uložit tlačítkem *Uložit*.",
        "player_keys": "*Klávesové zkratky přehrávače*\nMezerník – přehrát / pozastavit\n← / → – o 5 sekund zpět / vpřed\nShift + ← / → – o 30 sekund zpět / vpřed\nHome – prvních 6 sekund (ticho na začátku)\nEnd – posledních 6 sekund (ticho na konci)\nO – přepnout Původní / Remasterovaná (po remasteringu)\nEsc – zavřít přehrávač",
        "autostop": "Záznam se zastaví, když zadaný počet sekund nehraje žádný zvuk – třeba když dohraje album nebo playlist. Poslední skladba se uloží celá a ticho na jejím konci bude oříznuté. Ticho je detekováno až od prvního zvuku, takže můžete v klidu spustit záznam a teprve pak přehrávání. Pozor, pauza delší než zadaný čas záznam také ukončí.",
        "shutdown": "Po skončení záznamu se počítač sám vypne – hodí se třeba při nahrávání celého alba přes noc spolu s volbou *Zastavit záznam po … ticha*. Před vypnutím se na 20 sekund zobrazí dialog, ve kterém lze vypnutí zrušit. Dokud je volba zapnutá, svítí v záhlaví vedle menu oranžová ikona vypínače. Volba se neukládá a po dalším spuštění programu je vypnutá.",
        "skip_ads": "Reklamy se nezaznamenají. Program je pozná na základě informací z přehrávající aplikace: Spotify místo skladby ukazuje „Advertisement“, jiné aplikace posílají do Windows název jako „Advertisement“ či „Reklama“. Během reklamy je v záhlaví zobrazeno „Reklama – nenahrává se“, do protokolu se zapíše délka každé přeskočené reklamy a na konci i jejich počet. Reklamy, které aplikace neoznačují, rozpoznány nejsou. Pro nerušené přehrávání bez reklam použijte placené tarify, např. *Spotify Premium*.",
        "auto_quiet": "Skladba je přebuzená, když její špičky přesahují 0 dBFS (typicky když má Spotify zapnutou *Normalizaci hlasitosti*). Taková skladba bude před uložením rovnoměrně ztišena, aby nejvyšší špička vyšla na −0,1 dBFS. Nic se neuřízne ani nezkreslí, skladba bude jen nepatrně tišší. Bez této volby se špičky nad 0 dBFS při uložení uříznou a zvuk se zkreslí.",
        "partial": "Neúplná skladba vznikne, pokud záznam spustíte ve chvíli, kdy píseň již hraje, nebo ho zastavíte před jejím koncem. Takové skladby se standardně neukládají. Zapněte, jen pokud chcete zachovat i neúplnou část skladby.",
        "trim": "Odstraní ticho a šum na začátku či na konci skladby. Nástup prvního tónu zůstane zachovaný a konec dostane krátké tiché doznění, aby nelupal. Preferované mezery mezi skladbami pak nastavíte na záložce *Vypalování*. Doporučujeme ponechat zapnuté.",
        "simulate": "Vypalování v testovacím režimu. Na disk nebude nic zapsáno. Slouží pro ověření, že standardní vypálení projde bez chyb.",
        "loudness": "*Společná hlasitost* srovná všechny skladby na stejnou vnímanou hlasitost, která se měří v jednotkách LUFS. Čím nižší číslo, tím tišší výsledek: −14 LUFS odpovídá hlasitosti streamovacích služeb a šetří dynamiku i analogovou techniku, běžná komerční CD mívají −9 až −10 LUFS. *Max. špička* určuje, jak blízko maximu (0 dBFS) smí být nejhlasitější místo skladby, doporučená hodnota −0,5 dBFS chrání před přebuzením. Pokud si nejste jistí, ponechte výchozí hodnoty −14 LUFS a −0,5 dBFS. V seznamu skladeb vidíte u každé skladby její současnou hlasitost (sloupec *LUFS*) a nejvyšší špičku (sloupec *Špička*); špička 0,0 je zvýrazněna, protože skladba může být přebuzená.",
        "verify": "Po vypálení aplikace přečte z disku seznam stop a CD-TEXT a porovná je s tím, co mělo být zapsáno.",
        "meter_pos": "*Pozice* určuje, kde se na záložce *Záznam* zobrazuje ukazatel úrovně: *Vodorovná*, *Svislá vlevo* nebo *Svislá vpravo*.\n\nPokud je na podzáložce *Záložky* zvoleno zobrazení *Vlevo*, pozice se ignoruje. Ukazatel úrovně záznamu se v takovém případě zobrazuje pevně vlevo pod záložkami.",
    },
    "en": {
        "icons_only": "The main window tabs show only an icon without a name. The name appears when you hover over it. The tabs in *Settings* keep their names.",
        "format": "*FLAC 16 bit (CD)* – lossless format in audio CD quality (16-bit, 44.1 kHz). It captures everything Spotify plays at *Very high* quality (Ogg Vorbis 320 kbps) and *Lossless 16-bit*. The best and recommended choice for remastering and burning a CD.\n\n*FLAC 24 bit* – lossless, 24-bit, 44.1 kHz. Only worth it with Spotify Premium at *Lossless* quality, which offers FLAC up to 24-bit / 44.1 kHz. Files are about half as large again; an audio CD gets 16-bit anyway.\n\n*MP3 320 kb/s* – lossy format, 44.1 kHz, for players and phones. Not recommended for further remastering, as the sound would be compressed twice.",
        "hide_logs": "Hides the log on all tabs. Only the progress bar then stays at the bottom of the tabs. Error messages are still shown in a dialog.",
        "drive": "You change the burner drive, the burning method and the working folder for preparing files in *Settings* on the *Burning* tab. The drive status is shown at the top right of the header: whether it is open, whether a disc is loading and how much space a blank disc has.",
        "compare": "Switches between the original recording and the remastered version at the same point in the track, so you can hear right away what remastering changed. *Same loudness* turns the louder version down to the level of the quieter one, so you compare the sound (tone, space, dynamics) rather than just loudness; the louder version usually sounds \"better\" at first listen. Comparison is available for tracks remastered since the app was started.",
        "silence": "Goes through the selected tracks (all of them if none are selected) and finds needless silence at the start (over 0.3 s) or at the end (over 1 s). Such tracks are marked with an exclamation mark; hover over them or see the log for details. You can also play a track by double-clicking it.",
        "lists_window": "*Lists in a separate window* moves the track lists of all tabs into a separate window. It snaps to the left edge of the main window (or to the right one if there is no room on the left) and both windows then behave as one: they move together, and when you change the height of one, the other one changes the same way.\n\nA closed *clip* sits on the joint of the attached windows. The list window is *detached* only by clicking it – the clip opens and stays on the right side of the list window. While the windows are joined, moving one moves the other. To *attach* it, drag it with the mouse to the left or right edge of the main window – it snaps into place and takes the main window's height. Clicking the open clip attaches it too.\n\nThe window always shows the list of the tab open in the main window. Turning the option off or closing the window puts the lists back on the tabs. The window position is remembered for the next start.",
        "eq": "The *Equalizer* adjusts the sound of tracks in seven bands from the deepest bass (*60 Hz*) to the highest treble (*15 kHz*). Move a band up to boost it or down to cut it, by up to 12 dB. After clicking a band's knob, you can also move it with the *Up* and *Down* arrow keys (in 0.5 dB steps). Double-click the slider or press *Home* to return the band to 0 dB.\n\n*Preset* sets all bands at once: *More bass*, *Brighter*, *Emphasize vocals*, *Less harsh* or *Vinyl / tape* (livens up older recordings). When you move the sliders yourself, *Custom* is shown. *Reset* returns all bands to 0 dB.\n\nThe equalizer is applied after matching the reference and before setting the loudness, so *Common loudness* and *Max. peak* still apply. Listen to the result in the player with *Original* / *Remastered*. Small changes are enough – usually within ±4 dB.",
        "search": "*Search the list*\nType part of a title, artist, album or file name – only tracks containing the text stay visible. Case and accents do not matter, if you type several words separated by spaces, only tracks containing all of them are found.\n\nThe other tracks are only hidden for now: all of them are still processed, and only the ones you see can be removed or deleted.\n\nOpen the search with {find} or the right-click menu in the list. Down arrow or Enter moves to the first match, Esc or ✕ closes the search and shows all tracks again. Drag the ⠿ handle on the left to move the box anywhere on the screen, e.g. next to the list so it does not cover tracks.",
        "header_sort": "By default you can click a column name (e.g. Name, Length, LUFS) to sort the track list by that column, click again to reverse.\n\nWhen this is ticked, sorting is turned off. Useful when you arrange the track order by hand and do not want to mix it up by accident.",
        "remember": "The track lists on the *Remastering*, *Tags* and *Burning* tabs are kept after you close the app. When you start it again, you'll find the same files there, including their order and CD gaps. Files you've deleted or moved in the meantime are skipped. We recommend keeping this on.",
        "tray": "Closing the window doesn't quit the app, it hides it in the notification area at the bottom right next to the clock. Recording, remastering and burning keep running. An orange dot on the icon shows ongoing activity; hover over it for details. Click the icon to reopen the app, right-click it to quit.",
        "bulk": "The filled-in tags and the chosen cover will be saved to the tracks. Empty fields change nothing. *Letter case* changes the title, artist, album and genre. When you select a single track, the fields and cover show its tags. You can also edit any track right in the list by double-clicking. You write the changes to the files with *Save tags*.",
        "disc": "An *Audio CD* plays in any CD player and holds about 80 minutes of music. An *MP3 disc* is a data CD or DVD with MP3 files – a CD holds about 4.5 hours of music, a DVD over 30 hours (at 320 kb/s). Most car stereos and players play MP3 CDs; MP3 DVDs play only in DVD players and computers.",
        "widget": "When minimized, the app window hides in the notification area and a small widget appears on the desktop. It shows what the app is doing: the track being recorded, the progress of remastering or burning. The ring around the logo shows the progress and the dot pulses while working. Drag the widget anywhere with the mouse; next time it appears in the same place. Hovering shows a cross that closes the widget and restores the app window. You can also show the widget any time from the *Menu*.",
        "widget_top": "The widget stays visible above other windows. If you turn this off, other windows may cover it.",
        "no_help": "Explanatory tooltips stop appearing when you hover over buttons, options and column headers. The question marks with help next to the buttons stay.",
        "cover_search": "Covers are searched by album title and artist. The search uses the free music database *MusicBrainz*, the images come from the *Cover Art Archive*. To download, double-click a cover in the list or save it with the *Use cover* button. The cover is downloaded in the highest available quality. It is saved to the tracks only with the *Save tags* button, just like an image from a file. If the search fails, try a shorter album title or artist.\n\nThe dialog for adding a cover also opens when you double-click the empty album picture.",
        "burn_check": "Before burning, the files in the list are checked and a notice shows whether the disc can be burned or not.",
        "confirm": "Before each burn a summary is shown – the number and length of tracks, the drive and the speed – and burning starts only after you confirm. It protects against starting a write to a new disc by mistake. We recommend keeping this on.",
        "chain": "Finished files are added to the next tab automatically only after they're processed on the previous one: recorded tracks to *Remastering*, remastered ones to *Tags* and tracks with saved tags to *Burning*. If you turn it off, you add files on each tab yourself. If you want recorded tracks on all tabs right away, turn on *Add recorded files to the other tabs*. We recommend keeping this on.",
        "rec_all": "Each newly recorded track is added to *Remastering*, *Tags* and *Burning* right after it's saved – whether or not it has been remastered or had its tags saved. Tracks you remove from the list or delete from disk on the *Recording* tab are removed from the other tabs too. Handy when you want to tag or burn recordings straight away without remastering.",
        "rename": "After you save the tags with the button, the files are renamed by the pattern. You can use any separators between the inserted tags, e.g. \u201c*<number>. <title> - <artist>*\u201d. The track number is always padded to two digits (01, 02…). Below the field you'll see an example of the resulting name.",
        "ascii": "By the standard, CD-TEXT only supports characters without accents, so most CD players and car stereos would show accented characters wrongly or not at all. Titles are written to the CD without accents. We recommend keeping this on.",
        "nodupes": "When Spotify or another app plays a track that is already recorded in the target folder (same title and artist, the track number does not matter), it is not saved again and the log shows \"Skipping … already recorded\". Useful with shuffle or when a playlist repeats. With the option off the track is saved again and the log only notes that it was already recorded. Works with every app that reports the track title and artist.",
        "m3u": "Saves the track list in the current order as a playlist (.m3u8 file). Almost every player opens it – Windows Media Player, VLC, foobar2000, Winamp – as do many car stereos and smart TVs. The playlist is saved in the folder with the tracks by default and refers to them relatively, so it keeps working even when you move the whole folder or copy it to a USB stick. Before saving, change the order by dragging with the mouse or with the keys {up} / {down}.",
        "shortcuts": "*Keyboard shortcuts*\nClick the key next to an action and press a new one – you can combine it with Shift, Ctrl or Alt. The ↺ button restores the default shortcut.\n\n*Player* – the keys work when the player window is active.\n*Track lists* – adding tracks works anywhere on the tab, the other keys in the list when a track is selected in it. Move up / down works in the lists where order matters: Tags and Burning.\n*Undo* puts the last removed tracks back into the list or restores the previous order (after moving, dragging or sorting by a column). It works anywhere on the tab; press it again to go back more steps. Tags you edited in the meantime stay. Tracks deleted from disk do not come back – you will find them in the Windows Recycle Bin.\n\nIn each part, one key can belong to one action only. Don't forget to save the changes with *Save*.",
        "player_keys": "*Player keyboard shortcuts*\nSpace – play / pause\n← / → – 5 seconds back / forward\nShift + ← / → – 30 seconds back / forward\nHome – first 6 seconds (silence at the start)\nEnd – last 6 seconds (silence at the end)\nO – switch Original / Remastered (after remastering)\nEsc – close the player",
        "autostop": "Recording stops by itself when no sound plays for the given number of seconds – for example when an album or playlist ends. The last track is saved complete and the silence at its end is trimmed. Silence is counted only from the first sound, so you can start recording first and playback afterwards. Note that a pause longer than the given time also ends the recording.",
        "shutdown": "When recording ends, the computer shuts down by itself – handy, for example, when recording a whole album overnight together with *Stop recording after … of silence*. Before shutting down, a 20-second dialog appears in which you can cancel it. While the option is on, an orange power icon lights up in the header next to the menu. The option is not saved and is off the next time the program starts.",
        "skip_ads": "Ads are not saved to the recording. Re-Master recognises them from what the playing app reports: Spotify shows \"Advertisement\" instead of a track, other apps send a title such as \"Advertisement\" to Windows. During an ad the header shows \"Ad – not recording\", the log notes the length of each skipped ad and their total at the end. Ads the app does not label are not recognised. For uninterrupted listening without ads, use a paid plan such as Spotify Premium.",
        "auto_quiet": "If a track is clipping (peaks above 0 dBFS, typically when Spotify has *Volume normalization* on), the whole track is evenly turned down before saving so that the highest peak lands at −0.1 dBFS. Nothing is cut off or distorted, the track is just slightly quieter. Without this option, peaks above 0 dBFS are cut off when saving and the sound is distorted.",
        "partial": "A track is incomplete when you start recording while the song is already playing or stop before it ends. Such tracks aren't saved by default. Turn it on only if you want to keep an incomplete part of a track too.",
        "trim": "Removes silence and noise at the start or end of each track. The first note's attack is kept and the end gets a short fade so it doesn't click. You then set your preferred gaps between tracks on the *Burning* tab. We recommend keeping this on.",
        "simulate": "Burning in test mode. Nothing is written to the disc. Use it to check that a normal burn will go through without errors.",
        "loudness": "*Common loudness* brings all tracks to the same perceived loudness, measured in LUFS units. "
                    "The lower the number, the quieter the result: −14 LUFS matches streaming services and preserves "
                    "dynamics as well as analog equipment, while typical commercial CDs are around −9 to −10 LUFS. Max. peak "
                    "sets how close to the maximum (0 dBFS) the loudest point of a track may get; the recommended −0.5 dBFS "
                    "prevents clipping. If you're not sure, keep the defaults of −14 LUFS and −0.5 dBFS. The track list shows each track's current loudness (*LUFS* column) and highest peak (*Peak* column); a peak of 0.0 is highlighted because the track may be clipping.",
        "verify": "After burning, the application reads the track list and CD-TEXT back from the disc and compares them with what should have been written.",
        "meter_pos": "*Recording level position* sets where the level meter is shown on the *Recording* tab.\n\nIf *Left* is chosen in the *Tabs* settings, the position is ignored. In that case the recording level meter is always shown on the left below the tabs.",
    },
}


def help_text(key):
    if LANG in ("cs", "en"):
        return HELP[LANG][key]
    return _table(LANG).HELP.get(key) or HELP["cs" if LANG == "sk" else "en"][key]
