# 动画与渲染

## 坐标系

左手系：+X 右、+Y 上、**+Z 向前（进场景）**。所以「向前」是 +Z，不是 -Z。
旋转是 `{heading, pitch, bank}`，单位弧度；正的 heading 从 +Z 转向 -X。

## 打关键帧

`set_keyframe` 一次只打**一个通道**：传子通道 id，不要传整个向量。

顺序：`list_animation_tracks`（拿 `track_id`）→ `set_keyframe` →
`get_keyframes`（读回 frame / value / interpolation）→ 需要时
`remove_keyframe` / `remove_animation_track`。

用 Python 打关键帧时，`AddKey` 之后、`SetValue` 之前必须调
`curve.SetKeyDefault(doc, index)`，否则连样条关键帧都会线性移动。
`set_keyframe` 工具和 C4D 自己建的关键帧都会套用文档的关键帧默认值（插值和切线）。

## 对准目标用 Target Expression，不要算旋转

```python
tag = c4d.BaseTag(c4d.Ttargetexpression)
tag[c4d.TARGETEXPRESSIONTAG_LINK] = target_object
camera.InsertTag(tag)
```

用 `create_entity` 时传 `kind="tag"`、`type="Ttargetexpression"`、`param 1001` = 目标 handle。

**反向注意**：对象挂着 Target Expression（或任何驱动旋转的标签）时，每次场景求值
标签都会赢，`set_transform` 写进去的旋转看起来像被忽略。要自己设角度，先摘标签。

## set_transform / get_transform

`get_transform` 读的空间就是 `set_transform` 写的空间，读完可以直接改完写回。
`frames` 参数按帧采样场景（会恢复播放头）。

## MoGraph

`list_mograph_clones` 读克隆体相对生成器的位置。克隆器/效应器/域本身用
`create_entity` 建，参数 id 用 `get_entity_description` 查。

## 渲染

| 工具 | 用途 |
|---|---|
| `start_render` | **默认方式**。异步，立刻返回，C4D 保持可用；写一个文件或进 Picture Viewer |
| `get_render_status` | 轮询。`threaded_render` 里有 state / pass_progress / file_written / result_code |
| `render_to_file_blocking` | 同步，冻结 UI。**默认被拒**，拒绝信息里说传 `allow_blocking=true` |
| `start_queued_render` | 存场景副本丢给渲染队列，可跑几天；序列帧落盘用这个 |
| `stop_render` | 取消 |
| `remove_queued_render` | 清队列条目（磁盘上的帧和场景文件不动） |
| `render_preview_image` | 预览图内联返回；`renderer` 可选 hardware / standard / redshift |
| `capture_viewport` | 编辑器视图（含网格、坐标轴、手柄）；重场景会冻结 C4D，要给 `timeout_seconds` |

要点：

- `start_render` 渲染的是**调用那一刻的快照**，之后的编辑不影响这一帧。
- `render_preview_image` 的 `renderer`：`hardware` 最快但灯光/天空/着色器都是近似，
  回答不了「灯光对不对」；`standard` 是真实渲染器；`redshift` 才是「渲出来什么样」，
  配 `quality: final` 保留文档自身设置。
- `render_preview_image` 和 `start_render` 共用一个渲染槽，`start_render` 在跑时它会
  被拒为 busy。
- 队列从头往下跑，**不会跳过**已完成或报错的条目，后面的任务会等；`jobs_ahead`
  告诉你前面有几个。
- `render_to_file_blocking` 超过 timeout 后渲染还在继续，**不要重试**，
  用 `stop_render` 或让用户按 Escape。
- `call_command` 12163 是 C4D 自己的 Render View 按钮。

## 渲染设置

`create_render_data` 按名字匹配，传活动设置的名字就是改下一次渲染要用的设置。
`fps` 是**文档的**帧率，改它会影响整个工程；C4D 让 RenderData 的帧率镜像文档的，
直接写它会被忽略，所以没有「单设置帧率」这种东西。

## 确认 GPU 真的被吃到

Redshift 日志在
`<C4D 偏好目录>\Redshift\Log\Log.Latest.0\log.html`
（偏好目录路径见 Preferences > MCP 面板底部的 Open Preferences Folder），
找这些行：

```
CUDA init ok
Loaded CUDA runtime 'CUDA-12-8'
Device 1/1 : NVIDIA GeForce RTX 5060 Ti  (VMM)
Selected device NVIDIA GeForce RTX 5060 Ti (ordinal 0)
OIDN: Using Device NVIDIA GeForce RTX 5060 Ti
```

`nvidia-smi` 采样利用率对短渲染不可靠（实测 4 秒的渲染全程读数 1%），显存增长和
Redshift 日志才是可靠证据。

## 验收顺序

1. `render_preview_image`（hardware）看构图
2. `render_preview_image`（redshift）看灯光和材质
3. `start_render` 出单帧落盘，人工看图
4. 确认后再 `start_queued_render` 出序列

不要未确认就全量渲染。
