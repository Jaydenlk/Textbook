"""发布一篇改版 XML 到飞书：分段创建/追加 → 插回图片 → 折叠指定标题 → 回读核对。
用法: python publish.py <整篇.xml> [--doc 已有文档ID(断点续传，跳过创建)]
配置见 config.json：lark_cli、profile、folder_token、img_dir、captions_file、fold_prefixes 等。
注意：Windows Git Bash 会改写 /open-apis 路径，本脚本用子进程直接调用，不经过 shell。
"""
import json
import os
import re
import subprocess
import sys
import time

from common import in_work, load_config, read_text

CFG = load_config()
HEADING_TYPES = {3: "heading1", 4: "heading2", 5: "heading3", 6: "heading4", 7: "heading5"}
IMAGE_BLOCK, TEXT_BLOCK, PAGE_BLOCK = 27, 2, 1


def _cli(*args, cwd=None):
    cmd = list(CFG.get("lark_cli", ["lark-cli"]))
    if CFG.get("profile"):
        cmd += ["--profile", CFG["profile"]]
    r = subprocess.run(cmd + list(args), capture_output=True, text=True, encoding="utf-8", cwd=cwd)
    out = r.stdout.strip()
    try:
        d = json.loads(out[out.index("{"):]) if "{" in out else {}
    except ValueError:
        d = {}
    if not d.get("ok", False):
        raise RuntimeError(f"lark-cli failed: {args[:4]}\n{out[-800:]}\n{r.stderr[-800:]}")
    return d


def cli(*args, cwd=None):
    tries = 4 if args[:2] == ("api", "GET") else 1  # 只对读操作自动重试，写操作重试可能重复插入
    for k in range(tries):
        try:
            return _cli(*args, cwd=cwd)
        except RuntimeError:
            if k == tries - 1:
                raise
            time.sleep(3 * (k + 1))


def text_of(block, key):
    return "".join(e.get("text_run", {}).get("content", "") for e in (block.get(key) or {}).get("elements", []))


def all_blocks(doc):
    items, token = [], None
    while True:
        params = {"page_size": 500}
        if token:
            params["page_token"] = token
        d = cli("api", "GET", f"/open-apis/docx/v1/documents/{doc}/blocks", "--as", "user",
                "--params", json.dumps(params))
        items += d["data"].get("items", [])
        if not d["data"].get("has_more"):
            return items
        token = d["data"]["page_token"]


def create_chunked(xml, workdir):
    parts, cur = [], ""
    for seg in re.split(r"(?=<h1>)", xml):
        if cur and len(cur) + len(seg) > CFG.get("max_chunk_chars", 60000):
            parts.append(cur)
            cur = ""
        cur += seg
    parts.append(cur)
    tmp = os.path.join(workdir, "_publish_part.xml")
    doc = None
    try:
        for i, part in enumerate(parts):
            open(tmp, "w", encoding="utf-8", newline="").write(part)
            if i == 0:
                d = cli("docs", "+create", "--as", "user", "--parent-token", CFG["folder_token"],
                        "--content", "@_publish_part.xml", cwd=workdir)
                doc = d["data"]["document"]["document_id"]
                print("created", doc, d["data"]["document"]["url"], "parts", len(parts))
            else:
                cli("docs", "+update", "--as", "user", "--doc", doc, "--command", "append",
                    "--content", "@_publish_part.xml", cwd=workdir)
                print("appended part", i + 1)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return doc


