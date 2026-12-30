# 飞书发布

工具：`lark-cli`（飞书官方 CLI）。发布脚本 `scripts/publish.py` 已把下面的做法串起来；手动操作时也照此执行。

## 1. 先出副本，不动原版

- 新建一个对比文件夹（个人云盘，学生不可见），改版全部发到这里，标题加 `【改版】` 前缀。
- 用户确认后再替换知识库里的原版。

## 2. 分段写入（防静默截断）

- **单次写入超过约 6 万字会被飞书静默截断，且不报错**（试点：一篇 15 万字的例题篇只写进去 38/156 题）。
- 做法：按 `<h1>` 切成 ≤6 万字的段，第一段 `docs +create`，其余段 `docs +update --command append`。
- 内容用 `--content @文件名` 传（相对路径、在文件所在目录下执行），不要把长内容拼在命令行里。

## 3. 图片

- 改写稿里图片一律写占位段落 `<p>[[IMG:文件名.png]]</p>`。
- 发布时：`docs +media-insert --file <相对路径>` 把图插到文末，再用 `docs +update --command block_move_after --block-id <占位段落> --src-block-ids <图片块>` 移到占位后面，最后 `block_delete` 删掉占位段落。（lark-cli 1.0.101 起 `+media-insert` 不再支持 `--selection-with-ellipsis`。）
- `--file` 只接受当前目录下的相对路径。
- 整页教材图宽度设 800。
- **复制文档后整篇覆盖会丢图**（`overwrite` 不保留图片），所以不要走"复制再覆盖"，走"新建 + 插图"。
- 断点续传：插图前先看占位后面是否已经是图片块；是的话只删占位，不要重复插。

## 4. 折叠

- XML 写入不支持折叠属性。折叠要在写入后调用 docx 接口：
  `PATCH /open-apis/docx/v1/documents/{doc}/blocks/batch_update`，对标题块发
  `{"block_id": "...", "update_text_style": {"style": {"folded": true}, "fields": [3]}}`，每批 ≤50 个。
- 只折叠标题以「完整过程」「加练」「答案与过程」「思路与答案」开头的标题。
- 读块列表：`GET /open-apis/docx/v1/documents/{doc}/blocks?page_size=500`，有 `has_more` 就翻页。
- Windows 的 Git Bash 会把 `/open-apis/...` 路径改写成本地路径，raw api 调用请在 PowerShell 或 Python 子进程里执行。

## 5. 回读核对（必须）

发布完回读整篇，核对并记录：

- 题目 h2 数 = 本地稿 h2 数
- 图片块数 = 占位数，残留占位 = 0
- `<latex>` 数 = 本地稿
- 折叠标题数 = 预期
- 文档结尾那几行确实存在

任一不一致：删掉重发，不要交付。

## 6. 已知坑汇总

| 坑 | 现象 | 对策 |
|-|-|-|
| 长内容截断 | 文档后半段消失，命令不报错 | 分段写入 + 回读核对 |
| 反斜杠被吃 | `\frac` 变成换页符 + rac，`\right` 变成回车 + ight；该处之后内容全部丢失 | 不用 shell 内联脚本写 LaTeX；用 `scanctl.py` 和 `lint.py` 查控制字符 |
| 图片被折叠 | 整页图落在上一题「完整过程」折叠区里 | 图前加 `<h3>原书第 N 页</h3>`；`foldcheck.py` |
| 覆盖丢图 | 复制文档后 overwrite，图片全没 | 新建 + 插图 |
| 网络中断 | 插图/读块中途报连接重置 | 读操作自动重试；脚本支持 `--doc` 断点续传 |
