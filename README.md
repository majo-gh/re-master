# Re-Master

**English** · [Čeština](README.cs.md) · [Slovenčina](README.sk.md) · [Deutsch](README.de.md) · [Polski](README.pl.md)

![Re-Master – recording, remastering, tagging and CD burning](docs/images/re-master.png)

**Re-Master** is an app for Windows 10 and 11 that guides you through the whole journey of music or spoken word, from the recording to a finished CD. It records tracks from streaming services and music apps in lossless quality, evens out their sound and loudness, adds tags and album art, and finally burns them to an audio CD or an MP3 disc.

The app is free and open source (GPL-3 licence). The interface is available in English, Czech, Slovak, German and Polish. Download the ready-made installer from **[Releases](https://github.com/majo-gh/re-master/releases/latest)**. Full information and help are at **https://remasteraudio.com**.

## What each tab offers

The tabs follow one another: finished tracks move on to the next tab automatically (**Recording → Remastering → Tags → Burning**). You can also add tracks to any tab by hand or drag them in from File Explorer.

### 1. Recording
- Records in real time the music played by **streaming services and music apps**: either from one selected app only, or all sounds from the computer. A dedicated option for Spotify is included as well.
- Splits tracks automatically by the title the playing app reports to Windows and saves them as **FLAC 16 bit**, **FLAC 24 bit** or **MP3 320 kb/s** with tags (artist, title, number, album, year, genre).
- Looks for the break between tracks in the silence, so no fragments of the next track are left at the end. Incomplete tracks are not saved by default.
- Can **skip ads**, skip tracks that are already recorded and automatically lower the level of a clipping track.
- Recording can stop by itself after a set period of silence or when a different artist starts playing, and then even shut down the computer. Handy for recording overnight.
- Level meter in six styles, clipping warning, and starting the recording with a keyboard shortcut even outside the app window.

### 2. Remastering
- Matches the sound of the tracks to a chosen **reference track** (Matchering), so the whole album sounds consistent.
- Evens out loudness to a chosen **LUFS** value (−14 LUFS by default) while watching the highest peak, with no limiter and no distortion.
- Trims silence and noise at the start and end of a track. Finds tracks with long silence.
- While working, it shows the track being processed, the new LUFS and peak values and an estimate of the time remaining.
- Keeps **backups of the original tracks**, so you can restore a remastered track to its original form.
- In the built-in player you can compare the original and the remastered version at the same spot, even at matched loudness.

### 3. Tags
- Edit artist, title, number, album, year and genre for one track or for many tracks at once.
- Automatic track numbering by list order and unified letter case.
- **Album art** from a file, by dragging it in, or searched for and downloaded from the internet (MusicBrainz and Cover Art Archive).
- Rename files from tags using your own pattern, for example "01. Title - Artist".

### 4. Burning
- Burns an **audio CD** (with an optional gap before each track and with CD-TEXT) or an **MP3 disc** on CD or DVD.
- Checks the tracks before burning and tells you whether they fit on the disc. You see how full the disc is while you build the list.
- Burns with the built-in cdrdao module, or via ImgBurn. Offers a test burn and, after burning, a check of the written tracks and CD-TEXT.
- The list can be saved as a playlist (.m3u8), or you can just prepare a disc image (CUE + WAV) for another burning program.

## On every tab
- **Built-in player**: double-click a track to play it, with a waveform, volume and listening to the start and end of the track.
- Lists show the loudness (LUFS) and peak of each track, and can search, sort by column and undo changes.
- Track lists and logs are kept even after the computer is switched off. Optionally, the lists can be the same on all tabs.
- Free disk space check, custom keyboard shortcuts, light and dark theme with a choice of accent colour.
- A desktop mini-app and a notification area icon show what the program is doing right now.
- A "?" help next to every important option.

## Recording: how to get complete tracks

- In the playing app, turn off crossfade, automix and volume normalization, and set the sound quality to the highest.
- Set the volume in the app and in Windows to 100 %. Keep an eye on the level meter.
- Click **Start recording** first, and only then start the first track. If a track is already playing, its recording will be incomplete and by default it will not be saved.
- **Audio source "Selected app only"** (Windows 11): only the sound of the chosen app is recorded. Video, notifications and other programs do not get into the recording, and you still hear the music normally. The **"Spotify app only"** option works the same way and selects the Spotify app by itself.
- **Audio source "All sounds from the computer"** (Windows 10 too): all computer sound is recorded, so do not play anything else while recording.
- Pausing does not split a track. Ads that the app marks as ads are not saved.

Recording is intended for private use only. The terms of some services do not allow recording their content, so you are responsible for how you use it.

## Support the project

Re-Master is free. If it is useful to you, you can support its development with a voluntary donation: **https://remasteraudio.com/donate** (or the **Sponsor** button at the top of this page).

## Source code and licence

Re-Master is released under the **GNU GPL-3** licence (full text in [LICENSE](LICENSE)). The source code of every version is in this repository: each version has a tag `vX.XX`, and its release offers the source code for download. The installer contains the **cdrdao 1.2.6** burning module (GPL-2). Its source code is attached to every release as `cdrdao-1.2.6-source.tar.gz` (installers up to version 2.03 include it directly) (upstream: https://github.com/cdrdao/cdrdao). The installer does not include the source code; it installs the file `SOURCES.txt` with these links.

## For developers

### Installer build (GitHub Actions)

`.github/workflows/build.yml` runs on every push to `main` on a Windows server and builds:

1. the **cdrdao 1.2.6** burning module (in Cygwin),
2. **ReMaster.exe** (PyInstaller, with all libraries, no Python installation needed),
3. the **ReMaster-Setup-X.XX.exe** installer (Inno Setup) with the app, cdrdao and the GPL licence.

The installer is available under **Actions** → latest run → **Artifacts** → `ReMaster-Setup`. When a new version number reaches `main` (`VERSION` in `app.py`, `AppVersion` in `packaging/ReMaster.iss`), the build creates the tag `v<version>` and a release under **Releases** with the installer and the cdrdao source code.

### Checks

Every pull request and every push to `main` goes through fast checks (`.github/workflows/checks.yml`):

- **Lint** (ruff, settings in `ruff.toml`): syntax errors, undefined names and similar real errors,
- **Module import** (`tests/check_imports.py`): all modules, including those loaded at run time,
- **Translations** (`tests/check_i18n.py`): every text in `tr()` has a translation and translations contain no foreign `{x}` placeholders,
- **Start-up test** (`tests/smoke_start.py`): opens the main window in all languages and themes and goes through the tabs.

You can run the same at home: `pip install ruff`, `ruff check .` and `python tests/smoke_start.py` (plus the other scripts in `tests`).

### Running from source

1. Unpack the folder anywhere, for example to `C:\ReMaster`, and install Python 3.11.
2. In this folder, create an environment and install the libraries: `py -3.11 -m venv .venv` and `.venv\Scripts\python -m pip install -r requirements.txt`.
3. Start the app with `.venv\Scripts\pythonw app.py`.
4. The cdrdao module is only in the installer. When running from source, install **ImgBurn** for burning (free, https://www.imgburn.com) and decline any offers of other programs during its installation.
