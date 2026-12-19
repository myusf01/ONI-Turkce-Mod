"""GRAYSTROKE ve Economica TMP font asset'leri icin Turkce glif yamalari uretir.

Bu fontlarin kaynak TTF/OTF dosyalari oyunda yok; glifler SDF atlas olarak saklaniyor.
Eksik Turkce karakterleri, ayni fontun kendi taban harf ve aksan parcalarindan
(veya stile uygun analitik SDF sekillerden) birlestirerek sentezler.

Cikti (mod-font/patches/):
  <ad>.bin  : yeni atlas (Alpha8, Unity alt-sol orijin, genisletilmis yukseklik)
  <ad>.txt  : font adi, atlas boyutu, yeni glif ve karakter kayitlari

Dosya bicimi (C# tarafinda basit satir ayristirma icin):
  font=...
  width=...
  height=...
  file=...
  glyph=unicode,index,x,y,w,h,mw,mh,mbx,mby,madv,scale
  char=unicode,mevcut_glif_index
"""

import json
import math
from pathlib import Path

import numpy as np
import UnityPy
from PIL import Image
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "mod-font" / "patches"

GAME_DATA = Path(r"D:\Games\Oxygen Not Included\OxygenNotIncluded_Data")
ASSETS = GAME_DATA / "sharedassets0.assets"
MANAGED = GAME_DATA / "Managed"

TARGET_NAMES = [
    "Economica-Bold-OTF SDF",
    "GRAYSTROKE ITEM DROP SDF",
    "GRAYSTROKE NAME SDF",
    "GRAYSTROKE OUTLINE SDF",
    "GRAYSTROKE REGULAR SDF",
]

# Siralama: once kucuk/orta harfler, sonra buyukler. (Sadece eksik olanlar eklenir.)
TURKISH_ORDER = "çÇğĞıİöÖşŞüÜâÂîÎûÛ"

# Turkce karakter -> (taban karakter, aksan turu)
COMPOSE = {
    "ç": ("c", "cedilla"),
    "Ç": ("C", "cedilla"),
    "ğ": ("g", "breve"),
    "Ğ": ("G", "breve"),
    "ı": ("i", "dotless"),
    "İ": ("I", "dot"),
    "ö": ("o", "diaeresis"),
    "Ö": ("O", "diaeresis"),
    "ş": ("s", "cedilla"),
    "Ş": ("S", "cedilla"),
    "ü": ("u", "diaeresis"),
    "Ü": ("U", "diaeresis"),
    "â": ("a", "circumflex"),
    "Â": ("A", "circumflex"),
    "î": ("i", "circumflex"),
    "Î": ("I", "circumflex"),
    "û": ("u", "circumflex"),
    "Û": ("U", "circumflex"),
}


def safe_name(font_name):
    return "".join(ch if ch.isalnum() else "_" for ch in font_name)


# ---------------------------------------------------------------------------
# SDF yardimcilari
# ---------------------------------------------------------------------------

def clip_u8(arr):
    return np.clip(arr, 0, 255).astype(np.uint8)


def sdf_to_alpha(sd, k):
    return clip_u8(128.0 + k * sd)


def sdf_breve(px, py, w, h, t):
    """Asagi bakan kalin yay (breve). px, py merkezli koordinatlar (y asagi)."""
    halfw = w / 2.0
    R = (halfw * halfw + h * h) / (2.0 * h)  # dis yaricap
    sin_t = halfw / R
    cos_t = (R - h) / R
    theta = math.atan2(sin_t, cos_t)
    cy = -h / 2.0 - R * cos_t  # yay merkezi (yukarida)
    R_in = R - t

    ax = np.abs(px)
    dx = ax
    dy = py - cy
    r = np.hypot(dx, dy)
    phi = np.arctan2(dx, dy)

    d_arc = np.minimum(r - R_in, R - r)

    # Yay ucundaki kesik (radyal) noktaya mesafe
    Ax, Ay = R_in * sin_t, cy + R_in * cos_t
    Bx, By = R * sin_t, cy + R * cos_t
    vx, vy = Bx - Ax, By - Ay
    wx, wy = ax - Ax, py - Ay
    denom = vx * vx + vy * vy
    tt = np.clip((wx * vx + wy * vy) / denom, 0.0, 1.0) if denom > 1e-9 else 0.0
    qx, qy = Ax + tt * vx, Ay + tt * vy
    dist_cap = np.hypot(ax - qx, py - qy)

    return np.where(phi <= theta, d_arc, -dist_cap)


