"""机械检查改版 XML 是否符合写作规范。
用法: python lint.py <改版.xml> [<原文分块.xml 或 ->] [<验算.csv>]
"""
import csv
import re
import sys

from common import read_text

FOLD = ("完整过程", "加练", "答案与过程", "思路与答案")
SKIP_H2 = ("混合",)
NON_STANDARD = ("求导验证", "填系数", "查积分表", "定 C", "判断")


def heads(s):
    return [(m.start(), int(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2)).strip())
            for m in re.finditer(r"<h([1-6])>(.*?)</h\1>", s, re.S)]


def main():
    new = read_text(sys.argv[1])
    errs = []
    if re.search(r'\sid="', new):
        errs.append("残留 id 属性")
    if "<img " in new:
        errs.append("残留 <img>，应为 [[IMG:...]] 占位")
    if re.search("[\x00-\x08\x0b\x0c\x0e-\x1f]", new) or re.search("\r(?!\n)", new):
        errs.append("含控制字符或孤立回车（LaTeX 反斜杠可能被吃掉，如 \\frac→换页符、\\right→回车）")
    if "反对数指三" in new:
        errs.append("口诀写成了 反对数指三（应为 反对幂指三）")
    if re.search(r"∫ *从", new):
        errs.append("出现 '∫ 从…' 文字公式")
    hs = heads(new)
    for i, (pos, lv, t) in enumerate(hs):
        if t.startswith(FOLD):
            nxt = next((h for h in hs[i + 1:] if h[1] <= lv), None)
            inner = hs[i + 1:(hs.index(nxt) if nxt else len(hs))]
            if any(h[1] < lv for h in inner):
                errs.append(f"折叠标题 '{t}' 收口异常")
    problems = 0
    for pos, lv, t in [h for h in hs if h[1] == 2 and not h[2].startswith(SKIP_H2)]:
        end = next((h[0] for h in hs if h[0] > pos and h[1] <= 2), len(new))
        body = new[pos:end]
        if not re.search(r"第\s*[(（]?\s*\d+\s*[)）]?\s*(\([\d)(（）]+\))?\s*题|例\s*\d+|例[一二三四五六七八九十]+|自测"
                         r"|(阅读|填空|设计)\s*(程序)?\s*\d+|程序\s*\d+", t):
            continue
        problems += 1
        miss = [k for k, pat in (("思路", r"<b>思路</b>"), ("答案", r"<b>答案</b>"),
                                 ("完整过程/答案与过程", r"<h3>(完整过程|答案与过程)</h3>")) if not re.search(pat, body)]
        if miss:
            errs.append(f"{t}: 缺 {','.join(miss)}")
        if "<b>思路</b>" in body and "✓" not in body and not any(k in body for k in NON_STANDARD):
            errs.append(f"{t}: 思路里没有 ✓（非常规题可忽略）")
    report = {"题目h2": problems}
    if len(sys.argv) > 2 and sys.argv[2] not in ("", "-"):
        old = read_text(sys.argv[2])
        old_n = len([h for h in heads(old) if h[1] == 2])
        new_n = len([h for h in hs if h[1] == 2 and not h[2].startswith(SKIP_H2)])
        report.update(原文h2=old_n, 改版h2=new_n)
        if old_n != new_n:
            errs.append(f"h2 数量不一致：原 {old_n} 新 {new_n}（补题/拼装导致的要能解释）")
        oi, ni = re.findall(r"\[\[IMG:[^\]]+\]\]", old), re.findall(r"\[\[IMG:[^\]]+\]\]", new)
        if oi != ni:
            errs.append(f"图片占位不一致：原 {oi} 新 {ni}")
    if len(sys.argv) > 3:
        rows = list(csv.DictReader(open(sys.argv[3], encoding="utf-8-sig")))
        report["验算行"] = len(rows)
        report["验算未通过"] = len([r for r in rows if r.get("结果") != "通过"])
        if report["验算未通过"]:
            errs.append(f"验算未通过 {report['验算未通过']} 行")
    print(report)
    print("\n".join(errs) if errs else "LINT OK")


if __name__ == "__main__":
    main()
