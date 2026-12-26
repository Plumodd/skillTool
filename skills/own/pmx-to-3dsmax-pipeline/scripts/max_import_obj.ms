/* mmd2max：走 OBJ + 骨骼/权重数据的轻量装配路径。

   与 max_convert.ms（FBX 路径）的区别：
   Max 2022 的 FBX 导入器处理 555 骨骼 + 12 万面时会卡死，因此这里改为
   导入 OBJ（Max 原生、快速）+ 按 TSV 数据建骨骼 + 手动挂 Skin 权重。
   重活全部在 Python 侧（多进程）完成，Max 只做装配。

   必需全局变量（由生成脚本的头部提供）：
   MMD2MAX_OBJ / MMD2MAX_BONES / MMD2MAX_WEIGHTS / MMD2MAX_VERTS
   MMD2MAX_OUTPUT / MMD2MAX_MODE / MMD2MAX_MAP / MMD2MAX_MARKER / MMD2MAX_LOG

   可靠性约定（针对审查项 P0#3 / P0#6 / P1#18）：
   - 权重文件里的骨骼序号是「全局骨骼序号」，必须经由 globalToSkin 映射成 Skin 局部序号；
   - 任何骨骼加入失败、任何顶点写权重失败、顶点数不一致，都直接抛错，
     由外层 catch 写出 *.error.txt，绝不写出 success 标记；
   - 只有全部步骤 0 失败，才会写出 success 标记。
*/

fn mmd2maxIsQuiet =
(
    local flag = false
    try ( flag = (MMD2MAX_QUIET == true) ) catch ( flag = false )
    flag
)

fn mmd2maxIsInteractive =
(
    local flag = false
    try ( flag = (MMD2MAX_INTERACTIVE == true) ) catch ( flag = false )
    flag
)

/* Max 的 Skin 修改器在大网格 + 数百根骨骼下会卡死，
   因此提供开关：为 false 时只导入网格与骨架，不挂蒙皮。 */
fn mmd2maxSkinEnabled =
(
    local flag = true
    try ( flag = (MMD2MAX_SKIN == true) ) catch ( flag = true )
    flag
)

/* 截图开关：装配完成后额外抓一张「线框视口 + 可见骨骼」的 PNG，
   用于人工核对 Biped 是否贴合模型。默认关闭，避免影响常规装配。 */
fn mmd2maxScreenshotEnabled =
(
    local flag = false
    try ( flag = (MMD2MAX_SHOT == true) ) catch ( flag = false )
    flag
)

fn mmd2maxScreenshot =
(
    local outDir = "C:\\Users\\<USER>\\<SESSION_DIR>\\mmd2max\\outputs\\shots"
    try ( outDir = (MMD2MAX_SHOTDIR as string) ) catch ( outDir = outDir )
    try ( makeDir outDir ) catch ()
    try
    (
        /* 隐藏栅格，避免遮挡内部骨骼 */
        try ( hide (getNodeByName "Grid") ) catch ()

        /* 把所有材质设为线框：mesh 变线框、可透过看到内部 BIP 骨骼，
           骨骼本身是 BoneGeometry/Biped，仍按实体显示，清晰可见 */
        for m in sceneMaterials do ( try ( m.wire = true ) catch () )
        completeRedraw()

        /* 正视图 */
        viewport.setType #view_front
        max zoomextents
        completeRedraw()
        local b1 = gw.getViewportDib()
        if b1 == undefined do ( completeRedraw(); b1 = gw.getViewportDib() )
        if b1 != undefined then
        (
            local f1 = outDir + "\\kerei_front.png"
            try ( save b1 fileName:f1; close b1;
                  mmd2maxLog ("已保存正视图截图：" + f1) ) catch ()
        )
        else mmd2maxLog "正视图抓取失败：gw.getViewportDib() 返回未定义。"

        /* 顶视图 */
        viewport.setType #view_top
        max zoomextents
        completeRedraw()
        local b2 = gw.getViewportDib()
        if b2 == undefined do ( completeRedraw(); b2 = gw.getViewportDib() )
        if b2 != undefined then
        (
            local f2 = outDir + "\\kerei_top.png"
            try ( save b2 fileName:f2; close b2;
                  mmd2maxLog ("已保存顶视图截图：" + f2) ) catch ()
        )
        else mmd2maxLog "顶视图抓取失败：gw.getViewportDib() 返回未定义。"
        true
    )
    catch
    (
        mmd2maxLog ("截图异常：" + (getCurrentException()))
        false
    )
)

fn mmd2maxJsonStr s =
(
    /* 把 Windows 路径里的反斜杠与引号转义，保证 success 标记是合法 JSON */
    local t = s as string
    t = substituteString t "\\" "\\\\"
    t = substituteString t "\"" "\\\""
    t
)

