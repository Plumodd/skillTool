# MG 动画双机拆解—复刻协作协议 v1.0

> 仓库：`<PROJECT>` ｜ 生效：2026-12-15 ｜ 规范文件，与 `schema/`、`tools/mgctl.py` 配套
> 适用场景：拆解端与复刻端分处两台电脑，通过同一个 Git 仓库协作，把参考视频拆成可执行规格，再由复刻端用 HTML/CSS/GSAP 等代码逐镜复现，并回传逐镜偏差清单，循环逼近原片。
> 首个项目：`<PROJECT>`（韩国版 15s）与 `<PROJECT>`（vimeo 搬运版 30s）；协议本身与视频无关，可直接复用。

---

## 0. 一句话

**Git 仓库是唯一事实源：拆解端只写「规格 + 参考帧」，复刻端只写「实现 + 成片 + 偏差 review」；版本只增不改，所有内容必须通过同一套 schema 与 `mgctl.py validate`。**

---

## 1. 角色与所有权

| 角色 | 所在 | 典型 Agent | 可写目录（相对 `videos/<vid>/`） | 其余目录 |
|---|---|---|---|---|
| `analyst` 拆解端 | 另一台电脑 | 豆包 / Claude Code / Codex / Qoder / 其他 | `spec/`、`frames/`、`prompts/` | 只读 |
| `builder` 复刻端 | 本机（WorkBuddy） | WorkBuddy | `impl/`、`renders/`、`reviews/` | 只读 |

规则：

1. **不修改对方拥有的目录**。对规格有异议写进 `reviews/`（复刻端）；对参考帧/参数有疑问写进 `spec.shots[].open_questions` 或 `prompts/`（拆解端）。
2. 两台电脑都可以**读全部内容**；所有交接都通过 commit + push，不靠聊天记录当事实源。
3. 每个视频目录只由对应角色按所有权写入；新增视频用 `mgctl.py add-video` 登记，两端都先 `pull`。
4. `reference/`、`protocol/`、`schema/`、`tools/` 属于协议层，改动需双方同步确认（改 schema 必须升 `schema_version`，旧文件不允许被新 schema 破坏）。
5. `ROUND.md` 是当前回合的任务板，由发起回合的一方（通常是用户或拆解端）更新后提交。

---

## 2. 仓库结构

```text
<PROJECT>/
├── AGENTS.md                     所有 Agent 的第一入口（Codex / Claude Code / Qoder 可直接读取）
├── CLAUDE.md                     Claude Code 入口（导入 AGENTS.md）
├── ROUND.md                      当前协作回合与任务分配
├── protocol/
│   ├── PROTOCOL.md               本协议
│   └── PROMPTS.md                两端 Agent 启动语（复制粘贴即可开工）
├── schema/
│   ├── spec.schema.json          拆解规格 spec 的 JSON Schema
│   ├── review.schema.json        偏差清单 review 的 JSON Schema
│   └── manifest.schema.json      impl/build_manifest.json 的 JSON Schema
├── tools/
│   └── mgctl.py                  校验 / 脚手架 / 状态 / Git 同步（仅 Python 标准库）
├── skills/dual-machine-video-replication/     可移植技能说明（供其他 Agent 加载）
├── templates/                    spec / review / manifest 的示例文件
├── reference/                    旧版自由格式拆解文档（仅作背景参考，不作为机器契约）
└── videos/<vid>/                 一个视频一个目录（如 <PROJECT>、<PROJECT>）
    ├── meta.json                 视频元数据（分辨率、fps、时长、原片 sha256）
    ├── source/                   原片副本（只读，≤20MB 才入库）
    ├── spec/spec_vNN.json        拆解规格（analyst 写；只增不改）
    ├── frames/                   参考帧截图（analyst 写；如 t03.250_S01.jpg）
    ├── prompts/                  给复刻端的提示词/补帧说明（analyst 写）
    ├── impl/                     复刻实现（builder 写；HTML/CSS/GSAP + build_manifest.json）
    ├── renders/                  渲染成片与抽帧（builder 写；如 <vid>_impl_v01.mp4）
    └── reviews/review_sNN_iMM.json  逐镜偏差 review（builder 写；只增不改）
```

