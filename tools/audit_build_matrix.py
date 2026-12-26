#!/usr/bin/env python3
"""生成 index/TRIGGER-MATRIX.md（表 1 由扫描数据落表，其余章节内嵌手工结论）。"""
import json, re
from pathlib import Path

ROOT = Path(r"<SKILL_LIB>")
data = json.loads((ROOT / "index" / "scan-result.json").read_text(encoding="utf-8"))

MERGED = {
    "skills/claude/arkcli", "skills/doubao/browser-automation", "skills/qianwen/cloud-drive",
    "skills/doubao/computer-use", "skills/doubao/creative-image", "skills/doubao/creative-video",
    "skills/qianwen/deep-research", "skills/own/figma", "skills/qianwen/file-ops",
    "skills/qianwen/finance-data", "skills/doubao/lark-suite", "skills/doubao/media-toolkit",
    "skills/quark/office-docs", "skills/doubao/office-sheets", "skills/doubao/office-slides",
    "skills/kimi/plugin-creator", "skills/doubao/skill-creator", "skills/qianwen/visual-understanding",
    "skills/own/windows-toolchain",
}


def split_exclude(desc):
    """提取『不负责/边界』分句。"""
    m = re.search(r"(?:边界|不负责|不做|不处理|不归)[：:](.+)$", desc)
    if not m:
        m = re.search(r"(不做.+?)(?:。触发词|$)", desc)
    if not m:
        return "—"
    txt = m.group(1).strip()
    txt = re.split(r"。触发词", txt)[0]
    return txt


def parse_triggers(desc):
    """先切除边界段，再从『触发词：』后解析触发词。"""
    body = re.split(r"边界[：:]|不负责[：:]|不做|不处理|不归", desc)[0]
    m = re.search(r"触发词[:：]\s*(.+)$", body)
    if not m:
        return []
    toks = []
    for part in re.split(r"[、，,；;/\n]", m.group(1)):
        p = part.strip().strip("。")
        if p and len(p) >= 2:
            toks.append(p)
    return toks


def esc(t):
    return t.replace("|", "\\|").replace("\n", " ")


rows = []
for s in sorted(data["skills"], key=lambda x: (x["vendor"], x["dir"])):
    kind = "合并族" if s["rel"] in MERGED else "单例"
    trig_list = parse_triggers(s["description"])
    trig = "、".join(trig_list) if trig_list else "（场景词见 description）"
    scene = s["scene"] or "—"
    excl = split_exclude(s["description"])
    rows.append(
        f"| `{s['rel']}` | {kind} | {esc(trig)} | {esc(scene)} | {esc(excl)} |"
    )

table1 = "\n".join(rows)

