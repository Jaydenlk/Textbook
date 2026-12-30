"""机械检查。物理化学学习文档机械检查。用法: python 本脚本 <块目录>   检查 概念.xml（或 入门.xml / 速查.xml）、例题.xml、图片、验算.csv"""
import csv, json, os, re, sys
import xml.etree.ElementTree as ET
D = sys.argv[1]; bad = 0
FOLD = ("完整过程", "加练", "答案与过程", "思路与答案")
def err(m):
    global bad; bad += 1; print("  ✗", m)
def folded_ranges(s):
    hs = [(m.start(), int(m[1]), re.sub("<[^>]+>", "", m[2]).strip()) for m in re.finditer(r"<h([1-6])>(.*?)</h\1>", s, re.S)]
    out = []
    for i, (p, l, t) in enumerate(hs):
        if t.startswith(FOLD):
            e = next((q for q, m, _ in hs[i + 1:] if m <= l), len(s)); out.append((p, e))
    return out
for f in ("入门.xml", "概念.xml", "例题.xml", "速查.xml"):
    p = os.path.join(D, f)
    if not os.path.exists(p): continue
    s = open(p, encoding="utf-8").read(); print("==", p)
    try: ET.fromstring("<r>" + s + "</r>")
    except ET.ParseError as e: err(f"XML 解析失败 {e}")
    if not s.lstrip().startswith("<title>"): err("第一行不是 <title>")
    if re.search("[\x00-\x08\x0b\x0c\x0e-\x1f]", s) or re.search("\r(?!\n)", s): err("控制字符/孤立回车")
    for t in set(re.findall(r"</?([a-z0-9]+)", s)) - set("title h1 h2 h3 p b ul ol li table thead tbody tr td th callout latex hr br".split()): err(f"不允许的标签 {t}")
    for x in re.findall(r"<latex>(.*?)</latex>", s, re.S):
        if "|" in x: err(f"latex 里有竖线: {x[:50]}")
        if "·" in x: err(f"latex 里有·: {x[:50]}")
        if re.search(r"[\u4e00-\u9fff]", re.sub(r"\\text\{[^{}]*\}", "", x)): err(f"latex 里有裸中文: {x[:50]}")
        if re.search(r"\\text\{[^{}]*\\", x): err(f"\\text 里有命令: {x[:50]}")
        if x.count("{") != x.count("}"): err(f"花括号不配对: {x[:50]}")
    if re.search(r"(?<!\\)\$", s) or r"\(" in s: err("有 $ 或 \\( 形式的公式")
    if re.search(r"反比喻|待确认|请老师|主编", s): err("有编辑备注字样")
    fr = folded_ranges(s)
    for m in re.finditer(r"\[\[IMG:([^\]]+)\]\]|待生图：", s):
        if any(a < m.start() < b for a, b in fr): err(f"图落进折叠区 {m[0]}")
        if m[1] and not os.path.exists(os.path.join(D, "图片", m[1])): err(f"缺图 {m[1]}")
    main = "".join(ch if not any(a <= i < b for a, b in fr) else "" for i, ch in enumerate(s))
    main = re.sub(r"<callout emoji=\"📝\".*?</callout>", "", main, flags=re.S)
    n = len(re.sub(r"\s", "", re.sub("<[^>]+>", "", re.sub(r"<latex>.*?</latex>", "式", main, flags=re.S))))
    print(f"  主线字数 {n}，公式 {s.count('<latex>')}，图 {s.count('[[IMG:')}，待生图 {s.count('待生图：')}")
    lo, hi = {"电化学": (4500, 6500), "动力学": (4500, 6500), "界面": (4000, 6000), "上册必备": (4000, 6000)}.get(os.path.basename(os.path.normpath(D)), (3000, 4500))
    if f in ("概念.xml", "入门.xml") and not lo * .9 <= n <= hi * 1.1: print(f"  提醒：主线字数参考范围 {lo}–{hi}")
    if re.search("本学期|老师|考试重点", s): err("出现 本学期/老师/考试重点")
    if re.search(r"认(</b>)?[：:][^<]{0,60}；\s*(<b>)?列", s): err("有挤在一行的电报体五步")
    if f == "例题.xml":
        parts = re.split(r"(?=<h2>)", s); cnt = {}
        for q in parts[1:]:
            h = re.sub("<[^>]+>", "", re.match(r"<h2>(.*?)</h2>", q, re.S)[1]); k = re.match(r"\D+", h)[0].strip(); cnt[k] = cnt.get(k, 0) + 1
            if k.startswith(("计算", "综合")) and "加练" not in h:
                for need in ("思路", "答案", "只拿步骤分", "完整过程"):
                    if need not in q: err(f"{h} 缺 {need}")
                SETS = (("认", "列", "选", "代", "验"), ("分左右", "写两极", "相加", "列电动势"), ("写胶核", "定吸附", "配反离子", "数电荷"), ("找慢步", "写速率", "换中间物", "看级数"))
                if not any(all(f"【{x}】" in q for x in st) for st in SETS): err(f"{h} 完整过程没有走完任何一套清单")
            if k.startswith(("选择", "填空", "混合")) and not re.search("答案与过程|思路与答案", q): err(f"{h} 没有折叠答案")
        print("  题数", cnt)
c = os.path.join(D, "验算", "验算.csv")
if os.path.exists(c):
    r = list(csv.DictReader(open(c, encoding="utf-8-sig"))); no = [x["题号"] for x in r if x.get("是否一致") not in ("一致", "无数字")]
    print(f"== 验算 {len(r)} 行，不一致 {no}"); bad += len(no)
else: err("没有 验算.csv")
print("OK" if not bad else f"共 {bad} 处问题")
