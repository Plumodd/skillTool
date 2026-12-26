---
name: dual-machine-video-replication
description: 双机视频拆解—复刻协作协议与工具链：以单个 Git 仓库为唯一事实源，拆解端产出逐镜 JSON 规格与参考帧，复刻端按锁定规格实现代码动画并回传逐镜偏差 review；包含 spec/review/manifest 契约、校验器、版本只增不改与提交闭环。当任务涉及两台电脑分工协作、参考视频逐镜拆解、spec schema、逐镜偏差 review、Git 同步规格或版本锁定交接时使用。触发词：双机协作、拆解复刻、spec schema、review、manifest、版本锁定、Git 交接。
---

# 双机拆解—复刻协作协议

一个 Git 仓库作为两台电脑的唯一事实源，所有交接通过 commit + push 完成，不依赖聊天记录。

## 角色与所有权

| 角色 | 可写目录（相对 `videos/<vid>/`） | 其余目录 |
|---|---|---|
| `analyst` 拆解端 | `spec/`、`frames/`、`prompts/` | 只读 |
| `builder` 复刻端 | `impl/`、`renders/`、`reviews/` | 只读 |

- 双方均可读全部内容；对他人目录有异议时只能在自己的 `reviews/` 或 `open_questions` 中提出。
- 协议层目录（`protocol/`、`schema/`、`tools/`）改动需双方同步确认；升级 schema 必须升版本号。

## 目录骨架

```text
videos/<vid>/
├── meta.json                  分辨率、fps、时长、原片 sha256
├── source/                    原片只读副本（受体积上限约束）
├── spec/spec_vNN.json         拆解规格（只增不改）
├── frames/                    参考帧截图（相对路径引用）
├── prompts/                   提示词与补帧说明
├── impl/                      代码复刻实现 + build_manifest.json
├── renders/                   渲染成片与抽帧
└── reviews/review_sNN_iMM.json 逐镜偏差清单（提交后不可改）
```

## 数据约定

- 时间统一用秒（浮点）；帧号 = `round(t × fps)`；`start_s` 含、`end_s` 不含；镜头按时间升序、不重叠、无缝覆盖 `[0, duration]`。
- 坐标为归一化 0–1 相对整帧；变换字段支持 `scale`、`rotate_deg`、`opacity`、`skew_x/y`；ease 采用 GSAP 风格字符串或 cubic-bezier/spring 对象。
- 所有资源引用使用相对路径，禁止 `..` 与绝对路径；JSON/MD 采用 UTF-8 无 BOM、LF 换行。

## 契约要点

- **Spec**：`status` 为 `draft → locked → superseded`；`locked` 不允许 TODO 占位符、空 elements、末镜未覆盖片尾；修订新建下一版并用 `addresses_review` 指向对应 review。
- **Review**：`overall` 为 `accepted / needs_revision / blocked`；`accepted` 时不得存在 `major/fail/not_tested` 镜头或 `blocker` 偏差；shots 集合必须与 spec 一一对应；提交后不可修改，修一轮 = `impl_version + 1` + 新 review。
- **Manifest**：绑定 `impl_version`、`spec_sha256`、入口与成片路径；spec 更新后哈希自动失配，必须重新实现与渲染。

## 协作闭环

1. `pull` → `status`，确认最新 spec 状态与 build 是否失配。
2. 拆解端：`new-spec` → 填 `global` 与 `shots[]`（场景、转场、元素 bbox/样式/排版/运动、关键帧、验收项）→ 抽参考帧 → `validate` → `locked` → `submit`。
3. 复刻端：按 locked spec 实现 → 渲染 → 写 manifest（真实 spec sha）→ `new-review` → 同时间码抽帧对照，逐镜填 `verdict`、`deviations[]`（含数值与证据帧）、`ask` → `validate` → `submit`。
4. 拆解端读 review，处理偏差并发布新 spec 版本，进入下一轮。

## 铁律

- 只写自己所有权目录；版本文件只增不改；提交前必须 `validate` 通过。
- 单分支线性历史，禁止 force push；禁止提交超大文件、密钥、缓存与原片素材。
- 校验器需覆盖：时间覆盖与重叠、参考帧存在性、占位符、`accepted` 与严重偏差矛盾、manifest sha 失配、Git 冲突标记、凭据文件拦截。
