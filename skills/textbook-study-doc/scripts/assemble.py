"""把开头块 + 各改版分块 + 混合练习拼成一篇，可选在 callout 后插读法提示、给标题加前缀。
用法: python assemble.py --out <整篇.xml> [--tip] [--title-prefix 【改版】] <开头块.xml> <分块1.xml> ... <混合练习.xml>
"""
import argparse
import re

from common import read_text

TIP = ("<p><b>读法</b>：每题先看思路和答案，自己做完再点开「完整过程」对照。"
       "最后的「混合练习」不标方法，用来练判断该用哪一步。</p>")

ap = argparse.ArgumentParser()
ap.add_argument("parts", nargs="+")
ap.add_argument("--out", required=True)
ap.add_argument("--tip", action="store_true")
ap.add_argument("--title-prefix", default="")
a = ap.parse_args()

texts = [read_text(p).replace("\r\n", "\n").strip() + "\n" for p in a.parts]
if a.tip:
    i = texts[0].find("</callout>")
    texts[0] = texts[0][:i + 10] + "\n" + TIP + texts[0][i + 10:] if i != -1 else TIP + "\n" + texts[0]
doc = "".join(texts)
if a.title_prefix:
    doc = re.sub(r"<title>(.*?)</title>",
                 lambda m: "<title>" + a.title_prefix + m.group(1).replace(a.title_prefix, "") + "</title>", doc, count=1)
open(a.out, "w", encoding="utf-8", newline="").write(doc)
print(a.out, len(doc), "chars, h2 =", doc.count("<h2>"))
