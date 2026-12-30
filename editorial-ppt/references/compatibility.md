# 保版自动化

脚本路径相对技能根目录，实际执行时用脚本绝对路径，在工作区保存文件。Python 3.9+ 标准库，输入为标准 Transitional PPTX。不要在技能目录写项目文件。所有新文件名均须不存在。

```text
python -X utf8 scripts/editorial.py scan original.pptx initial.json --scene classroom
python -X utf8 scripts/editorial.py preview original.pptx approved.json
python -X utf8 scripts/editorial.py fix original.pptx approved.json styled.pptx
python -X utf8 scripts/editorial.py check original.pptx approved.json styled.pptx
```

1. 从只读原稿生成 initial.json。保留初始文件及哈希，复制计划为 approved.json，只编辑 edit。scene 选 screen、small、classroom、hall。baseline 含部件哈希、画幅、页序、对象及组关系、段落和复核提示。扫描角色只是提示。原稿与计划须来自可信工作区，哈希用于检测漂移。
2. scope 填从 1 起的放映页码。changes 只列需改段落，同页同键只出现一次。键按形状 ID / 文本体序号 / 段落序号，照抄 paragraphs 的键和原文。未列对象和属性保持原样。零改动可用空 changes，仍需判断用户目标是否已实现。示例为 edit 字段值。
 
```json
{
  "scene": "classroom",
  "scope": [2],
  "changes": [
    {
      "page": 2, "key": "2/0/0", "text": "项目进展",
      "reason": "标题弱于下方说明", "target": "标题 32 pt 且上下留白均衡",
      "component": "title", "role": "L1", "core": true,
      "background": "FFFFFF", "set": {"size": 32}, "spans": []
    }
  ]
}
```

3. component 取 [组件表](layout.md) 的英文值。语义层级与是否必须远读分开。L1、L2 或 core=true 的字号写入受场景下限约束。未改字号、继承值、字重、行距和真实远读效果仍须复核。background 为实际局部纯色六位 RGB，不确定填 null 并禁止自动改色。程序不改背景。保持主题色继承时不要指定 color。
4. set 仅列目标属性。字符属性包括 size（pt）、color（六位 RGB）、face（已核实的字面，作用于 latin、ea、cs）、bold（布尔）、trackingPt（磅）。段落另支持 linePt、beforePt、afterPt 固定磅值和 align（l、r、ctr、just）。段级字符属性会作用于该段所有普通文字，混排请用 spans，避免覆盖局部语义或合成双重加粗。段落间距按字号与行高计算。自动适应、默认字面和段尾不批改。
5. spans 按 Unicode 码点从零计数，左闭右开，按起点递增且不得相交。软换行计一个换行符，范围不可跨换行。保留空格、原标点，不按 run 编号或首次匹配定位。片段可跨普通 run，片段属性优先。原文“聚焦十二年成果”的示例为 `[{"start":2,"end":5,"text":"十二年","set":{"color":"82386C"}}]`。只改片段时段级 set 为 {}。字段、公式、特殊符号、链接等复杂内容保留并专项处理。
6. preview 核对差异，确认整段操作不会损害强调。fix 从原稿一次生成并重读。check 从原稿重演获准改动，逐部件严格比对，任何额外保存、第三方重新序列化也可能产生差异。退出 0 仅本命令成功，1 表示内容不符，2 表示输入或结构错误。发现差异逐项调查，禁止改原始基准来消除告警。

## 编辑器重排与旧流程

脚本不移动对象、不代替真实样式推断。若先在演示工具中改版，保留原稿及初始记录，另存布局副本，以布局副本生成对应的排字计划。独立对照原稿、授权清单和最终稿，检查重建对象映射、内容及关系。可用原稿空 changes 计划执行 check 列出全部受影响部件，其结果是严格差异线索，须逐项核实并在验收报告中说明。不能以布局副本的通过替代原稿核验。

仅在明确要求兼容旧计划并确认可全段统一时读取 [旧版流程](legacy.md)。旧版 typography.py 的 scan、fix、check 及参数保留。旧流程会覆盖混排，在保版任务中不自动回退。新计划使用独立 format 与 edit 外层。禁止向旧计划追加锁字段冒充新计划。
