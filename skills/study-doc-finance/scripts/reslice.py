"""把主题版（按知识块）的文档按讲重切成按讲版：每个 h2 标题末尾的「（DayN）」/「（Day2、Day9）」/「（Day16–Day19）」决定它去哪一讲。
内容不改写；图片和图注一起拷过去。

放置规则：
  概念小节 → 标注的第一讲（第一次讲到的地方），其余标注的讲在概念篇末尾「本讲还讲到的内容」里列一条指引。
  例题小节、概念篇的「本篇规条 / 自测」→ 标注的讲 ∪ 正文引用到的讲 里最晚的一讲（学完要用到的内容才做题），不放提示。

用法:
  python reslice.py 工作目录 [--out 按讲版] [--tag Day] [--days 1-21] [--check]
                    [--skip 入门] [--skip-days 1,21] [--skip-title 开始之前：交易入门]
    工作目录下每个块一个子目录（如 入门、1-大盘与阶段），里面有 概念.xml、例题.xml、图片\\。
    --check：只检查，不输出：列出没有标注的单元、每讲收到多少节、哪些讲还是空的。
    --skip：不切的块（如入门篇整篇先读）；--skip-days：这些块也讲到的讲，在该讲开头放一条提示指向 --skip-title。
    过渡句：工作目录\\过渡\\DayNN.xml（可选，XML 片段）插在该讲概念篇的「本篇对应课程」后面；重切不会覆盖它。
    标注规则：有 h2 的章节标在每个 h2 上；没有 h2 的 h1 章节标在 h1 上。
输出：<out>\\DayNN\\概念.xml、例题.xml（各自按块顺序）+ 图片\\ + 图片说明.json；最后报告缺图。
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
RECAP = r"\s*(本篇规条|小自测|自测)"  # 概念篇里的总结和自测，按例题的规则放
DECL = '<callout emoji="❗" background-color="light-yellow"><p>本文整理 TTT 课程的方法，仅供学习练习，不构成投资建议；文中个股均为课程讲过的历史案例。</p></callout>'


def days_in(text, tag):
    """文中所有讲次，支持「Day16–Day19」「Day16-19」这类区间。"""
    out = set()
    for m in re.finditer(tag + r"\s*(\d+)(?:\s*[–\-～~至]\s*(?:" + tag + r")?\s*(\d+))?", text):
        a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
        out.update(range(a, b + 1) if 0 <= b - a <= 30 else [a])
    return out


def parse_days(title, tag):
    m = re.search(r"（([^（）]*" + tag + r"[^（）]*)）\s*</h[12]>$", title)
    return sorted(days_in(m.group(1), tag)) if m else []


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
    ap.add_argument("--skip-days", default=""); ap.add_argument("--skip-title", default="开始之前：交易入门")
    a = ap.parse_args()
    work = Path(a.work); out = work / a.out
    lo, hi = map(int, a.days.split("-"))
    per = {d: {"概念": [], "例题": []} for d in range(lo, hi + 1)}
    ptr = {d: [] for d in range(lo, hi + 1)}  # 跨讲概念小节在其余讲的提示，集中放在该讲概念篇末尾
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
                plain = re.sub("<.*?>", "", title)
                if kind == "例题" or re.match(RECAP, plain):
                    used = {d for d in days_in(re.sub(r"<h2>.*?</h2>", "", sec, count=1, flags=re.S), a.tag) if lo <= d <= hi}
                    home = max(set(days) | (used if kind == "例题" else set()))  # 规条 / 自测只按标注
                    if home > max(days):
                        print(f"  ↪ 例题挪后：{b.name}「{plain[:30]}」标注 {days}，正文用到 {a.tag}{home} → 放 {a.tag}{home}")
                    per[home][kind].append((b, bname, sec))
                    continue  # 例题和概念篇末尾的规条 / 自测：放最晚一讲
                per[days[0]][kind].append((b, bname, sec))
                for d in days[1:]:
                    ptr[d].append(f"<li>「{plain}」→ {a.tag}{days[0]} 篇（{bname}）</li>")
    skip_days = {int(x) for x in a.skip_days.split(",") if x.strip()}
    print(f"块 {len(blocks)} 个；没有标注来源讲的 h2：{len(untagged)} 个")
    for u in untagged:
        print("  ✗", u)
    for d, kinds in per.items():
        n = {k: len(v) for k, v in kinds.items()}
        print(f"  {a.tag}{d}：概念 {n['概念']} 节，例题 {n['例题']} 节" + ("（空）" if not any(n.values()) else ""))
    if a.check:
        return
    missing = []
    for d, kinds in per.items():
        if not any(kinds.values()) and not ptr[d]:
            continue
        od = out / f"{a.tag}{d:02d}"
        (od / "图片").mkdir(parents=True, exist_ok=True)
        caps = {}
        for kind, secs in kinds.items():
            if not secs and not (kind == "概念" and ptr[d]):
                continue
            src = sorted({s[1] for s in secs})
            xml = [f"<title>{a.tag}{d}｜{kind}篇</title>", DECL,
                   f'<callout emoji="💡" background-color="light-blue"><p><b>本篇对应课程</b>：{a.tag}{d}。内容和主题版一样，按讲重新排列；来源：{"、".join(src)}。复习时看主题版更连贯。</p></callout>']
            if kind == "概念":
                if d in skip_days:
                    xml.append(f'<callout emoji="📌" background-color="light-green"><p>本讲还有一部分内容在《{a.skip_title}》篇，先读那篇。</p></callout>')
                tr = work / "过渡" / f"{a.tag}{d:02d}.xml"
                if tr.exists():
                    xml.append(tr.read_text(encoding="utf-8").strip())
                else:
                    print(f"  · {a.tag}{d} 没有过渡句（{tr.relative_to(work)}）")
            cur = None
            for b, bname, sec in secs:
                if bname != cur:
                    xml.append(f"<h1>{bname}</h1>")
                    cur = bname
                xml.append(re.sub(r"（" + a.tag + str(d) + r"）(</h2>)", r"\1", sec, count=1))  # 去掉只标本讲的标注
                for img in re.findall(r"\[\[IMG:(.*?)\]\]", sec):
                    p = b / "图片" / img
                    if p.exists():
                        shutil.copy2(p, od / "图片" / img)
                    else:
                        missing.append(f"{a.tag}{d}/{kind}: {b.name}/图片/{img}")
                    cj = b / "图片" / "图片说明.json"
                    if cj.exists():
                        c = json.loads(cj.read_text(encoding="utf-8"))
                        if img in c:
                            caps[img] = c[img]
            if kind == "概念" and ptr[d]:
                xml.append("<h1>本讲还讲到的内容（放在其他讲）</h1>")
                xml.append("<ul>" + "".join(ptr[d]) + "</ul>")
            (od / f"{kind}.xml").write_text("\n".join(xml), encoding="utf-8")
        (od / "图片" / "图片说明.json").write_text(json.dumps(caps, ensure_ascii=False, indent=1), encoding="utf-8")
    print("缺图", len(missing))
    for m in missing:
        print("  ✗", m)
    print("已输出到", out)
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