fn mmd2maxLog message =
(
    /* localTime 是系统全局变量，不是函数，绝对不能写成 localTime() */
    local stamp = localTime as string
    local body = message as string
    local text = stamp + "  " + body
    format "[mmd2max] %\n" text
    try
    (
        if MMD2MAX_LOG != undefined and MMD2MAX_LOG != "" do
        (
            local f = openFile MMD2MAX_LOG mode:"a" encoding:#utf8
            if f != undefined do ( format "%\n" text to:f; close f )
        )
    )
    catch ()
)

fn mmd2maxInitLog =
(
    try
    (
        if MMD2MAX_LOG != undefined and MMD2MAX_LOG != "" do
        (
            local f = createFile MMD2MAX_LOG encoding:#utf8
            if f != undefined do
            (
                format "mmd2max OBJ 装配日志\n" to:f
                local ver = "?"
                try ( ver = (maxVersion()) as string ) catch ( ver = maxVersion as string )
                format "3ds Max: %\n" ver to:f
                format "模式: %\n" (try (MMD2MAX_MODE) catch ("?")) to:f
                format "OBJ: %\n" (try (MMD2MAX_OBJ) catch ("?")) to:f
                format "输出: %\n" (try (MMD2MAX_OUTPUT) catch ("?")) to:f
                format "期望顶点数: %\n" (try (MMD2MAX_VERTS) catch ("?")) to:f
                close f
            )
        )
    )
    catch ()
)

fn mmd2maxPrepareScene =
(
    local doReset = true
    if (not (mmd2maxIsQuiet())) and (mmd2maxIsInteractive()) and objects.count > 0 do
    (
        doReset = queryBox "脚本需要重置场景才能导入模型，是否继续？" title:"mmd2max"
    )
    if not doReset do throw "已取消。"
    resetMaxFile #noPrompt
    mmd2maxLog "场景已重置。"
)

/* MaxScript 没有内建 split，这里按单个分隔符切分 */
fn mmd2maxSplit text sep =
(
    local parts = #()
    local current = ""
    for i = 1 to text.count do
    (
        local ch = substring text i 1
        if ch == sep then
        (
            append parts current
            current = ""
        )
        else current = current + ch
    )
    append parts current
    parts
)

fn mmd2maxReadLines path =
(
    local lines = #()
    local f = openFile path encoding:#utf8
    if f == undefined do throw ("无法打开数据文件：" + (path as string))
    while not (eof f) do
    (
        local line = readLine f
        if line != undefined and line != "" do append lines line
    )
    close f
    lines
)

