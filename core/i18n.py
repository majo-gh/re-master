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
    "Záznam ze streamovací služby Spotify, remastering podle referenční skladby a vypalování audio CD s CD-TEXTem.":
        "Recording from the Spotify streaming service, remastering to a reference track and burning audio CDs with CD-TEXT.",
    "Autor: {a}": "Author: {a}", "Webové stránky:": "Website:",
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
    "Záznam ze služby Spotify je určen jen pro soukromou potřebu. Podmínky služby Spotify nahrávání nepovolují.":
        "Recording from Spotify is for private use only. Spotify's terms don't allow recording.",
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


EN.update({
    "Zastavuji po dokončení aktuální skladby…": "Stopping after the current track…",
    "Jen aplikace Spotify": "Spotify app only",
    "Veškeré zvuky z počítače": "All sounds from the computer",
    "Tagy": "Tags", "Žánr:": "Genre:",
    "Postup: doporučujeme placený tarif Spotify Premium – je bez reklam a jen v něm lze nastavit nejvyšší kvalitu zvuku. Ve Spotify vypněte Prolínání skladeb, Automix a Normalizaci hlasitosti, kvalitu nastavte na Velmi vysoká. Hlasitost Spotify i Windows na 100 %. Klikněte na Začít nahrávat, pak ve Spotify spusťte album od první skladby. Se zdrojem „Jen aplikace Spotify“ se nenahraje nic jiného (video, upozornění). Se zdrojem „Veškeré zvuky z počítače“ během záznamu nepouštějte jiné zvuky.":
        "How to: we recommend the paid Spotify Premium plan – it has no ads and only it offers the highest sound quality. In Spotify turn off Crossfade, Automix and Normalize volume and set quality to Very high. Set Spotify and Windows volume to 100 %. Click Start recording, then play the album in Spotify from the first track. With the “Spotify app only” source nothing else is recorded (videos, notifications). With “All sounds from the computer” don't play other sounds while recording.",
    "Automaticky oříznout ticho": "Trim silence automatically",
    "Zastaveno – zpracováno {d} z {n} skladeb": "Stopped – {d} of {n} tracks processed",
    "Zapsat bez diakritiky": "Write without accents",
    "Zápis": "Writing",
    "Vestavěná aplikace (CDRDAO)": "Built-in application (CDRDAO)",
    "Externí aplikace ImgBurn": "External application ImgBurn",
    " (není nainstalována)": " (not installed)",
    "Test zápisu bez vypálení": "Test write without burning",
    "💿 Vypálit Audio CD": "💿 Burn Audio CD",
    "V mechanice {d} je prázdné {m} – {t} volného místa": "Blank {m} in drive {d} – {t} free",
    "Znovu načíst mechaniky (např. po připojení externí vypalovačky)": "Reload drives (e.g. after connecting an external burner)",
    "Skladeb: {n}   Celkem: {t} z {cap}": "Tracks: {n}   Total: {t} of {cap}",
    "   ⚠ Nevejde se na CD!": "   ⚠ Doesn't fit on the CD!",
    "Chybí disk": "No disc",
    "V mechanice {d} není disk. Vložte prázdné CD-R a spusťte vypalování znovu.": "There's no disc in drive {d}. Insert a blank CD-R and start burning again.",
    "Disk není prázdný": "Disc isn't blank",
    "Disk v mechanice {d} už obsahuje data. Vložte prázdné CD-R, nebo smazané CD-RW.": "The disc in drive {d} already contains data. Insert a blank CD-R or an erased CD-RW.",
    "Nevhodný disk": "Unsuitable disc",
    "V mechanice {d} je {m}. Audio CD lze vypálit jen na CD-R nebo CD-RW.": "Drive {d} contains a {m}. An audio CD can only be burned to CD-R or CD-RW.",
    "Nedostatek místa": "Not enough space",
    "Skladby trvají {t}, ale na vložený disk se vejde jen {cap}. Odeberte některé skladby, nebo použijte 80minutové CD-R.":
        "The tracks last {t} but the inserted disc only holds {cap}. Remove some tracks or use an 80-minute CD-R.",
    "Nejdřív přidejte skladby.": "Add tracks first.",
    "Vložte prázdné CD-R do mechaniky {d}": "Insert a blank CD-R into drive {d}",
    "Mechanika nenalezena": "No drive found",
    "Nebyla nalezena žádná vypalovací mechanika. Připojte ji a klikněte na tlačítko ⟳ vedle výběru mechaniky.":
        "No CD writer was found. Connect it and click the ⟳ button next to the drive list.",
    "Vybraná vypalovací aplikace není k dispozici.": "The selected burning application isn't available.",
    "Disk v mechanice {d} není prázdný": "The disc in drive {d} isn't blank",
    "Vypalování probíhá v okně ImgBurn.": "Burning runs in the ImgBurn window.",
    "V mechanice {d} je {m} – pro audio CD vložte CD-R": "Drive {d} contains a {m} – insert a CD-R for an audio CD",
    "Zkušební zápis…": "Test write…",
    "Zkušební zápis proběhl bez chyb": "Test write finished without errors",
    "Zkušební zápis proběhl bez chyb.": "Test write finished without errors.",
    "Vypáleno bez chyb – vložte další prázdné CD-R": "Burned without errors – insert another blank CD-R",
    "Vypalování se nezdařilo": "Burning failed",
    "Vypalovací mechanika nebyla nalezena": "No CD writer found",
    "Zkušební zápis – {p} %": "Test write – {p} %",
    "Kontroluji vypálený disk…": "Verifying the burned disc…",
    "Kontrola v pořádku: {n} stop{cdtext}.": "Verification OK: {n} tracks{cdtext}.",
    ", CD-TEXT přečten": ", CD-TEXT read",
    "Skladby se na vložený disk nevejdou. Použijte 80minutové CD-R, nebo odeberte některé skladby.":
        "The tracks don't fit on the inserted disc. Use an 80-minute CD-R or remove some tracks.",
    "Do mechaniky {d} je vložený disk, na který nelze zapsat audio CD. Použijte prázdné CD-R.":
        "The disc in drive {d} can't hold an audio CD. Use a blank CD-R.",
    "Zápis se nezdařil": "Write failed",
    "Při zápisu došlo k chybě. Zkuste nižší rychlost vypalování (např. 8x) a nové CD-R. Tento disk už nejspíš nepůjde použít.":
        "An error occurred while writing. Try a lower burning speed (e.g. 8x) and a new CD-R. This disc probably can't be used anymore.",
    "Mechanika není dostupná": "Drive not available",
    "Mechaniku {d} nelze otevřít. Zavřete ostatní programy, které s mechanikou pracují (přehrávač, jiný vypalovací program), případně spusťte Re-Master jako správce.":
        "Drive {d} can't be opened. Close other programs using the drive (player, another burning program) or run Re-Master as administrator.",
    "Vypalování se nezdařilo. Podrobnosti najdete v protokolu pod tlačítky.": "Burning failed. Details are in the log below the buttons.",
    "Kontrola se nezdařila": "Verification failed",
    "Vypálený disk se nepodařilo přečíst. Zkuste ho přehrát v přehrávači.": "The burned disc couldn't be read. Try playing it in a player.",
    "Na disku je {got} stop místo {want}.": "The disc has {got} tracks instead of {want}.",
})


