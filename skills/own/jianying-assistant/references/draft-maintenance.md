# 剪映更新后的维护手册

> 面向：智能体 / 维护者。当**剪映更新**或**用户反馈草稿效果不对**时，照本文执行。
> 一句话：**改的地方永远只有 `scripts/draft_format.py` 里的几个值**，逻辑代码不动。
> 基线：剪映 11.5.0.14471（2026-10-01 实测）

---

## 0. 先认清现实：能自动做什么、做不到什么

| | 结论 | 依据（实测） |
| --- | --- | --- |
| 自动感知「剪映刚更新了」 | ❌ **做不到** | 剪映无 changelog / 无 API / 无公告 |
| 自动读出剪映**主文件**的结构 | ❌ **做不到** | `draft_content.json`、`draft_meta_info.json`、`.backup/<时间线ID>/*.save.bak`、`*.close.bak` **全都加密**（2026-10-02 实测） |
| 自动发现「版本代变了 / 素材桶名表变了」 | ✅ **最稳的主信号** | 剪映自己的模板骨架 `<草稿>/Timelines/<id>/template.tmp` 是**明文**，带 `new_version` 与全量桶名 |
| 自动判断「这个草稿被剪映打开/编辑过」 | ❌ **做不到** | 剪映会自动**纳管**草稿根里的新草稿（未打开的新草稿 `real_edit_keys` 也是 1、sidecar 也齐全、主文件也被加密） |
| 拿到「剪映侧的明文结构」做 diff | ✅ **可以** | `<草稿>/.backup/<时间线ID>/<时间戳>_<哈希>.load.bak` 是**明文草稿快照**，实测结构与我们的写入**不同** |
| 判断「剪映是否已处理过这份草稿」 | ✅ 可以 | `<草稿>/Timelines/` 目录是否存在（pyJianYingDraft 从不创建它） |

> **曾经的错误结论（2026-10-01 复核推翻）**：早先记录「剪映打开草稿后会把主数据写回明文 `draft_info.json`」。
> 复核发现：本机 38 份明文 `draft_info.json` **全部是 capcut-mate 服务端产物**（`os = mac`，mtime 早于 `draft_content.json`）；
> 我们生成的草稿里那份明文 `draft_info.json` 也是**我们自己**双写的副本。
> ⇒ **不存在「剪映写回的明文主数据」这个窗口。**
>
> **又一个被推翻的结论（2026-10-02 实测）**：上面那句「不存在明文窗口」**不要读成「剪映不写明文」**。
> 剪映确实会留下明文，只是不在主文件里 —— 在 **`.backup/<时间线ID>/*.load.bak`**。
> 同一天还修正了两个判据（原实现据此报「用户打开过」，实际恒真、属误报）：
> `draft_settings.real_edit_keys`（未打开的新草稿也是 1）与「主文件是否已加密」（剪映纳管即加密）。
> 另附两个易混事实：
> ① `platform.app_version = 5.9.0` **不是**服务端签名 —— pyJianYingDraft 自带模板同样是 5.9.0 且 `os = windows`，服务端产物才是 `os = mac`；
> ② 草稿内容里的 `new_version` 实测恒为 `110.0.0`（**来自 pyJianYingDraft 的 `assets/draft_content_template.json`**），
> 与 `template.tmp` 里的剪映模板代 `75.0.0` **同名不同源**，不能互相换算。

因此维护是**半自动**的：脚本负责发现差异、给出差异清单；人只做两件不可替代的事 ——
**目视确认效果**、**改 `draft_format.py` 表里的值**。

---

## 1. 标准流程（5 步）

```
① 收到信号：版本守卫告警（--scan 报「模板代变化」） 或 用户说「某个动作在剪映里没生效」
        ↓
② 跑探针：  <PY> scripts/selftest_draft.py --make
   → 生成 `ZZ_直写探针_全动作`（一段一个动作，附逐段对照表；素材由 ffmpeg 自动生成，不占用你的素材）
        ↓
③ 人在剪映里打开该草稿，逐段目视（**唯一不可替代的人工步骤**）
        ↓
④ 跑扫描：  <PY> scripts/selftest_draft.py --scan --update-state
   → 版本代变化 / 桶名表增删 / 剪映侧明文快照与我们的结构差异，全部列出来
        ↓
⑤ 改表：    edit scripts/draft_format.py
   → 重跑 ④ 与 ②，再目视一次；跑 _tests/test_draft_format.py 确认没写坏
```

