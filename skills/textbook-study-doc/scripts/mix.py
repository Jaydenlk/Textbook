"""从已改写、已验算的分块里抽题，生成「混合练习」。
用法: python mix.py <picks.json> --out <混合练习.xml>
picks.json 示例（顺序即出现顺序，请事先打乱、覆盖不同方法和不同小节）:
[
  {"file": "改版/2_块5.xml", "h2": "第 1 题（5）", "label": "《微积分》习题 4-1"},
  {"file": "改版/2_块3.xml", "h2": "第 2 题（37）", "label": "同济习题 4-2"}
]
"""
import argparse
import json
import re

from common import read_text

ap = argparse.ArgumentParser()
ap.add_argument("picks")
ap.add_argument("--out", required=True)
a = ap.parse_args()

x = ["<h1>混合练习</h1>",
     "<p>下面 6 道题来自前面不同的小节，顺序打乱，<b>不告诉你用什么方法</b>。"
     "先别看答案，自己按思路清单从 ① 问到最后，判断该用哪一步，做完再点开「思路与答案」对照。</p>"]
for n, p in enumerate(json.load(open(a.picks, encoding="utf-8")), 1):
    s = read_text(p["file"])
    i = s.index(f"<h2>{p['h2']}</h2>")
    ends = [k for k in (s.find("<h2>", i + 5), s.find("<h1>", i + 5)) if k != -1]
    b = s[i:min(ends) if ends else len(s)]
    q = re.search(r"题目：</p>\s*(<p[^>]*><latex>.*?</latex></p>)", b, re.S).group(1)
    idea = re.search(r"(<p><b>思路</b>.*?</p>)", b, re.S).group(1)
    ans = re.search(r"(<p><b>答案</b>.*?</p>\s*<p[^>]*><latex>.*?</latex></p>)", b, re.S).group(1)
    x += [f"<h2>混合 {n}</h2>", q, "<h3>思路与答案</h3>", idea, ans,
          f"<p>完整过程见：{p['label']} {p['h2']}。</p>"]
open(a.out, "w", encoding="utf-8", newline="").write("\n".join(x) + "\n")
print(a.out, "ok")
