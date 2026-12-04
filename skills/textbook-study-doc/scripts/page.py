"""把教材某一页渲染成图片，用于核对题干（教材 PDF 路径与页码偏移在 config.json 的 books 里配置）。
用法: python page.py <书代号 如 A|B> <书中页码> [--dpi 200] [--top 0] [--bottom 1] [--left 0] [--right 1] [--rotate 0|90|180|270] [--out 目录]
看不清上下限/指数时：--dpi 500 配合 --top/--bottom 裁一小块放大。扫描件横置时加 --rotate。
依赖: pip install pymupdf pillow
"""
import argparse
import os

import fitz
from PIL import Image

from common import in_work, load_config

cfg = load_config()
ap = argparse.ArgumentParser()
ap.add_argument("book")
ap.add_argument("page", type=int)
ap.add_argument("--dpi", type=int, default=200)
for k, v in (("top", 0.0), ("bottom", 1.0), ("left", 0.0), ("right", 1.0)):
    ap.add_argument("--" + k, type=float, default=v)
ap.add_argument("--rotate", type=int, default=0)
ap.add_argument("--out", default="验算/页面")
a = ap.parse_args()

book = cfg["books"][a.book]
pg = fitz.open(in_work(cfg, book["pdf"]))[a.page + int(book["offset"])]
pix = pg.get_pixmap(dpi=a.dpi)
im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
if a.rotate:
    im = im.rotate(-a.rotate, expand=True)
w, h = im.size
crop = (a.top, a.bottom, a.left, a.right) != (0.0, 1.0, 0.0, 1.0)
if crop:
    im = im.crop((int(w * a.left), int(h * a.top), int(w * a.right), int(h * a.bottom)))
out_dir = in_work(cfg, a.out)
os.makedirs(out_dir, exist_ok=True)
out = os.path.join(out_dir, f"{a.book}-{a.page}{'-crop' if crop else ''}.png")
im.save(out)
print(out)
