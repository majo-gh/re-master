# Re-Master

[English](README.md) · [Čeština](README.cs.md) · [Slovenčina](README.sk.md) · **Deutsch** · [Polski](README.pl.md)

![Re-Master – recording, remastering, tagging and CD burning](docs/images/re-master.png)

**Re-Master** ist eine App für Windows 10 und 11, die Sie auf dem ganzen Weg von Musik oder gesprochenem Wort begleitet, von der Aufnahme bis zur fertigen CD. Sie nimmt Titel von Streaming-Diensten und Musik-Apps in verlustfreier Qualität auf, gleicht Klang und Lautstärke an, ergänzt Tags und Albumcover und brennt sie schließlich auf eine Audio-CD oder eine MP3-Disc.

Die App ist kostenlos und quelloffen (Lizenz GPL-3). Die Oberfläche gibt es auf Deutsch, Englisch, Tschechisch, Slowakisch und Polnisch. Den fertigen Installer finden Sie unter **[Releases](https://github.com/majo-gh/re-master/releases/latest)**, alle Informationen und die Hilfe auf **https://remasteraudio.com**.

## Was die einzelnen Registerkarten bieten

Die Registerkarten bauen aufeinander auf: Fertige Titel wandern automatisch zur nächsten Registerkarte (**Aufnahme → Remastering → Tags → Brennen**). Titel können Sie jeder Registerkarte auch von Hand hinzufügen oder aus dem Explorer hineinziehen.

### 1. Aufnahme
- Nimmt in Echtzeit Musik von **Streaming-Diensten und Musik-Apps** auf: entweder nur aus einer ausgewählten Anwendung oder alle Töne des Computers. Für Spotify gibt es zusätzlich eine eigene Option.
- Teilt die Titel automatisch anhand des Namens, den die abspielende Anwendung an Windows meldet, und speichert sie als **FLAC 16 Bit**, **FLAC 24 Bit** oder **MP3 320 kbit/s** mit Tags (Interpret, Titel, Nummer, Album, Jahr, Genre).
- Sucht den Übergang zwischen Titeln in der Stille, sodass am Ende eines Titels keine Bruchstücke des nächsten bleiben. Unvollständige Titel werden standardmäßig nicht gespeichert.
- Kann **Werbung nicht aufnehmen**, bereits aufgenommene Titel überspringen und einen übersteuerten Titel automatisch leiser machen.
- Die Aufnahme kann nach einer eingestellten Stillezeit oder beim Wechsel zu einem anderen Interpreten selbst anhalten und danach sogar den Computer ausschalten. Praktisch für Aufnahmen über Nacht.
- Pegelanzeige in sechs Stilen, Warnung bei Übersteuerung und Start der Aufnahme per Tastenkürzel auch außerhalb des App-Fensters.

### 2. Remastering
- Passt den Klang der Titel an einen gewählten **Referenztitel** an (Matchering), sodass das ganze Album ausgewogen klingt.
- Gleicht die Lautheit auf einen gewählten **LUFS**-Wert an (standardmäßig −14 LUFS) und überwacht dabei die höchste Spitze, ohne Limiter und ohne Verzerrung.
- Schneidet Stille und Rauschen am Anfang und Ende eines Titels ab. Findet Titel mit langer Stille.
- Zeigt während der Arbeit den gerade bearbeiteten Titel, die neuen LUFS- und Spitzenwerte und die geschätzte Restzeit.
- Bewahrt **Sicherungen der Originaltitel** auf, sodass Sie einen remasterten Titel wieder in den Originalzustand versetzen können.
- Im eingebauten Player vergleichen Sie Original und remasterte Version an derselben Stelle, auch bei gleicher Lautstärke.

### 3. Tags
- Bearbeiten von Interpret, Titel, Nummer, Album, Jahr und Genre für einen Titel oder für viele Titel auf einmal.
- Automatische Nummerierung nach der Reihenfolge in der Liste und einheitliche Groß- und Kleinschreibung.
- **Albumcover** aus einer Datei, per Ziehen oder im Internet gesucht und heruntergeladen (MusicBrainz und Cover Art Archive).
- Umbenennen der Dateien nach Tags mit eigenem Muster, zum Beispiel „01. Titel - Interpret“.

### 4. Brennen
- Brennt eine **Audio-CD** (mit wählbarer Pause vor jedem Titel und mit CD-TEXT) oder eine **MP3-Disc** auf CD oder DVD.
- Prüft die Titel vor dem Brennen und zeigt, ob sie auf das Medium passen. Den Füllstand der Disc sehen Sie schon beim Zusammenstellen der Liste.
- Brennt mit dem eingebauten Modul cdrdao oder über ImgBurn. Bietet einen Testbrand und nach dem Brennen eine Prüfung der geschriebenen Titel und des CD-TEXTs.
- Die Liste lässt sich als Playlist (.m3u8) speichern, oder Sie bereiten nur ein Disc-Abbild (CUE + WAV) für ein anderes Brennprogramm vor.

## Auf allen Registerkarten
- **Eingebauter Player**: Ein Doppelklick auf einen Titel spielt ihn ab, mit Wellenform, Lautstärke und Anhören von Anfang und Ende des Titels.
- Die Listen zeigen Lautheit (LUFS) und Spitze jedes Titels, können suchen, nach Spalten sortieren und Änderungen rückgängig machen.
- Titellisten und Protokolle bleiben auch nach dem Ausschalten des Computers erhalten. Wahlweise können die Listen auf allen Registerkarten gleich sein.
- Prüfung des freien Speicherplatzes, eigene Tastenkürzel, helles und dunkles Design mit wählbarer Akzentfarbe.
- Eine Mini-App auf dem Desktop und ein Symbol im Infobereich zeigen, was das Programm gerade tut.
- Eine Hilfe „?“ bei jeder wichtigen Option.

## Aufnahme: So erhalten Sie vollständige Titel

- Schalten Sie in der abspielenden App Überblenden, Automix und Lautstärkenormalisierung aus und stellen Sie die höchste Klangqualität ein.
- Stellen Sie die Lautstärke in der App und in Windows auf 100 %. Behalten Sie die Pegelanzeige im Blick.
- Klicken Sie zuerst auf **Aufnahme starten** und starten Sie erst dann den ersten Titel. Läuft ein Titel bereits, wird seine Aufnahme unvollständig und standardmäßig nicht gespeichert.
- **Audioquelle „Nur ausgewählte Anwendung“** (Windows 11): Aufgenommen wird nur der Ton der gewählten Anwendung. Videos, Benachrichtigungen und andere Programme gelangen nicht in die Aufnahme, und Sie hören die Musik dabei ganz normal. Die Option **„Nur Spotify-App“** funktioniert genauso und wählt die Spotify-App selbst aus.
- **Audioquelle „Alle Töne des Computers“** (auch Windows 10): Der gesamte Ton des Computers wird aufgenommen, spielen Sie während der Aufnahme also nichts anderes ab.
- Eine Pause teilt den Titel nicht. Werbung, die die App als solche kennzeichnet, wird nicht gespeichert.

Die Aufnahme ist nur für private Zwecke bestimmt. Die Bedingungen mancher Dienste erlauben das Aufnehmen ihrer Inhalte nicht, für die Nutzung sind Sie daher selbst verantwortlich.

## Projekt unterstützen

Re-Master ist kostenlos. Wenn es Ihnen hilft, können Sie die Entwicklung mit einer freiwilligen Spende unterstützen: **https://remasteraudio.com/donate** (oder über die Schaltfläche **Sponsor** oben auf dieser Seite).

## Quellcode und Lizenz

Re-Master steht unter der Lizenz **GNU GPL-3**. Der Quellcode jeder Version liegt in diesem Repository: Jede Version hat einen Tag `vX.XX`, und bei ihrem Release steht der Quellcode zum Download bereit. Der Installer enthält das Brennmodul **cdrdao 1.2.6** (GPL-2). Dessen Quellcode ist jedem Release als `cdrdao-1.2.6-source.tar.gz` beigefügt (Installer bis Version 2.03 enthalten ihn direkt) (ursprüngliches Projekt: https://github.com/cdrdao/cdrdao). Der Installer enthält keinen Quellcode, er installiert nur die Datei `SOURCES.txt` mit diesen Links.

## Für Entwickler

Das Erstellen des Installers, die automatischen Prüfungen und das Starten aus dem Quellcode beschreibt die [englische Version](README.md#for-developers).
