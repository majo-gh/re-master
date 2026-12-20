#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Sestaví cdrdao 1.2.6 v prostředí Cygwin a připraví ho k přibalení do instalátoru.
set -euo pipefail
export PATH=/usr/bin:/bin:$PATH
ROOT="$(pwd)"
OUT="$ROOT/build/cdrdao"
VERSION=rel_1_2_6
rm -rf /tmp/cdrdao-src
git clone --depth 1 --branch "$VERSION" https://github.com/cdrdao/cdrdao.git /tmp/cdrdao-src
cd /tmp/cdrdao-src
./autogen.sh || autoreconf -fi
./configure --without-gcdmaster --without-ogg-support --without-mp3-support
make -j4
mkdir -p "$OUT" "$ROOT/build/source"
cp dao/cdrdao.exe "$OUT/"
strip "$OUT/cdrdao.exe" || true
# DLL knihovny Cygwinu, které cdrdao potřebuje
cygcheck dao/cdrdao.exe | sed 's/^ *//' | grep -i 'cygwin.*\\bin\\.*\.dll$' | sort -u | while read -r dll; do
  cp "$(cygpath -u "$dll")" "$OUT/"
done
cp COPYING "$OUT/COPYING-cdrdao.txt"
"$OUT/cdrdao.exe" 2>&1 | head -3 || true
ls -la "$OUT"
# zdrojové kódy (GPL)
git archive --format=tar.gz -o "$ROOT/build/source/cdrdao-1.2.6-source.tar.gz" HEAD
{
  echo "Zdrojové kódy / Source code"
  echo "==========================="
  echo "Re-Master (GPL-3): https://github.com/majo-gh/re-master"
  echo "  Každá verze má na GitHubu značku vX.XX, v Releases je u ní ke stažení zdrojový kód (Source code)."
  echo "  Every version has a tag vX.XX on GitHub; its release offers the source code for download."
  echo "cdrdao 1.2.6 (GPL-2): cdrdao-1.2.6-source.tar.gz – příloha každého vydání na GitHubu / attached to every GitHub release"
  echo "  https://github.com/cdrdao/cdrdao (tag rel_1_2_6)"
  echo "Cygwin DLL: https://cygwin.com/packages/ - zdrojové balíčky těchto verzí / source packages of these versions:"
  cygcheck -c -d cygwin libiconv2 libgcc1 libstdc++6 libintl8 2>/dev/null || true
} > "$ROOT/build/source/SOURCES.txt"
