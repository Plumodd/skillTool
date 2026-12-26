# WSL、容器与虚拟化

> 读这份之前：已确认问题在子系统/虚拟化层；启用功能、安装发行版属变更操作，先说明影响并取得确认。

## 1. WSL 启用与安装

- 前置：Windows 已开启虚拟化（BIOS/固件层），“虚拟机平台”与“适用于 Linux 的 Windows 子系统”功能可用。
- 启用功能必须在 **PowerShell** 中执行 DISM；Git Bash 会把 `/online` 当路径吞掉（报错 87）。
- 启用后退出码 **3010 表示需要重启**；重启后再继续：

```powershell
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
# 重启后：
wsl --update
wsl --install -d Ubuntu
```

- 版本管理：`wsl --list --verbose` 查看发行版与 WSL 版本；`wsl --set-version <发行版> 2` 切换版本。
- 安装后首次启动需设置 Linux 用户；发行版安装位置、镜像导入等操作按官方文档执行。

## 2. 网络与路径

- **代理**：WSL 内访问 Windows 宿主服务时，注意宿主代理对 localhost 的劫持；按 `install-and-switch.md` 的 NO_PROXY 口径处理。
- **路径转换**：Windows 路径传入 WSL 前用 `wslpath -u '<Windows 路径>'` 转 `/mnt/c/...` 形式；在 WSL 外拼接路径时手工转换，避免混用两种斜杠。
- **宿主互访**：WSL2 访问 Windows 宿主服务用宿主 IP（`/etc/resolv.conf` 或网关地址），不是 `127.0.0.1`。

## 3. 容器后端

- Docker Desktop / 容器引擎以 WSL2 为后端时，先确认 WSL2 与虚拟化就位，再安装桌面端或引擎。
- 容器镜像拉取、compose 编排、镜像构建细节属于容器专项；本族只排查 WSL/虚拟化底座与网络连通性。

## 4. GPU 与新架构兼容提示

- WSL 内调用 GPU：Windows 侧装好 NVIDIA 驱动后，WSL2 内可直接 `nvidia-smi`；不需要在 WSL 内单独装显卡驱动。
- 新架构显卡（如 Blackwell / sm_120）上，部分编译型算子库可能缺少对应架构构建：
  - 注意力后端优先选有适配构建的方案；flash-attn 若无对应架构 wheel/源码构建，不要强行编译，换用可用后端（如 xformers + cutlass 路径）。
  - 装二进制 wheel 时核对 CUDA 版本与架构标签；按直接文件名 + `--no-deps` 安装可避免解析到不匹配的同名包。
  - 显存碎片 OOM 可尝试 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`；降模型规模/分辨率是兜底手段。
- 模型下载走镜像源时，按镜像文档设置端点变量；若下载后端绕过镜像直连官方源导致 401，禁用对应直连后端后重试。

## 5. 边界

- 具体模型仓库部署、依赖编译、模型权重离线化、产物格式验证等属于对应专项技能；本文件只提供 WSL/虚拟化底座与通用兼容判据。
- 归档成员中绑定单一模型与 `/root` 固定路径的部署脚本未移植；需要时从归档取回并按当前环境调整路径。

## 6. 常见问题

| 症状 | 排查方向 |
|---|---|
| `wsl` 命令不存在/功能未启用 | 回到第 1 节启用两个功能；确认已重启 |
| 启用后仍报虚拟化未开启 | 进固件确认虚拟化已开启；检查 Hyper-V/虚拟机平台依赖 |
| WSL 内访问宿主服务不通 | 核对宿主 IP 与 NO_PROXY；确认宿主服务监听地址不是仅本机回环 |
| 拉取镜像/模型 401 | 检查镜像端点变量与直连后端绕过问题 |
| CUDA 算子报架构不支持 | 核对 wheel/编译目标架构；换有适配构建的后端 |
| 显存 OOM | 降规模/分辨率；确认显存碎片回收配置；监控峰值显存 |
