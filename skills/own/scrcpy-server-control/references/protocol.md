# scrcpy-server v2.4 协议要点（自建客户端视角）

## 连接顺序

1. `adb forward tcp:PORT localabstract:scrcpy_<scid:08x>`
2. 连接 #1 = 视频流；连接 #2 = 控制通道。顺序不能反。
3. 视频流握手（仅视频 socket 有）：

   | 偏移 | 长度 | 内容 |
   |---|---|---|
   | 0 | 1 | 占位字节（读到即弃） |
   | 1 | 64 | 设备名 UTF-8，尾部补 \0 |
   | 65 | 4 | codec id（u32 BE）；h264 = 0x68323634（ASCII "h264"） |
   | 69 | 4 | 宽（i32 BE） |
   | 73 | 4 | 高（i32 BE） |

4. 之后是连续帧包，直到 socket 关闭。

## 帧包

| 长度 | 内容 |
|---|---|
| 8 | u64 BE：bit63 = config（SPS/PPS 等参数集）、bit62 = key（IDR）、低 62 位 = PTS |
| 4 | u32 BE 数据长度（防御：0 或 >32MB 视为流损坏，断线重建） |
| n | 编码数据（Annex-B） |

- config 包必须缓存：新解码器实例先喂 config 再喂首个 key 帧，否则解码无输出（纯 delta 帧先到时应丢弃）。
- 浏览器端常见做法：外包 13 字节头 `SCR1` + kind（0=config，1=key，2=delta）+ u64 PTS，再扇出给 WebCodecs。

## 控制消息（控制 socket，全部大端）

| type | 名称 | 布局 |
|---|---|---|
| 0 | 按键 | u8 type、u8 action（0 down / 1 up）、i32 keycode、i32 repeat、i32 metaState → 共 14B |
| 1 | 文本 | u8 type、u32 len、UTF-8（单条 ≤300B） → 5+n |
| 2 | 触摸 | u8 type、u8 action（0 down/1 up/2 move）、u64 pointerId、i32 x、i32 y、u16 w、u16 h、u16 pressure、i32 actionButton、i32 buttons → 32B |
| 3 | 滚动 | u8 type、i32 x、i32 y、u16 w、u16 h、i16 hScroll、i16 vScroll、i32 buttons → 21B |
| 4 | 返回/亮屏 | u8 type、u8 action → 2B |
| 9 | 剪贴板 | u8 type、u64 seq、u8 paste、u32 len、UTF-8 → 14+n |
| 10 | 屏幕电源 | u8 type、u8 mode → 2B |
| 11 | 旋转设备 | u8 type → 1B |

- 定点数：滚动 ±1.0 对应 ±32768（i16）；压力 1.0 对应 65535（u16）。
- 中文输入：type=9 且 paste=1（粘贴到焦点输入框）；纯 ASCII 才用 type=1。
- metaState：Ctrl = 0x1000（Ctrl+A..Z 可映射为 keycode 29+序号）。
- 消息发送用独立连接，不占视频 socket；发送失败（连接已断）时整轮重建。

## 元信息解析（SPS）

- config 包是 Annex-B；找 NAL type 7（SPS），去掉 0x000003 防竞争字节后按 Golomb 读：
  - profile_idc 决定是否包含 chroma_format_idc 等扩展字段；
  - 宽高 = mbs×16 − crop，cropUnit 依 chroma_format 与 frame_mbs_only_flag 决定。
- 用途：拿到真实宽高与 `avc1.xxyyzz` codec string（WebCodecs 需要）。
- 解析失败不要中断流，退回握手元信息即可。

## 启动参数语义

- `tunnel_forward=true`：手机端监听抽象 socket，adb forward 桥接；false 时客户端要反向连。
- `audio=false`：只要视频时关音频。
- `video_codec_options`：不要随意添加；三星等机型传了会令编码器崩溃。
- `clipboard_autosync=false`：避免双向剪贴板同步干扰输入法注入。
- `power_on=true` / `stay_awake=true`：点亮屏幕、会话期常亮（还原口径见 adb-pitfalls.md）。
- `max_fps` / `video_bit_rate`：先保稳（60fps / 8Mbps）再按链路质量调。
