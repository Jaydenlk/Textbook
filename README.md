# Textbook

把教材知识转化成"零基础大一学生能自学"的复习文档的方法论与工具，沉淀为可复用的 skill：**一个基座 + 多个科目模块**。

| 模块 | 用于 | 已落地 |
|-|-|-|
| `study-doc-baseline` 基座 | 所有科目共用：读者定位、分层折叠、思路清单原则、配图、验算审核、飞书发布、工具脚本 | — |
| `study-doc-science` 理科 | 数学、物理等重推导和计算的课程 | 高等数学·不定积分（4 篇，约 360 题全部验算） |
| `study-doc-programming` 程序 | Python 等编程课 | Python·程序认知入门 + 循环（3 篇，86 题全部运行验算） |
| `study-doc-chemistry` 化学 / 化工 | 波谱分析、化工原理、物理化学等 | 波谱分析（全套）、化工原理（5 章）；物理化学进行中 |
| `study-doc-finance` 金融 | 交易等技能导向的课 | TTT 趋势交易（全套） |
| 文科等 | 后续迭代 | — |

## 核心思路

读者是这个领域的零基础、定力有限、时间少，所以：

1. **主线短、加练折叠**：主线只有"画面 → 为什么 → 方法 → 例题的思路和答案 → 小自测"；完整过程、加练、课本对照默认折叠。
2. **用图降低认知成本**：抽象概念先给一张图和一个日常比喻。比喻图可由 AI 生成（图中不放文字），需要精确的技术图用代码画。
3. **每道题按同一份思路清单逐条对**：做多了形成条件反射；再用不标方法的混合练习练"选方法"。理科按知识块建清单，程序按题型建清单。
4. **准确是底线**：每题验算（理科符号计算、程序直接运行），题目对原始页面核对，"答案有误"必须有证据。

## 目录

```
skills/
├── study-doc-baseline/            # 基座（先读）
│   ├── SKILL.md                   # 工作流程、禁止事项、科目模块索引
│   ├── references/
│   │   ├── writing-spec.md        # 通用写作规范
│   │   ├── images.md              # 配图：何时配、谁来画、配图说明、检查
│   │   ├── accuracy.md            # 通用准确性原则
│   │   ├── review-checklist.md    # 自检 / 复审清单
│   │   ├── publishing-feishu.md   # 飞书发布要点
│   │   └── lessons.md             # 通用踩坑记录
│   ├── templates/说明.md
│   └── scripts/                   # 拆分、检查、页面渲染、拼装、混合练习、发布
├── study-doc-science/             # 理科模块
│   ├── SKILL.md
│   ├── references/                # 思路清单设计、数学写作、sympy 验算、数学踩坑
│   └── templates/                 # 数学例题、概念篇、混合练习
├── study-doc-chemistry/           # 化学 / 化工模块：SKILL.md + references + cases（每门课一个案例）
├── study-doc-finance/             # 金融模块：同上，另有图表和计算脚本
└── study-doc-programming/         # 程序模块
    ├── SKILL.md
    ├── references/                # 程序写作规范（三步走/单词本/题型清单）、运行验算、程序踩坑
    └── templates/                 # 认知入门四件套、四种题型例题
```

## 使用（给执行者，如 Grok bot）

1. 先读 `skills/study-doc-baseline/SKILL.md`，再读对应科目模块的 `SKILL.md`，按基座的"工作流程"执行。
2. 新知识块的思路清单先出草案，**经用户确认后**再写；先做试点，审过再铺开。
3. 脚本：

```bash
pip install sympy pymupdf pillow
cp skills/study-doc-baseline/scripts/config.example.json skills/study-doc-baseline/scripts/config.json   # 填写本地路径与飞书配置
cd skills/study-doc-baseline/scripts
python split.py 原文/*.xml --out ../../../work/分块           # 拆分原文
python page.py A 213 --dpi 500 --top 0.6 --bottom 0.75         # 放大核对教材题干
python lint.py 改版.xml 原文分块.xml 验算.csv                  # 结构检查
python foldcheck.py 改版.xml                                   # 图片是否被折叠藏住
python scanctl.py 改版目录                                     # 反斜杠被吃掉的痕迹
python mix.py picks.json --out 混合练习.xml                    # 生成混合练习
python assemble.py --tip --title-prefix 【改版】 --out 整篇.xml 开头.xml 块1.xml ... 混合练习.xml
python publish.py 整篇.xml                                     # 发布 + 回读核对
```

配置文件也可以用环境变量 `TEXTBOOK_CONFIG` 指定。`lark-cli` 是飞书官方命令行工具，需要事先登录授权。

## 不在仓库里的东西

本仓库公开，因此**不包含**：教材扫描件及其渲染图（版权）、老师题库原题、飞书文档链接与账号配置（`config.json` 已在 `.gitignore`）、具体学校与组织信息、学生文档成稿。
