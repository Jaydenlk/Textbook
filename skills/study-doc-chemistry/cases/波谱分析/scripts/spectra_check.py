"""波谱解析题验算：给出候选结构（SMILES）和题目数据，核对分子式、不饱和度、碳峰数、DEPT 类型、氢谱分组/积分/裂分。
用法:
  python spectra_check.py 题目.json            # 单题或题目列表
  python spectra_check.py --smiles "BrCCC(=O)O"  # 只看结构的理论谱图特征
题目 JSON 字段（除 smiles 外都可省略）:
  {"id": "练习一 Q1", "formula": "C3H5BrO2", "smiles": "BrCCC(=O)O",
   "c13": [178.6, 38.6, 24.3],                 # 碳谱峰（ppm），溶剂峰不要写
   "dept": {"CH3": 0, "CH2": 2, "CH": 0, "C": 1}, # 题目给了 DEPT 才写
   "h1": [{"delta": 11.0, "n": 1, "mult": "br"}, {"delta": 3.6, "n": 2, "mult": "t"}, {"delta": 2.9, "n": 2, "mult": "t"}]}
  mult 用 s d t q p(五重) sext sept m br dd 等；可交换峰写 br 或加 "exch": true。
需要 rdkit（pip install rdkit）。拓扑等价近似化学等价：非对映的 CH2 氢、苯环二级耦合不区分，结论里会提示。
"""
import argparse, json, sys
from collections import Counter
from rdkit import Chem
from rdkit.Chem.rdMolDescriptors import CalcMolFormula

MULT = {1: "s", 2: "d", 3: "t", 4: "q", 5: "p(五重)", 6: "sext(六重)", 7: "sept(七重)"}
EXCH = {"O", "N", "S"}


def omega(formula_mol):
    c = h = n = x = 0
    for a in formula_mol.GetAtoms():
        s = a.GetSymbol()
        c += s == "C"; n += s == "N"; x += s in ("F", "Cl", "Br", "I")
        h += a.GetTotalNumHs()
    return c + 1 + n / 2 - (h + x) / 2


def c_class(atom):
    """碳的大致类型和化学位移区间（ppm），用于提示，不是精确预测。"""
    nb = [b.GetOtherAtom(atom) for b in atom.GetBonds()]
    hetero = [x.GetSymbol() for x in nb if x.GetSymbol() not in ("C", "H")]
    dbl_o = any(b.GetBondTypeAsDouble() == 2 and b.GetOtherAtom(atom).GetSymbol() == "O" for b in atom.GetBonds())
    if dbl_o:
        return "羰基 C=O", (160, 220)
    if atom.GetIsAromatic():
        return "芳环碳", (100, 165)
    if atom.GetHybridization() == Chem.HybridizationType.SP2:
        return "烯碳", (100, 150)
    if atom.GetHybridization() == Chem.HybridizationType.SP:
        return "炔碳/腈碳", (65, 125)
    if hetero.count("O") >= 2:
        return "连两个氧的 sp3 碳（缩醛/缩酮）", (85, 115)
    if "O" in hetero:
        return "连氧 sp3 碳", (45, 90)
    if "N" in hetero:
        return "连氮 sp3 碳", (30, 65)
    if any(h in hetero for h in ("Cl", "Br", "I")):
        return "连卤 sp3 碳", (10, 65)
    return "烷基碳", (0, 50)


def analyze(smiles):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        sys.exit(f"SMILES 解析失败: {smiles}")
    mh = Chem.AddHs(mol)
    rank = list(Chem.CanonicalRankAtoms(mh, breakTies=False))
    carbons, hydros = {}, {}
    for a in mh.GetAtoms():
        if a.GetSymbol() == "C":
            nh = sum(1 for x in a.GetNeighbors() if x.GetSymbol() == "H")
            cls, rng = c_class(a)
            carbons.setdefault(rank[a.GetIdx()], {"n": 0, "H": nh, "类型": cls, "区间": rng, "idx": a.GetIdx()})["n"] += 1
    for a in mh.GetAtoms():
        if a.GetSymbol() != "H":
            continue
        heavy = a.GetNeighbors()[0]
        g = hydros.setdefault(rank[a.GetIdx()], {"n": 0, "连在": heavy.GetSymbol(), "heavy": heavy.GetIdx(),
                                                 "可交换": heavy.GetSymbol() in EXCH, "芳香": heavy.GetIsAromatic()})
        g["n"] += 1
    for k, g in hydros.items():
        heavy = mh.GetAtomWithIdx(g["heavy"])
        if g["可交换"]:
            g["裂分"] = "s/br（可交换，一般不裂分）"; continue
        nbr = 0
        for x in heavy.GetNeighbors():
            if x.GetSymbol() == "H":
                continue
            for hh in x.GetNeighbors():
                if hh.GetSymbol() == "H" and rank[hh.GetIdx()] != k and hh.GetNeighbors()[0].GetSymbol() not in EXCH:
                    nbr += 1
        g["邻H数"] = nbr
        g["裂分"] = MULT.get(nbr + 1, f"m（{nbr}个邻H）") + ("；芳环氢按取代类型看，n+1 只作参考" if g["芳香"] else "")
    return {"分子式": CalcMolFormula(mh), "不饱和度": omega(mol), "碳": list(carbons.values()), "氢": list(hydros.values())}


