# Python 常用片段（标准库）

> 读它之前：需要在脚本外补一段遍历、哈希或统计逻辑；读它之后：优先复用本族脚本，
> 片段仅用于理解与小改。

## 只读遍历（不跟随链接）

```python
from pathlib import Path

for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
    dirnames[:] = [d for d in dirnames if not os.path.islink(os.path.join(dirpath, d))]
    for name in filenames:
        f = Path(dirpath) / name
```

## 分块哈希

```python
import hashlib

def hash_file(path, algo="sha1", chunk=1 << 20):
    h = hashlib.new(algo)
    with open(path, "rb") as fp:
        while True:
            data = fp.read(chunk)
            if not data:
                break
            h.update(data)
    return h.hexdigest()
```

## 目录体积统计

```python
def dir_size(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
```

## 清单落盘（JSON，UTF-8）

```python
import json
from pathlib import Path

Path(manifest_path).write_text(
    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
```

## 安全命名（去非法字符）

```python
import re
INVALID = re.compile(r'[\\/:*?"<>|]')
safe = INVALID.sub("_", raw_name)
```

## 冲突唯一目标

```python
def unique_dst(directory: Path, name: str) -> Path:
    candidate = directory / name
    if not candidate.exists():
        return candidate
    stem, suffix = os.path.splitext(name)
    i = 2
    while True:
        candidate = directory / f"{stem}-{i}{suffix}"
        if not candidate.exists():
            return candidate
        i += 1
```

## 库根锚点

脚本引用库内文件时用 `scripts/_paths.py` 的 `lib_root()`（锚定
`Path(__file__).resolve().parents[4]`），不写绝对路径、不引用库外目录。
