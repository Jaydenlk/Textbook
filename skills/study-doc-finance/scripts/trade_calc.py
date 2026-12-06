"""交易计算核对：仓位、回报风险比、加注后总风险、连续亏损回撤。
正文要写手算过程，这里只用来核对。百分数一律输入小数或带 % 的字符串（"0.5%"、"8%"、0.08 都行）。

用法:
  python trade_calc.py size  --account 1000000 --risk 0.5% --stop 5%      # 仓位 = 单笔风险 ÷ 止损幅度
  python trade_calc.py size  --account 1000000 --risk 0.5% --entry 50 --stop-price 47.5
  python trade_calc.py r     --entry 50 --stop-price 47.5 --target 62.5   # 回报风险比
  python trade_calc.py add   --entry 50 --shares 1000 --stop-price 47.5 --add-price 55 --add-shares 500 --new-stop 52
  python trade_calc.py streak --risk 1% --n 10                           # 连亏 n 笔后的账户回撤
"""
import sys
for _st in (sys.stdout, sys.stderr):
    try:
        _st.reconfigure(encoding="utf-8")
    except Exception:
        pass
import argparse


def pct(s):
    s = str(s).strip()
    return float(s[:-1]) / 100 if s.endswith("%") else float(s)


def size(a):
    risk = pct(a.risk)
    stop = pct(a.stop) if a.stop else (a.entry - a.stop_price) / a.entry
    p = risk / stop
    print(f"单笔风险 {risk:.2%}，止损幅度 {stop:.2%} → 仓位 = {risk:.2%} ÷ {stop:.2%} = {p:.2%}")
    if a.account:
        amt = a.account * p
        print(f"账户 {a.account:,.0f} → 买入金额 {amt:,.0f}，止损时亏 {a.account * risk:,.0f}")
        if a.entry:
            print(f"按 {a.entry} 买入约 {int(amt / a.entry + 1e-9):,} 股")
    if stop > 0.08:
        print("⚠ 止损幅度超过 8%（TTT：单笔最大亏损接受程度一般 8%，讲师自己多在 5–6%；潜在回报很大时可放宽，但要把仓位做小，Day10 00:04:23；做空的上限按 Day21 另算）")
    if p > 1 / 3:
        print("⚠ 仓位超过总资金 1/3：按课程规则要降到 1/3 以内")


def r(a):
    side = 1 if a.stop_price < a.entry else -1  # 止损在进场价上方 = 做空
    risk = (a.entry - a.stop_price) * side
    reward = (a.target - a.entry) * side
    if side < 0:
        print("（按做空计算：止损在上方、目标在下方）")
    print(f"风险 {risk:.4g}（{risk / a.entry:.2%}），回报 {reward:.4g}（{reward / a.entry:.2%}）→ 回报风险比 {reward / risk:.2f} : 1")
    rr = reward / risk
    if rr < 2:
        print("⚠ 低于 2:1（TTT：到最近阻力至少 2:1、最好 3:1，Day10 00:07:10）")
    elif rr < 5:
        print("达到 2:1 底线（5:1 是讲师的理想目标、不是门槛；打折后实际平均约 3:1，Day10）")


def add(a):
    """加注不加风险：加仓后，按新止损全部卖出时的总亏损 ≤ 加仓前的原始风险。"""
    before = (a.entry - a.stop_price) * a.shares
    total = (a.new_stop - a.entry) * a.shares + (a.new_stop - a.add_price) * a.add_shares
    print(f"加仓前风险：({a.entry} − {a.stop_price}) × {a.shares} = {before:,.2f}")
    print(f"加仓后全部在 {a.new_stop} 止损的盈亏：({a.new_stop} − {a.entry}) × {a.shares} + ({a.new_stop} − {a.add_price}) × {a.add_shares} = {total:,.2f}")
    print("✓ 加注不加风险（总风险没有超过原始风险）" if -total <= before else "⚠ 加注后总风险超过原始风险")
    if a.add_shares > a.shares:
        print("⚠ 加注股数大于前一注：违反倒金字塔规则")


def streak(a):
    risk = pct(a.risk)
    left = (1 - risk) ** a.n
    print(f"每笔亏 {risk:.2%}，连亏 {a.n} 笔 → 账户剩 {left:.2%}，回撤 {1 - left:.2%}；回本需要涨 {1 / left - 1:.2%}")


def main():
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("size"); s.add_argument("--account", type=float); s.add_argument("--risk", required=True)
    s.add_argument("--stop"); s.add_argument("--entry", type=float); s.add_argument("--stop-price", type=float)
    s = sp.add_parser("r"); s.add_argument("--entry", type=float, required=True); s.add_argument("--stop-price", type=float, required=True); s.add_argument("--target", type=float, required=True)
    s = sp.add_parser("add")
    for k in ("entry", "stop-price", "add-price", "new-stop"):
        s.add_argument("--" + k, type=float, required=True)
    s.add_argument("--shares", type=int, required=True); s.add_argument("--add-shares", type=int, required=True)
    s = sp.add_parser("streak"); s.add_argument("--risk", required=True); s.add_argument("--n", type=int, required=True)
    a = p.parse_args()
    {"size": size, "r": r, "add": add, "streak": streak}[a.cmd](a)


if __name__ == "__main__":
    main()
