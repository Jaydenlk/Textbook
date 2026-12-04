"""按字节扫描目录下所有 XML，找孤立回车和控制字符（LaTeX 反斜杠被转义吃掉的痕迹）。
用法: python scanctl.py <目录>
"""
import glob
import os
import re
import sys

from common import read_text

bad = 0
for f in sorted(glob.glob(os.path.join(sys.argv[1], "**", "*.xml"), recursive=True)):
    s = read_text(f)
    lone_cr = len(re.findall("\r(?!\n)", s))
    ctrl = len(re.findall("[\x00-\x08\x0b\x0c\x0e-\x1f]", s))
    if lone_cr or ctrl:
        bad += 1
        print(f, "孤立回车:", lone_cr, "控制字符:", ctrl)
print("扫描完成，问题文件数:", bad)
sys.exit(1 if bad else 0)
