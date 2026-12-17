"""Oyunun orijinal 'LiberationSans SDF' atlasini Unity raw (Alpha8, alt-sol orijin) olarak cikarir.

Cikti: src/LiberationSansAtlas.bin  (1024*1024 = 1048576 bayt, her bayt SDF alfa degeri)

Kaynak: D:\\Games\\Oxygen Not Included\\OxygenNotIncluded_Data\\sharedassets0.assets
"""

import pathlib
import sys

import numpy as np
import UnityPy

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "LiberationSansAtlas.bin"

GAME_DATA = pathlib.Path(r"D:\Games\Oxygen Not Included\OxygenNotIncluded_Data")
ASSETS = GAME_DATA / "sharedassets0.assets"
ATLAS_NAME = "LiberationSans SDF Atlas"
ATLAS_SIZE = 1024


def main():
    if not ASSETS.exists():
        print(f"Assets bulunamadi: {ASSETS}", file=sys.stderr)
        sys.exit(1)

    env = UnityPy.load(str(ASSETS))
    found = False
    for obj in env.objects:
        if obj.type.name != "Texture2D":
            continue
        try:
            d = obj.read()
        except Exception:
            continue
        if getattr(d, "m_Name", "") != ATLAS_NAME:
            continue
        if getattr(d, "m_Width", 0) != ATLAS_SIZE or getattr(d, "m_Height", 0) != ATLAS_SIZE:
            continue
        img = d.image
        arr = np.array(img)
        alpha = arr[..., 3].astype(np.uint8)
        # UnityPy PIL goruntusu ust-sol orijinli; Unity dokulari alt-sol orijinli (satir 0 = alt).
        raw = np.flipud(alpha).tobytes()
        OUT.write_bytes(raw)
        print(f"Olusturuldu: {OUT}")
        print(f" boyut: {len(raw)} bayt")
        print(f" sifir olmayan piksel: {int((alpha > 0).sum())}")
        found = True
        break

    if not found:
        print("Atlas bulunamadi!", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
