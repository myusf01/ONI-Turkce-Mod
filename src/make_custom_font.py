"""Oyunun kullandigi Liberation Sans'in kendi parcalarindan Turkce glifler uretir.

Oyunun font varligi 'LiberationSans SDF' bu font ailesinden uretilmistir.
Gerekli 5 karakter zaten bu fontun taban harfleri + aksan isaretleriyle
birlesik (composite) yapilir. Bu script o parcalari yeniden birlestirerek
'oyun stiline uyumlu' ozel bir TTF olusturur.

Cikti: mod-font/LiberationSans-Regular-TR.ttf
"""

from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "LiberationSans-Regular.ttf"
OUT = ROOT / "mod-font" / "LiberationSans-Regular-TR.ttf"

# glif adi -> (beklenen taban harf, beklenen aksan parcasi)
TARGETS = {
    "gbreve": ("g", "breve"),
    "Gbreve": ("G", "breve.uc"),
    "scedilla": ("s", "cedilla"),
    "Scedilla": ("S", "cedilla"),
    "Idotaccent": ("I", "dotaccent"),
}


def rebuild(font):
    glyf = font["glyf"]
    done = []
    for name, (base, mark) in TARGETS.items():
        old = glyf[name]
        if not old.isComposite():
            raise RuntimeError(f"{name} composite degil")

        parts = list(old.components)
        names = [c.glyphName for c in parts]
        if base not in names or mark not in names:
            raise RuntimeError(f"{name} parcalari beklenmedik: {names}")

        # Sifirdan birlesik glif: ayni taban harf, ayni aksan, ayni konum.
        new = Glyph()
        new.glyphName = name
        new.numberOfContours = -1
        new.components = []
        for component in parts:
            copy = GlyphComponent()
            copy.glyphName = component.glyphName
            copy.flags = component.flags
            copy.x = component.x
            copy.y = component.y
            new.components.append(copy)
        new.recalcBounds(glyf)
        glyf[name] = new

        offsets = [(c.glyphName, c.x, c.y) for c in new.components]
        done.append((name, offsets))
    return done


def verify(path):
    font = TTFont(str(path))
    cmap = font.getBestCmap()
    glyf = font["glyf"]
    for cp, name in [
        (0x011F, "gbreve"),
        (0x011E, "Gbreve"),
        (0x015F, "scedilla"),
        (0x015E, "Scedilla"),
        (0x0130, "Idotaccent"),
    ]:
        if cmap.get(cp) != name:
            raise RuntimeError(f"U+{cp:04X} cmap bozuldu")
        if not glyf[name].isComposite():
            raise RuntimeError(f"{name} composite degil")
    return True


def main():
    if not SRC.exists():
        raise FileNotFoundError(SRC)
    OUT.parent.mkdir(parents=True, exist_ok=True)

    font = TTFont(str(SRC))
    done = rebuild(font)
    font.save(str(OUT))

    verify(OUT)
    print(f"Olusturuldu: {OUT}")
    for name, offsets in done:
        print(f"  {name}: {offsets}")


if __name__ == "__main__":
    main()
