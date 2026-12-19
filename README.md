# Re-Master

Aplikace pro Windows 10/11. Nahoře má hlavičku s animovaným pruhem, který ukazuje, co se právě děje (záznam, mastering, vypalování). Vpravo nahoře se přepíná vzhled. Rozhraní je česky, slovensky, anglicky, německy a polsky. Aplikace má čtyři záložky:

1. **Záznam ze Spotify.** V reálném čase nahrává zvuk, který přehrává Spotify, stejně jako Audials. Skladby rozdělí podle názvu v okně Spotify a uloží je jako FLAC s tagy (interpret, název, číslo, album, rok, žánr).
2. **Remaster.** Zvuk skladeb přizpůsobí zvolené referenční skladbě (Matchering), sjednotí hlasitost (LUFS) a ořízne ticho. Tagy i obaly zachová.
3. **Tagy.** Úprava interpreta, názvu, čísla, alba, roku, žánru a obalu, přejmenování souborů podle tagů.
4. **Vypalování.** Připraví audio CD s volitelnou mezerou před každou skladbou a s CD-TEXTem, nebo datový disk s MP3. Vypaluje vestavěným modulem cdrdao, volitelně přes ImgBurn.

Plné informace a nápověda jsou na https://remasteraudio.com.

## Hotový instalátor (GitHub Actions)

Repozitář obsahuje automatické sestavení `.github/workflows/build.yml`. Po každém nahrání změn do větve `main` sestaví GitHub na serveru s Windows:

1. vypalovací modul **cdrdao 1.2.6** (v prostředí Cygwin),
2. program **ReMaster.exe** (PyInstaller, se všemi knihovnami, bez nutnosti instalovat Python),
3. instalátor **ReMaster-Setup-1.16.exe** (Inno Setup), který obsahuje aplikaci, cdrdao, licenci GPL a zdrojové kódy.

Instalátor najdete na GitHubu v záložce **Actions** → poslední běh → **Artifacts** → `ReMaster-Setup`. Když se na `main` dostane nové číslo verze (`VERSION` v `app.py`, `AppVersion` v `packaging/ReMaster.iss`), sestavení samo vytvoří značku `v<verze>` a vydání v záložce **Releases** s instalátorem. Ruční vytvoření značky `v*` funguje dál.

## Kontroly změn

Každý pull request a každé nahrání do `main` projde rychlými kontrolami (`.github/workflows/checks.yml`), takže chyba se ukáže dřív než při sestavení instalátoru:

- **Lint** (ruff, nastavení v `ruff.toml`): chyby syntaxe, nedefinovaná jména a podobné skutečné chyby,
- **Načtení modulů** (`tests/check_imports.py`): všechny moduly i ty, které se načítají až za běhu,
- **Překlady** (`tests/check_i18n.py`): každý text v `tr()` má překlad do en, de a pl a překlady nemají cizí zástupné symboly `{x}`,
- **Zkouška spuštění** (`tests/smoke_start.py`): otevře hlavní okno ve všech jazycích a vzhledech a projde záložky.

Totéž lze spustit i doma: `pip install ruff`, `ruff check .` a `python tests/smoke_start.py` (a další skripty ve složce `tests`).

## Ruční instalace ze zdrojových kódů

1. Rozbalte složku kamkoli, například do `C:\ReMaster`, a nainstalujte Python 3.11.
2. V této složce vytvořte prostředí a nainstalujte knihovny: `py -3.11 -m venv .venv` a `.venv\Scripts\python -m pip install -r requirements.txt`. Při první instalaci se stahují knihovny, což trvá několik minut.
3. Aplikaci spouštějte příkazem `.venv\Scripts\pythonw app.py`.
4. Běžným uživatelům doporučujeme hotový instalátor `ReMaster-Setup-X.XX.exe` z vydání na GitHubu.
5. Instalátor obsahuje vypalovací modul cdrdao. Při ruční instalaci ze zdrojových kódů ho nemáte, a proto pro vypalování nainstalujte **ImgBurn** (zdarma, https://www.imgburn.com). Při instalaci odmítněte případné nabídky dalších programů.

## Záznam: jak získat celé skladby

- Ve Spotify vypněte **Prolínání skladeb**, **Automix** a **Normalizaci hlasitosti**. Kvalitu streamování nastavte na **Velmi vysoká**.
- Hlasitost ve Spotify i ve Windows nastavte na 100 %. Kontrolujte ukazatel úrovně.
- Nejdřív klikněte na **Začít nahrávat** a teprve potom ve Spotify spusťte první skladbu. Když už skladba hraje, záznam z ní bude neúplný a ve výchozím nastavení se neuloží.
- **Zdroj zvuku „Jen Spotify“** (Windows 11): nahrává se pouze zvuk aplikace Spotify. Video, upozornění ani jiné programy se do záznamu nedostanou a Spotify přitom normálně slyšíte. Pokud Spotify během záznamu zavřete a znovu spustíte, záznam zastavte a spusťte znovu.
- **Zdroj zvuku „Vše, co hraje v počítači“** (i Windows 10): nahrává se celý zvuk počítače, takže během záznamu nepouštějte nic jiného.
- Pozastavení skladbu nerozdělí. Reklamy (Spotify Free) se neukládají.
- Předěl mezi skladbami se hledá v tichu poblíž změny názvu. Úlomky začátku další skladby proto nezůstávají na konci předchozí, jak se to stávalo v Audials.

Záznam je určen pro soukromé účely. Podmínky služby Spotify nahrávání obsahu neumožňují, takže za jeho použití odpovídáte vy.

## Remaster

- Přidejte skladby a vyberte referenční skladbu. Výchozí hodnoty jsou −14 LUFS a špička nejvýš −0,5 dBFS. Výstup je FLAC 16 bit, tedy přímo pro CD.
- Limiter se nepoužívá. Kdyby skladba po zesílení přebuzovala, bude raději o pár dB tišší a v protokolu se objeví upozornění. Je to šetrné k analogové technice.
- Referenční skladba se jen ořízne a srovná na stejnou hlasitost, zvuk se jí nemění.

## CD

- Pořadí skladeb se načte z tagu čísla skladby. Měnit ho můžete tlačítky Nahoru a Dolů.
- **Mezera před (s)** se nastavuje u každé skladby zvlášť. Hodnota 0 znamená plynulé navázání. První skladba má podle normy vždy 2 s.
- CD-TEXT (album, interpret, názvy skladeb) se standardně zapisuje bez diakritiky, protože většina přehrávačů neumí české znaky.
- **Jen připravit obraz** vytvoří `disc.cue` a soubory WAV, které lze vypálit i jiným programem.
