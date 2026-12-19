using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using HarmonyLib;
using KMod;
using TMPro;
using UnityEngine;
using UnityEngine.TextCore;
using UnityEngine.TextCore.LowLevel;

namespace OniTurkceFont
{
    // KMod, mod klasorundeki DLL'leri tarar ve UserMod2'den tureyen sinifi bulup OnLoad'u cagirir.
    public class ModEntry : UserMod2
    {
        public override void OnLoad(Harmony harmony)
        {
            base.OnLoad(harmony);
            FontSwap.Init(path);
        }
    }

    internal static class FontSwap
    {
        private const string TurkishChars = "çğıöşüÇĞİÖŞÜâîûÂÎÛ";
        private const int ExtraAtlasHeight = 512;

        private static string modPath;
        private static TMP_FontAsset originalAsset;
        private static bool tried;

        internal static void Init(string path)
        {
            modPath = path;
            Log("Init: " + path);
        }

        internal static TMP_FontAsset GetAsset()
        {
            if (tried)
                return originalAsset;
            tried = true;

            originalAsset = FindOriginalFont();
            if (originalAsset == null)
            {
                LogWarning("Orijinal LiberationSans SDF bulunamadi.");
                return null;
            }

            Log("Orijinal font: " + originalAsset.name +
                " | atlas=" + originalAsset.atlasPopulationMode +
                " | boyut=" + originalAsset.atlasWidth + "x" + originalAsset.atlasHeight);

            List<char> missing = MissingChars(originalAsset);
            if (missing.Count == 0)
            {
                Log("Orijinal font Turkce karakterleri zaten iceriyor; degisiklik yok.");
                return originalAsset;
            }
            Log("Orijinal fontta eksik: " + Hex(new string(missing.ToArray())));

            try
            {
                InjectIntoOriginal(originalAsset, missing);
            }
            catch (Exception e)
            {
                LogWarning("Dogrudan enjeksiyon basarisiz: " + e.GetType().Name + ": " + e.Message);
                TryFallback(originalAsset, missing);
            }

            // GRAYSTROKE ve Economica gibi diger ekran fontlarina da Turkce glif yamalarini uygula.
            ApplyDisplayPatches();

            return originalAsset;
        }

        // mod-font/patches klasorundeki hazir yamalari (atlas + glif/karakter tablolari)
        // ilgili TMP font asset'lerine uygular.
        private static void ApplyDisplayPatches()
        {
            string dir = Path.Combine(modPath ?? string.Empty, "patches");
            if (!Directory.Exists(dir))
            {
                Log("Display patch klasoru yok: " + dir);
                return;
            }

            TMP_FontAsset[] all = Resources.FindObjectsOfTypeAll<TMP_FontAsset>();
            Dictionary<string, TMP_FontAsset> byName =
                new Dictionary<string, TMP_FontAsset>(StringComparer.Ordinal);
            foreach (TMP_FontAsset a in all)
            {
                if (a != null && !string.IsNullOrEmpty(a.name) && !byName.ContainsKey(a.name))
                    byName[a.name] = a;
            }

            foreach (string txtPath in Directory.GetFiles(dir, "*.txt"))
            {
                try
                {
                    ApplyOnePatch(txtPath, dir, byName);
                }
                catch (Exception e)
                {
                    LogWarning("Display patch hatasi (" + Path.GetFileName(txtPath) + "): " +
                        e.GetType().Name + ": " + e.Message);
                }
            }
        }