def sdf_oriented_box(px, py, cx, cy, half_len, half_thick, vx, vy):
    """Dondurulmus dikdortgen; iceride pozitif."""
    dx = px - cx
    dy = py - cy
    along = dx * vx + dy * vy
    across = -dx * vy + dy * vx
    qx = np.abs(along) - half_len
    qy = np.abs(across) - half_thick
    outside = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0)
    return -outside


def sdf_circumflex(px, py, w, h, t):
    """Tepe ustte, iki kolu asagi acilan chevron (^)."""
    result = None
    for sign in (1.0, -1.0):
        ax, ay = 0.0, -h / 2.0
        bx, by = sign * w / 2.0, h / 2.0
        L = math.hypot(bx - ax, by - ay)
        vx, vy = (bx - ax) / L, (by - ay) / L
        cx, cy = (ax + bx) / 2.0, (ay + by) / 2.0
        sd = sdf_oriented_box(px, py, cx, cy, L / 2.0, t / 2.0, vx, vy)
        result = sd if result is None else np.maximum(result, sd)
    return result


def draw_accent(sdf_fn, w, h, pad, k):
    W = w + 2 * pad
    H = h + 2 * pad
    ys, xs = np.mgrid[0:H, 0:W]
    px = (xs + 0.5) - W / 2.0
    py = (ys + 0.5) - H / 2.0
    sd = sdf_fn(px, py)
    return sdf_to_alpha(sd, k)


def scale_sdf_crop(crop, w, h, s, pad):
    """SDF crop'u olcekle: mesafe alani oldugu icin 128 etrafindaki degerler de olceklenir."""
    nw = max(1, int(round(w * s)))
    nh = max(1, int(round(h * s)))
    out_w = nw + 2 * pad
    out_h = nh + 2 * pad
    img = Image.fromarray(crop.astype(np.float32), mode="F")
    resized = np.array(img.resize((out_w, out_h), Image.BILINEAR), dtype=np.float32)
    arr = 128.0 + (resized - 128.0) * s
    return clip_u8(arr), nw, nh


# ---------------------------------------------------------------------------
# Font asset islemleri
# ---------------------------------------------------------------------------

