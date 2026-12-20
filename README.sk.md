# Re-Master

[English](README.md) · [Čeština](README.cs.md) · **Slovenčina** · [Deutsch](README.de.md) · [Polski](README.pl.md)

![Re-Master – recording, remastering, tagging and CD burning](docs/images/re-master.png)

**Re-Master** je aplikácia pre Windows 10 a 11, ktorá vás prevedie celou cestou hudby alebo hovoreného slova od nahrávky až po hotové CD. Skladby nahrá zo streamovacích služieb a hudobných aplikácií v bezstratovej kvalite, zjednotí ich zvuk a hlasitosť, doplní tagy a obal albumu a nakoniec ich napáli na audio CD alebo MP3 disk.

Aplikácia je zadarmo a s otvoreným zdrojovým kódom (licencia GPL-3). Rozhranie je v slovenčine, češtine, angličtine, nemčine a poľštine. Hotový inštalátor nájdete v sekcii **[Releases](https://github.com/majo-gh/re-master/releases/latest)**, úplné informácie a pomocníka na **https://remasteraudio.com**.

## Čo ponúkajú jednotlivé záložky

Záložky na seba nadväzujú: hotové skladby sa samy posúvajú do ďalšej záložky (**Záznam → Remastering → Tagy → Napaľovanie**). Skladby môžete do ktorejkoľvek záložky pridať aj ručne alebo pretiahnuť z Prieskumníka.

### 1. Záznam
- Nahráva v reálnom čase hudbu zo **streamovacích služieb a hudobných aplikácií**: buď len z vybranej aplikácie, alebo všetky zvuky z počítača. Pre Spotify je navyše pripravená samostatná voľba.
- Skladby sám rozdelí podľa názvu, ktorý aplikácia posiela do Windows, a uloží ich ako **FLAC 16 bit**, **FLAC 24 bit** alebo **MP3 320 kb/s** s tagmi (interpret, názov, číslo, album, rok, žáner).
- Predel medzi skladbami hľadá v tichu, takže na konci skladby nezostávajú úlomky ďalšej. Neúplné skladby štandardne neukladá.
- Vie **nenahrávať reklamy**, preskočiť už nahraté skladby a automaticky stíšiť prebudenú skladbu.
- Záznam sa môže sám zastaviť po zadanom čase ticha alebo keď začne hrať iný interpret, a potom aj vypnúť počítač. Hodí sa na nahrávanie cez noc.
- Ukazovateľ úrovne v šiestich vzhľadoch, upozornenie na prebudenie a spustenie záznamu klávesovou skratkou aj mimo okna aplikácie.

### 2. Remastering
- Prispôsobí zvuk skladieb zvolenej **referenčnej skladbe** (Matchering), takže celý album znie vyrovnane.
- Zjednotí hlasitosť na zvolenú hodnotu **LUFS** (predvolene −14 LUFS) so strážením najvyššej špičky, bez limitera a bez skreslenia.
- Oreže ticho a šum na začiatku a konci skladby. Nájde skladby s dlhým tichom.
- Počas práce ukazuje spracovávanú skladbu, nové hodnoty LUFS a špičky a odhad zostávajúceho času.
- Uchováva **zálohy pôvodných skladieb**, takže remasterovanú skladbu môžete vrátiť do pôvodnej podoby.
- Vo vstavanom prehrávači porovnáte pôvodnú a remasterovanú verziu na rovnakom mieste, aj pri rovnakej hlasitosti.

### 3. Tagy
- Úprava interpreta, názvu, čísla, albumu, roku a žánru pri jednej skladbe alebo hromadne pri viacerých skladbách naraz.
- Automatické očíslovanie skladieb podľa poradia v zozname a zjednotenie veľkosti písmen.
- **Obal albumu** zo súboru, pretiahnutím alebo vyhľadaný a stiahnutý z internetu (MusicBrainz a Cover Art Archive).
- Premenovanie súborov podľa tagov podľa vlastného vzoru, napríklad „01. Názov - Interpret“.

### 4. Napaľovanie
- Napáli **audio CD** (s voliteľnou medzerou pred každou skladbou a s CD-TEXTom) alebo **MP3 disk** na CD či DVD.
- Pred napálením skontroluje skladby a ukáže, či sa na médium zmestia. Zaplnenie disku vidíte už pri skladaní zoznamu.
- Napaľuje vstavaným modulom cdrdao, prípadne cez ImgBurn. Vie testovacie napálenie a po napálení kontrolu zapísaných stôp a CD-TEXTu.
- Zoznam sa dá uložiť ako playlist (.m3u8) alebo len pripraviť obraz disku (CUE + WAV) pre iný napaľovací program.

## Pre všetky záložky
- **Vstavaný prehrávač**: dvojklik na skladbu ju prehrá, s priebehom zvuku, hlasitosťou a počúvaním začiatku a konca skladby.
- Zoznamy ukazujú hlasitosť (LUFS) a špičku každej skladby, vedia hľadať, radiť podľa stĺpcov a vracať zmeny späť.
- Zoznamy skladieb aj protokoly zostanú zachované aj po vypnutí počítača. Voliteľne môžu byť zoznamy na všetkých záložkách rovnaké.
- Kontrola voľného miesta na disku, vlastné klávesové skratky, svetlý a tmavý vzhľad s voľbou farby.
- Miniaplikácia na ploche a ikona v oblasti oznámení ukazujú, čo program práve robí.
- Pomocník „?“ pri každej dôležitej voľbe.

## Záznam: ako získať celé skladby

- V prehrávajúcej aplikácii vypnite prelínanie skladieb, automatický mix a normalizáciu hlasitosti a kvalitu zvuku nastavte na najvyššiu.
- Hlasitosť v aplikácii aj vo Windows nastavte na 100 %. Sledujte ukazovateľ úrovne.
- Najprv kliknite na **Začať nahrávať** a až potom spustite prvú skladbu. Keď už skladba hrá, záznam z nej bude neúplný a v predvolenom nastavení sa neuloží.
- **Zdroj zvuku „Len vybraná aplikácia“** (Windows 11): nahráva sa len zvuk zvolenej aplikácie. Video, upozornenia ani iné programy sa do záznamu nedostanú a hudbu pritom normálne počujete. Voľba **„Len aplikácia Spotify“** funguje rovnako a aplikáciu Spotify vyberie sama.
- **Zdroj zvuku „Všetky zvuky z počítača“** (aj Windows 10): nahráva sa celý zvuk počítača, takže počas záznamu nepúšťajte nič iné.
- Pozastavenie skladbu nerozdelí. Reklamy, ktoré aplikácia označuje, sa neukladajú.

Záznam je určený na súkromné účely. Podmienky niektorých služieb nahrávanie obsahu neumožňujú, takže za jeho použitie zodpovedáte vy.

## Podporte projekt

Re-Master je zadarmo. Ak vám pomáha, môžete jeho vývoj podporiť dobrovoľným príspevkom: **https://remasteraudio.com/donate** (alebo tlačidlom **Sponsor** hore na tejto stránke).

## Zdrojové kódy a licencia

Re-Master je vydaný pod licenciou **GNU GPL-3**. Zdrojové kódy každej verzie sú v tomto repozitári: každá verzia má značku `vX.XX` a pri jej vydaní je zdrojový kód na stiahnutie. Inštalátor obsahuje napaľovací modul **cdrdao 1.2.6** (GPL-2). Jeho zdrojové kódy sú priložené ku každému vydaniu ako `cdrdao-1.2.6-source.tar.gz` (inštalátory do verzie 2.03 ich obsahujú priamo) (pôvodný projekt: https://github.com/cdrdao/cdrdao). Inštalátor zdrojové kódy neobsahuje, nainštaluje len súbor `SOURCES.txt` s týmito odkazmi.

## Pre vývojárov

Zostavenie inštalátora, automatické kontroly a spustenie zo zdrojových kódov popisuje [anglická verzia](README.md#for-developers).
