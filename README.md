# Textbook

把教材知识转化成"零基础大一学生能自学"的复习文档的方法论与工具，沉淀为可复用的 skill。

- 首个落地课程：高等数学（不定积分 4 篇已按本规范完成试点，约 360 道题全部验算）。
- 下一步：用 Python 课程验证方法的可迁移性，再推广到其他课程。

## 核心思路

读者学不懂、定力有限、时间少，所以：

1. **主线短、加练折叠**：主线只有"画面 → 为什么 → 方法 → 例题的思路和答案 → 小自测"；完整过程、加练、课本对照默认折叠。
2. **每道题按同一份思路清单逐条对**：做多了形成条件反射，遇到新题自动匹配方法；再用不标方法的混合练习练"选方法"。
3. **准确是底线**：每题符号计算验算，题干对原书放大核对，"书后答案有误"必须有证据。

## 目录

```
skills/textbook-study-doc/
├── SKILL.md                    # 入口：适用场景、工作流程、禁止事项
├── references/
│   ├── writing-spec.md         # 写作规范（结构、例题模板、折叠、排版公式）
│   ├── checklist-design.md     # 思路清单设计方法 + 高数各块清单（不定积分已定稿，其余为草案）
│   ├── accuracy.md             # 验算、题干核对、书后争议处理
│   ├── review-checklist.md     # 交付自检 / 复审抽检清单
│   ├── publishing-feishu.md    # 飞书发布：折叠、分段写入、图片、回读核对
│   └── lessons.md              # 试点中真实出过的错与对策
├── templates/                  # 例题、概念篇、混合练习、说明文档模板
└── scripts/                    # 拆分、检查、教材页渲染、拼装、混合练习、发布
```

## 使用（给执行者，如 Grok bot）

1. 读 `skills/textbook-study-doc/SKILL.md`，按其中"工作流程"执行；改写前必读 `references/writing-spec.md` 和 `references/checklist-design.md`。
2. 新知识块的思路清单先出草案，**经用户确认后**再写。
3. 脚本：

```bash
pip install sympy pymupdf pillow
cp skills/textbook-study-doc/scripts/config.example.json skills/textbook-study-doc/scripts/config.json   # 填写本地路径与飞书配置
cd skills/textbook-study-doc/scripts
python split.py 原文/*.xml --out ../../../work/分块           # 拆分原文
python page.py A 213 --dpi 500 --top 0.6 --bottom 0.75         # 放大核对教材题干
python lint.py 改版.xml 原文分块.xml 验算.csv                  # 结构检查
python foldcheck.py 改版.xml                                   # 图片是否被折叠藏住
python scanctl.py 改版目录                                     # 反斜杠被吃掉的痕迹
python mix.py picks.json --out 混合练习.xml                    # 生成混合练习
python assemble.py --tip --title-prefix 【改版】 --out 整篇.xml 开头.xml 块1.xml ... 混合练习.xml
python publish.py 整篇.xml                                     # 发布 + 回读核对
```

`lark-cli` 是飞书官方命令行工具，需要事先登录授权。

## 不在仓库里的东西

本仓库公开，因此**不包含**：教材扫描件及其渲染图（版权）、飞书文档链接与账号配置（`config.json` 已在 `.gitignore`）、具体学校与组织信息、学生文档成稿。