class FontAsset:
    def __init__(self, obj, typetree, atlas_img, atlas_frame):
        self.obj = obj
        self.t = typetree
        self.name = typetree["m_Name"]
        self.pad = int(typetree["m_AtlasPadding"])
        self.W = int(typetree["m_AtlasWidth"])
        self.H = int(typetree["m_AtlasHeight"])
        self.img = atlas_img  # PIL'den gelen ust-sol orijinli RGBA; alfa kanalini kullanacagiz
        self.frame = atlas_frame
        self.alpha = atlas_img[..., 3].astype(np.uint8)  # ust-sol (PIL) yonu
        self.k = 127.0 / (self.pad + 1)
        face = typetree["m_FaceInfo"]
        self.pt = float(face["m_PointSize"])
        self.xh = float(face["m_MeanLine"])
        self.cap = float(face["m_CapLine"])
        self.asc = float(face["m_AscentLine"])
        self.lineH = float(face["m_LineHeight"])
        self.glyphs = {g["m_Index"]: g for g in typetree["m_GlyphTable"]}
        self.char_map = {int(c["m_Unicode"]): int(c["m_GlyphIndex"]) for c in typetree["m_CharacterTable"]}
        self.max_index = max(self.glyphs.keys()) if self.glyphs else 0
        self.new_glyphs = []  # (unicode, index, glyph_dict, crop)
        self.alias_chars = []  # (unicode, mevcut glyph index)

    # --- glif erisimi -----------------------------------------------------
    def glyph_of(self, ch):
        u = ord(ch)
        if u not in self.char_map:
            return None
        return self.glyphs.get(self.char_map[u])

    def rect(self, g):
        r = g["m_GlyphRect"]
        return int(r["m_X"]), int(r["m_Y"]), int(r["m_Width"]), int(r["m_Height"])

    def metrics(self, g):
        m = g["m_Metrics"]
        return (float(m["m_Width"]), float(m["m_Height"]), float(m["m_HorizontalBearingX"]),
                float(m["m_HorizontalBearingY"]), float(m["m_HorizontalAdvance"]))

    def padded_crop(self, g):
        """Glifin cevresindeki padding halkasiyla birlikte crop'u (ust-sol, y asagi)."""
        x, y, w, h = self.rect(g)
        p = self.pad
        top = self.H - (y + h)  # PIL satiri
        out = np.zeros((h + 2 * p, w + 2 * p), dtype=np.uint8)
        # atlas uzerindeki kaynak pencere
        sy0, sy1 = top - p, top + h + p
        sx0, sx1 = x - p, x + w + p
        # kirpilmis pencereyi kopyala
        cy0, cy1 = max(0, sy0), min(self.H, sy1)
        cx0, cx1 = max(0, sx0), min(self.W, sx1)
        if cy1 > cy0 and cx1 > cx0:
            out[cy0 - sy0:cy1 - sy0, cx0 - sx0:cx1 - sx0] = self.alpha[cy0:cy1, cx0:cx1]
        return out

    # --- yeni glif kaydi --------------------------------------------------
    def alloc_index(self):
        self.max_index += 1
        return self.max_index

    def add_glyph(self, unicode_cp, glyph_dict, crop):
        idx = self.alloc_index()
        glyph_dict = dict(glyph_dict)
        glyph_dict["m_Index"] = idx
        self.new_glyphs.append((unicode_cp, idx, glyph_dict, crop))
        return idx

    # --- birlestirme ------------------------------------------------------
    def compose(self, base_crop, base_rect, base_metrics, parts):
        """
        base_crop  : (h+2p, w+2p) padded crop
        base_rect  : (x0, y0, w, h) -> y0 bottom-up atlas koordinati; sadece w,h kullanilir
        base_metrics: (w,h,bx,by,adv)
        parts      : list of (crop, w, h, left, top) pen koordinatlarinda (x sag, y yukari)
        Donus: (yeni_crop, yeni_rect_w, yeni_rect_h, yeni_metrics)
        """
        p = self.pad
        bw, bh = base_rect[2], base_rect[3]
        bstrut = {
            "crop": base_crop,
            "left": int(round(base_metrics[3] * 0 + base_metrics[2])),
            "top": int(round(base_metrics[3])),
            "w": bw,
            "h": bh,
        }
        # marks: (crop, w, h, left, top)
        marks = [(base_crop, bw, bh, bstrut["left"], bstrut["top"])]
        for (crop, w, h, left, top) in parts:
            marks.append((crop, w, h, int(round(left)), int(round(top))))

        L = min(m[3] for m in marks)
        R = max(m[3] + m[1] for m in marks)
        B = min(m[4] - m[2] for m in marks)
        T = max(m[4] for m in marks)
        W = R - L
        H = T - B

        canvas = np.zeros((H + 2 * p, W + 2 * p), dtype=np.uint8)
        for (crop, w, h, left, top) in marks:
            ch, cw = crop.shape
            if ch != h + 2 * p or cw != w + 2 * p:
                raise ValueError("crop boyutu rect ile uyusmuyor: %s vs %s" % ((ch, cw), (h + 2 * p, w + 2 * p)))
            y = T - top
            x = left - L
            if y < 0 or x < 0 or y + ch > canvas.shape[0] or x + cw > canvas.shape[1]:
                raise ValueError("crop canvas disina tasiyor")
            region = canvas[y:y + ch, x:x + cw]
            np.maximum(region, crop, out=region)

        m = base_metrics
        new_metrics = (float(W), float(H), float(L), float(T), float(m[4]))
        return canvas, W, H, new_metrics

    # --- aksan parcalari --------------------------------------------------
    def period_part(self):
        g = self.glyph_of(".")
        crop = self.padded_crop(g)
        x, y, w, h = self.rect(g)
        return crop, w, h

    def comma_part(self, target_h):
        g = self.glyph_of(",")
        crop = self.padded_crop(g)
        x, y, w, h = self.rect(g)
        s = target_h / float(h)
        return scale_sdf_crop(crop, w, h, s, self.pad)

    def drawn_part(self, kind, w, h, t):
        w = max(2, int(round(w)))
        h = max(2, int(round(h)))
        if kind == "breve":
            crop = draw_accent(lambda px, py: sdf_breve(px, py, w, h, t), w, h, self.pad, self.k)
        elif kind == "circumflex":
            crop = draw_accent(lambda px, py: sdf_circumflex(px, py, w, h, t), w, h, self.pad, self.k)
        else:
            raise ValueError(kind)
        return crop, w, h


