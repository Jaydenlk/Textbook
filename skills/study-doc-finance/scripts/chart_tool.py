"""交易课 K 线图工具：示意图（合成数据）、真实行情图（可隐藏股票名和日期）、按规则检查一段行情。
依赖：pip install mplfinance yfinance pandas matplotlib

用法:
  python chart_tool.py schematic spec.json out.png
      spec.json 例：{"title": "VCP 示意", "start": 50, "warmup": 220, "seed": 1, "mas": [50, 150],
                     "segments": [{"pct": 60, "days": 40}, {"pct": -25, "days": 15, "vol": 0.8},
                                  {"pct": 20, "days": 12}, {"pct": -12, "days": 10, "vol": 0.6},
                                  {"pct": 10, "days": 8}, {"pct": -6, "days": 6, "vol": 0.4},
                                  {"pct": 8, "days": 3, "vol": 2.0}],
                     "marks": [{"type": "entry", "day": -3}, {"type": "stop", "price": 0.94, "rel": "last_low"}]}
      pct 是这一段的涨跌幅（%，段终点精确等于它），vol 是成交量相对基准的倍数，noise 是日波动率（%，默认 1.2，
      可写在 spec 顶层或某一段）；warmup 天数只用来让均线有值，不画出来。可选："weekly": true（周线示意，
      默认均线 10/30/40 周）、"vol_ma": 50（成交量子图加均量线）。横轴显示"第 N 天/周"，运行时打印每段实际幅度。
  python chart_tool.py anatomy out.png        # 单根 K 线结构图（开高低收、实体、影线）
      day 为负数表示倒数第几天；stop 可给绝对价 price，或 rel="last_low"（price 为乘数）。
  python chart_tool.py case TICKER 2024-09-01 2024-11-15 out.png [--mas 20,50,150,200] [--weekly] [--hide]
                            [--marks marks.json] [--title 标题] [--vol-ma 50]
      marks.json 例：[{"type": "entry", "date": "2024-10-15", "price": 11.0}, {"type": "stop", "price": 9.5},
                      {"type": "exit", "date": "2024-11-08", "price": 22.0}, {"type": "text", "date": "2024-10-16", "price": 17, "text": "跳空"}]
      --hide：隐藏股票名，横轴改为"第 N 天"，价格换算成首日收盘 = 100（百分比关系不变）。
  python chart_tool.py check TICKER 2024-10-15 [--lookback 120] [--zigzag 5] [--hide]
      --hide：练习题用，只输出比值，不出股票名、日期、真实价格。
  python chart_tool.py dist ^GSPC 2020-01-15 2020-03-01 [--light 0.4]    # 出货日统计
      输出该日：收盘与 20/50/150/200 日线、均线方向、距 52 周高低点、成交量 / 50 日均量、跳空幅度、
      近 lookback 天的各次回调幅度（zigzag 阈值 %），以及之后 20 个交易日最大涨跌（"揭晓"用）。
"""
import argparse
import json
import random
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import mplfinance as mpf
import pandas as pd

for _st in (sys.stdout, sys.stderr):  # 中文 Windows 默认 GBK，统一 UTF-8 输出
    try:
        _st.reconfigure(encoding="utf-8")
    except Exception:
        pass

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
MC = mpf.make_marketcolors(up="#d62728", down="#2ca02c", inherit=True)
MC["vcedge"] = {"up": "#d62728", "down": "#2ca02c"}  # 成交量柱边框和柱子同色
STYLE = mpf.make_mpf_style(marketcolors=MC, gridstyle=":", rc={"font.sans-serif": plt.rcParams["font.sans-serif"], "axes.unicode_minus": False})
MA_COLORS = {10: "#9467bd", 20: "#9467bd", 21: "#9467bd", 30: "#1f77b4", 40: "#ff7f0e", 50: "#ff7f0e", 150: "#1f77b4", 200: "#8c564b"}


