## 第 4 版计划

Python 3.9+、fontTools，原生渲染另需 Windows PowerPoint 和 pywin32。先把下方 scripts 改为实际路径。旧命令不加 --v4 仍扫描成 /3。

```text
python -X utf8 scripts/design.py scan source.pptx scan.json --v4
python -X utf8 scripts/fontcheck.py candidates.json
python -X utf8 scripts/design.py preview source.pptx plan.json
python -X utf8 scripts/design.py fix source.pptx plan.json out.pptx
python -X utf8 scripts/design.py check source.pptx plan.json out.pptx
python -X utf8 scripts/render.py source.pptx out.pptx review --plan plan.json
python -X utf8 scripts/proof.py source.pptx plan.json out.pptx review
python -X utf8 scripts/audit.py source.pptx out.pptx --plan plan.json --render review/render.json --report audit.json
```

保留 scan 中 source、baseline、format、scene。复制到 plan 后填 scope 整数页码列表、fonts（同下文 /3 经核验的三字面）、mode、styles、pages。以下片段示范可改的字段，假定第 1 页形状 8 的首段是“条件未满足”。hash 用 Python hashlib.sha256(new.encode('utf-8')).hexdigest()，范围用改后字符码点半开区间。

```json
{"mode":"verbatim","scope":[1],"styles":{"main":{"role":"title","weight":"Heavy","size":30,"after":0,"spacing":105,"color":"10374B"}},"pages":{"1":{"message":"条件未满足","order":["8"],"groups":[["8"]],"grants":{"8":["style"]},"edits":{"8":{"box":null,"background":"FFFFFF","paragraphs":{"0":{"old":"条件未满足","new":"条件未满足","style":"main","breaks":[],"spans":[{"start":2,"end":5,"text":"未满足","color":"873F46","weight":"Bold"}],"guards":[],"reason":"保留完整否定","hash":"填实际摘要"}}}},"diagrams":[]}}}
```

- order 列出该页所有修改对象 ID，未列入 edits 的对象保持不动。groups 为要对照的正文模块 ID 数组的数组，相邻模块按阅读顺序排列。按源段落键 8/0/0 将末项用作 paragraphs 索引。只支持普通直接段落、纯色显式字符、已核实背景；复杂混排需先核实原重点映射到 spans。局部授权到段落，spans 控制段内强调，基本样式覆盖获准段落。保留链接、字段、真实符号的段落不要列入编辑。多 run 可统一样式，不跨 run 改写文字。
- geometry 权限允许 box 为 {"rect":[40,40,500,80],"fill":null,"margins":[0,0,0,0]}，单位 pt，边距为左上右下，设置时居中锚定。fill 设色会将普通矩形或圆角矩形改为无边框直角纯色底。继承位置先实测再给出显式坐标。核实 spAutoFit 是否改变实际框，禁止以自动缩字适配。
- equivalent 需逐框显式授予 content 和 style，guards 为必须保留的原文字串列表，至少一项。受保护数字和拉丁标识按序核对。页级可选 transfers 形如 [{"source":"8/2","target":"3/0","text":"指定短句"}]，只用于同页唯一原文短句原样移位，来源与目标用 形状ID/段落序号。保持来源对象其他内容，受限迁移不能牺牲关键条件。不支持自动移至备注或拆页。查看 [图示接口](diagrams.md)。
- preview 输出编辑段落的纯文字顺序。所有路径必须可信，保留原输出和计划。coverage.json 沿用逐字比较，改写稿优先看 mapped.json 和原生回放 proof.json。proof 的 1 也可能是复核提示，检查 errors 与 issues。无渲染器仍做 check，标明未测。对照稿另用计划副本撤去 spans 或 diagrams 后生成，保持完整原文去向。


# 第 3 版计划

Python 3.9+。scan 用标准库。preview、fix、check、proof 和字体检测还需要 fontTools。Windows 版 PowerPoint 导出另需 pywin32。若缺依赖，继续用可用的演示工具操作，逐项列出不能核实的目标。使用可信本地文件，路径相对于工作区，脚本改填技能绝对路径，输出一律取新名字。

```text
python -X utf8 scripts/design.py scan source.pptx initial.json --scene classroom
python -X utf8 scripts/fontcheck.py candidates.json
python -X utf8 scripts/design.py preview source.pptx plan.json
python -X utf8 scripts/design.py fix source.pptx plan.json out.pptx
python -X utf8 scripts/design.py check source.pptx plan.json out.pptx
python -X utf8 scripts/render.py source.pptx out.pptx preview
python -X utf8 scripts/proof.py source.pptx plan.json out.pptx preview --reference target.png
python -X utf8 scripts/audit.py source.pptx out.pptx --settings preview/settings.json --report geometry.json
```

## 计划由执行模型填写

