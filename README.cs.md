# Re-Master

[English](README.md) · **Čeština** · [Slovenčina](README.sk.md) · [Deutsch](README.de.md) · [Polski](README.pl.md)

![Re-Master – recording, remastering, tagging and CD burning](docs/images/re-master.png)

**Re-Master** je aplikace pro Windows 10 a 11, která vás provede celou cestou hudby nebo mluveného slova od nahrávky až po hotové CD. Skladby nahraje ze streamovacích služeb a hudebních aplikací v bezztrátové kvalitě, sjednotí jejich zvuk a hlasitost, doplní tagy a obal alba a nakonec je vypálí na audio CD nebo MP3 disk.

Aplikace je zdarma a s otevřeným zdrojovým kódem (licence GPL-3). Rozhraní je česky, slovensky, anglicky, německy a polsky. Hotový instalátor najdete v sekci **[Releases](https://github.com/majo-gh/re-master/releases/latest)**, plné informace a nápovědu na **https://remasteraudio.com**.

## Co nabízí jednotlivé záložky

Záložky na sebe navazují: hotové skladby se samy posouvají do další záložky (**Záznam → Remastering → Tagy → Vypalování**). Skladby můžete do kterékoli záložky přidat i ručně nebo přetáhnout z Průzkumníka.

### 1. Záznam
- Nahrává v reálném čase hudbu ze **streamovacích služeb a hudebních aplikací**: buď jen z vybrané aplikace, nebo veškerý zvuk počítače. Pro Spotify je navíc připravená samostatná volba.
- Skladby sám rozdělí podle názvu, který přehrávající aplikace posílá do Windows, a uloží je jako **FLAC 16 bit**, **FLAC 24 bit** nebo **MP3 320 kb/s** s tagy (interpret, název, číslo, album, rok, žánr).
- Předěl mezi skladbami hledá v tichu, takže na konci skladby nezůstávají úlomky další. Neúplné skladby standardně neukládá.
- Umí **nenahrávat reklamy**, přeskočit už nahrané skladby a automaticky ztišit přebuzenou skladbu.
- Záznam se může sám zastavit po zadané době ticha nebo když začne hrát jiný interpret, a potom i vypnout počítač. Hodí se pro nahrávání přes noc.
- Ukazatel úrovně v šesti vzhledech, upozornění na přebuzení a spuštění záznamu klávesovou zkratkou i mimo okno aplikace.

### 2. Remastering
- Přizpůsobí zvuk skladeb zvolené **referenční skladbě** (Matchering), takže celé album zní vyrovnaně.
- Sjednotí hlasitost na zvolenou hodnotu **LUFS** (výchozí −14 LUFS) s hlídáním nejvyšší špičky, bez limiteru a bez zkreslení.
- Ořízne ticho a šum na začátku a konci skladby. Najde skladby s dlouhým tichem.
- Za běhu ukazuje zpracovávanou skladbu, nové hodnoty LUFS a špičky a odhad zbývajícího času.
- Uchovává **zálohy původních skladeb**, takže remasterovanou skladbu můžete vrátit do původní podoby.
- Ve vestavěném přehrávači porovnáte původní a remasterovanou verzi na stejném místě, i při stejné hlasitosti.

### 3. Tagy
- Úprava interpreta, názvu, čísla, alba, roku a žánru u jedné skladby nebo hromadně u více skladeb najednou.
- Automatické očíslování skladeb podle pořadí v seznamu a sjednocení velikosti písmen.
- **Obal alba** ze souboru, přetažením nebo vyhledaný a stažený z internetu (MusicBrainz a Cover Art Archive).
- Přejmenování souborů podle tagů podle vlastního vzoru, například „01. Název - Interpret“.

### 4. Vypalování
- Vypálí **audio CD** (s volitelnou mezerou před každou skladbou a s CD-TEXTem) nebo **MP3 disk** na CD či DVD.
- Před vypálením zkontroluje skladby a ukáže, jestli se na médium vejdou. Zaplnění disku vidíte už při skládání seznamu.
- Vypaluje vestavěným modulem cdrdao, případně přes ImgBurn. Umí testovací vypálení a po vypálení kontrolu zapsaných stop a CD-TEXTu.
- Seznam lze uložit jako playlist (.m3u8) nebo jen připravit obraz disku (CUE + WAV) pro jiný vypalovací program.

## Pro všechny záložky
- **Vestavěný přehrávač**: dvojklik na skladbu ji přehraje, s průběhem zvuku, hlasitostí a poslechem začátku a konce skladby.
- Seznamy ukazují hlasitost (LUFS) a špičku každé skladby, umí hledat, řadit podle sloupců a vracet změny zpět.
- Seznamy skladeb i protokoly zůstanou zachované i po vypnutí počítače. Volitelně mohou být seznamy na všech záložkách stejné.
- Kontrola volného místa na disku, vlastní klávesové zkratky, světlý a tmavý vzhled s volbou barvy.
- Miniaplikace na ploše a ikona v oznamovací oblasti ukazují, co program právě dělá.
- Nápověda „?“ u každé důležité volby.

## Záznam: jak získat celé skladby

- V přehrávající aplikaci vypněte prolínání skladeb, automatický mix a normalizaci hlasitosti a kvalitu zvuku nastavte na nejvyšší.
- Hlasitost v aplikaci i ve Windows nastavte na 100 %. Kontrolujte ukazatel úrovně.
- Nejdřív klikněte na **Začít nahrávat** a teprve potom spusťte první skladbu. Když už skladba hraje, záznam z ní bude neúplný a ve výchozím nastavení se neuloží.
- **Zdroj zvuku „Jen vybraná aplikace“** (Windows 11): nahrává se pouze zvuk zvolené aplikace. Video, upozornění ani jiné programy se do záznamu nedostanou a hudbu přitom normálně slyšíte. Volba **„Jen aplikace Spotify“** funguje stejně a aplikaci Spotify vybere sama.
- **Zdroj zvuku „Veškeré zvuky z počítače“** (i Windows 10): nahrává se celý zvuk počítače, takže během záznamu nepouštějte nic jiného.
- Pozastavení skladbu nerozdělí. Reklamy, které aplikace označuje, se neukládají.

Záznam je určen pro soukromé účely. Podmínky některých služeb nahrávání obsahu neumožňují, takže za jeho použití odpovídáte vy.

## Podpořte projekt

Re-Master je zdarma. Pokud vám pomáhá, můžete jeho vývoj podpořit dobrovolným příspěvkem: **https://remasteraudio.com/donate** (nebo tlačítkem **Sponsor** nahoře na této stránce).

## Zdrojové kódy a licence

Re-Master je vydaný pod licencí **GNU GPL-3**. Zdrojové kódy každé verze jsou v tomto repozitáři: každá verze má značku `vX.XX` a u jejího vydání je zdrojový kód ke stažení. Instalátor obsahuje vypalovací modul **cdrdao 1.2.6** (GPL-2). Jeho zdrojové kódy jsou přiložené ke každému vydání jako `cdrdao-1.2.6-source.tar.gz` (instalátory do verze 2.03 je obsahují přímo) (původní projekt: https://github.com/cdrdao/cdrdao). Instalátor zdrojové kódy neobsahuje, nainstaluje jen soubor `SOURCES.txt` s těmito odkazy.

## Pro vývojáře

Sestavení instalátoru, automatické kontroly a spuštění ze zdrojových kódů popisuje [anglická verze](README.md#for-developers).
