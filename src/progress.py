"""strings.po icinde kac metnin cevrildigini gosterir."""
from pathlib import Path
import re
import sys

po = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "mod-lang" / "strings.po"
text = po.read_text(encoding="utf-8")
entries = re.findall(r"^msgctxt .*?^msgstr(?:\s+(?:\"[^\"]*\"\s*)+)", text, re.M | re.S)
total = text.count("msgctxt ")
done = sum(1 for e in entries if re.search(r"msgstr\s+(?:\"[^\"]*\"\s*)+", e) and not re.search(r'msgstr\s+""\s*$', e))
print(f"Ceviri dosyasi: {po}")
print(f"Toplam metin : {total}")
print(f"Cevrilen      : {done}")
print(f"Yuzde        : {(done / total * 100) if total else 0:.1f}%")
