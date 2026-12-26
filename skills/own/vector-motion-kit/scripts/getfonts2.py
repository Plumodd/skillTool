#!/usr/bin/env python3
"""从 google/fonts GitHub 仓库下载字体文件（TTF）。

用法:
  python getfonts2.py <outdir> <slug> [<slug> ...]
  slug 例如 outfit / nunito / dmsans
"""
import json
import os
import re
import subprocess
import sys

API = 'https://api.github.com/repos/google/fonts/contents/ofl/%s'


def curl(url, out=None):
    cmd = ['curl', '-s', '-m', '60', '-L', url]
    p = subprocess.run(cmd, stdout=subprocess.PIPE)
    if out:
        with open(out, 'wb') as f:
            f.write(p.stdout)
        return len(p.stdout)
    return p.stdout


def main():
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    for slug in sys.argv[2:]:
        raw = curl(API % slug)
        try:
            items = json.loads(raw)
        except Exception:
            print('MISS %s (api)' % slug)
            continue
        if isinstance(items, dict):
            print('MISS %s: %s' % (slug, items.get('message', '?')))
            continue
        ttf = [i for i in items if i['name'].lower().endswith('.ttf')]
        if not ttf:
            print('MISS %s (no ttf) :: %s' % (slug, [i['name'] for i in items][:6]))
            continue
        for it in ttf:
            name = it['name'].replace('[', '').replace(']', '')
            path = os.path.join(outdir, name)
            n = curl(it['download_url'], path)
            print('OK   %-34s %8d bytes' % (name, n))


if __name__ == '__main__':
    main()