# ---------- 数据 ----------
def fetch(ticker, start, end, warm_days=400):
    """取日线。每只股票缓存一份完整历史（CHART_TOOL_CACHE，默认 %LOCALAPPDATA%/chart_tool_cache），之后按需截取；
    缓存超过 7 天且请求的结束日在缓存之后才重新下载。被限流时重试 3 次。"""
    import os, time
    s = (pd.Timestamp(start) - pd.Timedelta(days=warm_days)).strftime("%Y-%m-%d")
    cache = os.environ.get("CHART_TOOL_CACHE") or os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "chart_tool_cache")
    os.makedirs(cache, exist_ok=True)
    fn = os.path.join(cache, f"{ticker.replace('^', '_')}_full.csv")
    d = None
    if os.path.exists(fn):
        d = pd.read_csv(fn, index_col=0, parse_dates=True)
        stale = time.time() - os.path.getmtime(fn) > 7 * 86400 and pd.Timestamp(end) > d.index[-1] + pd.Timedelta(days=5)
        if stale:
            d = None
    if d is None:
        import yfinance as yf
        for wait in (0, 15, 45):
            time.sleep(wait)
            d = yf.download(ticker, period="max", progress=False, auto_adjust=False)
            if not d.empty:
                break
        if d.empty:
            sys.exit(f"没有取到 {ticker} 的行情（可能已退市、代码不对，或被限流，稍后再试）")
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        d = d[["Open", "High", "Low", "Close", "Volume"]].dropna()
        d.to_csv(fn)
    out = d[(d.index >= pd.Timestamp(s)) & (d.index < pd.Timestamp(end))]
    if out.empty:
        sys.exit(f"{ticker} 在 {s}～{end} 没有行情")
    return out


def to_weekly(d):
    return d.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()


def synth(spec):
    """按段生成合成行情。每段终点精确等于 pct（布朗桥：段内随机游走，再把终点拉回目标）。
    noise = 日波动率（%，默认 1.2）；越大红绿越交错、段内起伏越大，但段终点不变。"""
    import math
    rnd = random.Random(spec.get("seed", 1))
    price = float(spec.get("start", 50))
    rows, base_vol, report = [], 1_000_000, []
    warm = {"pct": spec.get("warmup_pct", 5), "days": spec.get("warmup", 220), "vol": 1.0, "noise": 1.0, "_warm": True}
    for sg in [warm] + spec["segments"]:
        n, L = sg["days"], math.log(1 + sg["pct"] / 100)
        vol = sg.get("noise", spec.get("noise", 1.2)) / 100
        e = [rnd.gauss(0, vol) for _ in range(n)]
        tot, cum, seg_start = sum(e), 0.0, price
        for i in range(n):
            cum += e[i]
            c = seg_start * math.exp(cum - (i + 1) / n * tot + (i + 1) / n * L)
            o = price * (1 + rnd.gauss(0, vol * 0.3))
            hi = max(o, c) * (1 + abs(rnd.gauss(0, vol * 0.5)))
            lo = min(o, c) * (1 - abs(rnd.gauss(0, vol * 0.5)))
            rows.append((o, hi, lo, c, base_vol * sg.get("vol", 1.0) * rnd.uniform(0.8, 1.2)))
            price = c
        if not sg.get("_warm"):
            report.append((sg["pct"], (price / seg_start - 1) * 100, n))
    freq = "W-FRI" if spec.get("weekly") else "B"
    idx = pd.date_range("2020-01-03", periods=len(rows), freq=freq)
    d = pd.DataFrame(rows, index=idx, columns=["Open", "High", "Low", "Close", "Volume"])
    for k, (want, got, n) in enumerate(report, 1):
        print(f"  第 {k} 段：计划 {want:+.1f}%，实际 {got:+.1f}%（{n} 根）")
    return d, spec.get("warmup", 220)