def insert_images(doc, imgs):
    caps_path = in_work(CFG, CFG.get("captions_file", "分块/图片说明.json"))
    caps = json.load(open(caps_path, encoding="utf-8")) if os.path.exists(caps_path) else {}
    img_dir = CFG.get("img_dir", "图片")
    for name in imgs:
        ph = f"[[IMG:{name}]]"
        blocks = all_blocks(doc)
        byid = {b["block_id"]: b for b in blocks}
        kids = next(b for b in blocks if b["block_type"] == PAGE_BLOCK).get("children", [])
        ph_ids = [c for c in kids if byid[c]["block_type"] == TEXT_BLOCK and text_of(byid[c], "text").strip() == ph]
        if not ph_ids:
            print("img", name, "already done")
            continue
        k = kids.index(ph_ids[0])
        already = k + 1 < len(kids) and byid[kids[k + 1]]["block_type"] == IMAGE_BLOCK
        if not already:
            width = ["--width", str(CFG.get("book_image_width", 800))] if "book" in name else []
            r = cli("docs", "+media-insert", "--as", "user", "--doc", doc, "--file", f"{img_dir}/{name}",
                    "--align", "center", "--caption", caps.get(name, ""), *width, cwd=CFG["work_dir"]) or {}
            bid = (r.get("data") or {}).get("block_id") or next(
                b["block_id"] for b in reversed(all_blocks(doc)) if b["block_type"] == IMAGE_BLOCK)
            cli("docs", "+update", "--as", "user", "--doc", doc, "--command", "block_move_after",
                "--block-id", ph_ids[0], "--src-block-ids", bid)
        for bid in ph_ids:
            cli("docs", "+update", "--as", "user", "--doc", doc, "--command", "block_delete", "--block-id", bid)
        print("img", name, "ok" + (" (only removed placeholder)" if already else ""))


def fold(doc):
    prefixes = tuple(CFG.get("fold_prefixes", ["完整过程", "加练", "答案与过程", "思路与答案"]))
    reqs = [{"block_id": b["block_id"], "update_text_style": {"style": {"folded": True}, "fields": [3]}}
            for b in all_blocks(doc) if b["block_type"] in HEADING_TYPES
            and text_of(b, HEADING_TYPES[b["block_type"]]).strip().startswith(prefixes)]
    for i in range(0, len(reqs), 50):
        cli("api", "PATCH", f"/open-apis/docx/v1/documents/{doc}/blocks/batch_update", "--as", "user",
            "--data", json.dumps({"requests": reqs[i:i + 50]}, ensure_ascii=False))
    print("folded", len(reqs))
    return len(reqs)


def verify(doc, xml, imgs, fold_expected):
    blocks = all_blocks(doc)
    fetched = cli("docs", "+fetch", "--as", "user", "--doc", doc)["data"]["document"]["content"]
    rep = {
        "doc": doc,
        "h2": sum(1 for b in blocks if b["block_type"] == 4), "h2_in_xml": xml.count("<h2>"),
        "img": sum(1 for b in blocks if b["block_type"] == IMAGE_BLOCK), "img_in_xml": len(imgs),
        "latex": fetched.count("<latex>"), "latex_in_xml": xml.count("<latex>"),
        "folded": sum(1 for b in blocks if b["block_type"] in HEADING_TYPES
                      and (b[HEADING_TYPES[b["block_type"]]].get("style") or {}).get("folded")),
        "fold_expected": fold_expected,
        "placeholders_left": sum(1 for b in blocks if b["block_type"] == TEXT_BLOCK and "[[IMG:" in text_of(b, "text")),
    }
    ok = (rep["h2"] == rep["h2_in_xml"] and rep["img"] == rep["img_in_xml"] and rep["latex"] == rep["latex_in_xml"]
          and rep["folded"] == rep["fold_expected"] and rep["placeholders_left"] == 0)
    rep["ALL_MATCH"] = ok
    print(json.dumps(rep, ensure_ascii=False))
    if not ok:
        sys.exit("回读核对不一致：不要交付，检查后删掉重发。")


def main():
    path = os.path.abspath(sys.argv[1])
    xml = read_text(path)
    if re.search("[\x00-\x08\x0b\x0c\x0e-\x1f]", xml) or re.search("\r(?!\n)", xml):
        sys.exit("XML 含控制字符/孤立回车（LaTeX 反斜杠被吃掉），先修复再发布。")
    imgs = re.findall(r"\[\[IMG:([^\]]+)\]\]", xml)
    doc = sys.argv[sys.argv.index("--doc") + 1] if "--doc" in sys.argv else create_chunked(xml, os.path.dirname(path))
    insert_images(doc, imgs)
    n = fold(doc)
    verify(doc, xml, imgs, n)


if __name__ == "__main__":
    main()
