# 参考构图 /5

适用于经允许重建的普通文本与线描页。需要 Python 3.9+、fontTools，原生验收用 Windows PowerPoint、pywin32、Pillow。仅操作可信文件副本。源稿、指定样页、获准文字分别存放。

## 先整理输入

先读原文，标出唯一主判断、条件、三步有向关系、两组清单的父级与行、来源和备注。不能证实方向时退回 /4。对参考稿量取流程带高占全页比例、净左栏占比，二者分别作为 reference.flow 与 reference.left。先比较同宽与偏宽的下栏。若有黄金比例偏好可加入 0.382，具体由内容决定。仅近读稿可保留较小细节，字号不足时不强行压缩。确认原生组、标题占位符转普通文字和旧图形替换均获授权。含锁定元素、链接、动画、图片、图表、品牌图层或交互时不用整页重建。

## 命令

以下路径从 scripts 目录执行。输出文件和目录使用新名字。

    python design.py scan in.pptx scan.json --v5
    python fontcheck.py candidates.json
    python plan5.py in.pptx draft.json plan.json
    python design.py preview in.pptx plan.json
    python design.py fix in.pptx plan.json out.pptx
    python design.py check in.pptx plan.json out.pptx
    python render.py in.pptx out.pptx proof --plan plan.json
    python proof.py in.pptx plan.json out.pptx proof --reference target.png
    python audit.py in.pptx out.pptx --plan plan.json --render proof/render.json --report audit.json

## 从扫描记录编制草案

沿用扫描的指纹、画幅与基准，按 automation.md 填 fonts 和 scope。pages 以页码字符串为键。/5 的每页 q 按下列约定填写，表格尺寸按 960 宽的逻辑画布，实际坐标按页宽缩放。不同宽高比复测下栏和来源。参考开发套件中独立的 draft.json 或直接按 drawing5.draw 的字段编制。不要将本页示例作为其他主题的默认文案。

- kind 取 process，edges 为 [[1,2],[2,3]]。text 以角色名为键，值为字符串或手动断行的字符串数组。必须含角色1至角色3、职责1至职责3、栏头1、栏头2、来源。其他键由标题与行定义。art 是经审核的 SVG 片段，包含三个带 transform 的 g，子项限 path、circle、rect。坐标为各自中心附近的局部坐标，约 220×140，transform 仅用于定位分组。使用 cyan、soft、thin、w 类表示强调、浅色、细线和白底。复杂插画用其他工具处理。
- mode 在计划顶层。layout 要求 mapping 将每个源形状 ID 对应到有序目标键数组。逐形状拼回并核对非空白字符，保留原计划的段落与空白。严格保留所有空白与段落时用 /4 verbatim。supplied 限另行提供且授权的文案。notes 可按阅读顺序列出全部源 ID，将源文字补入备注，仅首张且无既有备注，其他场景保留原备注并另行处理。
- grant.rebuild 须为真，涉及占位符另需 flattenPlaceholders。显式授权备注才加 grant.notes。获得授权后，用 compose5.stamp 对规范化文本字典计算 grant.content，规范化表达式为 {k: ''.join(''.join(v).split()) for k,v in q['text'].items()}。supplied 另用 stamp(q['text']) 存 grant.alternate。摘要与原稿逐项人工核对。摘要校验值记录已确认输入，不能代替授权或语义审查。
- layout.bands 按顺序为带区上界、下界、图标轴 y、图标倍率、节点标题 y、说明 y、栏题线 y、来源 y。axes 为三个等距中心 x，length 为统一线长，optical 为两个光学平移量。heading、caption、headingCol、label 为节点标题、说明、栏题、行标字号。header 每项为 [键,x,y,w,h,字号,字重,六位颜色,对齐]，对齐 l、ctr、r。height 默认为 540。
- columns 两项各有 grid [栏左,宽度,值列左]、ends 各行下界和 rows。可选 titleWidth 与 tag [限定语相对横距,宽度]，后者取 text 的情景限定。每行定义 label 键、可选 color 和 cells，每个值单元为 [键,与值列的横距,相对行中心的上沿,宽,高,字号,字重,颜色]。同栏首值对齐。多行长文额外留出 6 pt。可用 lineBaseline 按行标签键给出原行数。
- 可显式给出 options 数组，提供多套完整 layout。缺省按参考比例、等宽、45%、40%、38.2% 试排。候选全部不合格时调整行高、栏宽与断行再试。计划编译会生成 expected，禁止手改成稿逃避核对。

## 验收

先核授权、来源和计划回放。光学检查针对浅底深色三幅插画，箭头净空不少于 12 逻辑点，左右不均衡率不超过 0.2，中点容差为节距的 2%，纵向 2 点。深底、复杂图或无法分离需人工复查。再看灰度、缩略图、栏标题归属与配对，移动节点后改标签、保存重开。REVIEW 表示仍需人工签收。旧版 coverage 的 ID 对照仅供定位，/5 核对以映射和原生回放为准。