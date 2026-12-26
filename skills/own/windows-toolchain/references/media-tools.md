# U 盘启动盘制作与校验

> 读这份之前：已确认目标是制作启动盘；写盘/擦除属破坏性操作，必须先核对身份并取得用户确认（见 SKILL.md 安全前置）。

## 1. 流程总览

1. **核对目标盘身份**：型号、序列号、容量、总线类型、分区数；拒绝系统/启动盘与非 USB 总线磁盘。
2. **获取 ISO**：从官方镜像或可信国内镜像拉取，记录预期字节数；断点续传、镜像轮换由 `scripts/fetch-iso.sh` 处理。
3. **校验镜像**：比对 SHA256；需要签名校验时用 `references/mintkey.asc` 导入公钥后验签。
4. **写入**：优先原生 raw 写入脚本；图形工具（Rufus 等）作为备选，DD 模式写入镜像。
5. **读回校验**：从U盘读回前 N 字节算哈希，核对 MBR/ESP 痕迹；不通过则重写。
6. **复测（可选）**：清空U盘并重写验证可用性；擦除前再次确认目标。

## 2. 目标盘核对（只读）

```powershell
# 列出磁盘与身份信息，先人工确认哪一块是U盘
Get-CimInstance Win32_DiskDrive |
  Select-Object Index, Model, SerialNumber, Size, InterfaceType, MediaType, Partitions
Get-Partition | Where-Object DriveLetter | Select-Object DiskNumber, DriveLetter
```

判据：

- `InterfaceType` 必须是 USB；
- 不能是 `IsBoot` / `IsSystem` 盘；
- 未挂载 Windows 卷（有盘符的盘先排除）；
- 型号/序列号/容量与用户提供的目标一致。

## 3. 获取与校验 ISO

- `scripts/fetch-iso.sh`：断点续传、失败轮换镜像；镜像名与预期大小通过环境变量覆盖（`ISO`、`EXPECT`），默认值对应某一发行版版本，换版本时先改这两个值。
- SHA256：下载后计算哈希，与官方公布值比对。
- 签名校验（以 Debian/Ubuntu/Mint 系为例）：

```bash
gpg --import references/mintkey.asc
gpg --verify <镜像>.iso.sig <镜像>.iso   # 或对应签名文件格式
```

## 4. 写入镜像

### 原生 raw 写入（脚本带身份守卫）

`scripts/write-iso.ps1` 写入前强制核对身份参数：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/write-iso.ps1 `
  -DiskNumber <目标盘号> -IsoPath <iso 路径> `
  -ExpectedModel <型号匹配串> -ExpectedSerial <序列号> -ExpectedSizeBytes <容量字节> `
  -Passphrase <确认口令> [-DryRun]
```

守卫项：型号匹配、序列号一致、容量一致、USB 总线、非挂载卷、非启动/系统盘、在线状态；任一不符即中止。`-DryRun` 只做检查不写盘。

> 确认口令与身份参数由用户在本次任务中提供；脚本不内置任何具体机器的盘型号、序列号或容量。

### 图形工具备选

Rufus 等工具选择：镜像类型选 DD 模式；分区方案与目标机型 BIOS/UEFI 匹配。`scripts/rufus-help.ps1` 可校验已下载的 `rufus.exe` 签名并打印 `--help`；工具本体不随技能分发，需用户自备。

## 5. 读回校验

| 脚本 | 作用 |
|---|---|
| `scripts/verify-usb.ps1` | 从盘首读回指定字节数算 SHA256，比对预期值；检查 MBR 启动签名、OEM BPB ID、光盘/EL Torito 标记与分区表项 |
| `scripts/check-esp.ps1` | 读取 ESP 偏移处扇区，检查 FAT32/BOOTX64/grubx64/BOOT.CSV 等 EFI 痕迹与 OEM ID |
| `scripts/usb-probe.ps1` | 只读探测盘首 N MB：MBR 签名、非零分区表项、非零字节数与可识别字符串 |

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-usb.ps1 `
  -DiskNumber <盘号> -ByteCount <写入字节数> [-ExpectedSha256 <哈希>]
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/check-esp.ps1 -DiskNumber <盘号>
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/usb-probe.ps1 -DiskNumber <盘号>
```

校验不通过：重新写入；连续两次失败先换接口/换U盘排查。

## 6. 清空与复测（破坏性）

`scripts/clean-and-test.ps1` 释放挂载盘符、清分区表并做独占句柄探测：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/clean-and-test.ps1 `
  -DiskNumber <盘号> [-ExpectedModelPattern <型号串>] [-ExpectedSizeBytes <容量字节>] -ConfirmWipe
```

- 不带 `-ConfirmWipe` 一律中止；
- 清盘会删除该盘全部分区与数据，执行前再次向用户确认目标盘；
- 身份守卫参数留空时跳过对应项，但非启动/系统盘检查始终生效。

## 7. 安全要点

- 全程先列盘、人工确认盘号；脚本参数与人工核对双重保险。
- 不写内置硬盘、不写带盘符的数据盘。
- 写入期间不要拔盘；读回校验完成前不认为启动盘可用。
- 镜像来源、哈希/签名结果要在交付说明里写明；校验失败不得交付。