        private static void ApplyOnePatch(string txtPath, string dir,
            Dictionary<string, TMP_FontAsset> byName)
        {
            string[] lines = File.ReadAllLines(txtPath, Encoding.UTF8);
            string fontName = null;
            string binFile = null;
            int width = 0, height = 0;
            List<string> glyphLines = new List<string>();
            List<string> charLines = new List<string>();

            foreach (string line in lines)
            {
                if (string.IsNullOrEmpty(line)) continue;
                int eq = line.IndexOf('=');
                if (eq <= 0) continue;
                string k = line.Substring(0, eq);
                string v = line.Substring(eq + 1);
                switch (k)
                {
                    case "font": fontName = v; break;
                    case "width": width = int.Parse(v, CultureInfo.InvariantCulture); break;
                    case "height": height = int.Parse(v, CultureInfo.InvariantCulture); break;
                    case "file": binFile = v; break;
                    case "glyph": glyphLines.Add(v); break;
                    case "char": charLines.Add(v); break;
                }
            }

            if (string.IsNullOrEmpty(fontName) || string.IsNullOrEmpty(binFile) || width <= 0 || height <= 0)
                throw new Exception("Patch basligi eksik: " + txtPath);

            TMP_FontAsset asset;
            if (!byName.TryGetValue(fontName, out asset))
            {
                LogWarning("Font asset bulunamadi: " + fontName);
                return;
            }

            byte[] raw = File.ReadAllBytes(Path.Combine(dir, binFile));
            if (raw.Length != width * height)
                throw new Exception("Atlas boyutu uyusmuyor: " + raw.Length + " != " + (width * height));

            Texture2D oldAtlas = asset.atlasTexture;
            Texture2D atlas = new Texture2D(width, height, TextureFormat.Alpha8, false);
            atlas.name = fontName + " Atlas (TR)";
            if (oldAtlas != null)
            {
                atlas.filterMode = oldAtlas.filterMode;
                atlas.wrapMode = oldAtlas.wrapMode;
                atlas.anisoLevel = oldAtlas.anisoLevel;
            }
            atlas.LoadRawTextureData(raw);
            atlas.Apply(false, false);

            SetField(asset, "m_AtlasTexture", atlas);
            SetField(asset, "m_AtlasTextures", new Texture2D[] { atlas });
            SetField(asset, "m_AtlasWidth", width);
            SetField(asset, "m_AtlasHeight", height);

            if (asset.material != null)
            {
                asset.material.SetTexture(ShaderUtilities.ID_MainTex, atlas);
                asset.material.SetFloat(ShaderUtilities.ID_TextureWidth, width);
                asset.material.SetFloat(ShaderUtilities.ID_TextureHeight, height);
            }

            Dictionary<uint, Glyph> glyphLookup = asset.glyphLookupTable;
            Dictionary<uint, TMP_Character> charLookup = asset.characterLookupTable;
            List<Glyph> addedGlyphs = new List<Glyph>();
            int glyphCount = 0, charCount = 0;

            foreach (string gl in glyphLines)
            {
                string[] p = gl.Split(',');
                if (p.Length < 12) continue;
                int unicode = int.Parse(p[0], CultureInfo.InvariantCulture);
                uint index = uint.Parse(p[1], CultureInfo.InvariantCulture);
                int rx = int.Parse(p[2], CultureInfo.InvariantCulture);
                int ry = int.Parse(p[3], CultureInfo.InvariantCulture);
                int rw = int.Parse(p[4], CultureInfo.InvariantCulture);
                int rh = int.Parse(p[5], CultureInfo.InvariantCulture);
                float mw = float.Parse(p[6], CultureInfo.InvariantCulture);
                float mh = float.Parse(p[7], CultureInfo.InvariantCulture);
                float mbx = float.Parse(p[8], CultureInfo.InvariantCulture);
                float mby = float.Parse(p[9], CultureInfo.InvariantCulture);
                float madv = float.Parse(p[10], CultureInfo.InvariantCulture);
                float scale = float.Parse(p[11], CultureInfo.InvariantCulture);

                Glyph g = new Glyph();
                g.index = index;
                g.metrics = new GlyphMetrics(mw, mh, mbx, mby, madv);
                g.glyphRect = new GlyphRect(rx, ry, rw, rh);
                g.scale = scale;
                g.atlasIndex = 0;
                asset.glyphTable.Add(g);
                glyphLookup[index] = g;
                addedGlyphs.Add(g);
                glyphCount++;

                // Ayni unicode'dan eski kayit varsa listeden kaldir (i remapi gibi);
                // sozluk kosulsuz guncellenir ama liste de tutarli kalmali.
                for (int ci = asset.characterTable.Count - 1; ci >= 0; ci--)
                    if (asset.characterTable[ci].unicode == (uint)unicode)
                        asset.characterTable.RemoveAt(ci);

                TMP_Character ch = new TMP_Character((uint)unicode, asset, g);
                asset.characterTable.Add(ch);
                charLookup[(uint)unicode] = ch;
                charCount++;
            }

            foreach (string cl in charLines)
            {
                string[] p = cl.Split(',');
                if (p.Length < 2) continue;
                uint unicode = uint.Parse(p[0], CultureInfo.InvariantCulture);
                uint index = uint.Parse(p[1], CultureInfo.InvariantCulture);
                if (charLookup.ContainsKey(unicode)) continue;
                Glyph g;
                if (!glyphLookup.TryGetValue(index, out g))
                {
                    LogWarning("Alias glif bulunamadi: " + index + " (" + fontName + ")");
                    continue;
                }
                TMP_Character ch = new TMP_Character(unicode, asset, g);
                asset.characterTable.Add(ch);
                charLookup[unicode] = ch;
                charCount++;
            }

            AddGlyphIndexList(asset, "m_GlyphIndexList", addedGlyphs);
            AddGlyphIndexList(asset, "m_GlyphIndexListNewlyAdded", addedGlyphs);

            List<char> stillMissing = MissingChars(asset);
            Log("Patch uygulandi: " + fontName + " | " + glyphCount + " glif, " + charCount +
                " karakter | atlas " + width + "x" + height +
                " | kalan eksik=" + stillMissing.Count);
        }

