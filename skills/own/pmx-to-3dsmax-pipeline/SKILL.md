---
name: pmx-to-3dsmax-pipeline
description: MMD PMX 模型转 3ds Max 的管线资产与骨骼装配调试：PMX 解析、骨骼语义分类、OBJ/FBX 导出、Biped 装配、真机缺陷诊断与测试回归，附 MAXScript 语法检查与非 ASCII 处理。当任务涉及 PMX/MMD 模型导入 3ds Max、Biped 骨骼装配、骨骼语义分类、IK/物理/表情、脚掌分界、手指末节、膝铰链轴或模型转换报错时使用。触发词：PMX、MMD、3ds Max、Biped、骨骼装配、膝轴、morph、MAXScript。
---

# PMX → 3ds Max 转换管线

本地工作副本、源 PMX、3ds Max 可执行文件路径均由调用方在运行时通过环境变量指定，本技能不绑定机器路径或仓库地址。

## 转换链路

```text
PMX 解析（scripts/pmx.py）
  → 语义分类（scripts/semantic.py：skeleton / control / morph）
  → OBJ / split OBJ 导出
  → Blender 无界面导出 FBX
  → 3ds Max 导入并另存 .max（scripts/max_import_*.ms）
```

- GUI / CLI 双入口：无参数启动 GUI；带参数走 CLI。
- 远程驱动采用「截屏 + 模拟鼠标键盘」桌面回路，主窗口标题表示可交互状态就绪。
- 工具：`scripts/check_ms_syntax.py` 做 MAXScript 语法检查；`scripts/make_ascii_copy.py` 处理非 ASCII 源码。
- 运行时环境变量：`MAX_EXE`、`PMX_SRC`、`MMD_WORKDIR`。

## 骨骼语义分类

把每根 PMX 骨分为三类：
- `skeleton`：主体骨架，参与 Biped 构建。
- `control`：零长度 IK 骨与末端带 IK 特征的控制骨，需剔除或特殊处理。
- `morph`：表情/形态相关骨。

标准人形骨名映射以 `configs/pmx_definition.json` 为准，配置缺失或损坏时回退内置标准集；胸部修复、膝铰链轴、脚掌分界、手指末节长度在迭代中逐项校正。

## 真机缺陷诊断表

| 症状 | 根因 | 处理要点 |
|---|---|---|
| 脚掌分界位置错误 | 足骨/趾骨长度关系不符结构 | 分界应在鞋长约 58.6%，贴鞋尖属错误 |
| 手指末节盒过长 | 非拇指末节按统一比例生成 | 单独校正末节长度 |
| 膝绕前后轴折 | 铰链轴选错 | 必须绕左右轴折（前后折） |
| 脚踝 X 是宽度不是长度 | 误把脚骨 X 当长度 | 按轴向语义重读数据 |
| 肘穿模 / 裙骨父级 | 长度对但位置或父级错 | 先改父级与位置，不重复调长度 |

- 每次修复都要真机截图对照（当前 vs 期望），不只靠数值推断；修复后跑测试套件并留真机产物。

## 版本管理

- 推送前先确认哪个目录有 `.git`、当前提交领先/落后关系；不假设副本是权威源，不直接把本地副本当成唯一版本。
- 历史交接材料在对应工作副本内，由调用方指定路径后读取。

## 验证清单

1. 确认权威副本与源 PMX 文件。
2. 运行转换，检查 OBJ/FBX 非空。
3. 导入 3ds Max 并另存 `.max`。
4. 真机截图对照关键骨骼：脚掌分界、手指末节、膝轴、裙骨父级、胸部。
5. 运行测试套件，记录通过数，改动可回滚。