> 命令里的 `<PY>` = 技能实际使用的解释器（见 `SKILL.md` 的「第 1 步｜确定解释器」）。

---

## 2. 差异定位：不同症状查哪里

| 症状 | 先看 | 处置 |
| --- | --- | --- |
| 某个动作**完全没效果**（蒙版/关键帧/滤镜/动画…） | `--scan` 报「档案里的桶 X 在剪映模板中已不存在」 | 该动作的桶名可能已被换代 → 改 `PROFILE_11["mask_bucket"]` 之类的值 |
| 蒙版无效 | 剪映模板里是 `common_mask` 还是 `masks` | 改 `PROFILE_11["mask_bucket"]` + `PROFILE_11["mask_resource_table"]` 的 id |
| 出现新的可用能力（模板多出新桶） | `--scan` 报「剪映模板里出现了档案未收录的素材桶 X」 | 把 X 加进 `BUCKET_VOCAB_75`，评估是否可写 |
| 草稿打开后**时长全变 0** | 先怀疑时间单位，不是版本问题 | 时间必须走 `write_draft._us()`（`trange` 的数字参数是**微秒**） |
| 草稿能打开但**素材丢失** | `assets/` 是否复制成功、路径是否在草稿内 | 看 `write_draft` 的 warnings；公网 URL 素材不会下载（零网络原则） |
| 只有一个动作坏、其它正常 | 用 `--no-advanced` 关掉高级动作先恢复可用 | 逐动作二分定位 |

---

## 3. 改表的位置：`scripts/draft_format.py`

这张表就是「易腐知识」的全部落点。常见改动：

```python
# ① 桶名换代（例：剪映某版把 common_mask 改名了）
PROFILE_11["mask_bucket"] = "common_mask"      # ← 改这里
PROFILE_11["legacy_mask_bucket"] = "masks"     # ← 旧名（用于清理旧桶）

# ② 蒙版资源 id 换代
MASK_RESOURCE_11["circle"] = ("7356934080102928946", "circle")

# ③ 桶名全表（照抄剪映模板 template.tmp 的 materials 键）
BUCKET_VOCAB_75 = [...]

# ④ 新增一代档案（旧代不要删，留着读老草稿）
PROFILE_80 = { ... "template_new_versions": ["80.0.0"], ... }
PROFILES["80"] = PROFILE_80
DEFAULT_PROFILE_KEY = "80"      # 只有确认新代可用后才提升默认
```

**纪律**：
- 改完必须跑 `_tests/test_draft_format.py`（89+ 项断言，会拦住 id 手滑、表间矛盾、别名缺失）。
- 新代没有实测通过前，**不要**改 `DEFAULT_PROFILE_KEY`，也不要把新代设成 `verified: True`。
- 旧代档案（如 `PROFILE_69`）保留 —— 读别人的老草稿时仍要用。

---

## 4. 剪映的明文窗口（怎么用）

```bash
# ① 模板骨架：版本代 + 该代桶名全表（自动、随剪映更新）★ 最稳的主信号
<某草稿>/Timelines/<timeline_id>/template.tmp

# ② 剪映侧的明文草稿快照 ★ diff 用这个（自动生成，无需人工准备）
<草稿>/.backup/<时间线ID>/<时间戳>_<哈希>.load.bak    # 明文、草稿形态
#   ↑ 同一目录下的 .save.bak / .close.bak 实测恒加密，读不了

# ③ 参考值（**不是判据**）
<草稿>/draft_settings          # draft_last_edit_time / real_edit_keys / real_edit_seconds
```

### 用 ② 拿「剪映侧结构」的正确姿势

**不需要**用户手工新建草稿做动作 —— 剪映只要纳管过一次就会留下这份明文快照，`--scan` 会自动比对。
实测（`ZZ_直写自测_花园里的小猫`）它比我们的写入多：