        // Eksik Turkce glifleri, oyunun kendi TTF'inin ayni ayarlarla urettigi SDF
        // bitmapinden alip orijinal asset'in atlasina (genisletilmis yeni bir dokuye)
        // ve karakter/glif tablolarina ekler. Boylece tum metin orijinal fontla cizilir.
        private static void InjectIntoOriginal(TMP_FontAsset asset, List<char> missing)
        {
            string ttf = Path.Combine(modPath ?? string.Empty, "LiberationSans-Regular-TR.ttf");
            string bin = Path.Combine(modPath ?? string.Empty, "LiberationSansAtlas.bin");
            if (!File.Exists(ttf))
                throw new FileNotFoundException("Ozel TTF bulunamadi: " + ttf);
            if (!File.Exists(bin))
                throw new FileNotFoundException("Atlas verisi bulunamadi: " + bin);

            int pointSize, padding, atlasW, atlasH;
            GlyphRenderMode renderMode;
            ReadSettings(asset, out pointSize, out padding, out renderMode, out atlasW, out atlasH);
            Log("Orijinal ayarlar: point=" + pointSize + " pad=" + padding +
                " mode=" + renderMode + " atlas=" + atlasW + "x" + atlasH);

            byte[] originalRaw = File.ReadAllBytes(bin);
            if (originalRaw.Length != atlasW * atlasH)
                throw new Exception("Atlas verisi boyutu uyusmuyor: " + originalRaw.Length +
                    " != " + (atlasW * atlasH));

            // 1) Oyunun TTF'inden ayni ayarlarla gecici bir dynamic asset uret.
            //    Sadece eksik 5 karakter icin glif + SDF bitmap elde ederiz.
            TMP_FontAsset temp = TMP_FontAsset.CreateFontAsset(
                ttf, 0, pointSize, padding, renderMode, atlasW, atlasH);
            if (temp == null)
                throw new Exception("Gecici TMP font asset olusturulamadi.");

            string missingStr = new string(missing.ToArray());
            temp.TryAddCharacters(missingStr);
            byte[] tempRaw = temp.atlasTexture.GetRawTextureData();

            // 2) Yeni atlas: orijinalin ustune bos bir serit ekle.
            int newH = atlasH + ExtraAtlasHeight;
            byte[] newRaw = new byte[atlasW * newH];
            Array.Copy(originalRaw, newRaw, originalRaw.Length);

            int cursorX = 0;
            int cursorY = atlasH;
            int rowHeight = 0;
            List<Glyph> addedGlyphs = new List<Glyph>();
            List<TMP_Character> addedChars = new List<TMP_Character>();

            foreach (char c in missing)
            {
                uint u = c;
                TMP_Character tempChar;
                if (!temp.characterLookupTable.TryGetValue(u, out tempChar) || tempChar.glyph == null)
                {
                    LogWarning("Gecici asset'te glif yok: U+" + ((int)c).ToString("X4"));
                    continue;
                }

                Glyph src = tempChar.glyph;
                GlyphRect sr = src.glyphRect;
                if (sr.width <= 0 || sr.height <= 0)
                    continue;

                if (cursorX + sr.width > atlasW)
                {
                    cursorX = 0;
                    cursorY += rowHeight + 1;
                    rowHeight = 0;
                }
                if (cursorY + sr.height > newH)
                    throw new Exception("Yeni atlas alani yetmedi.");

                // SDF piksel satirlarini kopyala (Alpha8, alt-sol orijin).
                for (int row = 0; row < sr.height; row++)
                {
                    int srcIdx = (sr.y + row) * atlasW + sr.x;
                    int dstIdx = (cursorY + row) * atlasW + cursorX;
                    Array.Copy(tempRaw, srcIdx, newRaw, dstIdx, sr.width);
                }

                Glyph glyph;
                Glyph existing;
                if (asset.glyphLookupTable.TryGetValue(src.index, out existing))
                {
                    glyph = existing;
                }
                else
                {
                    glyph = new Glyph(src);
                    glyph.glyphRect = new GlyphRect(cursorX, cursorY, sr.width, sr.height);
                    glyph.atlasIndex = 0;
                    asset.glyphTable.Add(glyph);
                    asset.glyphLookupTable[glyph.index] = glyph;
                    addedGlyphs.Add(glyph);
                }

                cursorX += sr.width + 1;
                if (sr.height > rowHeight)
                    rowHeight = sr.height;

                if (!asset.characterLookupTable.ContainsKey(u))
                {
                    TMP_Character ch = new TMP_Character(u, asset, glyph);
                    asset.characterTable.Add(ch);
                    asset.characterLookupTable[u] = ch;
                    addedChars.Add(ch);
                }
            }

            if (addedChars.Count == 0)
                throw new Exception("Hic karakter eklenemedi.");

            // 3) Yazilabilir yeni dokuyu olustur ve orijinal asset'e bagla.
            Texture2D oldAtlas = asset.atlasTexture;
            Texture2D atlas = new Texture2D(atlasW, newH, TextureFormat.Alpha8, false);
            atlas.name = asset.name + " Atlas (TR)";
            if (oldAtlas != null)
            {
                atlas.filterMode = oldAtlas.filterMode;
                atlas.wrapMode = oldAtlas.wrapMode;
                atlas.anisoLevel = oldAtlas.anisoLevel;
            }
            atlas.LoadRawTextureData(newRaw);
            atlas.Apply(false, false);

            SetField(asset, "m_AtlasTexture", atlas);
            SetField(asset, "m_AtlasTextures", new Texture2D[] { atlas });
            SetField(asset, "m_AtlasWidth", atlasW);
            SetField(asset, "m_AtlasHeight", newH);

            if (asset.material != null)
            {
                asset.material.SetTexture(ShaderUtilities.ID_MainTex, atlas);
                asset.material.SetFloat(ShaderUtilities.ID_TextureWidth, atlasW);
                asset.material.SetFloat(ShaderUtilities.ID_TextureHeight, newH);
            }

            AddGlyphIndexList(asset, "m_GlyphIndexList", addedGlyphs);
            AddGlyphIndexList(asset, "m_GlyphIndexListNewlyAdded", addedGlyphs);

            List<char> still = MissingChars(asset);
            Log("Enjeksiyon tamam: " + addedGlyphs.Count + " glif, " + addedChars.Count +
                " karakter eklendi. Kalan eksik=" + still.Count +
                " | yeni atlas=" + atlasW + "x" + newH);

            if (still.Count > 0)
                throw new Exception("Bazi Turkce karakterler hala eksik.");
        }

