# 质量门禁与排错

## 门禁清单

校验入口：`python tools\migrate.py --check`。`archive\` 与 `suppressed` 目录不参与统计。

### FAIL（必须修）

1. 每个 `skills\<vendor>\<skill>\` 目录都有 `SKILL.md`。
2. frontmatter 可解析，`name` 非空且与目录名一致。
3. 自有技能（`skills\own\`）目录内无 `README.md`、`INSTALL.md`、`CHANGELOG.md`、`QUICK_REFERENCE.md`。
4. 无 `.env`、密钥、token、凭据文件。

### WARN（记录并判断是否可接受）

1. `description` 缺失或短于 20 字符。
2. `SKILL.md` 超过 500 行（逼近上限就拆 references）。
3. 技能目录体积超过 8 MB（模板类 assets 需在合并族报告里写明理由）。
4. 单文件超过 20 MB。
5. `.md` / `.py` 中出现配置 `tools\skilllib.config.json` 的 `out_of_library_paths` 列出的库外绝对路径或用户目录占位符；命中即列出文件。
6. CSV 唯一技能行数与实际目录数不一致（多族并行改造期间允许滞后，收尾重建后复核）。
7. 第三方镜像保留的附加说明文件。

> 改造期间 WARN 允许存在；不得为消灭 WARN 去删改别的族正在改造的技能文件。脚本报错或崩溃必须修到能跑完。

## 排错

| 现象 | 处理 |
|---|---|
| 同名目录突然多出 `<name>-2` | 指纹不一致：核对库内副本内容后再重建索引 |
| `--check` 报技能数与 CSV 行数不符 | 先 `--scan` 看实时目录；全库索引由收尾环节 `--apply` 重建，不要手改 CSV |
| 复制中断留下残缺目录 | 删掉半成品重跑，不修补 |
| 迁移后磁盘暴涨 | 检查是否漏配排除表（媒体、模型权重、`node_modules`） |
| 报库外路径占位符 | 把绝对路径/用户目录改成锚定库根的相对路径；第三方镜像记为上游风险，不强行改写 |
| 第三方技能缺许可证 | 索引标 `license: unknown`，保留原文件不动 |

## manifest

每次 `--apply` 落一份 `manifests\manifest-<时间戳>.json`，记录时间、库根、扫描模式、跳过清单、错误清单、新增/去重统计：

```json
{
  "started_at": "2026-11-25T20:51:00+08:00",
  "root": "<库根>",
  "scan_mode": "local",
  "copied": 0,
  "deduped": 0,
  "unchanged": 182,
  "skipped_large": 0,
  "errors": []
}
```

迁移结果以 manifest 为准。

## 技能目录范式

```text
skills\own\<skill-name>\
├── SKILL.md
├── references\
│   └── <topic>.md
├── scripts\
│   └── <tool>.py
└── assets\
    └── <template>
```

`SKILL.md` 正文用祈使句，≤500 行；`references\` 只放按需加载的细节，不重复 SKILL.md 已有内容。
