# ONI Türkçe Mod (Orijinal Font)

**Oxygen Not Included** için sıfırdan hazırlanmış Türkçe çeviri ve **oyunun orijinal fontlarını değiştirmeden** Türkçe karakter desteği ekleyen bir mod projesidir.

> Amaç: Menü, başlık, buton, tooltip ve gövde metinlerinin tamamı oyunun kendi fontlarıyla (LiberationSans SDF, GRAYSTROKE ailesi, Economica-Bold, Noto Sans) çizilmeye devam etsin; eksik Türkçe glifler (ğ, Ğ, ı, İ, ş, Ş, ç, Ç, ö, Ö, ü, Ü, â, Â, î, Î, û, Û) bu fontların **kendi stillerine uygun** şekilde eklenmiş olsun.

---

## İçindekiler

- [Özellikler](#özellikler)
- [Nasıl Çalışır? (Teknik Mimari)](#nasıl-çalışır-teknik-mimari)
- [Klasör Yapısı](#klasör-yapısı)
- [Gereksinimler](#gereksinimler)
- [Kurulum ve Derleme](#kurulum-ve-derleme)
- [Oyun İçi Kurulum](#oyun-içi-kurulum)
- [Çeviri Sistemi](#çeviri-sistemi)
- [Font Sistemi Detayları](#font-sistemi-detayları)
- [Sorun Giderme](#sorun-giderme)
- [Geliştirme Notları](#geliştirme-notları)

---

## Özellikler

- **Orijinal font korunur**: `Localization.SwapToLocalizedFont` Harmony ile engellenir; oyunun tüm UI fontları olduğu gibi kalır.
- **LiberationSans SDF'e doğrudan glif enjeksiyonu**: Oyunun gömülü `LiberationSans` TTF'i (byte-for-byte orijinal) kullanılarak eksik 6 karakter (`ğ, Ğ, ı, İ, ş, Ş`) orijinal asset'in kendi ayarlarıyla (point 86, padding 9, SDFAA_HINTED) üretilir ve orijinal atlas/glif/karakter tablolarına eklenir.
- **GRAYSTROKE ve Economica fontlarına sentezlenmiş glifler**: Kaynak TTF/OTF dosyaları oyunda bulunmayan (sadece SDF atlası olarak paketlenmiş) ekran fontları için eksik Türkçe glifler fontun kendi parçalarından ve analitik SDF şekillerden sıfırdan üretilir.
- **İki ayrı mod paketi**: Font modu (DLL + veri) Modlar ekranından etkinleştirilir; dil modu (`strings.po`) Modlar ekranından **etkinleştirilmez**, Dil / Translations ekranından seçilir.
- **Sıfırdan çeviri dosyası**: Oyunun `strings_template.pot` şablonundan üretilen 22.142 girişlik `strings.po` (`Language: tr`). Mevcut topluluk modu kullanılmaz/değiştirilmez.
- **Tek komutla kurulum**: `build.ps1` çeviri dosyasını korur, DLL'i derler, font/atlas/yama verilerini üretir ve iki modu oyunun `mods/local` klasörüne kurar.

---

## Nasıl Çalışır? (Teknik Mimari)

### 1. Neden iki mod?

Oyunun `KMod.Mod.LoadTranslations()` metodu her zaman `false` döner. `.po` dosyası içeren bir mod, Modlar ekranından etkinleştirildiğinde oyun bunu "Translation" içeriği olarak sayar fakat yüklenmiş kabul etmez; sonuçta **`LOAD FAILURE`** (LOAD ERROR) oluşur ve mod devre dışı bırakılır.

Bu yüzden proje ikiye ayrılmıştır:

| Mod | Klasör | İçerik | Nasıl etkinleşir |
|---|---|---|---|
| **ONI Orijinal Font (DLL)** | `ONI-Turkce-Orijinal-Font` | `OniTurkceFont.dll`, `LiberationSans-Regular-TR.ttf`, `LiberationSansAtlas.bin`, `patches/*`, manifest | Modlar ekranından **etkinleştirilir** |
| **ONI Türkçe (Dil)** | `ONI-Turkce-Dil` | `strings.po`, manifest | Modlar ekranından **etkinleştirilmez**; Dil / Translations ekranından seçilir |

Dil paketi seçildiğinde oyun `strings.po`'yu doğrudan `File.ReadAllLines(path, Encoding.UTF8)` ile okur; `strings.mo` üretmeye gerek yoktur.

### 2. Font müdahalesi (Harmony)

`OniTurkceFont.dll`, `KMod.UserMod2` tabanlı bir giriş noktası (`ModEntry.OnLoad`) ve `Localization.SwapToLocalizedFont(string)` için bir Harmony **prefix** yaması içerir.

```
[tr locale] SwapToLocalizedFont(fontname) çağrıldığında:
  1) FontSwap.GetAsset()
     ├─ LiberationSans SDF bulunur
     ├─ Eksik Türkçe karakterler TTF'ten üretilen SDF glifleriyle orijinal atlasa eklenir
     └─ patches/*.txt + *.bin → GRAYSTROKE ve Economica fontlarına uygulanır
  2) Localization.sFontAsset = orijinal LiberationSans SDF (reflection)
  3) Prefix false döner → oyunun global font değiştirmesi hiç çalışmaz
```

- Prefix yalnızca `Localization.GetLocale().Code == "tr"` iken devreye girer; diğer diller etkilenmez.
- `sFontAsset` reflection ile orijinal fonta sabitlenir.
- `SwapToLocalizedFont` şu durumlarda da çağrılabildiği için işlem `tried` bayrağı ile bir kez yapılır.

### 3. LiberationSans SDF enjeksiyonu (çalışma anında)

Orijinal `LiberationSans SDF` asset'i statiktir ve atlas dokusu `isReadable = false`'dır; doğrudan `TryAddCharacters` çağırmak bu TMP sürümünde native çökme üretir. Bu yüzden:

1. `mod-font/LiberationSansAtlas.bin` → oyunun orijinal atlasının **Alpha8 ham baytları** (1024×1024, satır 0 = alt satır) olarak paketlenir.
2. Çalışma anında oyunun TTF'iyle aynı ayarlara sahip **geçici bir dynamic TMP asset** oluşturulur:
   - `FaceInfo.pointSize` (**property**! alan değil) → orijinal asset'te okunan değer: **86**
   - padding **9**, render mode **SDFAA_HINTED**, atlas **1024×1024**
3. Sadece eksik karakterler (`ğ, Ğ, ı, İ, ş, Ş`) için `TryAddCharacters` ile SDF glif bitmap'leri üretilir.
4. Yeni atlas `1024×1536` olacak şekilde üstte 512 px'lik boş bir şerit eklenir; gliflerin SDF satırları bu şeride kopyalanır.
5. Orijinal asset'e:
   - yeni `Texture2D` (Alpha8, `LoadRawTextureData` + `Apply`) atanır (`m_AtlasTextures`, `m_AtlasTexture`, `m_AtlasWidth/Height`, materyalin `_MainTex` / `_TextureWidth` / `_TextureHeight` alanları güncellenir)
   - `Glyph` ve `TMP_Character` kayıtları `glyphTable` / `characterTable` ve lookup sözlüklerine eklenir
   - `m_GlyphIndexList` güncellenir.
6. Sonuç: metinler orijinal `LiberationSans SDF` materyali/atlası ile çizilir; harf şekli, kalınlık ve ölçek birebir aynıdır.

### 4. GRAYSTROKE ve Economica yamaları (çevrimdışı sentez)

Oyunun UI'sinde `TextStyleSetting` ile farklı TMP font asset'leri kullanılır:

| Asset | Kullanım | Özgün durum |
|---|---|---|
| `LiberationSans SDF` | Stil atanmamış `LocText`'ler + genel fallback | `ğ, Ğ, ı, İ, ş, Ş` eksik |
| `GRAYSTROKE REGULAR SDF` | `style_buttontitle`, `style_titleText*`, `style_tableHeader`, `style_titleText_columnHeader` | `ç, Ç, ğ, Ğ, ı, İ, ş, Ş, â, Â, î, Î, û, Û` eksik |
| `GRAYSTROKE NAME SDF` | `style_nameLabel` | aynı 14 karakter |
| `GRAYSTROKE ITEM DROP SDF` | Eşya etiketleri | aynı 14 karakter |
| `GRAYSTROKE OUTLINE SDF` | Anahat varyantı | `ç, Ç, ğ, Ğ, ı, İ, ö, Ö, ş, Ş, ü, Ü, â, Â, î, Î, û, Û` (18) |
| `Economica-Bold-OTF SDF` | `style_tooltip_title`, `style_titleTextSmall` | 18 karakterin tamamı (sadece ASCII vardı) |
| `NotoSans-Regular*`, `RobotoCondensed-Regular` | Gövde metni vb. | Türkçe tamamı zaten mevcut |
| `NotoSansCJK*` | CJK dilleri | Türkçe için kullanılmaz |

GRAYSTROKE ve Economica'nın TTF/OTF kaynağı oyunda yoktur; fontlar `sharedassets0.assets` içinde **SDF atlası + glif metrikleri** olarak pişirilmiş haldedir. `src/make_display_patches.py` bu nedenle glifleri fontun kendi malzemesinden sentezler:

- **Taban harf**: aynı fontun kendi glifi (`g`, `s`, `c`, `i`, `I`, `G`, `S`, `C`, `a`, `u`, …)
- **Nokta / diaeresis** (İ, ö, Ö, ü, Ü): fontun `.` (period) glifi; çift nokta için iki kez yan yana
- **Cedilla** (ç, Ç, ş, Ş): fontun `,` (virgül) glifi, SDF mesafe ölçeği korunarak ölçeklenir (`alpha' = 128 + (alpha-128)·s`)
- **Breve** (ğ, Ğ): analitik kalın yay SDF'i (açıklık yukarı, kalınlık fontun kendi sap kalınlığından türetilir)
- **Circumflex** (â, Â, î, Î, û, Û): analitik chevron SDF'i (iki eğik dikdörtgen)
- **Noktasız ı**:
  - GRAYSTROKE'ta `i` zaten noktasızdır → `ı` doğrudan mevcut `i` glifine **alias** (`char=305,<i index>`)
  - Economica'da `i` noktalıdır → nokta kesilir, gövdenin üst SDF halkası yeniden hesaplanır; `î` bu noktasız gövde üzerine kurulur
- Her font kendi `pointSize`, padding ve atlas boyutuna göre ayrı işlenir; her yeni glif için `Glyph` metriği (width/height/bearingX/bearingY/advance) ve atlas dikdörtgeni üretilir.
- Atlaslar üstte yeni bir şerit eklenerek genişletilir ve çalışma anında yeni `Texture2D` ile değiştirilir.

Yama dosyaları `mod-font/patches/` altında üretilir:

```
<ad>.bin   → yeni atlas (Alpha8, Unity alt-sol orijin, genişletilmiş yükseklik)
<ad>.txt   → meta veri (aşağıdaki basit satır biçimi)
```

`*.txt` biçimi (C# tarafında `CultureInfo.InvariantCulture` ile ayrıştırılır):

```
font=GRAYSTROKE REGULAR SDF
width=1024
height=1172
file=GRAYSTROKE_REGULAR_SDF.bin
glyph=unicode,index,x,y,w,h,mw,mh,mbx,mby,madv,scale
char=unicode,mevcut_glif_index        (alias karakterler için)
```

Çalışma anında `ApplyDisplayPatches()` bu dosyaları okuyup aynı isimli `TMP_FontAsset`'lere uygular: atlas dokusunu değiştirir, glif/karakter tablolarını ve lookup sözlüklerini günceller.

### 5. Mod manifestleri

- **Outdated uyarısı**: Oyunun `GetMostSuitableArchive` kontrolü `APIVersion == 2 || APIVersion == 0` bekler. Eski `lastWorkingBuild: 0` yerine:
  ```yaml
  supportedContent: ALL
  minimumSupportedBuild: 766087
  APIVersion: 2
  ```
  (`766087` = oyunun `Assembly-CSharp.dll` içindeki hardcoded build numarası.)
- **Spaced Out DLC**: Oyun `EXPANSION1_ID` ile açıldığı için `mods.json` içinde font modunun `enabledForDlc` listesinde `""` ve `"EXPANSION1_ID"` bulunur; `enabled: true` yapılır.

---

## Klasör Yapısı

```
ONI-Turkce-Mod/
├─ README.md
├─ .gitignore
├─ build.ps1                      # Tek komutla üretim + kurulum
├─ src/
│  ├─ OniTurkceFont.cs            # Harmony font yaması + glif enjeksiyonu + patch uygulayıcı
│  ├─ OniTurkceFont.csproj        # netstandard2.1, oyun DLL referansları (Private=false)
│  ├─ font_mod.yaml               # Font modu başlığı/staticID
│  ├─ font_mod_info.yaml          # minimumSupportedBuild: 766087, APIVersion: 2
│  ├─ lang_mod.yaml               # Dil modu başlığı/staticID
│  ├─ lang_mod_info.yaml          # minimumSupportedBuild: 766087
│  ├─ make_po.py                  # strings_template.pot → mod-lang/strings.po
│  ├─ make_custom_font.py         # Liberation Sans TTF'inden birleşik glifleri yeniden kurar
│  ├─ extract_atlas.py            # Oyunun LiberationSans SDF atlasını .bin olarak çıkarır
│  ├─ make_display_patches.py     # GRAYSTROKE/Economica Türkçe glif sentezi + yamalar
│  ├─ set_test_translations.py    # Örnek ana menü çevirileri
│  ├─ progress.py                 # Çeviri ilerleme yüzdesi
│  ├─ LiberationSans-Regular.ttf  # Oyunun gömülü LiberationSans TTF'i (birebir aynı)
│  └─ LiberationSans-Oyun.ttf     # Oyun asset'inden çıkarılan karşılaştırma kopyası (git dışı)
├─ mod-font/                      # build.ps1 üretir (git dışı)
│  ├─ OniTurkceFont.dll
│  ├─ LiberationSans-Regular-TR.ttf
│  ├─ LiberationSansAtlas.bin
│  ├─ patches/*.txt, *.bin
│  ├─ mod_info.yaml
│  └─ mod.yaml
└─ mod-lang/                      # Dil modu
   ├─ strings.po                  # 22.142 girişlik Türkçe katalog (Language: tr)
   ├─ mod_info.yaml
   └─ mod.yaml
```

`.gitignore` şunları dışlar: `src/obj/`, `src/bin/`, `mod-font/`, `src/LiberationSansAtlas.bin`, `src/LiberationSans-Oyun.ttf`, editör/OS artıkları. `mod-lang/strings.po` çeviri kaynağı olduğu için takip edilir.

---

## Gereksinimler

| Araç | Amaç | Not |
|---|---|---|
| Windows + PowerShell | `build.ps1` | |
| .NET SDK | `OniTurkceFont.csproj` derleme (`netstandard2.1`) | `dotnet build` |
| Python 3 | Üretim script'leri | |
| `UnityPy` | `sharedassets0.assets` okuma | |
| `TypeTreeGeneratorAPI` | TMP_FontAsset MonoBehaviour tip ağaçları | |
| `numpy`, `Pillow`, `fontTools` | Atlas/glif işleme, TTF | |

Kurulum:

```powershell
python -m pip install UnityPy TypeTreeGeneratorAPI numpy Pillow fontTools
```

Script'ler ve `.csproj` içindeki oyun yolu **sabit**tir:

```
D:\Games\Oxygen Not Included\OxygenNotIncluded_Data
```

Oyun başka bir konumdaysa ilgili dosyalardaki `GAME_DATA` / `HintPath` değerleri güncellenmelidir (`make_po.py`, `extract_atlas.py`, `make_display_patches.py`, `OniTurkceFont.csproj`).

Modlar şu klasöre kurulur:

```
%USERPROFILE%\Documents\Klei\OxygenNotIncluded\mods\local\
```

---

## Kurulum ve Derleme

```powershell
powershell -ExecutionPolicy Bypass -File .\ONI-Turkce-Mod\build.ps1
```

`build.ps1` sırasıyla şunları yapar:

1. **strings.po kontrolü** — `mod-lang/strings.po` varsa korur; yoksa `src/make_po.py` ile oyunun `strings_template.pot` şablonundan üretir.
2. **DLL derleme** — `dotnet build src\OniTurkceFont.csproj -c Release`.
3. **Font/atlas/yama üretimi**:
   - `make_custom_font.py` → `mod-font\LiberationSans-Regular-TR.ttf` (birleşik glifler yeniden kurulur)
   - `extract_atlas.py` → `src\LiberationSansAtlas.bin` (orijinal 1024×1024 atlas)
   - `make_display_patches.py` → `mod-font\patches\*` (5 font için yama)
4. **Font modu hazırlığı** — `mod-font\mod_info.yaml`, `mod-font\mod.yaml`, `LiberationSansAtlas.bin`.
5. **Dil modu hazırlığı** — `mod-lang\mod_info.yaml`, `mod-lang\mod.yaml`.
6. **Kurulum** — iki mod klasörü `mods\local` altına kopyalanır (font klasörü ve `patches` dahil).

> İşlem sırasında oyun açıksa `OniTurkceFont.dll` kilitli olacağı için kopyalama başarısız olur. Kurulum öncesi oyunu kapatın.

---

## Oyun İçi Kurulum

1. Oyunu kapatıp açın.
2. **Modlar** ekranında **ONI Orijinal Font (DLL)** modunun açık olduğundan emin olun.
3. **ONI Türkçe (Dil)** modunu Modlar ekranından **etkinleştirmeyin** (LOAD FAILURE'a yol açar).
4. **Dil / Translations** ekranından **ONI Türkçe (Dil)** paketini seçin ve istendiğinde oyunu yeniden başlatın.
5. Font modunun çalıştığını `mods\local\ONI-Turkce-Orijinal-Font\oni-turkce-font.log` dosyasından doğrulayabilirsiniz. Sağlıklı bir açılış logu örneği:

```
[ONI Turkce Font] Init: ...\mods\Local\ONI-Turkce-Orijinal-Font
[ONI Turkce Font] Orijinal font: LiberationSans SDF | atlas=Static | boyut=1024x1024
[ONI Turkce Font] Orijinal fontta eksik: U+011F U+0131 U+015F U+011E U+0130 U+015E
[ONI Turkce Font] Orijinal ayarlar: point=86 pad=9 mode=SDFAA_HINTED atlas=1024x1024
[ONI Turkce Font] Enjeksiyon tamam: 6 glif, 6 karakter eklendi. Kalan eksik=0 | yeni atlas=1024x1536
[ONI Turkce Font] Patch uygulandi: Economica-Bold-OTF SDF | 18 glif, 18 karakter | atlas 512x696 | kalan eksik=0
[ONI Turkce Font] Patch uygulandi: GRAYSTROKE ITEM DROP SDF | 13 glif, 14 karakter | atlas 1024x1172 | kalan eksik=0
[ONI Turkce Font] Patch uygulandi: GRAYSTROKE NAME SDF | 13 glif, 14 karakter | atlas 1024x1140 | kalan eksik=0
[ONI Turkce Font] Patch uygulandi: GRAYSTROKE OUTLINE SDF | 17 glif, 18 karakter | atlas 512x688 | kalan eksik=0
[ONI Turkce Font] Patch uygulandi: GRAYSTROKE REGULAR SDF | 13 glif, 14 karakter | atlas 1024x1172 | kalan eksik=0
[ONI Turkce Font] UI fontlari degistirilmedi; sFontAsset = LiberationSans SDF
```

---

## Çeviri Sistemi

- Kaynak dosya: `mod-lang/strings.po` (UTF-8, satır sonu LF).
- Oyun şablonu: `D:\Games\Oxygen Not Included\OxygenNotIncluded_Data\StreamingAssets\strings\strings_template.pot` (22.142 giriş).
- Başlık: `Language: tr`, `Content-Type: text/plain; charset=UTF-8`.
- Her giriş şu biçimde: `#. STRINGS....`, `msgctxt "STRINGS...."`, `msgid "..."`, `msgstr ""`.

### Çeviri kuralları

1. `msgstr` boş bırakılan girişler İngilizce (`msgid`) olarak görünmeye devam eder.
2. **`<...>` ve `{...}` yer tutucuları birebir korunmalıdır** (ör. `{0}`, `<link="...">...</link>`, `<i>`, `<b>`, `<color=#...>`).
3. `msgctxt` / `msgid` satırlarına dokunulmaz; yalnızca `msgstr` doldurulur.
4. Kaçış dizileri: satır sonu `\n`, tırnak `\"`, ters bölü `\\`.
5. Çeviri yaparken mevcut topluluk modu (`workshop-2872159695`) referans olarak kullanılmaz; dosya sıfırdan hazırlanır.

### Yardımcı araçlar

```powershell
# Çeviri ilerlemesi (varsayılan: mod-lang/strings.po)
python src\progress.py
python src\progress.py baska\strings.po

# Örnek ana menü çevirilerini uygula (mevcut msgstr "" girişlerine yazar)
python src\set_test_translations.py
```

`make_po.py` yalnızca `strings.po` yoksa çalışır; `build.ps1` mevcut çevirileri asla ezmez. Sıfırdan yeniden üretmek isterseniz `mod-lang\strings.po` dosyasını silip `build.ps1` çalıştırın (çeviriler kaybolur).

`progress.py` çıktısı: toplam giriş, çevrilen adet ve yüzde.

---

## Font Sistemi Detayları

### Asset envanteri (`sharedassets0.assets`)

| Asset | Point | Pad | Render mode | Atlas | Türkçe durumu |
|---|---|---|---|---|---|
| `LiberationSans SDF` | 86 | 9 | SDFAA_HINTED (4169) | 1024×1024 → **1024×1536** | 6 glif runtime enjeksiyonu |
| `Economica-Bold-OTF SDF` | 87 | 5 | SMOOTH_HINTED (4121) | 512×512 → **512×696** | 18 glif patch |
| `GRAYSTROKE ITEM DROP SDF` | 124 | 5 | SMOOTH_HINTED (4121) | 1024×1024 → **1024×1172** | 13 glif + 1 alias |
| `GRAYSTROKE NAME SDF` | 86 | 9 | SDF32 (32806) | 1024×1024 → **1024×1140** | 13 glif + 1 alias |
| `GRAYSTROKE OUTLINE SDF` | 70 | 5 | SMOOTH_HINTED (4121) | 512×512 → **512×688** | 17 glif + 1 alias |
| `GRAYSTROKE REGULAR SDF` | 124 | 5 | SMOOTH_HINTED (4121) | 1024×1024 → **1024×1172** | 13 glif + 1 alias |
| `NotoSans-Regular`, `NotoSans-Regular-Underlay`, `NotoSans-SkinQuantityLabel` | 24 | 5 | 4121 | 2048×2048 | Tam (dokunulmaz) |
| `RobotoCondensed-Regular` | 51 | 2 | SDFAA (4165) | 1024×1024 | Tam (dokunulmaz) |

### SDF atlas kodlaması

TMP SDF atlaslarında alfa kanalı mesafe alanı taşır: `128 ≈ kenar`, `255 = iç bölge`, `0 = uzak dış`. Ölçek yaklaşık `k = 127 / (padding + 1)` alfa-birim/piksel'dir. Glif dikdörtgeni (`glyphRect`) glifin kendi sınırlarını kapsar; `padding` kadar halka dikdörtgenin **dışında** atlasta yer alır ve kenardan uzağa doğru sıfıra düşer. Sentezlenen gliflerde bu halka korunur/üretilir; `metrics` değerleri `glyphRect` boyutlarıyla tutarlıdır.

### `make_display_patches.py` ayrıntıları

- `sharedassets0.assets` yüklenir, `TypeTreeGeneratorAPI` ile `TMP_FontAsset` tip ağaçları üretilir; 5 hedef asset ada göre bulunur.
- Her asset için:
  - Eksik karakter listesi `TURKISH_ORDER = "çÇğĞıİöÖşŞüÜâÂîÎûÛ"` üzerinden hesaplanır.
  - Taban glifler + aksan parçaları `np.maximum` (SDF birleşimi) ile birleştirilir; yeni `glyphRect`, `metrics` ve `bearingY` hesaplanır.
  - Üst aksan yükseltisi (`accent_rise`): GRAYSTROKE'ta mevcut aksanlı gliflerden türetilen oran (`24.8 × pt/124`), Economica'da `15.4`.
  - Cedilla yüksekliği x-height oranından; breve/circumflex boyutları x-height ve fontun `I` glif genişliğinden (sap kalınlığı) türetilir.
  - Yeni glifler atlasın üstüne eklenen şeritte 2 px aralıkla paketlenir; atlas yüksekliği 4'ün katına yuvarlanır.
  - `.txt` + `.bin` yazılır; her glif için `unicode, index, rect, metrics, scale` kaydedilir; `ı` gibi mevcut glifi paylaşan karakterler `char=` satırıyla alias olarak eklenir.
- Yeni glif indeksleri mevcut en büyük `m_Index`'in üzerinden sırayla verilir.

### Runtime patch uygulama (`ApplyOnePatch`)

1. `.txt` başlığı okunur (`font`, `width`, `height`, `file`).
2. Aynı isimli `TMP_FontAsset` bulunur (`Resources.FindObjectsOfTypeAll<TMP_FontAsset>()`).
3. `.bin` uzunluğu `width*height` ile doğrulanır.
4. Yeni `Texture2D(width, height, TextureFormat.Alpha8, false)` oluşturulur; eski atlasın `filterMode`/`wrapMode`/`anisoLevel` değerleri kopyalanır; `LoadRawTextureData` + `Apply(false, false)`.
5. Asset alanları güncellenir: `m_AtlasTexture`, `m_AtlasTextures`, `m_AtlasWidth`, `m_AtlasHeight`; materyalde `_MainTex`, `_TextureWidth`, `_TextureHeight`.
6. `glyph=` satırları için `Glyph` (`index`, `GlyphMetrics`, `GlyphRect`, `scale`, `atlasIndex=0`) ve `TMP_Character` eklenir; `char=` satırları mevcut glife alias `TMP_Character` olarak eklenir.
7. `m_GlyphIndexList` ve `m_GlyphIndexListNewlyAdded` güncellenir.
8. `MissingChars(asset)` ile son durum loglanır (hedef: 0).

### `make_custom_font.py`

Liberation Sans TTF'inde `gbreve`, `Gbreve`, `scedilla`, `Scedilla`, `Idotaccent` glifleri zaten taban harf + aksan parçalarından birleşik (composite) yapıdadır. Script bu 5 glifi aynı parçalarla (aynı taban, aksan ve konumlarla) sıfırdan yeniden kurar ve `LiberationSans-Regular-TR.ttf` olarak yazar. Amaç, oyunun kendi font ailesinden türetilmiş, stil açısından tutarlı bir kaynak TTF elde etmektir. Çıktı, `LiberationSans-Regular.ttf` ile byte düzeyinde aynı font ailesindendir (oyunun `sharedassets0.assets` içindeki `LiberationSans` Font verisiyle karşılaştırıldığında birebir aynı içeriktedir).

---

## Sorun Giderme

| Belirti | Neden / Çözüm |
|---|---|
| `LOAD FAILURE` / `Failed to load one or more mods` | `.po` içeren dil modu Modlar ekranından etkinleştirilmiş. Dil modunu Modlar ekranında kapatın; yalnızca Dil / Translations ekranından seçin. |
| `Mod is outdated` uyarısı | `mod_info.yaml` içinde `APIVersion: 2` yoksa veya `lastWorkingBuild` kullanılıyorsa oluşur. Düzeltilmiş manifestler `src/font_mod_info.yaml` ve `src/lang_mod_info.yaml` içinde. |
| Font modu DLC ile açılmıyor | `mods.json` içindeki font kaydında `enabledForDlc` listesinde `"EXPANSION1_ID"` ve `""` bulunmalı, `enabled: true` olmalı. |
| Ana menü butonlarında bazı Türkçe harfler farklı görünüyor | `patches` klasörü kurulu font modunda yok veya log'da `Patch uygulandi` satırı yok. `build.ps1` tam kurulum yapın. |
| `Font kaynagi ayarlanıyor...` sonrası oyun çöküyor | Eski deneysel doğrudan `TryAddCharacters` yaklaşımı (orijinal statik atlasta desteklenmez). Güncel sürüm geçici asset + atlas kopyalama kullanır. |
| Türkçe glifler ~%5 büyük/küçük görünüyor | `FaceInfo.pointSize` bir property'dir; alan olarak okunursa varsayılan 90 kullanılır. Doğru değer 86'dır (`ReadSettings`). |
| `build.ps1` DLL kopyalarken hata | Oyun açık. Oyunu kapatın. |
| `Dil` ekranında paket görünmüyor | Mod klasörü `mods\local\ONI-Turkce-Dil` içinde olmalı ve `mod_info.yaml`/`mod.yaml`/`strings.po` bulunmalı. |
| `strings.po` yeniden üretilince çeviriler kayboldu | `build.ps1` mevcut dosyayı korur; dosyayı silip çalıştırmak sıfırdan üretir. Çevirileri düzenli olarak commit'leyin. |

---

## Geliştirme Notları

- **Hedef TMP**: Unity 6000.3.17f1 / TextMeshPro. Sınıf ve alan adları bu sürüme göredir.
- `OniTurkceFont.csproj` referansları `Private=false`'dur (oyun DLL'leri derlemeye dahil edilmez).
- Derleme çıktısı `mod-font\` altına yazılır; `src\obj\` ve `src\bin\` git dışıdır.
- `mods.json` düzenlemesi (DLC/etkinleştirme) `build.ps1` kapsamında değildir; oyun Modlar ekranından veya elle yapılır.
- Tüm loglar hem Unity `Debug.Log`'una hem de `oni-turkce-font.log` dosyasına (UTF-8) yazılır; Türkçe karakterler terminalde bozuk görünebildiği için log satırlarında kod noktaları `U+XXXX` biçiminde verilir.
- Yeni font asset'leri eklenirse `make_display_patches.py` içindeki `TARGET_NAMES` listesine eklenmeli ve yeniden build alınmalıdır.
- Oyun güncellemesi `minimumSupportedBuild` değerini değiştirebilir; güncel build numarası `Assembly-CSharp.dll` içindeki `GetMostSuitableArchive` filtresinden doğrulanabilir.

---

## Lisans / Kaynak Notları

- `LiberationSans-Regular.ttf` ve türevi `LiberationSans-Regular-TR.ttf`: **Liberation Fonts** (SIL Open Font License 1.1).
- Oyun varlıklarından çıkarılan atlas verileri yalnızca bu kişisel mod için kullanılır; Oxygen Not Included içeriği Klei Entertainment'a aittir.
- `strings_template.pot` ve oyun DLL'leri bu depoya dahil edilmez; script'ler bunları yerel oyun kurulumundan okur.