out = f"""# 触发词矩阵与一致性审计报告（TRIGGER-MATRIX）

> 审计日期：2026-11-25 ｜ 扫描根：`<SKILL_LIB>\\skills` ｜ 规范：`docs/specs/merge-family-spec.md`、`agentskill.md`（正文只读）
> 口径：本报告只做只读扫描与 description 层收窄；未合并、未移动、未删除任何技能目录；未改 `agentskill.md`；未跑 `migrate.py --apply`；`lark-suite` 全程未改动。

## 0. 总览

| 指标 | 数量 | 说明 |
|---|---:|---|
| 全库技能数（含 SKILL.md 的目录） | {data['total']} | 扫描 `skills\\<vendor>\\<skill>\\SKILL.md` |
| 合并族成品 | 19 | 多成员已并入 references/，原目录在 `archive\\作废_*` |
| 单例 | 46 | 含 own-pipelines 14 个保留优化目录（fate=retained_optimized，未合并） |
| 归档目录（`archive\\作废_*`） | 142 | 不参与索引统计 |
| 校验器 | `skills\\doubao\\skill-creator\\scripts\\quick_validate.py` | 本次改过的 9 个技能全部 `Skill is valid!` |

**20 条话术结论**：存在歧义 **6** 条（#2、#4、#7、#8、#13、#20），其中命中 ≥3 个技能的严重歧义 **2** 条（#2 图片文字识别、#7 录音转文字）；最严重冲突与处置见 §3。

---

## 1. 表 1 · 技能 → 触发词 → 主要场景 → 明确不负责

| 技能路径 | 类型 | 触发词 | 主要场景 | 明确不负责 / 边界 |
|---|---|---|---|---|
{table1}

---

## 2. 表 2 · 20 条高频真实话术命中判定

> 命中数：description 触发词/场景词同时匹配的技能个数；"正确答案"为唯一应路由目标。判定基于本次收窄后的 description。

| # | 用户话术 | 正确答案 | 实际命中数 | 命中技能 | 歧义判定 | 处置 |
|---:|---|---|---:|---|---|---|
| 1 | 帮我把这个 PDF 转成 Word | `quark/office-docs` | 1 | office-docs | 无 | — |
| 2 | 这张图里写的什么 | `doubao/media-toolkit`（OCR 文字识别） | 3 | media-toolkit、visual-understanding、office-docs | **严重（≥3）**：单图 OCR 被三处争抢；visual-understanding 已把单图文字抽取让出，office-docs 守成篇扫描件。残留：单图 OCR 与"扫描件转文档"需按是否成篇文档分流 | 见 C5 |
| 3 | 下周安排个会 | `doubao/lark-suite`（日程/会议室/会议） | 1 | lark-suite | 无 | — |
| 4 | C 盘满了清一下 | `doubao/doubao-pc-optimizer` | 2 | pc-optimizer、file-ops | 中：系统级清理 vs 文件去重整理；file-ops 已撤下"C盘满/清垃圾/释放空间"系统清理触发词 | 见 C3 |
| 5 | 给我做个汇报 PPT | `doubao/office-slides` | 1 | office-slides（kimi-slides 已收窄，不再抢通用 PPT） | 已消解 | 见 C1 |
| 6 | 这个技能太长了帮我压一下 | `doubao/skill-creator`（技能瘦身/压到 500 行） | 1 | skill-creator | 无 | — |
| 7 | 把这段录音转成文字 | `doubao/media-toolkit`（已有音频 ASR）；现场新录音才走 `doubao-record` | 3 | doubao-record、media-toolkit、kid-asr-local | **严重（≥3）**：record 只面向新录音、不处理已有音频；kid-asr-local 是离线 ASR 选型不是转写服务；现有音频转写应归 media-toolkit | 建议后续在 record/kid-asr-local description 补边界（本次未改，见 §4 遗留） |
| 8 | 做个活动页海报 | `doubao/creative-image`（海报图） | 2 | creative-image、html | 低-中：海报成图 vs 静态落地页；apps-builder 已撤下活动页/展示页泛词 | 见 C2 |
| 9 | 帮我查下茅台今天股价和 PE | `qianwen/finance-data` | 1 | finance-data | 无 | — |
| 10 | 调研一下国内储能行业竞争格局 | `qianwen/deep-research` | 1 | deep-research | 无 | — |
| 11 | 网页上这个按钮点不动，帮我看看 | `doubao/browser-automation` | 1 | browser-automation | 无（桌面本地应用归 computer-use，边界已双向声明） | — |
| 12 | 把这个文件夹里的重复图片清掉 | `qianwen/file-ops` | 1 | file-ops | 无 | — |
| 13 | 这个视频讲了什么，帮我总结一下 | `own/video-summary-analyzer` | 2 | analyzer、media-toolkit | 中：成稿内容总结 vs 工具链理解/标签/分段；analyzer 已补边界互指 | 见 C4 |
| 14 | 给这个模糊截图里的文字增强一下 | `qoder-cn/blur-text-enhance` | 1 | blur-text-enhance | 无 | — |
| 15 | 做个能互动的 H5 小游戏 | `qianwen/apps-builder` | 1 | apps-builder（html 守静态页，不再抢） | 已消解 | 见 C2 |
| 16 | 帮我订辆车回家 | `doubao/miniapp-caocao-ride-hailing-moa` | 1 | ride-hailing | 无 | — |
| 17 | 把设计稿还原成前端代码 | `own/figma` | 1 | figma | 无 | — |
| 18 | 整理下桌面，切个窗口打开 WPS | `doubao/computer-use` | 1 | computer-use | 无 | — |
| 19 | 提醒我每天晚上十点备份 | `doubao/doubao-cron-scheduler` | 1 | cron-scheduler（automation 已撤下周期任务/监控泛词） | 已消解 | 见 C6 |
| 20 | 这张截图和设计稿哪里不一样 | `own/ui-review` | 2 | ui-review、visual-understanding | 中：设计稿还原度走查 vs 通用图片对比；visual-understanding 已补边界互指 | 见 C7 |

**歧义统计**：共 6 条存在歧义——#4、#8、#13、#20 各命中 2 个；#2、#7 各命中 3 个（严重）；#5、#15、#19 为收窄前有歧义、本次已消解。

---

## 3. 表 3 · 疑似冲突清单与处置建议

> 处置类型：**收窄 A**＝撤下泛化触发词；**下放 reference**＝子能力归入族内 references；**改触发词**＝换更精确的词；**互指边界**＝在 description 补"交谁/归谁"句。

| 编号 | 冲突对（共享触发词/场景） | 严重度 | 现状 | 处置 | 本次是否已改 |
|---|---|---|---|---|---|
| C1 | `office-slides` ↔ `kimi-slides`：共享 ppt/pptx/slides/幻灯片/演示文稿 5 词 | 高 | 两者都抢"做 PPT/演示文稿"，近乎同义 | 收窄 A：kimi-slides 撤下"做PPT/演示文稿/幻灯片"，只守已有 PPTX 双向转换/复刻/截图渲染；通用汇报 PPT 归 office-slides；边界互指 | 已改（kimi-slides） |
| C2 | `html` ↔ `apps-builder`：共享 网页/HTML 页面/活动页/展示页 | 中 | 静态页与互动应用混在一起 | 收窄 A＋互指边界：html 守静态单页/原型/落地页/doubao-html 发布；apps-builder 守互动应用/H5/小游戏/动画特效页/读物；两侧 description 互指 | 已改（html、apps-builder） |
| C3 | `doubao-pc-optimizer` ↔ `file-ops`：共享 C盘满/清垃圾/释放空间 | 中 | 系统清理与文件治理混在一起 | 收窄 A：file-ops 撤下"清理磁盘/清垃圾/C盘满了/空间不足/释放空间"；系统级磁盘清理、卡顿开机优化归 pc-optimizer；文件去重/归类/改名留 file-ops | 已改（file-ops） |
| C4 | `media-toolkit` ↔ `video-summary-analyzer`：共享 摘要/视频理解/总结 | 中 | 工具链理解与成稿总结混在一起 | 互指边界：analyzer 注明现成素材的标签/审核/语义分段/理解路由归 media-toolkit，本技能做本地视频内容解读与成稿 | 已改（video-summary-analyzer） |
| C5 | `media-toolkit` ↔ `visual-understanding` ↔ `office-docs`：OCR/识图/图片里有什么 | 高（≥3 命中） | 单图文字抽取三处争抢 | 互指边界：visual-understanding 把"印刷/手写文字抽取识别"让给 media-toolkit OCR；office-docs 守成篇扫描件/图片转文档；残留边界靠"是否成篇文档"判断 | 已改（visual-understanding）；office-docs 边界本次未动 |
| C6 | `doubao-cron-scheduler` ↔ `kimi/automation`：共享 定时/周期任务/监控 | 中 | 通用定时提醒与 Blueprint 自动化混在一起 | 收窄 A：automation 撤下"周期任务/监控"，守 Daimon Blueprint 自动化；通用定时提醒/周期任务归 cron-scheduler | 已改（automation） |
| C7 | `ui-review` ↔ `visual-understanding`：页面比对/截图分析/界面还原 | 中 | 还原度走查与通用看图混在一起 | 互指边界：visual-understanding 把"设计稿与线上实现的还原度走查"让给 ui-review | 已改（visual-understanding） |
| C8 | `arkcli` ↔ `creative-image`/`creative-video`/`media-toolkit`：文生图/图生图/文生视频/TTS/ASR/OCR/字幕 | 中 | arkcli 子命令名与主族生成/识别触发词同形 | 互指边界：arkcli 注明通用生成/语音合成/OCR/字幕识别归主族，本技能只在 arkcli CLI 子命令语境使用 | 已改（arkcli） |
| C9 | `kimi/plugin-creator` ↔ `doubao/skill-creator`：skill-only/mcp+skills | 低 | 插件开发与 Agent Skill 创建边界不清 | 互指边界：plugin-creator 注明创建/改造 Agent Skill 归 skill-creator | 已改（plugin-creator） |
| C10 | quark 四技能：comment/email/message/form-batch | 低 | 评论区/私信/邮件/表单四类回复相邻 | 维持：四方 description 已显式互指不负责对象，无抢触发 | 未改（无需动作） |
| C11 | office-docs ↔ office-sheets ↔ office-slides | 低 | 文档/表格/演示三族相邻 | 维持：三族边界已双向互指（Word/PDF ↔ Excel ↔ PPT） | 未改 |
| C12 | `creative-image` ↔ `media-toolkit`：换背景/抠图 | 低 | 生成式改图与专用抠图相邻 | 维持：正文边界已双向声明；分流口径＝生成式局部改图归 creative-image，现成图专用去背景抠图归 media-toolkit | 未改 |
| C13 | `deep-research` ↔ `finance-data`：财报/估值/行业 | 低 | 调研成稿与金融取数相邻 | 维持：双向边界已声明（金融取数归 finance-data，长篇调研成稿归 deep-research） | 未改 |

**最严重的 3 个冲突**：
1. **C5 图片文字识别（≥3 命中）**：media-toolkit / visual-understanding / office-docs 三处都能接"图里写的什么"。已把单图文字抽取收拢到 media-toolkit；office-docs 只收成篇扫描件。
2. **C1 PPT 演示文稿（5 词同形）**：office-slides 与 kimi-slides 近乎同义。已收窄 kimi-slides 为 PPTX 转换/复刻，通用 PPT 归 office-slides。
3. **C3 磁盘清理（系统 vs 文件）**：pc-optimizer 与 file-ops 都接"C 盘满了"。已把系统清理收拢到 pc-optimizer，file-ops 只做文件治理。

---

## 4. 一致性检查

### 4.1 量化结果

| 检查项 | 阈值/规范 | 结果 | 数量 | 明细 |
|---|---|---|---:|---|
| SKILL.md 行数 | ≤500 行（§3.1） | PASS | 0 FAIL | 最长 `own/ui-review` 490 行、`own/jianying-assistant` 470 行、`doubao/doubao-cron-scheduler` 457 行 |
| 单技能目录体积 | ≤8 MB（§5 硬顶） | PASS | 0 FAIL | 最大 `quark/office-docs` 4.02 MB、`doubao/lark-suite` 2.43 MB、`quark/form-batch` 1.22 MB |
| description 长度 | ≤1024 字、无尖括号（校验器） | PASS | 0 FAIL | 全部通过 quick_validate |
| frontmatter 字段 | 仅 name/description/license/allowed-tools/metadata | PASS | 0 FAIL | 无扩展字段 |
| TODO 占位 | 正文不得留 `[TODO: ...]` | PASS | 0 FAIL | plugin-creator 第 50 行为"不留 TODO"禁令句，非占位 |
| 冗余目录 | 无 node_modules/.venv/__pycache__/.git/.cache | PASS | 0 | 全库扫描无命中 |
| 附加说明文档 | own 自有技能不得有 README/INSTALL/CHANGELOG | WARN | 1 | `qoder-cn/kid-asr-local/references/README.md`（第三方镜像保留，§3.3 例外） |
| 内部 references 链接 | 引用文件须存在 | PASS | 0 断链 | 初判 4 处缺失（kimi blueprint/canvas/widget），复核均为跨技能链接，目标文件存在 |
| 归档路径引用 | 不得引用 `archive\\作废_*` 断链 | WARN | 9 处技能 | 全部为 provenance/LICENSE/治理手册中的溯源文字，无功能性链接（明细见 4.3） |
| 库外路径 | 不得出现 C:\\Users、~/、%APPDATA% 等（§1） | FAIL 1 / WARN 4 | FAIL：deep-research 8 处 `/tmp`；WARN：lark-suite、openai-docs、office-docs、jianying-assistant（明细见 4.2） | 脚本默认路径锚定库内 |

### 4.2 库外路径明细（按严重度分级）

**FAIL（脚本默认路径锚到库外，需后续修；本次不在 description 改动范围内，未改脚本）**

| 技能 | 处数 | 文件与位置 | 问题 |
|---|---:|---|---|
| `qianwen/deep-research` | 8 | `scripts/run_social.py:187`；`browser_skill/.../config.py:76,99`；`utils/channel_client.py:94,115`；`utils/run_task_helpers.py:76`；`utils/step_reporter.py:53`；`utils/updata_message.py:376` | 浏览器运行时默认 `/tmp/...`，未锚定库内 `output/` 目录，违反 §1 |

**WARN（上游 CLI 契约/文档描述/宿主应用数据发现，保留）**

| 技能 | 处数 | 说明 |
|---|---:|---|
| `doubao/lark-suite` | 12 | 全部为 lark-cli 运行时允许根目录的文档描述（`/tmp`、`~/files`、`~/Downloads`），属上游 CLI 契约；**该技能由另一 Agent 瘦身，本次全程未改动** |
| `codex/openai-docs` | 1 | `references/codex-self-knowledge.md:52` 描述 `.codex/config.toml`，第三方文档说明 |
| `quark/office-docs` | 3 | 均为误报：禁令句中示例 `/tmp/...`、正则字面量 `/~~/`、`$(pwd)` 临时目录约定 |
| `own/jianying-assistant` | 若干 | 脚本经 `%LOCALAPPDATA`/`Path.home()` 发现本机剪映/CapCut 草稿目录，属宿主应用数据发现，非硬编码库外默认路径 |

### 4.3 归档路径引用明细（均为溯源文字，非断链）

| 技能 | 位置 | 性质 |
|---|---|---|
| `doubao/browser-automation` | `references/provenance.md:3` | 合并溯源说明，可回滚 |
| `doubao/computer-use` | `references/provenance.md:3` | 同上 |
| `doubao/creative-image` | `LICENSE.txt:3` | 许可证溯源 |
| `doubao/creative-video` | `LICENSE.txt:3` | 同上 |
| `doubao/media-toolkit` | `LICENSE.txt:3` | 同上 |
| `doubao/skill-creator` | `references/provenance.md:15` | 合并溯源 |
| `own/exhibition-web-visuals` | `SKILL.md:25` | 误报：`archive/timeline/growth` 指项目数据键，非全局归档 |
| `own/creative-production-playbook` | `references/qa-gates.md:83` | 命名规范文字（`99_作废/`） |
| `own/skill-tool-governance` | SKILL.md/references 共 11 处 | 治理手册本职：描述归档约定，按设计保留 |

### 4.4 正文误用段（本该只写在 description）

| 技能 | 位置 | 判定 |
|---|---|---|
| `doubao/skill-creator` | SKILL.md:38 | 误报：正文在教作者"何时用全部放进 description，正文不再写何时使用本技能"，属规范说明 |
| `own/skill-tool-governance` | SKILL.md:16 `## 何时使用` | **WARN 属实**：正文保留了"何时使用"小节，与 description 重复；按红线本次不改正文结构，留待后续瘦身时并入 description |

> 补充：`doubao/lark-suite` 的 `references/` 内另有 18 处"适用场景/何时使用"类标题，位于 references 明细层、非 SKILL.md 正文；该技能由另一 Agent 瘦身，本次全程未改动，不计入本项判定。

### 4.5 其他说明

- `archive\\` 内 142 个目录不参与索引；本次未读取其内容做路由判定。
- 未发现技能引用已归档目录中的脚本/模板作为运行时依赖（无功能性断链）。
- `agentskill.md` 正文未改动；与规范差异按 `merge-family-spec.md` §8 记录。

---

## 5. 本次改动记录（description 层收窄）

> 红线核对：只改 description 的触发词与边界句；未改正文结构、未合并技能、未动 archive、未碰 lark-suite。改后 9 个技能全部通过 `quick_validate.py`（`Skill is valid!`）。

| # | 技能 | 改动内容 | 理由（消解的冲突） |
|---:|---|---|---|
| 1 | `kimi/kimi-slides` | 撤下泛化触发词"做PPT/演示文稿/幻灯片"；description 收窄为已有 PPTX 双向转换/复刻/截图渲染；补"通用汇报 PPT 归 office-slides" | C1：消除与 office-slides 的 PPT 抢触发 |
| 2 | `doubao/html` | 触发词收窄到静态网页/原型/落地页/发布链接；补"互动 H5/小游戏/动态应用页归 apps-builder" | C2：静态页与互动应用分流 |
| 3 | `qianwen/apps-builder` | 撤下"做网页/HTML 页面/活动页"泛词；守小游戏/H5/互动页/特效页/读物；补"纯静态单页/原型页与发布交 html" | C2：同上 |
| 4 | `qianwen/file-ops` | 撤下系统清理触发词"清理磁盘/清垃圾/C盘满了/空间不足/释放空间"；补"系统级磁盘清理、卡顿开机优化归 doubao-pc-optimizer" | C3：系统清理与文件治理分流 |
| 5 | `own/video-summary-analyzer` | 补边界：现成素材的标签/审核/语义分段/理解路由归 media-toolkit，本技能做本地内容解读与成稿 | C4：工具链理解与成稿总结分流 |
| 6 | `qianwen/visual-understanding` | 补两条边界：图片文字抽取识别交 media-toolkit OCR；设计稿还原度走查交 ui-review | C5、C7：识图/OCR/UI 还原分流 |
| 7 | `kimi/automation` | 撤下"周期任务/监控"泛词；守 Blueprint 自动化；补"通用定时提醒与周期任务归 doubao-cron-scheduler" | C6：定时任务与自动化编排分流 |
| 8 | `claude/arkcli` | 补边界：通用文生图/图生图/文生视频/语音合成/OCR/字幕识别归主族，arkcli 仅 CLI 子命令语境 | C8：子命令名与主族触发词同形 |
| 9 | `kimi/plugin-creator` | 补边界：创建/改造 Agent Skill 交 skill-creator | C9：插件开发与技能创建分流 |

### 遗留（本次未动，建议后续处理）

1. `qianwen/deep-research` 浏览器运行时 8 处 `/tmp` 默认路径应锚定库内 `output/`（脚本层，不在本次 description 改动范围）。
2. `own/skill-tool-governance` 正文 `## 何时使用` 小节并入 description（正文结构层）。
3. #7 话术"录音转文字"：`doubao-record`（仅新录音）与 `qoder-cn/kid-asr-local`（离线选型）建议在 description 补边界，把已有音频 ASR 明确指向 media-toolkit。
4. `qoder-cn/kid-asr-local/references/README.md` 第三方镜像文档，确认上游来源后按 §3.3 处置。
"""

(ROOT / "index" / "TRIGGER-MATRIX.md").write_text(out, encoding="utf-8")
print("written:", ROOT / "index" / "TRIGGER-MATRIX.md", len(out), "chars")