fn mmd2maxImportObj =
(
    mmd2maxLog ("导入 OBJ：" + (MMD2MAX_OBJ as string))
    /* 锁定 OBJ 导入选项（审查项 P1#17）：禁用 Weld，保证顶点数与 Python 侧一致、
       顶点顺序稳定，否则权重按顶点序号写入会错位。FlipZAxis 等坐标轴选项保持
       Max 当前设置，但必须实地验证一次（见脚本末尾的哨兵说明）。 */
    try
    (
        OBJIMP.setWeld false
        OBJIMP.setWeldThreshold 0.0
        mmd2maxLog "已设置 OBJ 导入器：Weld=false（保留顶点数/顺序）。"
    )
    catch ( mmd2maxLog "无法修改 OBJ 导入器选项，沿用 Max 当前设置（请确认未启用 Weld）。" )

    disableSceneRedraw()
    local started = timeStamp()
    local ok = false
    /* catch 表达式内只允许不带参数的 throw，因此先在 catch 里保存异常，
       出 catch 之后再重新抛出。 */
    local caught = undefined
    try ( ok = importFile MMD2MAX_OBJ #noPrompt using:OBJIMP )
    catch ( caught = getCurrentException() )
    enableSceneRedraw()
    if caught != undefined do
    (
        mmd2maxLog ("OBJ 导入抛错：" + caught)
        throw caught
    )
    local elapsed = ((timeStamp() - started) / 1000.0) as string
    mmd2maxLog ("OBJ 导入耗时：" + elapsed + " 秒，场景对象数 " + (objects.count as string))
    if not ok do throw ("OBJ 导入失败（importFile 返回 false）：" + (MMD2MAX_OBJ as string))
    if objects.count == 0 do throw "OBJ 导入后场景为空。"
)

/* 收集所有可蒙皮的网格对象 */
fn mmd2maxMeshes =
(
    local result = #()
    for obj in objects do
    (
        local cls = classOf obj
        if (cls == Editable_Mesh) or (cls == Editable_Poly) do
        (
            append result obj
            continue
        )
        /* 骨骼（BoneGeometry）与 Biped 节点同样满足 canConvertTo Editable_Mesh，
           必须显式排除。本函数在「建骨之后」调用，若不排除会把几百根骨骼/Biped
           节点一起算成网格（实跑踩到：报「产生了 446 个网格对象」而中止）。 */
        if cls == BoneGeometry do continue
        try ( if (classOf obj.controller) == Biped_Control do continue ) catch ()
        if cls == Biped_Object do continue
        if (canConvertTo obj Editable_Mesh) do append result obj
    )
    result
)

/* ================= Biped 混合模式 =================
   人形骨 -> Biped 节点；衣服 / 头发 / 裙摆等附属骨 -> Bone。

   关键设计：boneNodes 的索引语义保持不变（索引 = 全局骨序号），
   只改变「该位置的节点从哪来」。因此 Skin 添加、权重写入、
   globalToSkin 映射等既有逻辑完全不需要修改。 */

fn mmd2maxBipedEnabled =
(
    local flag = false
    try ( flag = (MMD2MAX_MODE == "biped") ) catch ( flag = false )
    flag
)

/* 读 biped_map.tsv，返回 #(行号数组(1-based), Biped节点名数组)。
   注意：映射表以「骨序号」为键而非骨名 —— PMX 骨名是日文，
   按本地代码页解析会乱码，导致 getNodeByName 找不到节点。 */
fn mmd2maxReadBipedMap path =
(
    local rowIds = #()
    local targetNames = #()
    local f = openFile path encoding:#utf8
    if f == undefined do return #(rowIds, targetNames)
    while not eof f do
    (
        local line = readLine f
        if line.count > 0 and line[1] != "#" do
        (
            local parts = filterString line "\t"
            if parts.count >= 2 and parts[2].count > 0 do
            (
                append rowIds ((parts[1] as integer) + 1)
                append targetNames parts[2]
            )
        )
    )
    close f
    #(rowIds, targetNames)
)

fn mmd2maxFigureMode ctrl flag =
(
    /* 探针实测：Max 2022 用 controller.figureMode；该版本 biped.setMode/getMode 不存在。 */
    if (try ( ctrl.figureMode = flag; true ) catch ( false )) do return true
    false
)

/* 创建 Biped 并按 PMX 人形骨位置摆位。
   bipedNodes 为输出数组（长度 = 骨骼行数），命中的位置写入对应 Biped 节点。 */
fn mmd2maxBuildBiped lines rowIds targetNames bipedNodes =
(
    local headPos = undefined
    local footZ = undefined
    local centerPos = undefined
    for k = 1 to rowIds.count do
    (
        local row = rowIds[k]
        if row <= lines.count do
        (
            local p = mmd2maxSplit lines[row] "\t"
            if p.count >= 9 do
            (
                local pos = [(p[4] as float), (p[5] as float), (p[6] as float)]
                local t = targetNames[k]
                if t == "Bip001 Head" do headPos = pos
                if t == "Bip001" do centerPos = pos
                if t == "Bip001 L Foot" or t == "Bip001 R Foot" do
                (
                    if footZ == undefined then footZ = pos.z
                    else footZ = amin footZ pos.z
                )
            )
        )
    )
    if centerPos == undefined do centerPos = [0.0, 0.0, 0.0]
    local height = 160.0
    if headPos != undefined and footZ != undefined do
        height = amax (headPos.z - footZ) 1.0
    /* 身高优先用导入网格的包围盒（含脚底）。
       原先只用「头顶 - 脚踝」，而脚踝高于脚底，导致 Biped 比角色矮一截。 */
    local meshMin = undefined
    local meshMax = undefined
    for obj in objects do
    (
        local cls = classOf obj
        if (cls == Editable_Mesh) or (cls == Editable_Poly) do
        (
            if meshMin == undefined do
            (
                meshMin = obj.min.z
                meshMax = obj.max.z
            )
            meshMin = amin meshMin obj.min.z
            meshMax = amax meshMax obj.max.z
        )
    )
    if meshMin != undefined and meshMax != undefined do
        height = amax (meshMax - meshMin) 1.0
    mmd2maxLog ("Biped 高度：" + (height as string))

    /* 实测朝向：脚尖(Toe0) - 脚踝(Foot) 的水平投影。
       原先硬编码 -90 与模型无关，必然与角色朝向对不上（用户报告「朝向相反」）。 */
    local fwdX = 0.0
    local fwdY = 1.0
    local footP = undefined
    local toeP = undefined
    for k = 1 to rowIds.count do
    (
        local row = rowIds[k]
        if row <= lines.count do
        (
            local pp = mmd2maxSplit lines[row] "\t"
            if pp.count >= 9 do
            (
                local pos = [(pp[4] as float), (pp[5] as float), (pp[6] as float)]
                if targetNames[k] == "Bip001 L Foot" do footP = pos
                if targetNames[k] == "Bip001 L Toe0" do toeP = pos
            )
        )
    )
    if footP != undefined and toeP != undefined do
    (
        local dv = toeP - footP
        local flatLen = sqrt (dv.x * dv.x + dv.y * dv.y)
        if flatLen > 0.0001 do
        (
            fwdX = dv.x / flatLen
            fwdY = dv.y / flatLen
        )
    )
    /* biped.createNew 的 angle 零点方向随 Max 版本/本地化而变：实测本环境
       angle=0 对应 +X（不是想当然的 +Y），按 +Y 推算会整整偏 90 度
       （用户截图：角色朝 +Y 而骨骼朝 -X）。因此不再猜测约定，改为「探针自校正」：
       先建一个 angle=0 的临时 Biped，实测它的真实朝向角，再换算出目标角。 */
    local probeAngle = 0.0
    local probe = undefined
    try
    (
        probe = biped.createNew height 0.0 [0.0, 0.0, 0.0] arms:true neckLinks:1 spineLinks:3 \
            legLinks:3 fingers:5 fingerLinks:3 toes:1 toeLinks:1 trianglePelvis:false
    )
    catch ()
    if probe != undefined do
    (
        local plf = getNodeByName (probe.name + " L Foot") exact:true
        local prf = getNodeByName (probe.name + " R Foot") exact:true
        if plf != undefined and prf != undefined do
        (
            local lp = plf.transform.translationpart
            local rp = prf.transform.translationpart
            local leftV = lp - rp
            /* forward = left × up（up=+Z）；(a,b,0)×(0,0,1) = (b,-a,0) */
            probeAngle = atan2 (-leftV.x) leftV.y
        )
        delete probe
    )
    local wantAngle = atan2 fwdY fwdX
    local facing = wantAngle - probeAngle
    local facingMsg = "实测朝向=(" + (fwdX as string) + "," + (fwdY as string) + ")"
    facingMsg = facingMsg + " 目标角=" + (wantAngle as string)
    facingMsg = facingMsg + " 探针基准角(angle=0 时)=" + (probeAngle as string)
    facingMsg = facingMsg + " 采用 facing=" + (facing as string)
    mmd2maxLog facingMsg

    local root = undefined
    try
    (
        root = biped.createNew height facing centerPos arms:true neckLinks:1 spineLinks:3 \
            legLinks:3 fingers:5 fingerLinks:3 toes:1 toeLinks:1 trianglePelvis:false
    )
    catch ( mmd2maxLog ("biped.createNew 抛错：" + (getCurrentException())) )
    if root == undefined do throw "创建 Biped 失败：请确认 3ds Max 的 Biped（Character Studio）可用。"
    local angleMsg = "已创建 Biped：" + root.name
    angleMsg = angleMsg + "，采用角度=" + (facing as string)
    mmd2maxLog angleMsg
    /* 诊断：输出 Biped 初始左右脚位置，用于核对 facing 约定与左右是否匹配。
       Biped 若朝向 +Y，其 L Foot 应落在 -X 一侧。 */
    local diagL = getNodeByName (root.name + " L Foot") exact:true
    local diagR = getNodeByName (root.name + " R Foot") exact:true
    if diagL != undefined and diagR != undefined do
    (
        /* Biped 节点没有 .pos 属性，必须从 transform 取平移分量 */
        local lp = diagL.transform.translationpart
        local rp = diagR.transform.translationpart
        local dmsg = "Biped 初始: L Foot=" + (lp as string)
        dmsg = dmsg + " R Foot=" + (rp as string)
        mmd2maxLog dmsg
    )
    if footP != undefined do
    (
        local cmsg = "角色侧: L Foot 目标位置=" + (footP as string)
        mmd2maxLog cmsg
    )

    local figOk = mmd2maxFigureMode root.controller true
    mmd2maxLog ("进入 Figure 模式：" + (figOk as string))

    /* 先看核心链（父->子顺序），再摆手指等其余节点 */
    local ordered = #("Bip001", "Bip001 Pelvis", "Bip001 Spine", "Bip001 Spine1", \
        "Bip001 Spine2", "Bip001 Neck", "Bip001 Head", "Bip001 L Clavicle", \
        "Bip001 L UpperArm", "Bip001 L Forearm", "Bip001 L Hand", \
        "Bip001 R Clavicle", "Bip001 R UpperArm", "Bip001 R Forearm", "Bip001 R Hand", \
        "Bip001 L Thigh", "Bip001 L Calf", "Bip001 L Foot", "Bip001 L Toe0", \
        "Bip001 R Thigh", "Bip001 R Calf", "Bip001 R Foot", "Bip001 R Toe0")
    local placed = 0
    local poseFailed = 0
    local poseMissing = 0
    local passList = #(ordered)
    local rest = #()
    for k = 1 to targetNames.count do
        if findItem ordered targetNames[k] == 0 do append rest targetNames[k]
    append passList rest

    for nameList in passList do
    (
        for targetName in nameList do
        (
            local srcIdx = findItem targetNames targetName
            if srcIdx > 0 do
            (
                local row = rowIds[srcIdx]
                if row <= lines.count do
                (
                    local p = mmd2maxSplit lines[row] "\t"
                    if p.count >= 9 do
                    (
                        local pos = [(p[4] as float), (p[5] as float), (p[6] as float)]
                        local actual = root.name + (substring targetName 7 -1)
                        local node = getNodeByName actual exact:true
                        if node != undefined then
                        (
                            try ( biped.setTransform node #pos pos false; placed += 1 ) \
                            catch ( poseFailed += 1; \
                                    if poseFailed <= 5 do mmd2maxLog ("  摆位失败: " + actual) )
                        )
                        else
                        (
                            poseMissing += 1
                            if poseMissing <= 5 do mmd2maxLog ("  Biped 缺少节点: " + actual)
                        )
                    )
                )
            )
        )
    )
    local poseMsg = "Biped 摆位: 成功=" + (placed as string)
    poseMsg = poseMsg + " 失败=" + (poseFailed as string)
    poseMsg = poseMsg + " 节点缺失=" + (poseMissing as string)
    mmd2maxLog poseMsg
    mmd2maxFigureMode root.controller false

    /* 摆位校验：对比关键关节「实际位置 vs PMX 目标位置」。
       偏差接近 0 说明摆位生效；若某段偏差很大，说明 Biped 内部比例
       把它拉回了默认位置，需要按段缩放骨骼。 */
    for targetName in #("Bip001 Head", "Bip001 Neck", "Bip001 Spine2", \
        "Bip001 L Hand", "Bip001 R Hand", "Bip001 L Foot", "Bip001 R Foot") do
    (
        local srcIdx = findItem targetNames targetName
        if srcIdx > 0 do
        (
            local row = rowIds[srcIdx]
            if row <= lines.count do
            (
                local p = mmd2maxSplit lines[row] "\t"
                if p.count >= 9 do
                (
                    local want = [(p[4] as float), (p[5] as float), (p[6] as float)]
                    local actual = root.name + (substring targetName 7 -1)
                    local node = getNodeByName actual exact:true
                    if node != undefined do
                    (
                        local got = node.transform.translationpart
                        local dd = distance got want
                        local vmsg = "  校验 " + targetName + " 目标=" + (want as string)
                        vmsg = vmsg + " 实际=" + (got as string)
                        vmsg = vmsg + " 偏差=" + (dd as string)
                        mmd2maxLog vmsg
                    )
                )
            )
        )
    )

    /* 把 Biped 节点写回 boneNodes 的对应位置 */
    for k = 1 to targetNames.count do
    (
        local row = rowIds[k]
        local actual = root.name + (substring targetNames[k] 7 -1)
        local node = getNodeByName actual exact:true
        if node != undefined and row <= bipedNodes.count do bipedNodes[row] = node
    )
    root
)