def anatomy(out):
    """单根 K 线结构图：一根阳线、一根阴线，标注开、高、低、收、实体、影线。"""
    fig, ax = plt.subplots(figsize=(10, 7))
    for x, (o, h, l, c), col, name in ((1, (40, 80, 20, 70), "#d62728", "阳线（收 > 开）"), (3, (70, 80, 20, 40), "#2ca02c", "阴线（收 < 开）")):
        ax.plot([x, x], [l, h], color=col, lw=2)
        ax.add_patch(plt.Rectangle((x - 0.35, min(o, c)), 0.7, abs(c - o), color=col))
        for y, t in ((h, "最高价"), (l, "最低价")):
            ax.annotate(t, (x, y), (x + 0.55, y), fontsize=13, va="center", arrowprops=dict(arrowstyle="-", color="#888"))
        ax.annotate("收盘价" if c > o else "开盘价", (x + 0.35, max(o, c)), (x + 0.55, max(o, c) - 4), fontsize=13)
        ax.annotate("开盘价" if c > o else "收盘价", (x + 0.35, min(o, c)), (x + 0.55, min(o, c) + 1), fontsize=13)
        ax.text(x, 8, name, ha="center", fontsize=14)
    ax.text(0.2, 55, "实体", fontsize=13); ax.text(0.2, 76, "上影线", fontsize=13); ax.text(0.2, 28, "下影线", fontsize=13)
    ax.set_xlim(0, 4.6); ax.set_ylim(0, 90); ax.axis("off")
    ax.set_title("一根 K 线 = 一段时间的开盘、最高、最低、收盘", fontsize=15)
    fig.savefig(out, dpi=100, bbox_inches="tight", pad_inches=0.3)
    print("已保存", out)


# ---------- 画图 ----------
def draw(d, show_from, out, title, mas, marks, hide=False, weekly=False, relabel=False, vol_ma=None):
    """hide：隐藏真实信息（价格换算、成交量相对化、横轴第 N 天/周）；relabel：只把横轴换成第 N 天/周（示意图用）。"""
    full = d.copy()
    for m in mas:
        full[f"MA{m}"] = full["Close"].rolling(m).mean()
    v = full.iloc[show_from:].copy()
    if hide:
        k = 100 / v["Close"].iloc[0]
        for c in ["Open", "High", "Low", "Close"] + [f"MA{m}" for m in mas]:
            v[c] = v[c] * k
        for mk in marks:
            if "price" in mk and mk.get("rel") is None:
                mk["price"] = mk["price"] * k
        v["Volume"] = v["Volume"] / v["Volume"].mean() * 100  # 成交量换成相对值，避免凭量级认出股票
    unit = "周线" if weekly else "日线"
    ap = [mpf.make_addplot(v[f"MA{m}"], color=MA_COLORS.get(m, "#7f7f7f"), width=1.2, label=f"{m} {'周' if weekly else '日'}线")
          for m in mas if v[f"MA{m}"].notna().any()]
    hl, n = [], len(v)
    entry = pd.Series(float("nan"), index=v.index)
    exitp = pd.Series(float("nan"), index=v.index)
    texts = []

    def pos(mk):
        if "day" in mk:
            return mk["day"] % n
        return v.index.get_indexer([pd.Timestamp(mk["date"])], method="nearest")[0]

    for mk in marks:
        t = mk["type"]
        if t == "stop":
            p = mk["price"]
            if mk.get("rel") == "last_low":
                p = v["Low"].iloc[-15:].min() * mk["price"]
            hl.append(p)
        elif t in ("entry", "exit"):
            i = pos(mk)
            p = mk.get("price") or (v["Low"].iloc[i] * 0.97 if t == "entry" else v["High"].iloc[i] * 1.03)
            (entry if t == "entry" else exitp).iloc[i] = p
        elif t == "text":
            texts.append((pos(mk), mk["price"], mk["text"]))
    if vol_ma:
        vm = full["Volume"].rolling(vol_ma).mean().iloc[show_from:]
        if hide:
            vm = vm / full["Volume"].iloc[show_from:].mean() * 100
        ap.append(mpf.make_addplot(vm, panel=1, color="#555555", width=1.0, label=f"{vol_ma} {'周' if weekly else '日'}均量"))
    if entry.notna().any():
        ap.append(mpf.make_addplot(entry, type="scatter", marker="^", markersize=160, color="#d62728"))
    if exitp.notna().any():
        ap.append(mpf.make_addplot(exitp, type="scatter", marker="v", markersize=160, color="#2ca02c"))
    kw = dict(type="candle", style=STYLE, volume=True, addplot=ap, figsize=(12, 7.5), returnfig=True,
              tight_layout=True, ylabel="价格", ylabel_lower="成交量", datetime_format="%Y-%m-%d")
    cols = ["Low", "High"] + [f"MA{m}" for m in mas]
    lo_y = min(v[c].min() for c in cols if v[c].notna().any())
    hi_y = max(v[c].max() for c in cols if v[c].notna().any())
    tp = [t[1] for t in texts]
    lo_y, hi_y = min([lo_y] + hl + tp + [p for p in entry.dropna()]), max([hi_y] + hl + tp + [p for p in exitp.dropna()])
    kw["ylim"] = (lo_y - (hi_y - lo_y) * 0.05, hi_y + (hi_y - lo_y) * 0.05)  # 均线、止损线不被截掉
    if hl:
        kw["hlines"] = dict(hlines=hl, colors="#555555", linestyle="--", linewidths=1.2)
    fig, axes = mpf.plot(v, **kw)
    ax = axes[0]
    ax.set_title(f"{title} · {unit}" if title else unit, fontsize=15)
    for i, p, s in texts:
        ax.annotate(s, (i, p), fontsize=12, ha="center", color="#333333")
    if hide or relabel:
        u = "周" if weekly else "天"
        fmt = FuncFormatter(lambda x, _: f"第{int(x) + 1}{u}" if x >= 0 else "")
        for a_ in axes:
            a_.xaxis.set_major_formatter(fmt)
    if ap:
        handles = [h for h in ax.get_lines() if not h.get_label().startswith("_")]
        if handles:
            ax.legend(handles=handles, loc="upper left", fontsize=11)
    fig.savefig(out, dpi=100, bbox_inches="tight", pad_inches=0.2)  # 标题不被裁
    print("已保存", out, f"（{n} 根 K 线）")


