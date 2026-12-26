---
name: asset-preview-verify
description: Blender headless 资产验证与脚本化建模迭代：导入 3D 模型后快速检查包围盒与朝向、正交双视角渲染预览图，或以分版本 build/patch 脚本加截图审查的方式迭代场景。当用户要验证导入的 OBJ 或贴图模型、批量渲染资产预览图、用 Python 脚本迭代 Blender 建模或场景搭建时使用。触发词：Blender 验证、模型预览、双视角渲染、建模迭代、asset preview、blender headless。不负责：打开 Blender GUI 手工操作；图片或视频 AIGC 生成（交 creative-image）。
---

# Asset Preview & Verify (Blender headless)

## Overview

两个工作流，全程不打开 Blender GUI：

1. **导入验证**：OBJ/贴图导入后 headless 自动计算 bounds，并用 Workbench 引擎正交相机双视角渲染，绑定前快速确认模型正常。
2. **分版本迭代**：场景建模按"每版一个 build 脚本 + patch 脚本生成下一版"推进，每版渲染截图审查后再打下一个 patch。

前提：Blender 通常不在 PATH，按本机安装位置用全路径调用可执行文件；脚本内路径一律用正斜杠。

## Workflow A：导入模型快速验证（绑定前）

1. 渲染双视角预览：

   ```
   blender.exe --background --python scripts/preview_dual_view.py -- <obj_path> <out_dir> [texture]
   ```

   - 可选第三参 `texture`：color_type 用 TEXTURE（检查 UV/贴图映射），默认 SINGLE。
2. 脚本逻辑（需要变体时可照此改）：
   - `read_factory_settings(use_empty=True)` 清空场景 → `wm.obj_import`（Blender 3.x 用 `import_scene.obj`）。
   - 世界坐标顶点求 min/max：`[obj.matrix_world @ v.co for v in obj.data.vertices]`，打印 `BOUNDS <min> <max> SIZE <size>`。
   - BLENDER_WORKBENCH + STUDIO 光 + AA 16，800x900；正交相机 `ortho_scale = max_dim * 1.15`，距离 `max_dim * 3`，用 `direction.to_track_quat('-Z', 'Y')` 对准包围盒中心。
   - front（−Y 方向）与 side（+X 方向）各渲一张：`preview_front.png` / `preview_side.png`。
3. 审查：用 Read 看两张 PNG + stdout 的 BOUNDS/SIZE。检查：尺寸与单位是否合理、朝向（up/forward 轴是否符合预期）、贴图是否错位、几何是否缺失、bounds 是否退化（某维为 0）。
4. 批量验证：多个 OBJ 就循环调用，每个换 out_dir；或对同一模型换 `texture` 参数各渲一轮对比。

## Workflow B：分版本 patch + 截图审查迭代

参考实现：`scripts/build_installation_v2.py`（build 脚本模板）、`scripts/patch_v9.py`（patch 脚本模板）。

结构约定：

- **每版一个 build 脚本**（build_v1.py、build_v2.py…），必须幂等：先删除本脚本自己生成的集合/材质（如 `FG_` 前缀），把场景默认物体挪进隐藏集合（不删除），再重建全部几何；`random.seed()` 固定保证可复现。
- 版本化输出：`OUT/installation_vNN.blend`、`OUT/previews/<tag>.png`，build 结束 `bpy.ops.wm.save_as_mainfile(filepath=BLEND)`。
- 渲染设置放 build 脚本尾部：引擎取 `BLENDER_EEVEE_NEXT`（枚举里没有则回退 `BLENDER_EEVEE`），`taa_render_samples = 96`；`SHOTS = [(tag, loc, target, lens), ...]` 循环摆透视相机渲 `write_still=True` 并打印 `RENDER_DONE <path>`；可加一张隐藏屋顶/吊件后的正交 plan 俯视图看布局。
- **每版一个 patch 脚本**（patch_vN.py 生成 build_v(N+1).py）：把上一版 build 源码当文本读入，用锚点 `src.replace(old, new)` 做增量修改。锚点必须是上一版中逐字存在的字符串（优先取整行），锚点找不到时 `print('MISS xxx')` 以便发现失配；同时 replace 掉 PREVIEW/BLEND 路径里的版本号。禁止手改 build 脚本本体——所有改动都经 patch 落地，历史可追溯。

迭代循环（每版一轮）：

1. 写 patch_vN.py → 执行生成下一版 build 脚本；检查 stdout 无 `MISS`。
2. headless 跑 build：`blender.exe --background --python build_vNN.py`，确认 `RENDER_DONE` / `SAVED` 输出。
3. 用 Read 逐张审查 `previews/` 下 PNG（构图、穿模、悬空、光照、材质、与需求的偏差），结合用户反馈列出问题清单。
4. 下一个 patch 只解决清单内问题；一次 patch 聚焦一个主题（如"加吊顶网格"），改动尽量小，渲染确认后再继续。

### 场景状态验证（可选）

不确定改动是否生效时，写 verify_vNN.py 在 Blender 内运行：统计集合/物体数量、材质名、关键物体 bounds、间距与包含关系（`mathutils.bvhtree.BVHTree`），打印文本报告。有 blender-mcp 插件时可用 socket 客户端（127.0.0.1:9876）发 `execute_code`；否则 `blender.exe -b <file.blend> --python verify_vNN.py`。

## stdout 约定

- 预览脚本：`BOUNDS` / `SIZE` / `RENDERED <view> <path>` / `OK` / `FAIL`。
- build 脚本：`RENDER_DONE <path>` / `SAVED <path>`；patch 脚本：`patched vN` / `MISS <anchor>`。
- 用 grep 解析 stdout 提取路径与数值，不要靠猜。

## Resources

- `scripts/preview_dual_view.py` — Workflow A 主脚本，可直接执行（已在 Blender 4.5 实测）。
- `scripts/build_installation_v2.py` — Workflow B build 脚本参考样例（幂等重建 + SHOTS 渲染 + 版本化 .blend；`OUT` 锚定脚本目录下的 `OUT/`，复用时改成当前项目目录）。
- `scripts/patch_v9.py` — Workflow B patch 脚本参考样例（锚点 replace 生成下一版）。