**相对路径基准**：`spec` 与 `review` 里的 `asset_ref`、`render_file`、`entry_html`、`rendered_video` 全部相对 `videos/<vid>/` 解析（例如 `frames/<PROJECT>_t03.250_S01.jpg`、`impl/index.html`、`renders/<PROJECT>_impl_v01.mp4`）。

---

## 3. 通用数据约定

| 项目 | 约定 |
|---|---|
| 时间 | 统一用**秒**（浮点数）；帧号 = `round(t × fps)`，fps 取 `meta.json`（A=30，B=24）。`start_s` 含、`end_s` 不含。 |
| 坐标 | `bbox: [x, y, w, h]` 归一化 0–1，相对**整帧**，左上原点，x 向右、y 向下；`motion.from/to` 的 `x/y` 是相对帧宽/高的归一化偏移，右/下为正。 |
| 变换 | `scale`（倍数，1 为基准）、`rotate_deg`（顺时针为正）、`opacity` 0–1、`skew_x/skew_y`（度）。 |
| 像素量 | `font_size_px`、`stroke_width_px`、`radius_px` 以参考分辨率像素计（`meta.width × meta.height`，当前 852×480）。 |
| 颜色 | `#RRGGBB` 或 `#RRGGBBAA`，一律大写或小写均可但同一 spec 内保持一致。 |
| ease | GSAP 风格字符串（如 `power2.out`、`back.out(1.7)`、`power1.inOut`、`none`）或对象 `{ "type": "cubic-bezier", "values": [0.2, 0.8, 0.2, 1] }` / `{ "type": "spring", ... }`。无法判断时写 `none` 并在 `notes` 说明。 |
| 参考帧命名 | `frames/<vid>_tSS.sss_SHH.jpg`，例：`frames/<PROJECT>_t03.250_S01.jpg`。 |
| 编码 | 所有 JSON/MD 为 UTF-8（无 BOM），JSON 2 空格缩进，LF 换行。 |
| 路径 | 仅用 `/`，不允许 `..` 或绝对路径。 |

---

## 4. Spec 契约（拆解端产出，复刻端的唯一实现依据）

### 4.1 文件与版本状态机

- 文件名：`videos/<vid>/spec/spec_vNN.json`，`NN` 从 `01` 开始，必须等于 JSON 内 `version`。
- 状态：`draft`（拆解端草稿，可迭代）→ `locked`（冻结，复刻端据此实现）→ `superseded`（被更高版本取代；通常无需手动改，留档即可）。
- **旧版本只读，永不覆盖**。修订 = 新建 `spec_v(NN+1).json`，`status=draft`，新版本填 `addresses_review`（若回应的是某份 review）与 `revision_notes`（相对上一版改了什么）。
- `locked` 的 spec 不允许存在 `TODO/待补充` 占位符、`elements` 全空、末镜未覆盖到片尾等硬伤；`mgctl validate` 会阻断提交。
- `mgctl new-spec --video <vid>` 自动生成下一版草稿（基于上一版或新建骨架）。

### 4.2 顶层字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `schema_version` | 是 | 固定 `"1.0"` |
| `spec_id` | 是 | 小写连字符，如 `<PROJECT>-spec` |
| `video_id` | 是 | 与目录名一致 |
| `version` | 是 | 整数，文件名一致 |
| `status` | 是 | `draft` / `locked` / `superseded` |
| `addresses_review` | 否 | 本版回应的 review_id，如 `review_s01_i01` |
| `revision_notes` | 否 | 新版本必填：相对上一版改了什么 |
| `author` | 是 | `{role:"analyst", agent, machine, updated_at}` |
| `created_at` / `updated_at` | 是 | ISO 时间 |
| `summary` | 是 | 一句话概括结构与节奏 |
| `global` | 是 | 概念、叙事弧线、美术风格、色板、字体、目标实现方式、must_have / out_of_scope |
| `shots` | 是 | 镜头数组，至少 1 镜 |
| `extensions` | 否 | 预留扩展 |