# ---------- 检查 ----------
def zigzag_pullbacks(s_high, s_low, thr):
    """从高点到其后低点的回调幅度序列（阈值 thr%），用于 VCP 收缩判断。"""
    res, hi_v, hi_d, lo_v, lo_d, mode = [], s_high.iloc[0], s_high.index[0], None, None, "up"
    for d in s_high.index:
        h, l = s_high[d], s_low[d]
        if mode == "up":
            if h >= hi_v:
                hi_v, hi_d = h, d
            elif (hi_v - l) / hi_v * 100 >= thr:
                mode, lo_v, lo_d = "down", l, d
        else:
            if l <= lo_v:
                lo_v, lo_d = l, d
            elif (h - lo_v) / lo_v * 100 >= thr:
                res.append((hi_d.date(), round(hi_v, 2), lo_d.date(), round(lo_v, 2), round((hi_v - lo_v) / hi_v * 100, 1)))
                mode, hi_v, hi_d = "up", h, d
    if mode == "down":
        res.append((hi_d.date(), round(hi_v, 2), lo_d.date(), round(lo_v, 2), round((hi_v - lo_v) / hi_v * 100, 1)))
    return res


def check(a):
    """--hide：练习题用，不输出股票名、日期、真实价格，只输出比值和百分比（和 case --hide 的图对得上）。"""
    end = (pd.Timestamp(a.date) + pd.Timedelta(days=45)).strftime("%Y-%m-%d")
    d = fetch(a.ticker, a.date, end, warm_days=760)
    for m in (20, 50, 150, 200):
        d[f"MA{m}"] = d["Close"].rolling(m).mean()
    d["V50"] = d["Volume"].rolling(50).mean()
    i = d.index.get_indexer([pd.Timestamp(a.date)], method="pad")[0]
    r, H = d.iloc[i], a.hide
    pct = lambda x, y: f"{(x / y - 1) * 100:+.1f}%"
    print("练习图（已隐藏股票名、日期、价格）" if H else f"{a.ticker} {d.index[i].date()} 收盘 {r.Close:.2f}")
    for m in (20, 50, 150, 200):
        ma, ma_prev = r[f"MA{m}"], d[f"MA{m}"].iloc[i - 20]
        if pd.isna(ma):
            print(f"  {m} 日线：历史不足，无值"); continue
        if H:
            print(f"  价格相对 {m} 日线 {pct(r.Close, ma)}；{m} 日线比 20 天前 {pct(ma, ma_prev)}")
        else:
            print(f"  {m} 日线 {ma:.2f}：价格在{'上方' if r.Close > ma else '下方'}；比 20 天前{'上升' if ma > ma_prev else '下降'}（{ma_prev:.2f} → {ma:.2f}）")
    print(f"  150 日线{'在' if r.MA150 > r.MA200 else '不在'} 200 日线上方（相差 {pct(r.MA150, r.MA200)}）")
    y = d.iloc[max(0, i - 251):i + 1]
    hi52, lo52 = y.High.max(), y.Low.min()
    print(f"  距 52 周高点 {(r.Close / hi52 - 1) * 100:.1f}%，高于 52 周低点 {(r.Close / lo52 - 1) * 100:.1f}%")
    v20 = d["Volume"].rolling(20).mean().shift(1).iloc[i]
    print(f"  成交量 / 50 日均量 = {r.Volume / r.V50:.2f} 倍；成交量 / 前 20 日均量 = {r.Volume / v20:.2f} 倍")
    w10 = d.iloc[max(0, i - 9):i + 1]
    print(f"  近 10 日区间幅度（最高 / 最低 − 1）= {(w10.High.max() / w10.Low.min() - 1) * 100:.1f}%")
    ema = lambda x, n: x.ewm(span=n, adjust=False).mean()
    dif = ema(d.Close, 12) - ema(d.Close, 26); dea = ema(dif, 9)
    cross = (dif > dea).astype(int).diff()
    up_i = cross.iloc[:i + 1][cross.iloc[:i + 1] == 1].index
    dn_i = cross.iloc[:i + 1][cross.iloc[:i + 1] == -1].index
    since = lambda idx: (i - d.index.get_loc(idx[-1])) if len(idx) else None
    print(f"  日线 MACD（12,26,9）：DIF {'在' if dif.iloc[i] > dea.iloc[i] else '不在'} DEA 上方；最近金叉在 {since(up_i)} 天前，最近死叉在 {since(dn_i)} 天前")
    tpl = [("价格在 150、200 日线上方", r.Close > r.MA150 and r.Close > r.MA200),
           ("150 日线在 200 日线上方", r.MA150 > r.MA200),
           ("200 日线比 1 个月（21 天）前高", r.MA200 > d["MA200"].iloc[i - 21]),
           ("50 日线在 150、200 日线上方", r.MA50 > r.MA150 and r.MA50 > r.MA200),
           ("价格在 50 日线上方", r.Close > r.MA50),
           ("高于 52 周低点至少 30%", r.Close >= lo52 * 1.30),
           ("距 52 周高点不超过 25%（讲师用 15%）", r.Close >= hi52 * 0.75)]
    print("  第二阶段趋势模板（相对强度评级需另查）：")
    for name, ok in tpl:
        print(f"    {'✓' if ok else '✗'} {name}")
    up_m = 0
    for k in range(1, 13):
        cur, prev = d["MA200"].iloc[i - 21 * (k - 1)], d["MA200"].iloc[i - 21 * k] if i - 21 * k >= 0 else float("nan")
        if pd.isna(prev) or not cur > prev:
            break
        up_m += 1
    print(f"    200 日线连续上升的月数（每 21 天比一次，最多数 12）：{up_m if up_m < 12 else '≥12'}")
    w50 = d.iloc[max(0, i - 49):i + 1]
    above = (w50.Close > w50.MA50)
    print(f"  近 50 天：收在 50 日线上方 {int(above.sum())} 天，穿越 50 日线 {int((above != above.shift()).iloc[1:].sum())} 次")
    prev = d.iloc[i - 1]
    print(f"  开盘相对前收跳空 {(r.Open / prev.Close - 1) * 100:+.1f}%" + ("" if H else f"（前收 {prev.Close:.2f}，今开 {r.Open:.2f}）"))
    w = d.iloc[max(0, i - a.lookback):i + 1]
    pb = zigzag_pullbacks(w.High, w.Low, a.zigzag)
    print(f"  近 {a.lookback} 天回调（阈值 {a.zigzag}%）：")
    for n_, (h_d, h_v, l_d, l_v, p) in enumerate(pb, 1):
        print(f"    第 {n_} 次：回调 {p}%" if H else f"    {h_d} 高 {h_v} → {l_d} 低 {l_v}：回调 {p}%")
    nxt = d.iloc[i + 1:i + 21]
    if len(nxt):
        print(f"  之后 {len(nxt)} 个交易日：最高涨 {(nxt.High.max() / r.Close - 1) * 100:+.1f}%，最低点 {(nxt.Low.min() / r.Close - 1) * 100:+.1f}%，第 {len(nxt)} 天收盘 {(nxt.Close.iloc[-1] / r.Close - 1) * 100:+.1f}%")