| 类别 | 多出来的项 |
| --- | --- |
| 素材桶 | `placeholder_infos` |
| 段字段 | `enable_adjust_mask`、`enable_hsl`、`render_timerange`、`responsive_layout`、`source` |

这些**未必**都需要补写（P0 目视实测已确认蒙版/滤镜/关键帧/转场/动画都生效），
但它们是「剪映自己会写什么」的第一手清单 —— 一旦某个动作在剪映里不生效，
**先看这一栏有没有相关字段**。

> ⚠️ 两类 `.load.bak` 要分清（同名不同物）：
> · `.backup/<时间戳>_<哈希>.load.bak`（**根层**）= 与我们双写的 `draft_info.json` **逐字节相同**，是剪映原样搬运的**我方**内容；
> · `.backup/<时间线ID>/<时间戳>_<哈希>.load.bak`（**时间线子目录**）= **剪映侧**结构，才是 diff 的对象。
> 脚本已按「草稿形态（含 tracks + materials）」过滤，`.backup/projectBackUp/*.bak`（project.json）
> 会被正确排除，不会刷出假的桶差异。

### 「用户有没有打开过」判不出来 —— 别再找判据了

剪映客户端只要在运行，就会**自动扫描草稿根里的新草稿并纳管**（建 `Timelines/`、写 sidecar、加密主文件）。
对照实验：草稿根**之外**用 pyJianYingDraft 新建的草稿 20s 后仍只有 `draft_content.json` +
`draft_meta_info.json` 两个文件、且恒为明文；放进草稿根的两份新草稿（用户从未打开）则 6/6 签名文件齐全。
⇒ `--scan` 只把它当 notes 提示「剪映已纳管」，**不告警**。

---

## 5. 兜底：草稿路坏了不影响出片

| 层级 | 机制 | 命令 |
| --- | --- | --- |
| ① 双轨互保 | MP4 走纯 ffmpeg，**完全不碰剪映格式**，剪映怎么更新都不影响出片 | `scripts/render_video.py` |
| ② 动作隔离 | 关掉高级动作（蒙版/关键帧/滤镜/动画），只写基础结构，先恢复可用 | `write_draft.py --no-advanced` |
| ③ 退回服务端路 | 服务端路（5.9 结构）保留为并行分支，基础动作仍能用 | `scripts/assemble_draft.py` |
| ④ 结构降级 | 版本代未知（高于已验证最高代）时按默认代写入，**并明确告警** | 自动，见 `select_profile()` |

**原则**：宁可产出「基础但能打开」的草稿 + 一条明确告警，也不要**静默**产出一份动作全不生效的草稿。

---

## 6. 已采集基线（改动前先对一眼）

| 项 | 值 | 来源 |
| --- | --- | --- |
| 剪映模板代 | `75.0.0`（对应剪映 11.x） | 本机 54 份 `template.tmp` |
| 旧模板代 | `69.0.0`（用 `masks` 桶） | 本机同名模板 |
| 蒙版桶 | `common_mask`（旧代 `masks`） | 两个模板代对比 |
| segment 启用标记 | `enable_video_mask: true` | 用户目视实测通过 |
| 蒙版资源包 | **不需要**随草稿打包 | 段2「有结构无资源包」同样生效 |
| 圆形 resource_id | `7356934080102928946` | 用户目视实测通过 |
| 时间单位 | 微秒（`trange()` 的数字参数即微秒） | 服务端草稿/剪映草稿一致 |
| 草稿内容 `new_version` | `110.0.0` —— **来自 pyJianYingDraft 模板**，非剪映代 | pyJY `assets/draft_content_template.json` |
| 剪映侧明文快照位置 | `.backup/<时间线ID>/*.load.bak` | 2026-10-02 实测（多 `placeholder_infos` + 5 个段字段） |
| 剪映加密范围 | `draft_content.json` / `draft_meta_info.json` / `*.save.bak` / `*.close.bak` / `template-2.tmp` | 2026-10-02 实测 |
| 「用户打开过」判据 | **不存在**（剪映自动纳管，所有候选判据恒真） | 草稿根内外对照实验 |
