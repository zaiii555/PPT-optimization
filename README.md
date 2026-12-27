# PPT optimization

一款面向中文 PowerPoint 的 Codex Skill。它先判断每页要让观众看懂什么，再选择版式，并按观看距离统一字号、字重与间距。适用于课堂汇报、论文答辩和项目提案。

**输入**为待优化的 PPTX，**输出**为保留原稿的可编辑 PPTX 副本。技能调用名为 `$editorial-ppt`。

## 同样是三个要点，为什么要用不同版式？

| 页面内容 | 观众需要看懂什么 | 排版选择 |
| --- | --- | --- |
| 三个方案的覆盖范围与运行时段 | 哪个方案有什么限制 | 按同一组指标逐行对照，突出关键差异 |
| 采集、识别、处置 | 先做什么，下一步做什么 | 沿阅读方向排列步骤，只标出真实的依赖关系 |
| 各时段的监测数据 | 变化从何时开始 | 用统一时间轴展示趋势，标注关键转折，缺失数据留空 |
| 一张风险分布图与两条说明 | 风险集中在哪里 | 地图占主幅，图例和来源紧贴地图，窄栏解释证据与局限 |

这套方法借鉴编辑设计（Editorial Design），用对齐、字号对比和留白组织信息。每个图形和颜色都应帮助观众读出数据、关系或重点。

## 快速开始

1. 在 GitHub 选择 **Code → Download ZIP** 并解压。将其中的 [editorial-ppt](editorial-ppt/) 文件夹完整放入 Codex 的技能目录，例如 `~/.codex/skills/`。确认文件路径为 `~/.codex/skills/editorial-ppt/SKILL.md`。
2. 在能编辑和渲染演示文稿的 Codex 环境中，附上 PPTX。排字脚本需要 Python 3.9 或更高版本，仅使用标准库。仓库不附带字体，请确认放映设备上的字体可用。
3. 输入以下提示词，按实际情况替换场景和限制。

> 使用 $editorial-ppt 优化这份答辩 PPT。最后一排距离屏幕约 5 米。保留原始数据、图表、引用和页数，允许改写标题。逐页检查投影可读性，另存为可编辑的 PPTX，并列出仍需复核的页面。

## 工作流程

1. **场景定标**　根据观看距离选择字号下限，确认颜色、字体和不可修改的内容。
2. **层级映射**　逐页确定主旨和证据，选择构图，按标题、结论、正文、注释和标签划分五级文字。按实际需要使用层级。
3. **间距调整**　对原生文本框和表格段落应用样式。中文标题默认 1.2 倍行高，英文标题 1.0 倍，正文默认 1.7 倍。
4. **检查与修正**　重新打开输出文件核对样式，再渲染检查溢出、遮挡、缺字和图表可读性。

### 默认字号（pt）

| 场景 | 标题 L1 | 结论 L2 | 正文 L3 | 注释 L4 | 标签 L5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 屏幕阅读 | 36 | 22 | 16 | 11 | 9 |
| 小型会议室 | 32 | 22 | 16 | 10 | 9 |
| 教室与中型会议室 | 32 | 24 | 16 | 10 | 9 |
| 大型报告厅 | 44 | 32 | 18 | 11 | 9 |

远处观众必须读到的内容放在 L1 或 L2。全套优先使用一至两个字体家族、一种主色、一种强调色及中性色。可在 [参数配置](editorial-ppt/references/system.json) 中查看预设。

## 自动检查的范围

Codex 结合演示编辑工具完成内容判断和布局调整。[Python 脚本](editorial-ppt/scripts/typography.py) 负责扫描、应用和核对文字样式。它不会自行移动图形或重写文字。单独运行时，先生成计划，再逐页填写任务、主旨、布局与段落层级。

```bash
python editorial-ppt/scripts/typography.py scan layout.pptx plan.json --scene classroom
# 按下方的计划填写说明检查并补全 plan.json，再运行后两条命令
python editorial-ppt/scripts/typography.py fix layout.pptx plan.json styled.pptx
python editorial-ppt/scripts/typography.py check styled.pptx plan.json
```

脚本处理标准 Transitional PPTX，不覆盖已有文件。同一段内不同字色、粗体及字号可能被统一。对于公式、局部警示色、复杂混排和品牌锁定对象，请先检查原稿。脚本通过仅代表可检查的段落符合计划，仍需核对母版、图表标签、图片文字、实际字体和渲染效果。

[执行流程](editorial-ppt/SKILL.md) · [版式决策](editorial-ppt/references/layout.md) · [字体与间距](editorial-ppt/references/typography.md) · [计划填写说明](editorial-ppt/references/automation.md)
