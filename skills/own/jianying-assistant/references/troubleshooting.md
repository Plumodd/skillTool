# 排错与边界

## 先跑自检

```bash
<PY> scripts/selfcheck.py
```

自检是**离线、无凭据、无剪映**也能跑的，所以出任何问题都先跑它 —— 它会把「文件缺了 / frontmatter 写坏 / 分辨率表被改乱 / 组装防呆失效 / 生成链路意外回流」这些结构性问题一次点出来。

常见自检失败与处理：

| 失败项 | 原因 | 处理 |
|---|---|---|
| `必需文件齐全` | 打包时漏了文件 | 补回文件；若是手动改过结构，按包内清单还原 |
| `文档内部链接` | 改名 / 删文档后留下死链 | 按提示把链接改到实际存在的文件 |
| `生成链路已移除` | 包内出现了生成能力的代码或文档 | **这是本技能的红线**，必须清干净 |
| `组装输入体检` | `assemble_draft.py` 的坏输入拦截被改坏 | 还原 `validate_storyboard()` |
| `分辨率映射精度` | `RESOLUTION_MAP` 被改成了非标准值 | 按 [technical-rules.md](technical-rules.md) §5 的表恢复 |

## 步骤 5 下载失败对照表

先看脚本返回的 `status` / `error`：

| 现象 | 含义 | 处理 |
|---|---|---|
| `status=success` 且 `failure_count=0` | 真成功 | — |
| `status=success_degraded` | 本机没检测到剪映草稿目录，已导出到 `./capcut_draft_output/` | 草稿完整可用；装好剪映后用 `--target_dir "<草稿目录>"` 重跑 |
| `status=error` + `failure_count>0` | 有文件没下下来 | 重跑步骤 5；反复失败看下一条 |
| `error` 提到占位素材找不到原件 | 本机路径下文件已被移动 / 删除，或**跨机**执行 | 确认文件还在原路径；跨机请把原件拷到同路径或改用公网 URL |
| `error` 提到连接 / 超时 | 网络或组装服务不可达 | 确认能访问外网；`CAPCUT_BASE_URL` 若被改成过本机地址，改回默认 |
| `draft_id` 拿不到 | 组装根本没成功 | 回到步骤 4 看 stderr 的 `[ERROR]` 行 |

> ⚠️ **草稿在服务端每天清理一次** —— 组装完当天必须下载，隔天 `draft_id` 就失效了，只能重跑组装。

## 草稿打开后不对，怎么查

| 现象 | 常见原因 | 处理 |
|---|---|---|
| 某个镜头是黑的 / 没画面 | 该镜素材缺失，或 `duration` 比素材实际时长长 | 看 `materials.json` 该镜有没有 URL；视频是否比 `duration` 短 |
| 视频轨跑完就黑了 | 音轨段（音频 / BGM / 标题）末端越过了总时长，把画布拉长了 | 检查各段 `end` ≤ 各镜时长之和；脚本会打 `[WARN]` 提示已截断 |
| 字幕位置 / 字号不合适 | 字号与 Y 轴按比例硬编码，**没有环境变量** | 换比例，或直接改 `assemble_draft.py` 里两张样式表 |
| 字体没生效（变成剪映默认体） | 字体名没匹配上服务端字体库 | 用精确名 `SourceHanSansCN-Regular`（或 `_Regular` 下划线写法）；中文名会被静默忽略 |
| 素材挂到了错误的镜头 | `shot_id` 对不上 | 秒级检查两侧 `shot_id` 是否一致（`1` 与 `"1"` 视为同一条，其余值不匹配） |
| 打开 `draft_content.json` 报 JSON 错误 | **剪映已经打开过这个草稿**，文件被加密了 | 这是预期行为，不是坏文件 —— 核查要在下载后、用剪映打开前做 |

## 依赖缺失的边界行为