def detect_dotless_i(asset):
    """'i' glifinde nokta boslugu var mi? Varsa (dotless_crop, w, h, metrics) uretir."""
    g = asset.glyph_of("i")
    x, y, w, h = asset.rect(g)
    m = asset.metrics(g)
    crop = asset.padded_crop(g)
    p = asset.pad
    # glif alanindaki satir maksimumlari (padding haric)
    inner = crop[p:p + h, p:p + w]
    row_max = inner.max(axis=1)
    has_gap = bool((row_max < 128).any())
    if not has_gap:
        return None  # i zaten noktasiz

    # bosluk bolgesinden sonra govdenin basladigi ilk satiri bul
    # (once >=128 satirlar = nokta, sonra <128 satirlar = bosluk, sonra >=128 = govde)
    r0 = None
    seen_dot = False
    seen_gap = False
    for i, v in enumerate(row_max):
        if v >= 128:
            if seen_gap:
                r0 = i
                break
            seen_dot = True
        elif seen_dot:
            seen_gap = True
    if r0 is None:
        raise ValueError("i glifinde nokta/govde ayrimi bulunamadi")

    R0 = p + r0  # padded crop satiri
    rect_rows = crop[R0:p + h]  # yeni govde satirlari
    new_h = rect_rows.shape[0]
    bottom_ring = crop[p + h:p + h + p]
    # ust padding halkasini SDF egimiyle yeniden olustur
    top_ring = np.zeros((p, w + 2 * p), dtype=np.uint8)
    for j in range(p):
        # j=0 en uzak ust satir, j=p-1 glifin 1 px ustu
        dist = p - j
        top_ring[j] = clip_u8(rect_rows[0].astype(np.float32) - asset.k * dist)
    new_crop = np.vstack([top_ring, rect_rows, bottom_ring])
    new_m = (m[0], float(new_h), m[2], m[3] - (R0 - p), m[4])
    return new_crop, w, new_h, new_m


