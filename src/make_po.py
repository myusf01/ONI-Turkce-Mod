"""Oyunun POT sablonundan temiz bir Turkce strings.po uretir."""
from pathlib import Path

GAME_TEMPLATE = Path(
    r"D:\Games\Oxygen Not Included\OxygenNotIncluded_Data\StreamingAssets"
    r"\strings\strings_template.pot"
)
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "mod-lang" / "strings.po"

OLD_HEADER = (
    'msgid ""\n'
    'msgstr ""\n'
    '"Application: Oxygen Not Included"\n'
    '"POT Version: 2.0"\n'
)

NEW_HEADER = (
    'msgid ""\n'
    'msgstr ""\n'
    '"Project-Id-Version: ONI Turkce (kendi modum)\\n"\n'
    '"Language: tr\\n"\n'
    '"MIME-Version: 1.0\\n"\n'
    '"Content-Type: text/plain; charset=UTF-8\\n"\n'
    '"Content-Transfer-Encoding: 8bit\\n"\n'
    '"Plural-Forms: nplurals=1; plural=0;\\n"\n'
    '"Application: Oxygen Not Included\\n"\n'
    '"POT Version: 2.0\\n"\n'
)


def main() -> None:
    if not GAME_TEMPLATE.exists():
        raise SystemExit(f"Sablon bulunamadi: {GAME_TEMPLATE}")

    text = GAME_TEMPLATE.read_text(encoding="utf-8").replace("\r\n", "\n")
    if OLD_HEADER not in text:
        raise SystemExit("Sablon basligi beklenenden farkli; make_po.py guncellenmeli.")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text.replace(OLD_HEADER, NEW_HEADER, 1), encoding="utf-8", newline="\n")
    print(f"Olusturuldu: {OUT}")
    print(f"Metin sayisi: {text.count('msgctxt ')}")


if __name__ == "__main__":
    main()
