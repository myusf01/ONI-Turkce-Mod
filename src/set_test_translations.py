"""Ana menuya görünür birkaç çeviri yazar (font testi için).

Kaynak: mod-lang/strings.po (utf-8)
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PO = ROOT / "mod-lang" / "strings.po"

# msgctxt -> Turkce metin
TRANSLATIONS = {
    "STRINGS.UI.FRONTEND.MAINMENU.NEWGAME": "YENİ OYUN",
    "STRINGS.UI.FRONTEND.MAINMENU.LOADGAME": "OYUNU YÜKLE",
    "STRINGS.UI.FRONTEND.MAINMENU.RESUMEGAME": "OYUNA DEVAM ET",
    "STRINGS.UI.FRONTEND.MAINMENU.OPTIONS": "AYARLAR",
    "STRINGS.UI.FRONTEND.MAINMENU.QUITTODESKTOP": "ÇIKIŞ",
    "STRINGS.UI.FRONTEND.MAINMENU.TRANSLATIONS": "ÇEVİRİLER",
    "STRINGS.UI.FRONTEND.MAINMENU.KLEIINVENTORY": "KLEİ ENVANTERİ",
    "STRINGS.UI.FRONTEND.MAINMENU.SAVEANDQUIT": "KAYDET VE ÇIK",
    "STRINGS.UI.FRONTEND.MAINMENU.COLONY": "KOLONİLER",
    "STRINGS.UI.FRONTEND.MAINMENU.DLC.ACTIVATE_EXPANSION1": "DLC'Yİ ETKİNLEŞTİR",
}


def escape(value):
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def main():
    text = PO.read_text(encoding="utf-8")
    changed = []
    for ctx, tr in TRANSLATIONS.items():
        # Bu msgctxt'i izleyen ilk bos msgstr'i degistir.
        pattern = re.compile(
            r'(msgctxt "' + re.escape(ctx) + r'"\nmsgid "(?:[^"\\]|\\.)*"\n)msgstr ""',
            re.MULTILINE,
        )
        text, count = pattern.subn(r'\1msgstr "' + escape(tr) + '"', text, count=1)
        if count == 0:
            print(f"BULUNAMADI: {ctx}")
        else:
            changed.append(ctx)
    PO.write_text(text, encoding="utf-8")
    print(f"Guncellenen: {len(changed)}")
    for ctx in changed:
        print("  " + ctx)


if __name__ == "__main__":
    main()