        private static void AddGlyphIndexList(TMP_FontAsset asset, string fieldName, List<Glyph> glyphs)
        {
            FieldInfo field = typeof(TMP_FontAsset).GetField(
                fieldName, BindingFlags.NonPublic | BindingFlags.Instance);
            if (field == null)
                return;
            List<uint> list = field.GetValue(asset) as List<uint>;
            if (list == null)
                return;
            foreach (Glyph g in glyphs)
            {
                if (!list.Contains(g.index))
                    list.Add(g.index);
            }
        }

        private static void ReadSettings(TMP_FontAsset asset,
            out int pointSize, out int padding, out GlyphRenderMode renderMode,
            out int atlasW, out int atlasH)
        {
            pointSize = 90;
            padding = 9;
            renderMode = GlyphRenderMode.SDFAA;
            atlasW = asset.atlasWidth;
            atlasH = asset.atlasHeight;
            try
            {
                FieldInfo faceField = typeof(TMP_FontAsset).GetField(
                    "m_FaceInfo", BindingFlags.NonPublic | BindingFlags.Instance);
                object face = faceField == null ? null : faceField.GetValue(asset);
                if (face != null)
                {
                    Type faceType = face.GetType();
                    // FaceInfo.pointSize bir property'dir (m_PointSize alanindan okunur).
                    PropertyInfo pointProp = faceType.GetProperty("pointSize");
                    float value = 0f;
                    if (pointProp != null)
                    {
                        value = Convert.ToSingle(pointProp.GetValue(face, null), CultureInfo.InvariantCulture);
                    }
                    else
                    {
                        FieldInfo pointField = faceType.GetField(
                            "m_PointSize", BindingFlags.NonPublic | BindingFlags.Instance);
                        if (pointField != null)
                            value = Convert.ToSingle(pointField.GetValue(face), CultureInfo.InvariantCulture);
                    }
                    if (value > 0f) pointSize = (int)Math.Round(value);
                }
                padding = asset.atlasPadding;
                renderMode = asset.atlasRenderMode;
            }
            catch (Exception e)
            {
                LogWarning("Ayarlar okunamadi, varsayilan kullaniliyor: " + e.Message);
            }
        }

