# 百炼 CLI 命令模板

以下模板用于已安装并配置 `bl` 的环境。参数可能随 CLI 更新，执行新路由前用对应 `--help` 或 `--introspect` 复核。示例不包含密钥；认证使用用户已有配置。

## 认证与模型

```powershell
bl auth status
bl model search --query "image" --output json
bl model list --output json
bl image edit --help
bl video generate --help
bl speech synthesize --help
```

`--biz-from bailian-media-api` 可加到实际调用中做来源归因；若当前版本不支持，以帮助为准。

## 参考图编辑

```powershell
bl image edit `
  --image <first-reference.png> `
  --image <second-reference.png> `
  --prompt "以图1为构图与残损状态，以图2为完整结构参考；保持同机位，仅复原缺口，不生成文字。" `
  --model qwen-image-3.0-pro `
  --size 1536*2048 `
  --n 1 `
  --watermark false `
  --prompt-extend false `
  --out-dir <output-dir> `
  --out-prefix <name> `
  --output json `
  --timeout 600 `
  --biz-from bailian-media-api
```

横版尺寸可用 `2048*1152`，竖版可用 `1536*2048`；提交前仍要核对模型支持的范围。图1、图2的角色必须与提示词一致。

## 文生图

```powershell
bl image generate `
  --prompt "博物馆深色背景中的青铜器概念主视觉，右侧保留标题留白，无文字无水印。" `
  --model qwen-image-3.0-pro `
  --size 2048*1152 `
  --n 1 `
  --watermark false `
  --out-dir <output-dir> `
  --out-prefix <name> `
  --output json `
  --biz-from bailian-media-api
```

## 首尾帧图生视频

```powershell
bl video generate `
  --model <model-id> `
  --image <first-frame-url> `
  --last-frame <last-frame-url> `
  --prompt "固定机位，光束扫描后粒子汇聚，残损结构逐渐复原，器物身份保持稳定。" `
  --negative-prompt "结构融化，器物替换，镜头跳切，文字，水印" `
  --resolution 1080P `
  --duration 5 `
  --watermark false `
  --prompt-extend false `
  --async `
  --output json `
  --biz-from bailian-media-api
```

当前 CLI 帮助将 `--image` 标为 URL。只有本地文件时，先用当前环境支持的上传方式取得 URL，或按帮助确认是否允许本地路径；不要盲目传入。

## 查询视频任务

```powershell
bl video task get --task-id <task-id> --output json
```

保存创建响应中的真实 `task_id`。任务状态未明时只查询原任务，避免重复扣费。

## 查询音色并生成一段语音

```powershell
bl speech synthesize --model qwen-audio-3.1-tts-flash --list-voices --output json

bl speech synthesize `
  --text "只放入本镜头需要说出的旁白。" `
  --model qwen-audio-3.1-tts-flash `
  --voice <voice-id> `
  --out <01.mp3> `
  --output json `
  --biz-from bailian-media-api
```

音色 ID 必须从当前模型返回的列表选择。逐段生成后测量时长，再按时间轴装配；不要把一次长音频的估算切点当作真实句界。

## 生产记录最小字段

```json
{
  "operation": "image-edit | video-generate | speech-synthesize",
  "model": "实际模型",
  "inputs": ["按顺序记录输入引用"],
  "prompt": "实际完整提示词",
  "parameters": {"size": "实际尺寸", "duration": "实际时长"},
  "task_id": "异步任务ID或null",
  "status": "created | succeeded | failed",
  "outputs": ["实际URL或文件"],
  "error": null
}
```

记录中不得出现 API Key、完整账户信息或与复现无关的私人路径。
