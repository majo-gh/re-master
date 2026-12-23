# SPDX-License-Identifier: GPL-3.0-or-later
"""Nejdůležitější novinky jednotlivých verzí – ukazuje je Nastavení → Aktualizace.

Texty jsou klíče pro tr() (překlady v core/i18n.py a core/lang/*). Klávesy se v textech nejmenují,
protože si je uživatel může změnit.
"""

CHANGES = {
    "2.08": [
        "Novou verzi program po odsouhlasení sám stáhne, nainstaluje a znovu se spustí.",
        "Instalace nové verze počká, až skončí záznam, remastering nebo vypalování.",
        "Remasterovanou skladbu vrátíte do původní podoby přímo v seznamu hned po poslechu.",
        "Přehrávač má tlačítka předchozí a další skladba, takže seznam projdete bez zavírání okna.",
        "Přehrávač si pamatuje volbu Původní / Remasterovaná a porovnání funguje i po novém spuštění programu.",
        "Zálohy se ukládají do podsložek podle data a času remasteringu.",
        "Remastering nepřepíše cizí soubory, zachová upravené tagy a vychází vždy z původní skladby.",
        "Tagy: smazat jdou i jednotlivé tagy, třeba jen interpret alba.",
    ],
    "2.07": [
        "Hlášení o chybě jde odeslat přímo z programu, uložené protokoly se přiloží samy.",
        "Záznam upozorní, když Spotify hraje na jiném zařízení než na tomto počítači.",
        "Záznam sám najde správný zdroj zvuku aplikace a upozorní, když z ní žádný zvuk nepřichází.",
        "Spuštění záznamu a otevření Nastavení už nezablokuje okno programu.",
        "Podrobný průběh každého nahrávání se ukládá do složky logs, aby šlo dohledat, proč se skladba neuložila.",
    ],
    "2.06": [
        "Remastering ukazuje právě zpracovávanou skladbu, nové hodnoty LUFS a špičky a odhad zbývajícího času.",
        "Zálohy původních skladeb a vrácení remasterované skladby do původní podoby (Nastavení → Remastering).",
        "Volba Synchronizovat záložky drží stejné seznamy skladeb na všech záložkách.",
        "Tagy: pole Pořadí, oprava zdvojeného čísla v názvu souboru a funkční klávesa pro vložení skladeb.",
        "Během práce je ovládání zamčené a skladby, které už v seznamu jsou, se znovu nepřidají.",
        "Kontrola volného místa na disku, zaplnění CD už při skládání seznamu a zastavení otáčení disku.",
        "Instalátor má všechno v jednom okně a upozorní na instalaci starší verze.",
    ],
    "2.05": [
        "Ukazatel úrovně záznamu má šest vzhledů a umí barevně ukázat přebuzení.",
        "Záhlaví Záznamu ukazuje celkový čas a seznam vždy ukáže právě nahrávanou skladbu.",
        "Záznam se umí zastavit, když začne hrát skladba jiného interpreta.",
        "Seznamy skladeb a protokoly zůstanou zachované i po vypnutí počítače.",
        "Přehrávač si pamatuje umístění okna a délku úseku začátku a konce si nastavíte (1–10 s).",
        "Vypalování: volba Zapsat CD-TEXT pro starší přehrávače a kontrola po vypálení vidět v záhlaví.",
    ],
    "2.04": [
        "Kontrola před vypálením ukazuje průběh v záhlaví a umí poslat skladby rovnou do Remasteringu.",
        "Záznam jde spustit a zastavit klávesovou zkratkou i mimo okno aplikace.",
        "Zahájení záznamu může ohlásit zvuk, prázdný seznam Záznam radí, jak začít.",
        "Přehlednější dialogy: barevné ikony podle závažnosti a srozumitelnější texty.",
        "Instalátor upozorní, když je spuštěná starší verze aplikace.",
    ],
    "2.03": [
        "Dvojklik na skladbu v kterémkoli seznamu ji přehraje ve vestavěném přehrávači.",
        "Remastering umí zpracovat všechny skladby nebo jen označené.",
        "Při načítání média se disk v záhlaví Vypalování točí.",
        "Kolečko posuvníku v přehrávači už není oříznuté.",
    ],
    "2.02": [
        "Právě nahrávaná skladba se hned ukáže v seznamu Záznam s průběžnou délkou.",
        "Přehrávač má tlumené pozadí průběhu a opakování úseku jde zapnout v libovolném pořadí.",
        "Nastavení má novou podzáložku Úroveň záznamu.",
        "Najetím myší na uříznutý text v seznamu uvidíte celý text.",
        "Aktivní pole v označeném řádku je lépe vidět, ikony se přebarví se vzhledem.",
        "Po zavření mechaniky se hned ukáže, že se disk načítá.",
        "Instalátor nabízí aktualizaci nebo odinstalování přímo v průvodci.",
    ],
    "2.01": [
        "Ukazatel úrovně záznamu je složený z hranatých ledek.",
        "Přehrávač se zapnutým opakováním přehrává dokola prvních nebo posledních 6 sekund.",
        "Přetažený obal alba se uloží s tagy, dvojklikem na prázdný obal ho přidáte.",
        "Nastavení má pevnou velikost a přehlednější podzáložky.",
        "Nastavení ukazuje novinky poslední verze.",
        "Instalátor upozorní na nainstalovanou verzi a nabídne aktualizaci nebo odinstalování.",
    ],
    "2.00": [
        "Přehrávač ukazuje průběh zvuku, porovná původní a remasterovanou verzi a má hlasitost a opakování.",
        "Seznamy ukazují hlasitost (LUFS) a špičku skladeb, záznam upozorní na přebuzení.",
        "Záznam umí nenahrávat reklamy, přeskočit už nahrané skladby a po skončení vypnout počítač.",
        "Obal alba můžete vyhledat a stáhnout z internetu.",
        "Skladby a složky přetáhnete do seznamu přímo z Průzkumníka.",
        "Hledání v seznamu, vrácení zpět a řazení podle sloupců.",
        "Kontrola skladeb před vypálením a uložení seznamu jako playlist.",
        "Klávesové zkratky si můžete nastavit podle sebe.",
    ],
}


def latest(version):
    """Novinky pro danou verzi, jinak pro nejnovější verzi v seznamu. Vrací (verze, [texty])."""
    if version in CHANGES:
        return version, CHANGES[version]
    from core.updates import _ver
    v = max(CHANGES, key=_ver)
    return v, CHANGES[v]