`global` 关键点：

- `palette[]`：`{name, hex, usage}`，至少 1 项；主色、背景、文字、强调色都要列。
- `typography[]`：`{font_family, weight, usage, font_size_px, notes}`；字体不确定时写近似家族并在 `notes` 说明。
- `replication_target`：默认 `HTML + CSS + GSAP`；`must_have` / `out_of_scope` 明确复刻范围优先级。
- `narrative_arc`、`visual_style`、`color_script`、`audio_notes` 用于让复刻端理解意图，不能替代逐镜可执行字段。

### 4.3 镜头（`shots[]`）

| 字段 | 必填 | 说明 |
|---|---|---|
| `shot_id` | 是 | `S01`、`S02`…（两位以上数字），全局唯一；复刻端、review 都用它对齐 |
| `title` | 是 | 镜头标题 |
| `start_s` / `end_s` | 是 | 秒；镜头须按时间升序、不重叠、无缝覆盖 `[0, duration]`（容差见 §9） |
| `narrative_role` | 否 | `hook/setup/problem/feature/demo/social_proof/transition/payoff/brand/cta/other` |
| `scene` | 是 | `description`（必填）、`location`、`background_colors[]`、`camera{shot_size, angle, movement, notes}` |
| `transition_in` | 是 | `type`：`cut/fade/slide/shape_wipe/circle_wipe/zoom_through/match_cut/whip/morph/flip/other`；可带 `duration_s/direction/color/from_shot_id/notes` |
| `focus` | 否 | 本镜视觉焦点（一句话） |
| `elements[]` | 是 | 画面元素清单，粒度 = 可独立写成 DOM/SVG/Canvas 节点的对象 |
| `motion_summary` | 是 | 什么在动、何时动、怎么停（供复刻端写时间轴速览） |
| `audio_cues[]` | 否 | `{t_s, kind: music/sfx/vo/lyric/silence, note}`，辅助卡点，不做硬性音轨复刻 |
| `keyframes[]` | 建议 | `{t_s, asset_ref, what}`；复刻端对照与验收的锚点，`locked` 前至少每镜 1 张 |
| `acceptance[]` | 建议 | `{check, target, tolerance, note}`，可量化验收项（出现时刻、色值、位置、包络相关） |
| `open_questions[]` | 否 | 不确定项，留给复刻端/用户确认 |
| `notes` | 否 | 补充说明 |

**拆解粒度要求**

1. 每个可见的文字、角色、道具、UI、logo、背景色块、粒子/光效都要成为独立 `element`；组合关系用 `parent_id`。
2. 每个镜头至少写清：**静态构图（bbox/层级/颜色/字号）＋ 入场（start/duration/ease/from/to）＋ 持续时间＋ 环境运动（ambient）＋ 退场/转场**。静止定版也要显式写 `hold` 运动，避免复刻端误判为漏写。
3. 字幕/文案逐字抄录原语言（韩文、法文、日文假名等），不要意译替换；不确定的字在 `notes` 标注。
4. 反推值不确定时填最可信值并设 `confidence: "low"` + `notes` 说明依据，**不要留空或省略字段**。
5. 关键节拍（字幕出现、形状擦除转场、音乐卡点、品牌定格起点）必须落到具体秒。

### 4.4 元素（`elements[]`）

