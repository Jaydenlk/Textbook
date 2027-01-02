"""化工原理文档机械检查（--fix 会把裸露下标转成行内公式、给重点题补 ⭐）。
用法: python check_doc.py [--fix] <块>/概念.xml <块>/例题.xml ...
查：XML 能否解析；裸露下标（x_F、E_MV、y_{n+1}）；题库五部分是否齐全、第一部分每题是否带 ⭐；
    思路是不是套话（同一句出现 3 次以上）；高亮块后面有没有重复同一条公式。
"""
import re, sys, xml.etree.ElementTree as ET
from collections import Counter

SUB = re.compile(r"(?<![A-Za-z\\_^{])((?:[FDWSb](?=[xX]_))?)([A-Za-zαηρμΔ]{1,2}′?)_(\{[^{}]*\}|[A-Za-z]{1,3}|\d)(\*?)(?![A-Za-z_{])")
GREEK = {"′": "'", "Δ": r"\Delta ", "α": r"\alpha", "η": r"\eta", "ρ": r"\rho", "μ": r"\mu"}
PARTS = ["<h1>⭐ 第一部分", "<h1>第二部分", "<h1>第三部分", "<h1>第四部分", "<h1>第五部分"]


def to_latex(m):
    b = "".join(GREEK.get(c, c) for c in m[2])
    return f"{m[1]}<latex>{b}_{{{m[3].strip('{}')}}}{'^{*}' if m[4] else ''}</latex>"


def check(path, fix):
    s = open(path, encoding="utf-8").read()
    bad = []
    seg = re.split(r"(<latex>.*?</latex>|<[^>]+>|\[\[IMG:[^\]]*\]\])", s, flags=re.S)
    n = sum(len(SUB.findall(t)) for t in seg[::2])
    if n:
        bad.append(f"裸露下标 {n} 处")
        if fix:
            seg[::2] = [SUB.sub(to_latex, t) for t in seg[::2]]
            s = "".join(seg)
    if "<h1>⭐ 第一部分" in s or "例题" in path:
        miss = [p for p in PARTS if p not in s]
        if miss:
            bad.append("缺部分: " + "、".join(re.sub("<[^>]+>", "", p) for p in miss))
        else:
            i, j = s.index(PARTS[0]), s.index(PARTS[1])
            new, k = re.subn(r"<h2>(?!⭐)", "<h2>⭐ ", s[i:j])
            if k:
                bad.append(f"第一部分缺 ⭐ {k} 题")
                if fix:
                    s = s[:i] + new + s[j:]
    for line, k in Counter(re.findall(r"<p><b>思路</b>[^\n]*?</p>", s)).items():
        if k > 2:
            bad.append(f"思路是套话，重复 {k} 次: " + re.sub("<[^>]+>", "", line)[:40])
    for box in re.findall(r'<callout emoji="⭐".*?</callout>\s*<p[^>]*><latex>.*?</latex></p>', s, re.S):
        fs = re.findall(r"<latex>(.*?)</latex>", box, re.S)
        if fs[-1] in fs[:-1]:
            bad.append("高亮块后重复公式: " + fs[-1][:40])
    try:
        ET.fromstring("<r>" + s + "</r>")
    except ET.ParseError as e:
        print(path, "XML 解析失败", e)
        return False
    if fix:
        open(path, "w", encoding="utf-8", newline="\n").write(s)
    print(path, "OK" if not bad else "；".join(bad))
    return not bad


if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if a != "--fix"]
    sys.exit(not all([check(f, "--fix" in sys.argv) for f in files]))