        private static void SetField(object target, string fieldName, object value)
        {
            FieldInfo field = target.GetType().GetField(
                fieldName, BindingFlags.NonPublic | BindingFlags.Instance);
            if (field == null)
                throw new Exception("Alan bulunamadi: " + fieldName);
            field.SetValue(target, value);
        }

        // Yedek plan: dogrudan enjeksiyon calismazsa eski fallback yontemi.
        private static void TryFallback(TMP_FontAsset original, List<char> missing)
        {
            TMP_FontAsset fallback = CreateFromTtf(original);
            if (fallback == null)
            {
                LogWarning("Fallback olusturulamadi; font oldugu gibi birakildi.");
                return;
            }

            TMP_FontAsset[] all = Resources.FindObjectsOfTypeAll<TMP_FontAsset>();
            int added = 0;
            foreach (TMP_FontAsset a in all)
            {
                if (a == null || a == fallback || string.IsNullOrEmpty(a.name))
                    continue;
                if (MissingChars(a).Count == 0)
                    continue;
                AddFallback(a, fallback);
                added++;
            }
            Log("Fallback " + added + " varliga eklendi (" + Hex(new string(missing.ToArray())) + ").");
        }

        private static void AddFallback(TMP_FontAsset asset, TMP_FontAsset fallback)
        {
            List<TMP_FontAsset> table = asset.fallbackFontAssetTable;
            if (table == null)
            {
                table = new List<TMP_FontAsset>();
                asset.fallbackFontAssetTable = table;
            }
            foreach (TMP_FontAsset f in table)
            {
                if (f == fallback || (f != null && f.name == fallback.name))
                    return;
            }
            table.Add(fallback);
        }

        private static List<char> MissingChars(TMP_FontAsset asset)
        {
            List<char> missing = new List<char>();
            foreach (char c in TurkishChars)
            {
                if (!asset.HasCharacter(c))
                    missing.Add(c);
            }
            return missing;
        }