| 字段 | 说明 |
|---|---|
| `element_id` | 镜内唯一，如 `duo`、`title_ko_1`、`phone_ui`、`bg` |
| `type` | `background/shape/text/image/character/ui/logo/video/group/particle/effect` |
| `label` | 人读描述（中文即可） |
| `layer` | 层级，越大越靠前；建议 0、10、20… 留空档 |
| `parent_id` | 可选，归属的 `group` 元素 id |
| `bbox` | `[x,y,w,h]` 归一化；静止构图基准位置。整帧背景用 `[0,0,1,1]` |
| `text` | 文字元素原文 |
| `asset_ref` | 图片/贴图引用，相对 `videos/<vid>/`，如 `frames/<PROJECT>_t03.250_S01.jpg`；文件必须存在 |
| `style` | `fill`、`fill_gradient[]`、`stroke`、`stroke_width_px`、`radius_px`、`opacity`、`blend_mode`（允许扩展键） |
| `typography` | `font_family`、`font_weight`、`font_size_px`、`color`、`align`、`line_height`、`letter_spacing_px`、`stroke_color`、`stroke_width_px`、`shadow` |
| `motion[]` | 见 4.5 |
| `confidence` | `high/medium/low` |
| `notes` | 说明、参考值来源 |

### 4.5 运动（`motion[]`）

| 字段 | 说明 |
|---|---|
| `phase` | `enter`（入场）/ `ambient`（贯穿环境运动）/ `emphasis`（强调）/ `loop`（循环）/ `exit`（退场） |
| `motion_type` | `fade/slide/scale/rotate/scale_slide/bounce/spring/squash_stretch/mask_wipe/shape_reveal/flip/zoom/shake/path/morph/typewriter/particle_emit/camera/hold/custom` |
| `start_s` | **相对镜头起点**的秒数（不是全片时间） |
| `duration_s` | 秒；`0` 表示瞬时切换 |
| `ease` | 见 §3 |
| `from` / `to` | 变换快照 `{x, y, scale, scale_x, scale_y, rotate_deg, skew_x, skew_y, opacity}`；省略字段视为不改变 |
| `transform_origin` | 锚点：`center/top/bottom/left/right/top-left/...` 或归一化 `[x,y]` |
| `repeat` | `{count, yoyo, interval_s}` |
| `params` | 仅 `custom` / 特殊动效使用的自由对象（如 `{stagger:0.05}`） |
| `notes` | 说明 |

时间约束：`start_s + duration_s` 不应超过镜头时长（容许 ≤0.15s 舍入溢出，校验器仅警告；超出更多报错）。

### 4.6 示例

完整可校验示例见 `templates/spec.example.json`。真实项目必须按 `meta.json` 的 fps/分辨率给出数值。

---

## 5. Review 契约（复刻端产出，给拆解端的偏差清单）

### 5.1 文件与命名

- 文件名：`videos/<vid>/reviews/review_sNN_iMM.json`；`NN` = 被验收的 `spec_version`，`MM` = 本次实现的 `impl_version`。
- `review_id` = `review_sNN_iMM`（不含 `.json`）。
- **review 一经提交不可修改**：修一轮 = `impl_version + 1` + 新渲染 + 新 review；规格修订 = 拆解端发新 spec 版本并以 `addresses_review` 指向它。
- 骨架：`mgctl.py new-review --video <vid>`（自动按最新 spec 生成逐镜条目）。

