# 来源与上游覆盖说明

本成品由多媒体工具箱族 3 个成员合并而成（2026-11-25，canonical vendor = doubao）：

| 原成员 | 体积 | 去向 |
|---|---|---|
| doubao / byted-mediakit-image | 42.9 KB | 图片抠图、瘦身、OCR、画质评估、人脸打码、元信息探测的能力、输入限制与枚举折进 `references/image-tools.md` |
| doubao / byted-mediakit-shared | 24.3 KB | 封闭白名单准则、工具路由、JSON 传参、异步轮询、幂等 token、产物交付约定折进 SKILL.md 与 `references/batch-and-limits.md` |
| doubao / byted-mediakit-video | 132.3 KB | 字幕识别 / OCR / 擦除、转码、极智超清、增强、检测、理解、分段、抠像、打码、暗水印、元信息探测折进 video 四份参考 |

## 未纳入项及原因

- 共享清单中的音频域工具（音频元信息、人声分离、人声活动检测、音频转码）与剪辑域工具（字幕压制）不属于本族成员范围，本成品不收录其说明；边界在 SKILL.md 与 `troubleshooting.md` 写明。
- 各工具逐字段完整参数表未整份搬运：必填 / 可选、枚举与关键限制蒸馏进参考文件，逐字段合同以 `mediakit-cli <domain> <tool> --schema` 实时读取为准，避免文档与后端版本漂移。
- 外部 `mediakit-cli` 二进制不作为本族脚本收录；其鉴权、端点由运行环境注入，本族不保存凭据。

## 脚本保留清单

- `scripts/quick_validate.py` — 技能结构校验（自样板族复制）。

## 上游覆盖风险

三个成员均为 doubao 库内技能；上游升级后需手工摘取新增工具、枚举与限制变更，并在本文件追加记录。
