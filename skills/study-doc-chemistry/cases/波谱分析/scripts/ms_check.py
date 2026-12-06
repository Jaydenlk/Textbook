"""质谱计算验算：标称分子量、氮规则、Cl/Br 同位素峰比例、ESI 相邻两峰求电荷数和分子量。
用法:
  python ms_check.py formula C3H5BrO2        # 标称分子量（整数）、氮规则、M:M+2:M+4 比例
  python ms_check.py esi 1001.0 858.1        # 相邻两峰 m/z：大的 a 在前、小的 b 在后，求 z 和 M
  python ms_check.py isotope 2 0             # 2 个 Br、0 个 Cl 的 M:M+2:M+4
正文里的计算要写成"考场手算"版本（考试不能带计算器），这里只用来核对。
"""
import re, sys
from math import comb

NOMINAL = {"C": 12, "H": 1, "N": 14, "O": 16, "F": 19, "Cl": 35, "Br": 79, "I": 127, "S": 32, "P": 31, "Si": 28}


def parse(f):
    d = {}
    for el, n in re.findall(r"([A-Z][a-z]?)(\d*)", f):
        d[el] = d.get(el, 0) + (int(n) if n else 1)
    return d


def isotope(nbr, ncl):
    """Br: 79/81 约 1:1；Cl: 35/37 约 3:1。返回 M, M+2, M+4… 的相对强度（最大为 100）。"""
    dist = [1.0]
    for p, k in ((0.5, nbr), (0.25, ncl)):
        for _ in range(k):
            new = [0.0] * (len(dist) + 1)
            for i, v in enumerate(dist):
                new[i] += v * (1 - p); new[i + 1] += v * p
            dist = new
    m = max(dist)
    return [round(100 * v / m, 1) for v in dist]


def main():
    cmd = sys.argv[1]
    if cmd == "formula":
        d = parse(sys.argv[2])
        M = sum(NOMINAL[e] * n for e, n in d.items())
        n = d.get("N", 0)
        print(f"标称分子量 {M}；N 个数 {n} → 按氮规则分子量应为{'奇' if n % 2 else '偶'}数，实际为{'奇' if M % 2 else '偶'}数")
        print("M : M+2 : M+4 … =", " : ".join(map(str, isotope(d.get("Br", 0), d.get("Cl", 0)))))
    elif cmd == "esi":
        a, b = float(sys.argv[2]), float(sys.argv[3])  # a 大（电荷 z），b 小（电荷 z+1）
        z = (b - 1.008) / (a - b)
        zi = round(z)
        print(f"z = (b − 1)/(a − b) = {z:.3f} ≈ {zi}；M = z(a − 1) = {zi * (a - 1.008):.1f}；核对 (z+1)(b − 1) = {(zi + 1) * (b - 1.008):.1f}")
    elif cmd == "isotope":
        print("M : M+2 : M+4 … =", " : ".join(map(str, isotope(int(sys.argv[2]), int(sys.argv[3])))))


if __name__ == "__main__":
    main()