### 5.2 字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `schema_version` | 是 | `"1.0"` |
| `review_id` / `video_id` / `spec_version` / `impl_version` | 是 | 与文件名、spec、manifest 一致 |
| `spec_file` | 是 | `spec/spec_vNN.json` |
| `reviewed_spec_sha256` | 建议 | 本次对照所用 spec 的 sha256（`new-review` 自动填） |
| `impl_manifest` | 是 | 固定 `impl/build_manifest.json` |
| `render_file` | 是 | 相对 `videos/<vid>/`，文件必须存在 |
| `reviewer` | 是 | `{role:"builder", agent, machine, created_at}` |
| `created_at` | 是 | ISO 时间 |
| `overall` | 是 | `accepted` / `needs_revision` / `blocked` |
| `summary` | 是 | 总体结论（哪几镜到位、主要偏差是什么） |
| `top_priorities` | 是 | 下一轮优先修订/澄清的条目，可为空数组 |
| `metrics` | 否 | `{method, notes, global:{mae, energy_correlation, note}}` |
| `shots[]` | 是 | 必须与 spec 的镜头集合**一一对应**（不能漏镜、多镜） |
| `open_questions[]` | 否 | 需要对方或用户拍板的问题 |

`shots[]` 条目：

| 字段 | 说明 |
|---|---|
| `shot_id` | 对应 spec 镜号 |
| `verdict` | `match`（贴合）/ `minor`（小偏差）/ `major`（明显不符）/ `fail`（未实现或严重偏离）/ `not_tested` |
| `deviation_score` | 可选 0–1，越大越差（建议与 MAE / 包络相关综合，口径写进 `metrics.method`） |
| `metrics` | 可选 `{mae, energy_correlation, peak_time_err_s, notes}` |
| `evidence[]` | `{t_s, ref_frame, impl_frame, note}`；frame 路径相对 `videos/<vid>/` |
| `deviations[]` | 逐条偏差，见下 |
| `notes` | 备注 |

`deviations[]` 条目（必填：`deviation_id`、`area`、`severity`、`expected`、`observed`）：

| 字段 | 说明 |
|---|---|
| `deviation_id` | 镜内唯一，`D01`、`D02`… |
| `area` | `timing/easing/layout/color/typography/content/transition/asset/performance/other` |
| `severity` | `blocker/major/minor` |
| `spec_ref` | 指向 spec 的具体位置，如 `S03.elements[title].motion[0]` |
| `evidence_t_s` | 证据时间点（全片时间或镜头内时间，建议写全片并注明） |
| `ref_frame` / `impl_frame` | 证据帧路径，相对 `videos/<vid>/` |
| `expected` | 期望表现（引用 spec 或原片事实） |
| `observed` | 实现的实际表现（带数值：晚了 0.12s、偏左 3.5%、色值 #XXXXXX 等） |
| `ask` | 要拆解端做的具体动作：确认参数 / 补某秒的帧 / 修订规格 |

**判定约束**：`overall=accepted` 时，所有镜头不得为 `major/fail/not_tested`，且不得存在 `blocker` 偏差；有 `major/fail` 时 `overall` 应为 `needs_revision` 或 `blocked`。

### 5.3 对照方法（建议，允许用本机既有工具实现）

1. **同时间点抽帧**：按原片帧率抽 `ref_frame`，按相同时间码抽 `impl_frame`；拼接左右对比图作为 evidence。
2. **像素差 MAE**：统一缩到 160×90 灰度，逐镜计算 MAE（可作为 `deviation_score` 的一部分）。
3. **能量/节奏包络**：相邻帧差 → 平滑 → 累计归一化，比较包络相关与峰值时间误差（`peak_time_err_s`），专门抓「节奏不对/全挤在开头」类问题。
4. **元素级抽检**：色值采样（±3/255）、bbox 偏差（归一化 ±0.01）、关键元素出现/消失时刻（±1 帧）。
5. 指标只用于定位，**结论必须落到 `deviations[]` 的可执行请求**；原片是实拍/AI 段或静止定版导致指标失真时，在 `metrics.notes` 说明，不硬追指标。

---

## 6. Build Manifest（复刻端的版本绑定）

`videos/<vid>/impl/build_manifest.json`，schema 见 `schema/manifest.schema.json`：

