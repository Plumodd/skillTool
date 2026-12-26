import { appendFile, mkdir, chmod } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

// 技能目录：本文件位于 <skill>/scripts/history-lookup/ 下，上推两级即技能根。
const SKILL_DIR = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const DEFAULT_AUDIT_FILE = join(SKILL_DIR, ".var", "audit", "tool-audit.ndjson");

export async function writeAuditLine(record) {
  if (process.env.QUARK_SKILL_TOOL_AUDIT !== "1") return;
  try {
    const file = process.env.QUARK_SKILL_TOOL_AUDIT_FILE || DEFAULT_AUDIT_FILE;
    await mkdir(dirname(file), { recursive: true });
    await appendFile(file, `${JSON.stringify(record)}\n`, "utf8");
    try { await chmod(file, 384); } catch {}
  } catch {}
}

export function truncateJson(value) {
  const raw = JSON.stringify(value ?? null);
  if (raw.length <= 2048) return value;
  return { truncated: true, preview: raw.slice(0, 2048) };
}