将 initial.json 复制成 plan.json。冻结 format、source、baseline。scene 取 screen/small/classroom/hall。scope 是获准处理的页码列表，从 1 开始。fonts 取 candidates.json 内一个完整主族的值（不含外层族名），含 Heavy、Bold、Regular，每项为 file、name、hash。若需增加 Serif，单独核实该衬线 Regular 的真实名称、文件、SHA-256。不要写入脚本推断出的不确定别名。可在 fontcheck.py 的输出路径后列出实际字体目录。Windows 用户字体目录也要核对。字体文件不随包分发。
 
styles 按同类组件复用，选真实字重。下列是仅有一个标题和一段锁定正文时的计划片段，保留扫描基线和 fonts。把例中对象号换成实际形状 ID。
 
```json
{
  "scope": [1],
  "styles": {
    "heading": {"component":"title","weight":"Heavy","size":32,"color":"FFFFFF","reason":"提高标题与解释之间的层级差"},
    "detail": {"component":"body","weight":"Regular","size":16,"color":null,"reason":"保留链接混排"}
  },
  "pages":{"1":{
    "message":"比较两组数据的变化",
    "order":["7","8"],
    "mode":"distance",
    "objects":{
      "7":{"style":"heading","layer":"","priority":"primary","far":true,"locked":false,"breaks":[]},
      "8":{"style":"detail","layer":"","priority":"detail","far":false,"locked":true,"breaks":[]}
    },
    "boxes":{"7":{"rect":[24,6,690,50],"fill":null,"behind":null,"reason":"避开右上角标志"}},
    "art":null
  }}
}
```

- 每个 scope 页以字符串页码作键。message 写唯一主旨。order 按阅读顺序列该页所有非空可扫描文本形状 ID，含锁定项，每个只出现一次。objects 键对应 baseline.pages 内 paragraphs 键的第一段。layer 仅录可见的业务层名，priority 用 primary、anchor、detail、note。far 为必须远读。标题和结论明确标为 title 和 conclusion，不能用业务编号代替。distance 严格按场景下限，reference 优先匹配明确样页，仍报告未达下限对象。未指定样页时不为缩字切换模式。
- 只有锁定之外的普通独立文本形状会按组改字面、字号与明确指定的颜色。color 为 null 保留颜色。breaks 是单一普通 run 内的 Unicode 码点断点，例 [14] 表示前 14 个字符后插入软换行。保持标点、数字、单位及专名。已有软换行、混排、字段、公式、表格、组内对象、复杂继承与自动适应需逐项判断，风险对象先锁定。可用编辑器或 [兼容流程](compatibility.md) 处理安全的局部片段，不能以重扫覆盖原稿。
- boxes 是可选改动白名单。rect 为 [左,上,宽,高] 单位 pt，fill 是直接纯色六位 RGB。无修改用 null。behind 为希望置于其后的参照对象 ID，将无字背景放到该对象之前绘制。调整层叠要复查遮挡和交互。
- art 默认 null。支持每页附加一张经授权 PNG，例 `{"file":"sample.png","hash":"实际SHA256","rect":[500,80,180,250],"crop":[0,0,360,500],"description":"用户提供的示意" }`。crop 是原图像素左右范围 [左,上,右,下]。原生裁剪会嵌入完整源图，先确保隐藏部分可随文件交付。不可整页栅格化。其他图片类型和多图使用编辑器处理。
- 计划只允许可信工作区文件。verify 通过同一原稿和计划回放，额外保存也可能引发 XML 差异。由编辑工具外部处理时，保留原稿、布局副本和输出各自哈希及明确授权差异。辅助核对原稿与最终稿所有页、文字和关系，无法重放的差异独立复核。禁止把副本上的 PASS 当作全流程通过。
- render 保存逐行文字及宽度、字体报告、原图和缩略图。coverage.json 单列缺失、变化、软换行和覆盖率。用 coverage3.py render.json new.json 可复查历史记录。proof 校对原稿及计划重放、渲染指纹和有效文字，输出 proof.json 和可切换灰度、缩略图的 compare.html。无参考时省略 --reference。audit 另查对象边界、图片和对齐组，按 [验收方法](review.md) 设置目标。0 仅表示本命令无错误，1 为差异或需复核，2 为输入、环境或执行错误。仍需实际查看并逐一排除警报。

合并检查可运行 python scripts/audit.py source.pptx final.pptx --settings review/settings.json --plan plan.json --render review/render.json --report audit.json 。protected 核对授权回放，targets 记录指定对象边界，reading 列出阅读检查。groups 按页和样式汇总最长行估算终点、剩余内宽、基线间距近似值和中心偏差。仅在同一列左对齐的情况下直接比较终点。段落缩进、软换行标记和字体替代可能影响估算，结合预览核实。
