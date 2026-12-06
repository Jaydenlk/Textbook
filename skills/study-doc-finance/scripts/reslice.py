"""把主题版（按知识块）的文档按讲重切成按讲版：每个 h2 标题末尾的「（DayN）」/「（Day2、Day9）」决定它去哪一讲。
内容不改写；跨讲的 h2 放进第一个标注的讲，其余讲放一条链接提示；图片和图注一起拷过去。

用法:
  python reslice.py 工作目录 [--out 按讲版] [--tag Day] [--days 1-21] [--check]
    工作目录下每个块一个子目录（如 入门、1-大盘与阶段），里面有 概念.xml、例题.xml、图片\\。
    --check：只检查，不输出：列出没有标注的单元、每讲收到多少节、哪些讲还是空的。
    标注规则：有 h2 的章节标在每个 h2 上；没有 h2 的 h1 章节标在 h1 上。
输出：<out>\\DayNN\\概念.xml（该讲全部小节，按块顺序、概念在前例题在后）+ 图片\\ + 图片说明.json。
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

for _st in (sys.stdout, sys.stderr):
    try:
        _st.reconfigure(encoding="utf-8")
    except Exception:
        pass

H2 = re.compile(r"(<h2>.*?</h2>)", re.S)


def parse_days(title, tag):
    m = re.search(r"（([^（）]*" + tag + r"[^（）]*)）\s*</h[12]>$", title)
    if not m:
        return []
    return [int(x) for x in re.findall(tag + r"\s*(\d+)", m.group(1))]


def split_sections(xml):
    """切成单元 [(标题, 全文)]：有 h2 的 h1 按 h2 切（h1 到第一个 h2 之间的引言并入第一个 h2）；
    没有 h2 的 h1 整章是一个单元，标题改成 h2。第一个 h1 之前的内容（开头声明等）丢弃。"""
    out = []
    chunks = re.split(r"(<h1>.*?</h1>)", xml, flags=re.S)
    for i in range(1, len(chunks), 2):
        h1, body = chunks[i], chunks[i + 1]
        parts = H2.split(body)
        if len(parts) == 1:
            t = h1.replace("<h1>", "<h2>").replace("</h1>", "</h2>")
            out.append((t, t + body))
            continue
        intro = parts[0]
        for j in range(1, len(parts), 2):
            out.append((parts[j], parts[j] + (intro if j == 1 else "") + parts[j + 1]))
    return out


def block_name(d):
    t = re.search(r"<title>(.*?)</title>", (d / "概念.xml").read_text(encoding="utf-8")) if (d / "概念.xml").exists() else None
    return t.group(1) if t else d.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work"); ap.add_argument("--out", default="按讲版"); ap.add_argument("--tag", default="Day")
    ap.add_argument("--days", default="1-21"); ap.add_argument("--check", action="store_true"); ap.add_argument("--skip", default="入门")
    a = ap.parse_args()
    work = Path(a.work); out = work / a.out
    lo, hi = map(int, a.days.split("-"))
    per = {d: [] for d in range(lo, hi + 1)}
    untagged = []
    blocks = sorted([d for d in work.iterdir() if d.is_dir() and ((d / "概念.xml").exists() or (d / "例题.xml").exists()) and d.name != a.out and d.name not in a.skip.split(",")],
                    key=lambda p: p.name)
    for b in blocks:
        bname = block_name(b)
        for kind in ("概念", "例题"):
            f = b / f"{kind}.xml"
            if not f.exists():
                continue
            for title, sec in split_sections(f.read_text(encoding="utf-8")):
                days = [d for d in parse_days(title, a.tag) if lo <= d <= hi]
                if not days:
                    untagged.append(f"{b.name}/{kind}: {re.sub('<.*?>', '', title)}")
                    continue
                per[days[0]].append((b, bname, kind, sec, days))
                for d in days[1:]:
                    plain = re.sub("<.*?>", "", title)
                    per[d].append((b, bname, kind, f"<p>📌 「{plain}」也讲到本讲内容，放在 Day{days[0]} 篇（{bname}·{kind}篇）。</p>", days))
    print(f"块 {len(blocks)} 个；没有标注来源讲的 h2：{len(untagged)} 个")
    for u in untagged:
        print("  ✗", u)
    for d, secs in per.items():
        n = sum(1 for s in secs if not s[3].startswith("<p>📌"))
        print(f"  {a.tag}{d}：{n} 节" + ("（空）" if not secs else ""))
    if a.check:
        return
    for d, secs in per.items():
        if not secs:
            continue
        od = out / f"{a.tag}{d:02d}"
        (od / "图片").mkdir(parents=True, exist_ok=True)
        caps = {}
        src = sorted({s[1] for s in secs})
        xml = [f"<title>{a.tag}{d}｜学习篇</title>",
               '<callout emoji="❗" background-color="light-yellow"><p>本文整理 TTT 课程的方法，仅供学习练习，不构成投资建议；文中个股均为课程讲过的历史案例。</p></callout>',
               f'<callout emoji="💡" background-color="light-blue"><p><b>本篇对应课程</b>：{a.tag}{d}。内容和主题版一样，按讲重新排列；来源：{"、".join(src)}。复习时看主题版更连贯。</p></callout>']
        cur = None
        for b, bname, kind, sec, _ in secs:
            if (bname, kind) != cur:
                xml.append(f"<h1>{bname}·{kind}</h1>")
                cur = (bname, kind)
            xml.append(re.sub(r"（" + a.tag + str(d) + r"）(</h2>)", r"\1", sec, count=1))  # 按讲版里去掉只标本讲的标注
            for img in re.findall(r"\[\[IMG:(.*?)\]\]", sec):
                p = b / "图片" / img
                if p.exists():
                    shutil.copy2(p, od / "图片" / img)
                cj = b / "图片" / "图片说明.json"
                if cj.exists():
                    c = json.loads(cj.read_text(encoding="utf-8"))
                    if img in c:
                        caps[img] = c[img]
        (od / "概念.xml").write_text("\n".join(xml), encoding="utf-8")
        (od / "图片" / "图片说明.json").write_text(json.dumps(caps, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已输出到", out)


if __name__ == "__main__":
    main()