def build_asset_patch(asset):
    missing = [ch for ch in TURKISH_ORDER if ord(ch) not in asset.char_map]
    if not missing:
        return [], []

    p = asset.pad
    xh = asset.xh
    pt = asset.pt
    name = asset.name
    is_economica = name.startswith("Economica")

    # --- stil parametreleri -------------------------------------------------
    if is_economica:
        accent_rise = 15.4
        breve_w, breve_h, breve_t = 20.0, 9.0, 5.2
        circ_w, circ_h, circ_t = 17.5, 8.5, 5.0
        cedilla_h = 15.0
        dia_gap = 5
    else:
        # GRAYSTROKE ailesi: pt 124 referans; x-height oranli
        accent_rise = 24.8 * pt / 124.0
        I_g = asset.glyph_of("I")
        I_w = float(asset.rect(I_g)[2]) if I_g else 16.0
        stroke = 0.8 * I_w
        breve_w, breve_h, breve_t = 0.42 * xh, 0.165 * xh, stroke
        circ_w, circ_h, circ_t = 0.36 * xh, 0.14 * xh, stroke
        cedilla_h = 0.20 * xh
        dia_gap = int(round(0.45 * asset.period_part()[1]))

    accent_rise_i = int(round(accent_rise))
    overlap = max(1, int(round(0.015 * xh)))

    # dotless i (gerekirse) hazirla
    dotless = None
    if "ı" in missing or "î" in missing:
        dotless = detect_dotless_i(asset)
        if dotless is not None:
            d_crop, d_w, d_h, d_m = dotless
            d_idx = asset.add_glyph(ord("ı"), {
                "m_Index": 0,
                "m_Metrics": {
                    "m_Width": d_m[0], "m_Height": d_m[1],
                    "m_HorizontalBearingX": d_m[2], "m_HorizontalBearingY": d_m[3],
                    "m_HorizontalAdvance": d_m[4],
                },
                "m_GlyphRect": {"m_X": 0, "m_Y": 0, "m_Width": d_w, "m_Height": d_h},
                "m_Scale": 1.0, "m_AtlasIndex": 0, "m_ClassDefinitionType": 0,
            }, d_crop)

    def base_of(ch):
        """Taban glifi (crop, rect_w, rect_h, metrics, mevcut_glif_index veya None) dondurur."""
        if ch == "i" and dotless is not None:
            d_crop, d_w, d_h, d_m = dotless
            return d_crop, d_w, d_h, d_m, None
        g = asset.glyph_of(ch)
        if g is None:
            raise ValueError("%s icin taban glif yok: %r" % (name, ch))
        x, y, w, h = asset.rect(g)
        return asset.padded_crop(g), w, h, asset.metrics(g), int(g["m_Index"])

    for ch in missing:
        base_ch, accent_kind = COMPOSE[ch]
        u = ord(ch)
        g = asset.glyph_of(base_ch)

        if accent_kind == "dotless":
            # ı: noktasiz i zaten uretildi (dotless yoksa i glifi zaten noktasiz)
            if dotless is not None:
                continue  # yukarida eklendi
            i_g = asset.glyph_of("i")
            asset.alias_chars.append((u, int(i_g["m_Index"])))
            continue

        b_crop, b_w, b_h, b_m, base_idx = base_of(base_ch)
        base_left = int(round(b_m[2]))
        base_top = int(round(b_m[3]))
        base_bottom = base_top - b_h
        base_center = base_left + b_w / 2.0

        if accent_kind == "dot":
            crop, aw, ah = asset.period_part()
            left = base_center - aw / 2.0
            top = base_top + accent_rise_i
            parts = [(crop, aw, ah, left, top)]
        elif accent_kind == "diaeresis":
            crop, aw, ah = asset.period_part()
            total = 2 * aw + dia_gap
            left = base_center - total / 2.0
            top = base_top + accent_rise_i
            parts = [
                (crop, aw, ah, left, top),
                (crop, aw, ah, left + aw + dia_gap, top),
            ]
        elif accent_kind == "cedilla":
            crop, aw, ah = asset.comma_part(cedilla_h)
            left = base_center - aw / 2.0
            top = base_bottom + overlap
            parts = [(crop, aw, ah, left, top)]
        elif accent_kind == "breve":
            crop, aw, ah = asset.drawn_part("breve", breve_w, breve_h, breve_t)
            left = base_center - aw / 2.0
            top = base_top + accent_rise_i
            parts = [(crop, aw, ah, left, top)]
        elif accent_kind == "circumflex":
            crop, aw, ah = asset.drawn_part("circumflex", circ_w, circ_h, circ_t)
            left = base_center - aw / 2.0
            top = base_top + accent_rise_i
            parts = [(crop, aw, ah, left, top)]
        else:
            raise ValueError(accent_kind)

        new_crop, W, H, new_m = asset.compose(
            b_crop, (0, 0, b_w, b_h), b_m, parts)
        glyph_dict = {
            "m_Index": 0,
            "m_Metrics": {
                "m_Width": new_m[0], "m_Height": new_m[1],
                "m_HorizontalBearingX": new_m[2], "m_HorizontalBearingY": new_m[3],
                "m_HorizontalAdvance": new_m[4],
            },
            "m_GlyphRect": {"m_X": 0, "m_Y": 0, "m_Width": W, "m_Height": H},
            "m_Scale": 1.0, "m_AtlasIndex": 0, "m_ClassDefinitionType": 0,
        }
        asset.add_glyph(u, glyph_dict, new_crop)

    # Turkce okunurluk: GRAYSTROKE'un yerel 'i' glifi tasarim geregi noktasiz.
    # 0x69'u noktali yeni bir glife yonlendiriyoruz — runtime 'glyph=' satirini
    # islerken charLookup'i kosulsuz gunceller ('char=' mevcut karakteri atlar).
    # 0x131 (ı) eski noktasiz glife alias olarak kalmaya devam eder.
    if dotless is None and "ı" in missing:
        b_crop, b_w, b_h, b_m, _ = base_of("i")
        base_left = int(round(b_m[2]))
        base_top = int(round(b_m[3]))
        base_center = base_left + b_w / 2.0
        crop, aw, ah = asset.period_part()
        parts = [(crop, aw, ah, base_center - aw / 2.0, base_top + accent_rise_i)]
        new_crop, W, H, new_m = asset.compose(
            b_crop, (0, 0, b_w, b_h), b_m, parts)
        glyph_dict = {
            "m_Index": 0,
            "m_Metrics": {
                "m_Width": new_m[0], "m_Height": new_m[1],
                "m_HorizontalBearingX": new_m[2], "m_HorizontalBearingY": new_m[3],
                "m_HorizontalAdvance": new_m[4],
            },
            "m_GlyphRect": {"m_X": 0, "m_Y": 0, "m_Width": W, "m_Height": H},
            "m_Scale": 1.0, "m_AtlasIndex": 0, "m_ClassDefinitionType": 0,
        }
        asset.add_glyph(ord("i"), glyph_dict, new_crop)

    return asset.new_glyphs, asset.alias_chars