def dist(a):
    """出货日统计。TTT 讲师口径（Day1 02:18:01、02:18:40）：下跌日且成交量 > 前一日且 > 50 日均量；
    或轻微上涨日（涨幅 < --light%，逐字稿没给数值，默认 0.4 是假设）且成交量 > 前一日。"""
    d = fetch(a.ticker, a.start, a.end, warm_days=120)
    d["V50"], d["chg"], d["vprev"] = d.Volume.rolling(50).mean(), d.Close.pct_change() * 100, d.Volume.shift(1)
    x = d[a.start:a.end]
    down = (x.chg < 0) & (x.Volume > x.vprev) & (x.Volume > x.V50)
    light = (x.chg >= 0) & (x.chg < a.light) & (x.Volume > x.vprev)
    print(f"{a.ticker} {a.start}~{a.end} 出货日（轻微上涨阈值 {a.light}%，假设值）：")
    for dt, r in x[down | light].iterrows():
        print(f"  {dt.date()} {'下跌日' if r.chg < 0 else '轻微上涨日'} 涨跌 {r.chg:+.2f}%  量/前日 {r.Volume / r.vprev:.2f}  量/50日均量 {r.Volume / r.V50:.2f}")
    print(f"  合计 {int((down | light).sum())} 个")


def main():
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("schematic"); s.add_argument("spec"); s.add_argument("out")
    s = sp.add_parser("anatomy"); s.add_argument("out")
    s = sp.add_parser("case"); s.add_argument("ticker"); s.add_argument("start"); s.add_argument("end"); s.add_argument("out")
    s.add_argument("--mas", default="50,150,200"); s.add_argument("--weekly", action="store_true"); s.add_argument("--hide", action="store_true")
    s.add_argument("--marks"); s.add_argument("--title", default=""); s.add_argument("--vol-ma", type=int)
    s = sp.add_parser("check"); s.add_argument("ticker"); s.add_argument("date")
    s.add_argument("--lookback", type=int, default=120); s.add_argument("--zigzag", type=float, default=5); s.add_argument("--hide", action="store_true")
    s = sp.add_parser("dist"); s.add_argument("ticker"); s.add_argument("start"); s.add_argument("end"); s.add_argument("--light", type=float, default=0.4)
    a = p.parse_args()
    if a.cmd == "schematic":
        spec = json.load(open(a.spec, encoding="utf-8"))
        d, warm = synth(spec)
        weekly = bool(spec.get("weekly"))
        draw(d, warm, a.out, spec.get("title", "示意图（合成数据）"), spec.get("mas", [10, 30, 40] if weekly else [50]),
             spec.get("marks", []), weekly=weekly, relabel=True, vol_ma=spec.get("vol_ma"))
    elif a.cmd == "anatomy":
        anatomy(a.out)
    elif a.cmd == "case":
        mas = [int(x) for x in a.mas.split(",") if x]
        d = fetch(a.ticker, a.start, a.end, warm_days=int(max(mas) * (7 if a.weekly else 1.5)) + 30)
        if a.weekly:
            d = to_weekly(d)
        start_i = d.index.searchsorted(pd.Timestamp(a.start))
        marks = json.load(open(a.marks, encoding="utf-8")) if a.marks else []
        title = "练习图" if a.hide else (a.title or a.ticker)
        draw(d, start_i, a.out, title, mas, marks, hide=a.hide, weekly=a.weekly, vol_ma=a.vol_ma)
    elif a.cmd == "dist":
        dist(a)
    else:
        check(a)


if __name__ == "__main__":
    main()