        private static TMP_FontAsset FindOriginalFont()
        {
            TMP_FontAsset[] assets = Resources.FindObjectsOfTypeAll<TMP_FontAsset>();
            foreach (string exact in new[] { "LiberationSans SDF", "Liberation Sans SDF" })
            {
                foreach (TMP_FontAsset a in assets)
                {
                    if (a != null && string.Equals(a.name, exact, StringComparison.OrdinalIgnoreCase))
                        return a;
                }
            }
            foreach (TMP_FontAsset a in assets)
            {
                if (a == null || string.IsNullOrEmpty(a.name))
                    continue;
                if (a.name.IndexOf("Liberation", StringComparison.OrdinalIgnoreCase) >= 0 &&
                    a.name.IndexOf("SDF", StringComparison.OrdinalIgnoreCase) >= 0 &&
                    a.name.IndexOf("Material", StringComparison.OrdinalIgnoreCase) < 0 &&
                    a.name.IndexOf("Metalic", StringComparison.OrdinalIgnoreCase) < 0)
                    return a;
            }
            return null;
        }

        private static TMP_FontAsset CreateFromTtf(TMP_FontAsset reference)
        {
            try
            {
                string ttf = Path.Combine(modPath ?? string.Empty, "LiberationSans-Regular-TR.ttf");
                if (!File.Exists(ttf))
                {
                    LogWarning("Ozel TTF bulunamadi: " + ttf);
                    return null;
                }

                int pointSize, padding, atlasW, atlasH;
                GlyphRenderMode renderMode;
                ReadSettings(reference, out pointSize, out padding, out renderMode, out atlasW, out atlasH);

                TMP_FontAsset asset = TMP_FontAsset.CreateFontAsset(
                    ttf, 0, pointSize, padding, renderMode, atlasW, atlasH);
                if (asset == null)
                {
                    LogWarning("TMP asset olusturulamadi.");
                    return null;
                }

                asset.name = "ONI Turkce - Oyun Stili";
                asset.TryAddCharacters(TurkishChars);
                return asset;
            }
            catch (Exception e)
            {
                LogWarning("TTF hatasi: " + e.Message);
                return null;
            }
        }

        private static string Hex(string s)
        {
            StringBuilder sb = new StringBuilder();
            foreach (char c in s)
            {
                if (sb.Length > 0) sb.Append(' ');
                sb.Append("U+").Append(((int)c).ToString("X4"));
            }
            return sb.ToString();
        }

        internal static void Log(string message) => Write("[ONI Turkce Font] " + message);
        private static void LogWarning(string message) => Write("[ONI Turkce Font UYARI] " + message);

        private static void Write(string line)
        {
            try
            {
                Debug.Log(line);
                if (!string.IsNullOrEmpty(modPath))
                {
                    string log = Path.Combine(modPath, "oni-turkce-font.log");
                    File.AppendAllText(log, System.DateTime.UtcNow.ToString("HH:mm:ss") + " " + line + "\n", Encoding.UTF8);
                }
            }
            catch
            {
                // Log yazilamazsa oyunu etkilemesin.
            }
        }
    }

    // Oyun dil paketiyle birlikte TUM UI fontlarini tek fontla degistirir.
    // Biz bunu engelleriz; fontlar orijinal kalir, eksik glifler orijinal varliga eklenir.
    [HarmonyPatch(typeof(Localization), "SwapToLocalizedFont", new[] { typeof(string) })]
    internal static class Localization_SwapToLocalizedFont_Patch
    {
        private static bool Prefix(string fontname)
        {
            Localization.Locale locale = Localization.GetLocale();
            if (locale == null || !string.Equals(locale.Code, "tr", StringComparison.OrdinalIgnoreCase))
                return true;

            TMP_FontAsset original = FontSwap.GetAsset();
            if (original != null)
            {
                FieldInfo field = typeof(Localization).GetField(
                    "sFontAsset", BindingFlags.NonPublic | BindingFlags.Static);
                if (field != null)
                    field.SetValue(null, original);
                FontSwap.Log("UI fontlari degistirilmedi; sFontAsset = " + original.name);
            }
            return false; // Orijinal SwapToLocalizedFont calismaz.
        }
    }
}