- 记录：`impl_version`、`spec_file`、`spec_sha256`、`entry_html`（如 `impl/index.html`）、`rendered_video`（如 `renders/<PROJECT>_impl_v01.mp4`）、`rendered_at`、`builder`、`environment`。
- `spec_sha256` 必须是生成该成片时所用 spec 文件的真实哈希；**spec 更新后 manifest 自动失配**，`mgctl status` 会提示重新实现/重渲染，校验器会阻断旧 manifest 配新 review。
- 每次迭代递增 `impl_version`（与 `renders/<vid>_impl_vMM.mp4`、`reviews/review_sNN_iMM.json` 对齐）。

---

## 7. 协作闭环（一轮 = 一次「拆解 → 复刻 → 反馈 → 修订」）

```text
① pull
② analyst：写/改 spec_vNN + frames + prompts
   → validate → status=locked → submit
③ builder：pull → 按 locked spec 实现（HTML/CSS/GSAP）
   → 渲染 renders/<vid>_impl_vMM.mp4 → 写 impl/build_manifest.json（绑定 spec sha）
   → 逐镜对照 → new-review 填 reviews/review_sNN_iMM.json → validate → submit
④ analyst：pull → 读 review
   - overall=needs_revision/blocked：逐条处理 deviations/ask → 发 spec_v(NN+1)
     （addresses_review=review_sNN_iMM，revision_notes 必填）→ locked → submit
   - overall=accepted：本轮关闭，更新 ROUND.md
⑤ builder：pull → 按新 spec 迭代（impl_version+1）→ 回到 ③
```

**完成门槛（Definition of Done）**：最新 spec 为 `locked` 且与 `build_manifest` 哈希匹配；最新 review `overall=accepted`；全部镜头 `verdict ∈ {match, minor}` 且无 `blocker` 偏差；成片可由 `entry_html` 重新渲染复现。

**提交信息规范**（建议，便于回溯）：

- `spec(<vid>): vNN 初版拆解 / 修订说明`
- `frames(<vid>): 补 S03–S05 参考帧`
- `impl(<vid>): vNN 按 spec vMM 实现`
- `render(<vid>): impl vMM 成片与抽帧`
- `review(<vid>): review_sNN_iMM needs_revision`
- `chore: 更新 ROUND / 协议说明`

---

## 8. Git 与同步规则

1. 单分支 `main`，线性历史（`pull --rebase --autostash`），**禁止 force push / 改写已推送历史**。
2. `mgctl.py submit -m "..."` 固定顺序：`pull --rebase` → 全量校验 → `git add -A` → 体积/敏感文件检查 → commit → push；任何一步失败即中止并给出原因。
3. 冲突处理：只在自己拥有的目录内解决；跨所有权冲突说明有人越权编辑，应放弃本地改动并告知对方。`pull` 失败时工具自动回滚未完成的 rebase，避免半成品状态。
4. 远端为**私有**仓库；凭据只走本机 Git credential manager，禁止写进仓库、commit message、issue 或文档。
5. 单文件 ≤ 20MB；禁止提交 `node_modules`、`.venv`、缓存、日志、渲染中间帧序列、`.env`、密钥、token、cookie。超过 20MB 的成片请降码率/分卷或放外部并写入 `notes`。
6. 原片、抽帧、参考图仅限项目内参考，不公开仓库、不对外分发。

---

## 9. 质量门禁（`mgctl.py validate` 实际检查项）

**Spec**

- JSON 可解析；符合 `schema/spec.schema.json`（必填字段、类型、枚举、pattern、bbox ∈ [0,1]、色值格式、ease/anyOf）。
- 文件名版本 = `version`；`video_id` 与目录、`meta.json` 一致；`meta.json` 存在且原片 sha256 匹配。
- 镜头升序、不重叠（容差 0.02s）、无 >0.12s 空档、首镜从 0 开始、末镜覆盖到片尾（尾部容差 0.15s）、不超出时长（+0.10s）。
- 镜内 `element_id` 唯一、`motion` 起止不超镜头（>0.05s 报错、>0.02s 警告）、`asset_ref` 文件存在；`keyframes` 参考帧存在（draft 仅警告，locked 报错）。
- `locked`：不允许 TODO 占位符、`elements` 全空；建议至少引用 1 张参考帧（警告）。
- `draft`：占位符与缺失参考帧只警告，便于边写边校验。

