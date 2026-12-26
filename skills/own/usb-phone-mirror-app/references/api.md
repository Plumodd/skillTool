# USB 手机控制器 · 接口明细

## HTTP（127.0.0.1:7788）

| 方法/路径 | 返回 |
|---|---|
| GET `/api/health` | `{ok, adb, jar, mirrors:[{serial, scid, clients, started, stopped, clientDetail}]}` |
| GET `/api/devices` | `{devices:[{serial, status, model, product, device, transport}], adbPath, adbOk}` |
| GET `/api/device/:serial/info` | `{ok, info:{brand, model, android, sdk, resolution, physicalResolution, battery}}` |
| POST `/api/shutdown` | `{ok:true}` 后 ~150ms 内停全部镜像会话并退出进程 |

- 设备列表解析自 `adb devices -l`；status=device 才可用（unauthorized/offline 会在客户端状态栏提示）。
- info 聚合：getprop 品牌/型号/Android 版本/SDK、`wm size`（含 Override）、`dumpsys battery`。

## WebSocket（/ws?role=native）

### 上行（客户端 → 服务端，文本 JSON）

| type | 字段 | 说明 |
|---|---|---|
| watch | serial | 请求镜像；服务端按需建会话（已有会话则复用/按策略重启） |
| unwatch | — | 释放本连接；最后一个客户端离开即停会话 |
| touch | action (down/up/move), x, y, fw, fh | fw/fh 为客户端当前帧尺寸；与服务端尺寸不一致时丢弃该次注入 |
| scroll | x, y, v（-1..1） | 坐标取帧中心即可 |
| key | code（数字或别名）, meta | 别名表：back=4, home=3, recents=187, power=26, menu=82, enter=66, wakeup=224, sleep=223, volume_up=24, volume_down=25, camera=27, notification=83 |
| text | text | 纯 ASCII 走 TEXT 消息（200 字符切片，间隔 30ms）；非 ASCII 走 SET_CLIPBOARD 粘贴 |
| ping | t | 保活；服务端回 pong |

### 下行（服务端 → 客户端）

- 文本 JSON：`mirror-meta`（width/height/codec/deviceName）、`watching`（serial/model/status）、`mirror-error`（message）、`device-info`、`pong`。
- 二进制 SCR1 帧：`"SCR1"`(4B) + kind(1B: 0=config, 1=key, 2=delta) + u64 PTS + 编码数据（H.264 Annex-B）。
- 背压：单连接 `bufferedAmount > 4MB` 时跳帧，不排队。

## 会话策略

- 会话键 = serial；每个会话随机 `scid`，抽象 socket `scrcpy_<scid:08x>`。
- 新原生客户端接入且会话已在推流 → 重启会话换立即关键帧；非原生客户端接入只补发缓存的 config 包。
- 心跳：10s 一轮 ping；应用层 `lastSeen` 超 20s 直接 terminate（BFCache 页面会回 pong 但不再发消息）。
- 镜像异常：`mirror-error` 广播给该会话全部客户端并拆除会话；客户端收到后走重连+重新 watch。

## KEYCODE 补充

- Ctrl+A..Z：`code = 29 + (字母序号-1)`，meta = 0x1000（CTRL_ON）。
- 文本注入失败排查：确认目标输入框已聚焦；中文必须走剪贴板粘贴路径（手机端 IME 对 TEXT 消息只认 ASCII）。