HELP = {
    "cs": {
        "ascii": "Doporučujeme nechat zapnuté. CD-TEXT podle normy spolehlivě podporuje jen znaky bez diakritiky, "
                 "takže většina CD přehrávačů a autorádií by české znaky jako č, ř, ž zobrazila chybně nebo vůbec. "
                 "Názvy se na CD zapíší bez háčků a čárek (např. „Druha tvar“), vaše soubory ani tagy se nemění.",
        "partial": "Doporučujeme nechat vypnuté. Neúplná skladba vznikne, když záznam spustíte, až skladba hraje, "
                   "nebo ho zastavíte před jejím koncem. Takové skladby se standardně neukládají, aby se na CD "
                   "nedostaly useknuté písně. Zapněte, jen pokud chcete zachovat i část skladby.",
        "trim": "Doporučujeme nechat zapnuté. Odstraní ticho a šum na začátku a na konci skladby. Nástup prvního "
                "tónu zůstane zachovaný a konec dostane krátké doznění, aby nelupal. Mezery mezi skladbami pak "
                "nastavíte přesně na záložce Vypalování.",
        "simulate": "Mechanika projde celým vypalováním, ale laser na disk nic nezapíše. Hodí se k ověření, "
                    "že vypalování s vaší mechanikou a diskem funguje. Disk zůstane prázdný a lze ho pak normálně vypálit.",
        "verify": "Po vypálení aplikace přečte z disku seznam stop a CD-TEXT a porovná je s tím, co se mělo zapsat. "
                  "Trvá to jen pár sekund a odhalí vadně vypálený disk.",
    },
    "en": {
        "ascii": "We recommend keeping this on. By the standard, CD-TEXT reliably supports only characters without "
                 "accents, so most CD players and car stereos would show accented letters wrongly or not at all. "
                 "Titles are written without accents (e.g. “Druha tvar”); your files and tags aren't changed.",
        "partial": "We recommend keeping this off. A track is incomplete when you start recording while it's already "
                   "playing or stop before it ends. Such tracks aren't saved by default so cut-off songs don't end up "
                   "on your CD. Turn it on only if you want to keep part of a track.",
        "trim": "We recommend keeping this on. Removes silence and noise at the start and end of each track. The "
                "first note's attack is kept and the end gets a short fade so it doesn't click. You then set the "
                "exact gaps between tracks on the Burning tab.",
        "simulate": "The drive goes through the whole burning process but the laser doesn't write anything. Use it "
                    "to check that burning works with your drive and disc. The disc stays blank and can be burned normally.",
        "verify": "After burning, the application reads the track list and CD-TEXT back from the disc and compares "
                  "them with what should have been written. It only takes a few seconds and reveals a faulty disc.",
    },
}


def help_text(key):
    return HELP["en" if LANG == "en" else "cs"][key]
