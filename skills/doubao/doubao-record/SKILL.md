---
name: doubao-record
description: 现场录制面聊或会议并实时转写，结束后生成纪要；发起录音，以及录音过程中查询内容、状态与纪要。当用户要开始录音、记录会议、问刚才说了什么、要会议纪要时使用。面向新录音，不处理已有音频文件；不做实时同传（交 doubao-interpretation），不做操作录制转技能（交 record-operations-to-skill）。触发词：开始录音、记录会议、录音转写、刚才说了什么、会议纪要；record, recording。
---

# 录音转写

判断本轮是想发起新录音，还是在录音过程中询问录音相关问题。

## 路由

| 本轮意图 | 工具 |
|---|---|
| 明确要发起语音记录 / 开始录音 | `start_recording` |
| 录音中读取、查看、总结录音内容或判断录音状态 | `get_recording` |
| 录音已完成，再次触发录音转写 | 新开一场，用 `start_recording` |

## 工具

- `start_recording`：启动当前飞书会话的录音，成功后立即返回 record_id，作为后续查询的唯一句柄。
- `get_recording`：按 record_id 查询指定录音的聚合信息，返回录音元信息（创建时间、创建地点、录音状态、创建人）与录音内容。不要用它启动录音；不要传编造的 record_id。

## 流程

1. 调用 `start_recording` 后，成功返回的 record_id 作为后续查询句柄。
2. 用自然语言告知用户：录音过程中会记录说话内容，录音结束后生成纪要文档。
3. 录音中用户问“刚才说了什么”“这场会的纪要给我”，或需要判断状态时调用 `get_recording`；录音状态以该工具返回为准，不根据对话上下文自行假设。

## 硬约束

- `get_recording` 只查不启；record_id 必须来自真实的 `start_recording` 返回。
- 本技能面向新录音；已有音频文件的转写不在这里处理。

## 边界

- 正在进行的实时同传、口译归 `doubao-interpretation`；本技能只做现场录音与会后纪要。
- 录制电脑操作演示并生成个人技能归 `record-operations-to-skill`，不调用录音工具。
