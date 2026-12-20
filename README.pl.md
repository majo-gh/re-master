# Re-Master

[English](README.md) · [Čeština](README.cs.md) · [Slovenčina](README.sk.md) · [Deutsch](README.de.md) · **Polski**

![Re-Master – recording, remastering, tagging and CD burning](docs/images/re-master.png)

**Re-Master** to aplikacja dla Windows 10 i 11, która przeprowadzi cię przez całą drogę muzyki lub słowa mówionego, od nagrania aż po gotową płytę CD. Nagrywa utwory z serwisów streamingowych i aplikacji muzycznych w jakości bezstratnej, wyrównuje ich brzmienie i głośność, uzupełnia tagi i okładkę albumu, a na koniec wypala je na płytę Audio CD lub płytę MP3.

Aplikacja jest darmowa i ma otwarty kod źródłowy (licencja GPL-3). Interfejs jest dostępny po polsku, angielsku, czesku, słowacku i niemiecku. Gotowy instalator znajdziesz w sekcji **[Releases](https://github.com/majo-gh/re-master/releases/latest)**, pełne informacje i pomoc na **https://remasteraudio.com**.

## Co oferują poszczególne karty

Karty następują po sobie: gotowe utwory same przechodzą do kolejnej karty (**Nagrywanie → Remastering → Tagi → Wypalanie**). Utwory możesz też dodać do dowolnej karty ręcznie lub przeciągnąć z Eksploratora plików.

### 1. Nagrywanie
- Nagrywa w czasie rzeczywistym muzykę z **serwisów streamingowych i aplikacji muzycznych**: tylko z wybranej aplikacji albo wszystkie dźwięki z komputera. Dla Spotify przygotowana jest dodatkowo osobna opcja.
- Sama dzieli utwory według tytułu, który aplikacja przekazuje do Windows, i zapisuje je jako **FLAC 16 bit**, **FLAC 24 bit** lub **MP3 320 kb/s** z tagami (wykonawca, tytuł, numer, album, rok, gatunek).
- Granicę między utworami szuka w ciszy, więc na końcu utworu nie zostają fragmenty następnego. Niekompletnych utworów domyślnie nie zapisuje.
- Potrafi **nie nagrywać reklam**, pomijać już nagrane utwory i automatycznie ściszyć przesterowany utwór.
- Nagrywanie może samo się zatrzymać po zadanym czasie ciszy lub gdy zacznie grać inny wykonawca, a potem nawet wyłączyć komputer. Przydaje się przy nagrywaniu przez noc.
- Wskaźnik poziomu w sześciu wyglądach, ostrzeżenie o przesterowaniu i uruchamianie nagrywania skrótem klawiszowym także poza oknem aplikacji.

### 2. Remastering
- Dopasowuje brzmienie utworów do wybranego **utworu referencyjnego** (Matchering), dzięki czemu cały album brzmi spójnie.
- Wyrównuje głośność do wybranej wartości **LUFS** (domyślnie −14 LUFS), pilnując najwyższego szczytu, bez limitera i bez zniekształceń.
- Przycina ciszę i szum na początku i na końcu utworu. Znajduje utwory z długą ciszą.
- W trakcie pracy pokazuje przetwarzany utwór, nowe wartości LUFS i szczytu oraz szacowany pozostały czas.
- Przechowuje **kopie zapasowe oryginalnych utworów**, więc zremasterowany utwór możesz przywrócić do oryginału.
- We wbudowanym odtwarzaczu porównasz wersję oryginalną i zremasterowaną w tym samym miejscu, także przy tej samej głośności.

### 3. Tagi
- Edycja wykonawcy, tytułu, numeru, albumu, roku i gatunku dla jednego utworu lub dla wielu utworów naraz.
- Automatyczna numeracja utworów według kolejności na liście i ujednolicenie wielkości liter.
- **Okładka albumu** z pliku, przez przeciągnięcie albo wyszukana i pobrana z internetu (MusicBrainz i Cover Art Archive).
- Zmiana nazw plików według tagów i własnego wzoru, na przykład „01. Tytuł - Wykonawca”.

### 4. Wypalanie
- Wypala **Audio CD** (z opcjonalną przerwą przed każdym utworem i z CD-TEXT) lub **płytę MP3** na CD albo DVD.
- Przed wypaleniem sprawdza utwory i pokazuje, czy zmieszczą się na nośniku. Zapełnienie płyty widzisz już podczas układania listy.
- Wypala wbudowanym modułem cdrdao lub przez ImgBurn. Umożliwia wypalanie testowe, a po wypaleniu sprawdzenie zapisanych ścieżek i CD-TEXT.
- Listę można zapisać jako playlistę (.m3u8) albo tylko przygotować obraz płyty (CUE + WAV) dla innego programu do wypalania.

## Na wszystkich kartach
- **Wbudowany odtwarzacz**: dwuklik na utworze go odtwarza, z przebiegiem dźwięku, głośnością i odsłuchem początku i końca utworu.
- Listy pokazują głośność (LUFS) i szczyt każdego utworu, umożliwiają wyszukiwanie, sortowanie według kolumn i cofanie zmian.
- Listy utworów i dzienniki zostają zachowane także po wyłączeniu komputera. Opcjonalnie listy mogą być takie same na wszystkich kartach.
- Sprawdzanie wolnego miejsca na dysku, własne skróty klawiszowe, jasny i ciemny motyw z wyborem koloru.
- Miniaplikacja na pulpicie i ikona w obszarze powiadomień pokazują, co program właśnie robi.
- Pomoc „?” przy każdej ważnej opcji.

## Nagrywanie: jak uzyskać całe utwory

- W aplikacji odtwarzającej wyłącz przenikanie utworów, automiks i normalizację głośności, a jakość dźwięku ustaw na najwyższą.
- Głośność w aplikacji i w Windows ustaw na 100 %. Obserwuj wskaźnik poziomu.
- Najpierw kliknij **Zacznij nagrywać**, a dopiero potem uruchom pierwszy utwór. Jeśli utwór już gra, jego nagranie będzie niekompletne i domyślnie nie zostanie zapisane.
- **Źródło dźwięku „Tylko wybrana aplikacja”** (Windows 11): nagrywany jest tylko dźwięk wybranej aplikacji. Wideo, powiadomienia ani inne programy nie trafią do nagrania, a muzykę przy tym normalnie słyszysz. Opcja **„Tylko aplikacja Spotify”** działa tak samo i sama wybiera aplikację Spotify.
- **Źródło dźwięku „Wszystkie dźwięki z komputera”** (także Windows 10): nagrywany jest cały dźwięk komputera, więc podczas nagrywania nie odtwarzaj niczego innego.
- Pauza nie dzieli utworu. Reklamy, które aplikacja oznacza, nie są zapisywane.

Nagrywanie jest przeznaczone wyłącznie do użytku prywatnego. Warunki niektórych serwisów nie pozwalają na nagrywanie ich treści, więc za sposób użycia odpowiadasz ty.

## Wesprzyj projekt

Re-Master jest darmowy. Jeśli ci pomaga, możesz wesprzeć jego rozwój dobrowolną darowizną: **https://remasteraudio.com/donate** (lub przyciskiem **Sponsor** na górze tej strony).

## Kod źródłowy i licencja

Re-Master jest wydany na licencji **GNU GPL-3**. Kod źródłowy każdej wersji znajduje się w tym repozytorium: każda wersja ma tag `vX.XX`, a przy jej wydaniu kod źródłowy jest dostępny do pobrania. Instalator zawiera moduł do wypalania **cdrdao 1.2.6** (GPL-2). Jego kod źródłowy jest dołączony do każdego wydania jako `cdrdao-1.2.6-source.tar.gz` (instalatory do wersji 2.03 zawierają go bezpośrednio) (oryginalny projekt: https://github.com/cdrdao/cdrdao). Instalator nie zawiera kodu źródłowego, instaluje tylko plik `SOURCES.txt` z tymi odnośnikami.

## Dla programistów

Budowanie instalatora, automatyczne kontrole i uruchamianie z kodu źródłowego opisuje [wersja angielska](README.md#for-developers).