| 缺什么 | 会怎样 |
|---|---|
| `requests` | 组装脚本 import 即失败（exit 3，打印安装指引）；`download_draft.py` 不受影响（纯标准库） |
| `mutagen` | 组装脚本 import 即失败（exit 3）—— 时长实测依赖它 |
| `pyJianYingDraft` | 只有路线 B 第 ④ 步（本地直写草稿）不可用，exit 3；第 ③ 步 MP4 渲染与路线 A 全链路不受影响 |
| **ffmpeg**（外部程序） | 路线 B 第 ① 步（探测素材）/ 第 ③ 步（渲 MP4）**exit 3**；草稿链路不受影响 |
| 安装命令 | 基础：`<PY> -m pip install requests mutagen -i https://pypi.tuna.tsinghua.edu.cn/simple`<br>路线 B 追加：`<PY> -m pip install pyJianYingDraft imageio-ffmpeg -i https://pypi.tuna.tsinghua.edu.cn/simple`<br>（**必须用运行技能的那个解释器**；带 `-i` 走国内镜像，实测比官方源快两个数量级） |

> **ffmpeg 不需要用户自己装**：pip 的 `imageio-ffmpeg` 自带全平台预编译 ffmpeg（wheel≈31MB，
> 构建含 libass / libx264 / aac），装完脚本会自动找到它，**不必配 PATH**。
> 它不含 ffprobe，但脚本在缺 ffprobe 时会自动改用 `ffmpeg -i` 解析流信息
> （字段与 ffprobe 逐项一致，仅 duration 精度 0.01s）—— **无需任何额外处理**。

> 判断解释器：`<PY> -c "import sys; print(sys.executable)"`。装到了别的环境里照样报缺失。

## 没装剪映能不能用

能。**剪映不是运行前提**：

- 装了且探测到草稿目录 → 草稿直接落进去，打开剪映就能看到
- 没装 / 探测不到 → 导出到 `./capcut_draft_output/<draft_id>/`，`exit 0`，**草稿内容完整**
- 也可以完全绕开探测：`--target_dir "任意目录"` 或环境变量 `CAPCUT_MATE_DRAFT_DIR`

## 平台边界（引擎做不到的事）

| 项 | 边界 |
|---|---|
| 画布比例 | 支持 9:16 / 16:9 / 1:1 / 3:4 / 4:3；其他比例回落 9:16 |
| 分辨率 | 支持 480p / 720p / 1080p |
| 字幕样式 | 只开放颜色 / 对齐 / 字体；字号与 Y 轴按比例硬编码 |
| 素材上传 | 无需上传：本机素材走占位 URL，服务端不校验 URL 可达性 |
| 跨机 | 占位素材在另一台机器上不可用（见 [technical-rules.md](technical-rules.md) §8） |

## 两处容易误判为 bug 的上游约定

1. `styles[].font` 里的 `"path": "D:"` 是**刻意占位符** —— 剪映打开后会自动改写为真实字体路径
2. 草稿开头 **2 条空 video 轨**（`name="main_track"`、`segments=0`）是 `create_draft` 的标准初始结构

## 排错方法论（本技能历史上的教训）

1. **"跑完了" ≠ "跑对了"**：`status=success` 必须与 `failure_count=0` 同时成立才算成功。
2. **`exit 0` ≠ "规则生效了"**：历史上出现过「用了中文中括号的 font 键根本没被读取，但流程照样跑完」。凡"某参数没生效"，先确认它真的被脚本消费了。
3. **改规则要连锚点一起改**：校验脚本里的判定字符串与文档标题是一对，改了一边必须改另一边，否则校验会变成假红灯（或假绿灯）。
4. **匹配要精确到段内 / 守卫语句本体**：对整篇文档做裸串匹配会被"历史记录""交叉引用"骗过 —— 判定规则是否存在，要匹配规则本体的那一行。
5. **缺文件不能让校验脚本崩掉**：`selfcheck` 承诺的是「打印 FAILED + 逐条原因」，不是吐 traceback。
