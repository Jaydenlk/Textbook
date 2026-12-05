"""读取 config.json（与本脚本同目录，或环境变量 TEXTBOOK_CONFIG 指定）。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def load_config():
    path = os.environ.get("TEXTBOOK_CONFIG") or os.path.join(HERE, "config.json")
    if not os.path.exists(path):
        sys.exit(f"找不到配置文件 {path}：请复制 config.example.json 为 config.json 并填写。")
    cfg = json.load(open(path, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(path))
    cfg["work_dir"] = os.path.abspath(os.path.join(base, cfg.get("work_dir", ".")))
    return cfg


def in_work(cfg, p):
    return p if os.path.isabs(p) else os.path.join(cfg["work_dir"], p)


def read_text(path):
    """按字节读取并解码，不做换行转换（避免孤立 \\r 被悄悄变成换行）。"""
    return open(path, "rb").read().decode("utf-8")