fn mmd2maxCreateBones =
(
    local lines = mmd2maxReadLines MMD2MAX_BONES
    mmd2maxLog ("读取骨骼数：" + (lines.count as string))
    /* biped 模式：先创建 Biped，人形骨的位置预留给 Biped 节点 */
    local bipedNodes = #()
    local bipedRoot = undefined
    if mmd2maxBipedEnabled() do
    (
        for i = 1 to lines.count do append bipedNodes undefined
        local mapData = mmd2maxReadBipedMap MMD2MAX_MAP
        local rowIds = mapData[1]
        local targetNames = mapData[2]
        mmd2maxLog ("Biped 映射条目：" + (rowIds.count as string))
        if rowIds.count == 0 do throw "biped 模式需要 biped_map.tsv，但未读到有效映射条目。"
        bipedRoot = mmd2maxBuildBiped lines rowIds targetNames bipedNodes
    )

    local nodes = #()
    disableSceneRedraw()
    for line in lines do
    (
        local p = mmd2maxSplit line "\t"
        if p.count >= 9 do
        (
            local rowId = nodes.count + 1
            local existing = undefined
            if bipedNodes.count >= rowId do existing = bipedNodes[rowId]
            if existing != undefined then
            (
                /* 人形骨：直接复用 Biped 节点，不新建 Bone */
                append nodes existing
            )
            else
            (
                local head = [(p[4] as float), (p[5] as float), (p[6] as float)]
                local tail = [(p[7] as float), (p[8] as float), (p[9] as float)]
                local dir = tail - head
                local len = length dir
                if len < 0.0001 do
                (
                    dir = [0.0, 0.0, 0.001]
                    len = 0.001
                )
                /* 审查项 P1#21：BoneSys.createBone 第三参数是骨骼局部 Z 轴，
                   骨骼方向是局部 X 轴；不能把同一个方向向量同时当 X 和 Z，
                   否则 Max 会替你正交化，导致骨骼 roll 不稳。
                   这里取与骨骼方向垂直的参考向量做叉乘，得到真正垂直的局部 Z。 */
                local xaxis = normalize dir
                local ref = [0.0, 0.0, 1.0]
                if abs (dot xaxis ref) > 0.99 do ref = [0.0, 1.0, 0.0]
                local zaxis = normalize (cross xaxis ref)
                local bone = BoneSys.createBone head (head + xaxis * len) zaxis
                /* 不显式设置的话，Max 的骨骼显示尺寸会取默认值，
                   短骨骼会显示为巨大的锥体。按骨长比例设置宽高。 */
                local thickness = len * 0.2
                if thickness < 0.001 do thickness = 0.001
                try
                (
                    bone.width = thickness
                    bone.height = thickness
                    bone.taper = 90
                )
                catch ()
                append nodes bone
            )
        )
    )
    /* 第二遍设置名称与父级。
       注意：Biped 节点既不能改名也不能改父级（会破坏 Biped 系统的内部结构），
       因此只对 BoneGeometry 执行；人形骨保持 Biped 原始名称与层级。 */
    for i = 1 to nodes.count do
    (
        local p = mmd2maxSplit lines[i] "\t"
        if p.count >= 9 do
        (
            if (classOf nodes[i]) != BoneGeometry do continue
            local boneName = p[2]
            try ( nodes[i].name = boneName ) catch ( nodes[i].name = ("mmdbone" + (i as string)) )
            local parentIndex = p[3] as integer
            if parentIndex >= 0 and parentIndex < nodes.count then
            (
                /* 关键：Max 里设置 .parent 后，物体的变换会被当成「相对父级」重新解释，
                   世界位置会变。必须先记下世界变换，链接后再写回去，骨骼才不会飞散。 */
                local worldTM = nodes[i].transform
                try
                (
                    nodes[i].parent = nodes[parentIndex + 1]
                    nodes[i].transform = worldTM
                )
                catch ()
            )
            else if bipedRoot != undefined do
            (
                /* MMD 的根骨（如 全ての親 / 操作中心）在 biped 模式下没有对应
                   Biped 节点（ROOT 语义刻意不映射，避免两个源骨指向 Bip001）。
                   这里统一挂到 Biped 根下，避免它们游离在场景根层级。 */
                local worldTM = nodes[i].transform
                try
                (
                    nodes[i].parent = bipedRoot
                    nodes[i].transform = worldTM
                )
                catch ()
            )
        )
    )
    enableSceneRedraw()
    mmd2maxLog ("已创建骨骼：" + (nodes.count as string))

    /* 诊断：统计附属骨的父级构成，确认「附属骨挂到最近人形骨」确实生效，
       而不是散落在场景根下。 */
    if mmd2maxBipedEnabled() do
    (
        local childOfBiped = 0
        local childOfBone = 0
        local noParent = 0
        for i = 1 to nodes.count do
        (
            if (classOf nodes[i]) != BoneGeometry do continue
            local pr = nodes[i].parent
            if pr == undefined then noParent += 1
            else if (classOf pr) == BoneGeometry then childOfBone += 1
            else childOfBiped += 1
        )
        local statMsg = "附属骨父级统计：挂 Biped=" + (childOfBiped as string)
        statMsg = statMsg + "，挂 Bone=" + (childOfBone as string)
        statMsg = statMsg + "，无父级=" + (noParent as string)
        mmd2maxLog statMsg
    )
    nodes
)