def mergeable(obs, th):
    """观测积分能否由理论等价组分组相加得到（每个理论组只用一次）。"""
    th = sorted(th, reverse=True)

    def go(i, bins):
        if i == len(th):
            return all(b == 0 for b in bins)
        for j in range(len(bins)):
            if bins[j] >= th[i]:
                bins[j] -= th[i]
                if go(i + 1, bins):
                    return True
                bins[j] += th[i]
        return False
    return go(0, list(obs))


def dept_type(nh):
    return {3: "CH3", 2: "CH2", 1: "CH", 0: "C"}[nh]


def check(q):
    r = analyze(q["smiles"])
    out = {"id": q.get("id", ""), "smiles": q["smiles"], "分子式": r["分子式"], "不饱和度": r["不饱和度"], "问题": []}
    if q.get("formula") and q["formula"].replace(" ", "") != r["分子式"]:
        out["问题"].append(f"分子式不符：题目 {q['formula']}，结构 {r['分子式']}")
    out["理论碳峰数"] = len(r["碳"])
    out["理论DEPT"] = dict(Counter(dept_type(c["H"]) for c in r["碳"]))
    out["理论碳"] = [f"{c['类型']}（{dept_type(c['H'])}，{c['n']}个等价碳，约 {c['区间'][0]}–{c['区间'][1]} ppm）" for c in r["碳"]]
    out["理论氢"] = [f"{g['n']}H，连在 {g['连在']}，{g['裂分']}" for g in r["氢"]]
    if "c13" in q:
        if len(q["c13"]) != len(r["碳"]):
            out["问题"].append(f"碳峰数不符：题目 {len(q['c13'])} 个，结构应有 {len(r['碳'])} 个")
        exp = sorted((c["区间"] for c in r["碳"]), key=lambda t: -t[1])
        obs = sorted(q["c13"], reverse=True)
        for o, (lo, hi) in zip(obs, exp):
            if not (lo - 5 <= o <= hi + 5):
                out["问题"].append(f"碳峰 {o} 不在对应类型的常见区间 {lo}–{hi}（按从大到小配对，仅提示）")
    if "dept" in q:
        d = {k: q["dept"].get(k, 0) for k in ("CH3", "CH2", "CH", "C")}
        t = {k: out["理论DEPT"].get(k, 0) for k in d}
        if d != t:
            out["问题"].append(f"DEPT 不符：题目 {d}，结构 {t}")
    if "h1" in q:
        obs_n = sorted((h["n"] for h in q["h1"]), reverse=True)
        th_n = sorted((g["n"] for g in r["氢"]), reverse=True)
        if sum(obs_n) != sum(th_n):
            out["问题"].append(f"氢总数不符：积分合计 {sum(obs_n)}，结构 {sum(th_n)}")
        if obs_n != th_n:
            if sum(obs_n) == sum(th_n) and mergeable(obs_n, th_n):
                out.setdefault("提示", []).append(f"题目积分 {obs_n} 可由结构等价组 {th_n} 合并得到（峰重叠），正文要说明哪几组叠在一起")
            else:
                out["问题"].append(f"氢分组不符：题目积分 {obs_n}，结构等价组 {th_n}（芳环、非对映氢可能合并或拆开，人工判断）")
        sym = {"s": 1, "d": 2, "t": 3, "q": 4, "p": 5, "sext": 6, "sept": 7}
        obs_m = sorted(h["mult"] for h in q["h1"] if not (h.get("exch") or h["mult"] == "br") and h["mult"] in sym)
        th_m = sorted({v: k for k, v in sym.items()}.get(g.get("邻H数", -1) + 1, "m") for g in r["氢"]
                      if not g["可交换"] and not g["芳香"])
        th_m = [m for m in th_m if m != "m"]
        if Counter(obs_m) - Counter(th_m):
            out["问题"].append(f"裂分不符（不含芳环/可交换/m）：题目 {obs_m}，结构 {th_m}")
    out["结论"] = "一致" if not out["问题"] else "有出入，人工核对"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--smiles")
    a = ap.parse_args()
    if a.smiles:
        qs = [{"smiles": a.smiles}]
    else:
        d = json.load(open(a.file, encoding="utf-8"))
        qs = d if isinstance(d, list) else [d]
    res = [check(q) for q in qs]
    print(json.dumps(res, ensure_ascii=False, indent=1))
    bad = [r["id"] for r in res if r["问题"]]
    print(f"\n共 {len(res)} 题，一致 {len(res) - len(bad)}，有出入 {len(bad)}：{bad}", file=sys.stderr)


if __name__ == "__main__":
    main()
