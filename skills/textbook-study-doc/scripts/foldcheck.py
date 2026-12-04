"""检查 [[IMG:...]] 图片占位是否落进了折叠区（会被默认藏起来）。
用法: python foldcheck.py <xml> [<xml> ...]
"""
import re
import sys

from common import read_text

FOLD = ("完整过程", "加练", "答案与过程", "思路与答案")

bad_total = 0
for f in sys.argv[1:]:
    s = read_text(f)
    toks = [(m.start(), "h", int(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2)).strip())
            for m in re.finditer(r"<h([1-6])>(.*?)</h\1>", s, re.S)]
    toks += [(m.start(), "img", 0, m.group(1)) for m in re.finditer(r"\[\[IMG:([^\]]+)\]\]", s)]
    toks.sort()
    level, bad = None, []
    for _, kind, lv, t in toks:
        if kind == "h":
            if level is not None and lv <= level:
                level = None
            if t.startswith(FOLD):
                level = lv
        elif level is not None:
            bad.append(t)
    bad_total += len(bad)
    print(f, "图落入折叠区:", bad or "无")
sys.exit(1 if bad_total else 0)