fn mmd2maxApplySkin meshes boneNodes =
(
    if meshes.count == 0 do throw "没有可蒙皮的网格"
    /* 审查项 P1#24：本脚本只处理单一网格对象。OBJ 导入产生多于一个网格说明
       导入设置或模型分组异常，必须显式失败，而不是默认取第一个。 */
    if meshes.count > 1 do
        throw ("OBJ 导入产生了 " + (meshes.count as string) + " 个网格对象，单网格模式不支持；请检查 OBJ/MTL 或改用分块模式。")
    local meshObj = meshes[1]
    mmd2maxLog ("开始挂 Skin，网格=" + meshObj.name + "，骨骼总数=" + (boneNodes.count as string))

    /* 先统一转成 Editable_Mesh，并从网格对象直接取顶点数。
       不要用 skinOps.GetNumberVertices：它在 Skin 尚未初始化/未激活时会返回 0
       （实跑踩到：明明网格名为 default、骨骼也加进去了，却报「顶点数 0」）。
       这样取数同时也真实反映 OBJ 导入是否启用了 Weld（焊点会改变顶点数）。 */
    if (classOf meshObj) != Editable_Mesh do
        meshObj = convertTo meshObj Editable_Mesh
    local meshVertexCount = meshObj.numVerts
    mmd2maxLog ("网格顶点数（取自网格对象）：" + (meshVertexCount as string))

    local skinMod = Skin()
    addModifier meshObj skinMod

    /* 只把「参与蒙皮」的骨骼加进 Skin。第 10 列是标记位（1=参与）。
       把全部 555 根都加进去会让 Max 的 Skin 修改器卡死。 */
    local lines = mmd2maxReadLines MMD2MAX_BONES
    local skinFlags = #()
    local target = 0
    for i = 1 to lines.count do
    (
        local p = mmd2maxSplit lines[i] "\t"
        local flag = 1
        if p.count >= 10 do
        (
            local raw = p[10]
            if raw == "0" do flag = 0
        )
        append skinFlags flag
        if flag == 1 do target += 1
    )
    mmd2maxLog ("加入 Skin 的骨骼数：" + (target as string) + " / 总数 " + (lines.count as string))

    /* 预建 全局骨骼序号 -> Skin 局部序号 的映射（审查项 P0#3 / P1#23）。
       AddBone 按 skinFlags 顺序加入，因此 skinId 即累加计数。
       这样权重写入时 O(1) 查表，且不会把全局索引误当成 Skin 局部索引。 */
    local globalToSkin = #()
    for i = 1 to boneNodes.count do append globalToSkin 0
    local skinId = 0
    for i = 1 to boneNodes.count do
    (
        if skinFlags[i] == 1 do
        (
            skinId += 1
            globalToSkin[i] = skinId
        )
    )

    /* 逐根添加骨骼，但用 update=0 延迟更新，最后统一 forceUpdate（审查项 P1#22）。 */
    disableSceneRedraw()
    local addStart = timeStamp()
    local failedBones = 0
    local failedBoneNames = #()
    for i = 1 to boneNodes.count do
    (
        if skinFlags[i] == 1 do
        (
            local added = false
            try ( skinOps.AddBone skinMod boneNodes[i] 0; added = true ) \
                catch ( failedBones += 1; append failedBoneNames boneNodes[i].name )
            if not added do ( failedBones += 1; append failedBoneNames boneNodes[i].name )
        )
        if (mod i 50) == 0.0 do mmd2maxLog ("已处理骨骼 " + (i as string) + "/" + (boneNodes.count as string))
    )
    try ( skinOps.forceUpdate skinMod ) catch ()
    local addElapsed = ((timeStamp() - addStart) / 1000.0) as string
    local boneTotal = (skinOps.GetNumberBones skinMod) as string
    mmd2maxLog ("添加骨骼耗时：" + addElapsed + " 秒，Skin 内骨骼数 " + boneTotal)
    if failedBones > 0 do
        throw ("有 " + (failedBones as string) + " 根骨骼加入 Skin 失败：" + (failedBoneNames as string))

    /* 写权重前先让 Skin 成为修改器面板的当前对象。
       实跑踩到：第一个顶点（vi=1）ReplaceVertexWeights 失败、其余 5893 个全部正常，
       属于 Skin 修改器尚未进入编辑状态的时序问题。标准做法是先 select 网格再
       modPanel.setCurrentObject。 */
    select meshObj
    modPanel.setCurrentObject skinMod

    /* 读权重并写入 */
    local wlines = mmd2maxReadLines MMD2MAX_WEIGHTS
    mmd2maxLog ("读取权重行数：" + (wlines.count as string))
    -- 顶点数取自网格对象本身（见上方 meshVertexCount），不用 skinOps.GetNumberVertices
    local vertexCount = meshVertexCount
    local expected = 0
    try ( expected = MMD2MAX_VERTS as integer ) catch ( expected = 0 )

    /* 审查项 P1#18：顶点数必须严格一致，否则权重按顶点序号写会整体错位。
       这里直接抛错，而不是只告警。 */
    if expected > 0 and vertexCount != expected do
        throw ("网格顶点数 " + (vertexCount as string) + " 与期望 " + (expected as string) + " 不一致，权重可能错位，已中止。")
    if wlines.count != vertexCount do
        throw ("权重行数 " + (wlines.count as string) + " 与网格顶点数 " + (vertexCount as string) + " 不一致，已中止。")

    local weightStart = timeStamp()
    local applied = 0
    local failedVerts = 0
    for i = 1 to wlines.count do
    (
        local p = mmd2maxSplit wlines[i] "\t"
        if p.count >= 2 do
        (
            local vi = (p[1] as integer) + 1
            if vi >= 1 and vi <= vertexCount do
            (
                local ids = #()
                local weights = #()
                local hadPairs = false
                for j = 2 to p.count do
                (
                    local pair = mmd2maxSplit p[j] ":"
                    if pair.count >= 2 do
                    (
                        hadPairs = true
                        local g = (pair[1] as integer)   -- 0-based 全局骨骼序号
                        local w = pair[2] as float
                        if g >= 0 and g < boneNodes.count and globalToSkin[g + 1] > 0 do
                        (
                            append ids (globalToSkin[g + 1])
                            append weights w
                        )
                    )
                )
                /* 注意：MaxScript 的 if...do 形式不允许带 else；
                   要接 else 必须用 if...then。...else（本次实跑 Syntax error 的修复点）。 */
                if ids.count > 0 then
                (
                    local okWrite = false
                    try ( skinOps.ReplaceVertexWeights skinMod vi ids weights; okWrite = true ) \
                        catch ( failedVerts += 1; \
                                if failedVerts <= 5 do mmd2maxLog ("  写权重失败 vi=" + (vi as string) \
                                    + " ids=" + (ids as string) + " ws=" + (weights as string)) )
                    if okWrite do applied += 1
                )
                else if hadPairs do
                (
                    /* 有权重数据，但没有一根指向参与蒙皮的骨骼：视为失败，不能静默跳过 */
                    failedVerts += 1
                    if failedVerts <= 5 do mmd2maxLog ("  无可蒙皮骨骼 vi=" + (vi as string) \
                        + " 原始对=" + (pairs.count as string))
                )
            )
        )
        if (mod i 10000) == 0.0 do
            mmd2maxLog ("权重进度：" + (i as string) + "/" + (wlines.count as string))
    )
    enableSceneRedraw()
    local weightElapsed = ((timeStamp() - weightStart) / 1000.0) as string
    /* MaxScript 换行即语句结束，不能把 + 放在续行行首（会报 expected <factor>），
       这里改用局部变量分步拼接，保证每行都是完整语句。 */
    local wmsg = "权重写入耗时：" + weightElapsed + " 秒，已写入顶点 " + (applied as string)
    wmsg = wmsg + "，失败顶点 " + (failedVerts as string)
    mmd2maxLog wmsg
    if failedVerts > 0 do
        throw ("有 " + (failedVerts as string) + " 个顶点未能写入有效蒙皮权重，已中止（不写 success 标记）。")
)

