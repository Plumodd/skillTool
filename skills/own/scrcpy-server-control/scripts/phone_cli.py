#!/usr/bin/env python3
"""adb 手机常用操作：相机占用检测 / 安全推送（显式远程名 + 媒体扫描）/ 常亮状态读取。"""
import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000 if os.name == 'nt' else 0


def find_adb():
    cands = [os.environ.get('ADB_PATH')]
    for env in ('ANDROID_HOME', 'ANDROID_SDK_ROOT'):
        root = os.environ.get(env)
        if root:
            cands.append(os.path.join(root, 'platform-tools', 'adb.exe' if os.name == 'nt' else 'adb'))
    cands.append(shutil.which('adb'))
    for c in cands:
        if c and os.path.exists(c):
            return c
    return 'adb'


def adb(args, serial=None, timeout=30):
    argv = [find_adb()] + (['-s', serial] if serial else []) + args
    r = subprocess.run(argv, capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).decode('utf-8', 'replace').strip()
        raise SystemExit(msg or f'adb exit {r.returncode}')
    return r.stdout.decode('utf-8', 'replace')


def pick_serial(explicit=None):
    if explicit:
        return explicit
    for line in adb(['devices']).splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == 'device' and not parts[0].startswith('emulator-'):
            return parts[0]
    raise SystemExit('没有已授权的 USB 设备')


def cmd_camera(ns):
    text = adb(['shell', 'dumpsys media.camera'], pick_serial(ns.serial))
    m = re.search(r'Active Camera Clients:(.*?)(?:\nAllowed User IDs:|\Z)', text, re.S)
    body = m.group(1).strip() if m else ''
    active = bool(body) and body != '[]'
    print('ACTIVE' if active else 'IDLE')
    return 0


def cmd_push(ns):
    serial = pick_serial(ns.serial)
    done = 0
    for src in ns.files:
        name = os.path.basename(src.rstrip('\\/'))
        remote = f'/sdcard/Download/{name}'
        adb(['push', src, remote], serial, timeout=600)
        quote = shlex.quote(f'file://{remote}')
        adb(['shell', f'am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d {quote}'],
            serial, timeout=20)
        print(f'pushed {src} -> {remote}')
        done += 1
    print(f'{done}/{len(ns.files)} 完成')
    return 0


def cmd_stayon(ns):
    value = adb(['shell', 'settings get global stay_on_while_plugged_in'], pick_serial(ns.serial))
    print(value.strip())
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--serial', help='目标设备 serial（默认取第一台非模拟器在线设备）')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('camera', help='相机占用检测：打印 ACTIVE/IDLE').set_defaults(fn=cmd_camera)
    p = sub.add_parser('push', help='推送文件到 /sdcard/Download（显式名 + 媒体扫描）')
    p.add_argument('files', nargs='+')
    p.set_defaults(fn=cmd_push)
    sub.add_parser('stayon', help='读取 stay_on_while_plugged_in').set_defaults(fn=cmd_stayon)
    ns = ap.parse_args()
    return ns.fn(ns)


if __name__ == '__main__':
    sys.exit(main())