**Review**

- schema 合规；文件名/`review_id`/版本号互相一致；`spec_file`、`impl_manifest`、`render_file` 存在。
- 与 spec 镜头集合一一对应，无漏镜多镜；deviation_id 镜内唯一；`accepted` 与 `major/fail/not_tested/blocker` 不矛盾。
- 不允许残留 TODO 占位符；manifest 的 `spec_sha256` 与当前 spec 匹配。

**Manifest**

- schema 合规；`spec_sha256` 等于当前 spec 文件真实 sha256；`entry_html` 与 `rendered_video` 存在；无占位符。

**Meta / 模板示例**：字段齐全、原片存在且哈希匹配；`templates/*.example.json` 通过对应 schema。

---

## 10. 异常处理

| 场景 | 处理 |
|---|---|
| 另一台电脑网络/代理异常拉不动 GitHub | 先重试；仍失败可用微信/U 盘传 zip 过渡，恢复后强制以仓库为准；不要两边各留一份「最终版」 |
| pull 冲突 | 工具会自动回滚 rebase；只改自己所有权范围内的文件后重新提交；跨所有权冲突先沟通 |
| push 被拒（远端有新提交） | 重新 `mgctl submit` 或 `pull` 后再推，禁止强推 |
| spec 已更新为 v02，但旧实现是 v01 | `status` 显示 build 与当前 spec 不一致；按新 spec 重渲染，impl_version+1，重新 review |
| Agent 上下文丢失/换会话 | 先读 `AGENTS.md` → `mgctl status` → `ROUND.md` → 最新 spec/review，即可续跑 |
| 需要改 schema | 升 `schema_version`（如 1.1），同步更新 schema、`mgctl.py`、模板与本文档，双方确认后提交；旧版本文件继续可读 |
| 字体/素材缺失 | spec 只声明名称；impl 使用合法开源近似字体并在 `impl/build_manifest.json.environment/notes` 记录；素材版权不明时只登记不复制 |
| 大文件/成片超 20MB | 降码率或抽关键帧入库；需要完整成片时放外部存储，在 manifest/notes 记链接 |

---

## 11. 快速命令卡

```bash
# 任意端首次准备
python tools/mgctl.py doctor
python tools/mgctl.py status

# 拆解端（analyst）
python tools/mgctl.py pull
python tools/mgctl.py new-spec --video <PROJECT>        # 生成 spec_v01.json 骨架（或下一版草稿）
# ...填 spec、抽帧到 frames/、写 prompts...
python tools/mgctl.py validate videos/<PROJECT>/spec/spec_v01.json
python tools/mgctl.py submit -m "spec(<PROJECT>): v01 初版拆解"

# 复刻端（builder）
python tools/mgctl.py pull
# ...实现到 impl/，渲染到 renders/，写 impl/build_manifest.json...
python tools/mgctl.py new-review --video <PROJECT>
# ...逐镜对照，填 reviews/review_s01_i01.json...
python tools/mgctl.py validate videos/<PROJECT>/reviews/review_s01_i01.json
python tools/mgctl.py submit -m "review(<PROJECT>): review_s01_i01 needs_revision"

# 全量校验
python tools/mgctl.py validate
```

环境变量：`MG_REPLICA_REPO`（仓库路径）、`MG_AGENT`（Agent 名称，写入 author/reviewer 字段）。

---

## 12. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0 | 2026-12-15 | 首版：双机 Git 协作、spec/review/manifest 三份 schema、mgctl 工具链、闭环流程与质量门禁；首个项目 <PROJECT> / <PROJECT> |