def pack_atlas(asset):
    """Yeni glifleri mevcut atlasta genisletilmis yeni bir serite yerlestirir."""
    p = asset.pad
    W = asset.W
    H = asset.H
    spacing = 2

    if not asset.new_glyphs:
        return None

    # Gecici olarak genis bir serit (top-down) uzerine yerlestir
    band = np.zeros((8192, W), dtype=np.uint8)
    placed = []  # (unicode, idx, glyph_dict, x_topdown, y_topdown, w, h)
    cx = spacing
    cy = spacing
    row_h = 0
    for (ucp, idx, gd, crop) in asset.new_glyphs:
        ch, cw = crop.shape
        w = gd["m_GlyphRect"]["m_Width"]
        h = gd["m_GlyphRect"]["m_Height"]
        if cx + cw + spacing > W:
            cx = spacing
            cy += row_h + spacing
            row_h = 0
        if cy + ch + spacing > band.shape[0]:
            raise ValueError("serit alani yetmedi")
        band[cy:cy + ch, cx:cx + cw] = crop
        placed.append((ucp, idx, gd, cx, cy, w, h))
        cx += cw + spacing
        if ch > row_h:
            row_h = ch

    extra = cy + row_h + spacing
    # 4'un kati olsun
    extra = (extra + 3) // 4 * 4
    band = band[:extra]
    newH = H + extra

    # glif rect koordinatlari (Unity alt-sol)
    out_glyphs = []
    for (ucp, idx, gd, bx, by, w, h) in placed:
        gx = bx + p
        gy = newH - (by + p + h)
        out_glyphs.append({
            "unicode": ucp,
            "index": idx,
            "rect": (gx, gy, w, h),
            "metrics": (
                gd["m_Metrics"]["m_Width"],
                gd["m_Metrics"]["m_Height"],
                gd["m_Metrics"]["m_HorizontalBearingX"],
                gd["m_Metrics"]["m_HorizontalBearingY"],
                gd["m_Metrics"]["m_HorizontalAdvance"],
            ),
            "scale": float(gd.get("m_Scale", 1.0)),
        })

    # Unity alt-sol orijinli raw atlas
    orig_bottomup = np.flipud(asset.alpha)  # H x W
    band_bottomup = np.flipud(band)  # extra x W
    final = np.vstack([orig_bottomup, band_bottomup])  # (H+extra) x W
    assert final.shape == (newH, W)
    return final.tobytes(), newH, out_glyphs


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    env = UnityPy.load(str(ASSETS))
    ver = next(iter(env.files.values())).unity_version
    gen = TypeTreeGenerator(ver)
    gen.load_local_dll_folder(str(MANAGED))
    env.typetree_generator = gen

    byid = {o.path_id: o for o in env.objects}

    # hedef font asset MonoBehaviour'larini bul
    found = {}
    names_bytes = {n: n.encode("utf-8") for n in TARGET_NAMES}
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        hit = None
        for n, b in names_bytes.items():
            if b in raw:
                hit = n
                break
        if hit is None:
            continue
        try:
            t = obj.read_typetree()
        except Exception:
            continue
        if t.get("m_Name") == hit and "m_GlyphTable" in t:
            found[hit] = (obj, t)

    print("Bulunan font asset sayisi:", len(found), sorted(found.keys()))
    if len(found) < len(TARGET_NAMES):
        print("UYARI: bazi hedefler bulunamadi:", set(TARGET_NAMES) - set(found.keys()))

    for name in TARGET_NAMES:
        if name not in found:
            continue
        obj, t = found[name]
        texid = t["m_AtlasTextures"][0]["m_PathID"]
        tex = byid[texid].read()
        atlas_img = np.array(tex.image)  # RGBA, ust-sol
        asset = FontAsset(obj, t, atlas_img, texid)

        new_glyphs, alias_chars = build_asset_patch(asset)
        if not new_glyphs and not alias_chars:
            print("[%s] eksik yok, atlandi" % name)
            continue

        packed = pack_atlas(asset)
        if packed is None:
            # sadece alias karakterler var (ör. ı)
            data = np.flipud(asset.alpha).tobytes()
            newH = asset.H
            out_glyphs = []
        else:
            data, newH, out_glyphs = packed

        base = safe_name(name)
        bin_name = base + ".bin"
        (OUT_DIR / bin_name).write_bytes(data)

        lines = [
            "font=" + name,
            "width=%d" % asset.W,
            "height=%d" % newH,
            "file=" + bin_name,
        ]
        for g in out_glyphs:
            lines.append(
                "glyph=%d,%d,%d,%d,%d,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f" % (
                    g["unicode"], g["index"],
                    g["rect"][0], g["rect"][1], g["rect"][2], g["rect"][3],
                    g["metrics"][0], g["metrics"][1], g["metrics"][2],
                    g["metrics"][3], g["metrics"][4], g["scale"],
                ))
        for (ucp, idx) in alias_chars:
            lines.append("char=%d,%d" % (ucp, idx))
        (OUT_DIR / (base + ".txt")).write_text("\n".join(lines) + "\n", encoding="utf-8")

        print("[%s] %d yeni glif, %d alias karakter | atlas %dx%d -> %dx%d" % (
            name, len(out_glyphs), len(alias_chars), asset.W, asset.H, asset.W, newH))
        for g in out_glyphs:
            print("    U+%04X %s idx=%d rect=%s metrics=%s" % (
                g["unicode"], chr(g["unicode"]), g["index"],
                g["rect"], tuple(round(v, 1) for v in g["metrics"])))


if __name__ == "__main__":
    main()