fn mmd2maxMain =
(
    mmd2maxInitLog()
    mmd2maxPrepareScene()
    mmd2maxImportObj()
    local boneNodes = mmd2maxCreateBones()
    local meshes = mmd2maxMeshes()
    if mmd2maxSkinEnabled() then
        mmd2maxApplySkin meshes boneNodes
    else
        mmd2maxLog "按 MMD2MAX_SKIN=false 跳过蒙皮（仅网格 + 骨架）。"

    clearSelection()
    for obj in meshes do selectMore obj
    if selection.count > 0 do max zoomext sel

    mmd2maxLog ("保存：" + (MMD2MAX_OUTPUT as string))
    local saveStart = timeStamp()
    saveMaxFile MMD2MAX_OUTPUT useFileDialog:false quiet:true
    local saveElapsed = ((timeStamp() - saveStart) / 1000.0) as string
    mmd2maxLog ("保存耗时：" + saveElapsed + " 秒")

    if mmd2maxScreenshotEnabled() do
    (
        mmd2maxLog "开始抓取线框视口截图（正视图/顶视图）..."
        mmd2maxScreenshot()
    )

    local marker = createFile MMD2MAX_MARKER encoding:#utf8
    if marker == undefined do throw ("无法写入成功标记：" + (MMD2MAX_MARKER as string))
    format "{\n  \"success\": true,\n  \"mode\": \"%\",\n  \"output\": \"%\",\n  \"nodes\": %\n}\n" \
        (try (MMD2MAX_MODE) catch ("?")) (mmd2maxJsonStr (MMD2MAX_OUTPUT as string)) objects.count to:marker
    close marker
    mmd2maxLog ("完成，场景对象数：" + (objects.count as string))
    if mmd2maxIsInteractive() do
        messageBox ("已保存：\n" + (MMD2MAX_OUTPUT as string)) title:"mmd2max 完成"
)

try
(
    mmd2maxMain()
)
catch
(
    local message = getCurrentException()
    mmd2maxLog ("错误：" + message)
    try
    (
        local errorFile = createFile (MMD2MAX_MARKER + ".error.txt") encoding:#utf8
        format "%\n" message to:errorFile
        close errorFile
    )
    catch ()
    if mmd2maxIsInteractive() do
    (
        try ( messageBox ("转换失败：\n" + message) title:"mmd2max 失败" ) catch ()
    )
)
