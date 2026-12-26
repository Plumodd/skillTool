"""阶段 A 前置打包：创建输出目录并写入模式标记（替代原来多轮目录操作）。

用法:
    python3 prepare_run.py <输出根目录> <general|industry>

行为:
    在输出根目录下创建 时间戳-8位随机后缀 的子目录，写入 mode.txt。
    stdout 仅输出创建的输出目录绝对路径（供 shell 捕获），其余信息走 stderr。
"""
import hashlib
import os
import sys
from datetime import datetime


def main() -> None:
    if len(sys.argv) < 3:
        print(f"用法: python3 {sys.argv[0]} <输出根目录> <general|industry>", file=sys.stderr)
        sys.exit(1)
    root = os.path.abspath(sys.argv[1])
    mode = sys.argv[2].strip()
    if mode not in ("general", "industry"):
        print(f"FAIL: 模式必须是 general 或 industry，收到: {mode}", file=sys.stderr)
        sys.exit(1)

    os.makedirs(root, exist_ok=True)
    suffix = hashlib.md5(os.urandom(16)).hexdigest()[:8]
    name = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + suffix
    out_dir = os.path.join(root, name)
    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(out_dir, "mode.txt"), "w", encoding="utf-8") as f:
        f.write(mode)

    print(out_dir)


if __name__ == "__main__":
    main()
