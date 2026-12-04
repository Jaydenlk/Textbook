"""把从飞书拉下来的原文 XML（docs +fetch --detail full）清洗并按 h1 拆块。
- 去掉 id 属性；<img> 换成 [[IMG:文件名]] 占位，图片说明存到 图片说明.json；一行一个块。
用法: python split.py <原文.xml> [<原文.xml> ...] --out <输出目录>
输出: <名>_全文.xml、<名>_块N.xml、图片说明.json（合并已有）
"""
import argparse
import json
import os
import re

from common import read_text

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+")
ap.add_argument("--out", required=True)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
cap_path = os.path.join(a.out, "图片说明.json")
caps = json.load(open(cap_path, encoding="utf-8")) if os.path.exists(cap_path) else {}


def clean(s):
    s = re.sub(r'\s+id="[^"]*"', "", s)

    def img(m):
        tag = m.group(0)
        name = re.search(r'name="([^"]*)"', tag).group(1)
        cap = re.search(r'caption="([^"]*)"', tag)
        caps[name] = cap.group(1).replace("&#xA;", "").strip() if cap else ""
        return f"<p>[[IMG:{name}]]</p>"

    s = re.sub(r"<img [^>]*/>", img, s)
    s = re.sub(r"(</(?:p|h[1-9]|callout|ul|ol|table|pre|blockquote|grid)>)(?=<)", r"\1\n", s)
    s = re.sub(r"(<p>\[\[IMG:[^\]]+\]\]</p>)", r"\n\1\n", s)
    return re.sub(r"\n+", "\n", s).strip() + "\n"


for f in a.files:
    s = clean(read_text(f))
    base = os.path.splitext(os.path.basename(f))[0]
    open(os.path.join(a.out, base + "_全文.xml"), "w", encoding="utf-8", newline="").write(s)
    for i, part in enumerate(re.split(r"(?=<h1>)", s)):
        t = re.search(r"<h1>(.*?)</h1>", part)
        title = re.sub(r"<[^>]+>", "", t.group(1)) if t else "开头"
        open(os.path.join(a.out, f"{base}_块{i}.xml"), "w", encoding="utf-8", newline="").write(part)
        print(f"{base}_块{i}.xml", len(part), title, "h2=", part.count("<h2>"))
json.dump(caps, open(cap_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
