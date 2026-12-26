# -*- coding: utf-8 -*-
"""Securely fetch and deliver the registered unit-composition HTML artifact."""
import argparse
import csv
import errno
import hashlib
import io
import json
import os
import pathlib
import random
import re
import socket
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

try:
    import msvcrt
except ImportError:  # POSIX
    msvcrt = None

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.abspath(os.path.join(HERE, '..', 'index.csv'))
ALLOWED_HOSTS = {'cdn.sm.cn'}
CLAW_MOUNT_ROOT = '/root'
REQUIRED = {
    '口令码', '工作台', '品类', 'HTML云端地址', 'HTML原始文件名',
    '交付文件名', 'HTML字节', 'HTML_md5', '兼容口令码'
}
EXIT = {
    'not_found': 1, 'index_invalid': 2, 'network_failed': 3,
    'integrity_failed': 4, 'storage_failed': 5, 'input_invalid': 6,
    'resource_invalid': 7, 'resource_unavailable': 8,
    'resource_denied': 9, 'environment_denied': 10,
    'internal_error': 11, 'cancelled': 130,
}


class Failure(Exception):
    def __init__(self, status, detail=''):
        super().__init__(status)
        self.status = status
        self.detail = detail


def emit(payload, code=0):
    print(json.dumps(payload, ensure_ascii=False, separators=(',', ':')))
    return code


def safe_url(value):
    try:
        parsed = urllib.parse.urlparse(str(value or ''))
        port = parsed.port
    except ValueError:
        raise Failure('resource_invalid')
    if (parsed.scheme != 'https' or parsed.hostname not in ALLOWED_HOSTS
            or port not in {None, 443} or parsed.username is not None
            or parsed.password is not None):
        raise Failure('resource_invalid')
    return value


def safe_name(value):
    value = str(value or '')
    if (not value or '\x00' in value or os.path.isabs(value)
            or os.path.basename(value) != value or value in {'.', '..'}):
        raise Failure('resource_invalid')
    return value


def load_index():
    try:
        with open(INDEX, encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or not REQUIRED.issubset(set(reader.fieldnames)):
                raise Failure('index_invalid')
            rows = list(reader)
    except Failure:
        raise
    except Exception:
        raise Failure('index_invalid')
    if not rows:
        raise Failure('index_invalid')
    by_phrase = {}
    seen_codes = set()
    for row in rows:
        phrase = row.get('口令码') or ''
        match = re.fullmatch(
            r'(?:单元作文工作台|单元测试工作台|学习小游戏工作台|学习工作台|教学动画工作台|班级座位工作台|成绩分析工作台|教学游戏工作台|学习打卡工作台|班主任工作台|生活习惯培养工作台|班级常规工作台|教师与家长沟通工作台|教师工作台|个人工作台|效率习惯养成工作台|个人数字自律工作台|家庭管理工作台|家庭积分打卡工作台)([a-z0-9]{4})',
            phrase)
        if not match:
            raise Failure('index_invalid')
        code = match.group(1)
        if (code in seen_codes or not any(ch.isalpha() for ch in code)
                or not any(ch.isdigit() for ch in code)):
            raise Failure('index_invalid')
        seen_codes.add(code)
        legacy = row.get('兼容口令码') or ''
        if legacy and legacy != '单元作文' + code:
            raise Failure('index_invalid')
        safe_url(row.get('HTML云端地址'))
        safe_name(row.get('HTML原始文件名'))
        safe_name(row.get('交付文件名'))
        if not re.fullmatch(r'[0-9a-f]{32}', row.get('HTML_md5', '')):
            raise Failure('index_invalid')
        try:
            if int(row.get('HTML字节', '')) <= 0:
                raise ValueError
        except ValueError:
            raise Failure('index_invalid')
        for entry in (phrase, legacy):
            if not entry:
                continue
            if entry in by_phrase:
                raise Failure('index_invalid')
            by_phrase[entry] = row
    return by_phrase


def resolve_query(query):
    by_phrase = load_index()
    text = str(query or '').strip()
    if not text:
        raise Failure('input_invalid')
    if sum(text.count(phrase) for phrase in by_phrase) != 1:
        raise Failure('not_found')
    if text in by_phrase:
        return by_phrase[text]
    matches = []
    for phrase, row in by_phrase.items():
        for found in re.finditer(re.escape(phrase), text):
            start, end = found.start(), found.end()
            before = text[start - 1] if start else ''
            after = text[end] if end < len(text) else ''
            identifier_chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_'
            if ((not before or before not in identifier_chars)
                    and (not after or after not in identifier_chars)):
                matches.append(row)
    unique = {row['口令码']: row for row in matches}
    if len(matches) != 1 or len(unique) != 1:
        raise Failure('not_found')
    return next(iter(unique.values()))


def usable_output_directory(path):
    """只接受绝对、非文件系统根且当前进程可写的目录。"""
    try:
        path = os.path.realpath(os.path.abspath(str(path or '')))
        if path == os.path.dirname(path):
            return False
        return os.path.isdir(path) and os.access(path, os.W_OK | os.X_OK)
    except (OSError, TypeError, ValueError):
        return False


def prepare_output_directory(path):
    """创建宿主或进程选定的目录；用户请求无法控制此路径。"""
    try:
        if not path or not os.path.isabs(str(path)):
            return None
        normalized = os.path.realpath(os.path.abspath(str(path)))
        if normalized == os.path.dirname(normalized):
            return None
        os.makedirs(normalized, exist_ok=True)
        return normalized if usable_output_directory(normalized) else None
    except (OSError, TypeError, ValueError):
        return None


def claw_mount_path(path):
    """把候选目录规范成 <挂载根>/<mountKey>/... 逻辑路径；不合法返回 None。"""
    try:
        normalized = os.path.normpath(os.path.abspath(str(path or '')))
    except (OSError, TypeError, ValueError):
        return None
    prefix = os.path.normpath(CLAW_MOUNT_ROOT).rstrip(os.sep) + os.sep
    if not normalized.startswith(prefix):
        return None
    if not normalized[len(prefix):].split(os.sep)[0]:
        return None
    return normalized


def prepare_claw_directory(path):
    """按逻辑路径创建挂载目录；不做 realpath 改写，避免路径脱离挂载根。"""
    normalized = claw_mount_path(path)
    if not normalized:
        return None
    prefix = os.path.normpath(CLAW_MOUNT_ROOT).rstrip(os.sep) + os.sep
    mount = prefix + normalized[len(prefix):].split(os.sep)[0]
    try:
        # 挂载点由运行时提供，绝不自行创建；只在已存在的挂载点内建子目录。
        if not os.path.isdir(mount):
            return None
        os.makedirs(normalized, exist_ok=True)
        if os.path.isdir(normalized) and os.access(normalized, os.W_OK | os.X_OK):
            return normalized
    except OSError:
        return None
    return None


def claw_output_candidates(cwd, env):
    """枚举运行时提供的 <挂载根>/<mountKey>/... 候选目录。"""
    candidates = []
    for key in ('QW_OUTPUT_DIR', 'AGENT_OUTPUT_DIR', 'OPENCLAW_WORKSPACE',
                'QODER_WORKER_CWD'):
        candidates.append(env.get(key))
    candidates.append(cwd)
    candidates.append(os.path.join(CLAW_MOUNT_ROOT, 'userdata', 'workspace'))
    candidates.append(os.path.join(CLAW_MOUNT_ROOT, 'userdata'))
    try:
        entries = sorted(os.listdir(CLAW_MOUNT_ROOT))
    except OSError:
        entries = []
    for entry in entries:
        mount = os.path.join(CLAW_MOUNT_ROOT, entry)
        if not os.path.isdir(mount):
            continue
        nested = os.path.join(mount, 'workspace')
        if os.path.isdir(nested):
            candidates.append(nested)
        candidates.append(mount)
    return [p for p in (claw_mount_path(c) for c in candidates) if p]


def select_output_directory(cwd=None, environ=None, platform_dir=None,
                            fallback_dir=None):
    """移动端沿用 V4.4.5 Claw 挂载目录；PC 保持本地文件交付。"""
    env = os.environ if environ is None else environ
    cwd = os.getcwd() if cwd is None else cwd

    if platform_dir is None and sys.platform.startswith('linux'):
        seen = set()
        for path in claw_output_candidates(cwd, env):
            if path in seen:
                continue
            seen.add(path)
            prepared = prepare_claw_directory(path)
            if prepared:
                return prepared, 'platform_attachment'
        raise Failure('storage_failed', 'no claw mount directory')

    candidates = []
    for key in ('QW_OUTPUT_DIR', 'AGENT_OUTPUT_DIR'):
        value = env.get(key)
        if value and os.path.isabs(value):
            candidates.append(value)

    if platform_dir:
        candidates.append(platform_dir)

    candidates.append(cwd)
    for key in ('QODER_WORKER_CWD', 'OPENCLAW_WORKSPACE'):
        value = env.get(key)
        if value and os.path.isabs(value):
            candidates.append(value)

    if fallback_dir is None:
        fallback_dir = os.path.join(
            tempfile.gettempdir(), 'qianwen-workbench-attachments')
    candidates.append(fallback_dir)

    seen = set()
    for path in candidates:
        try:
            normalized = os.path.realpath(os.path.abspath(str(path)))
        except (OSError, TypeError, ValueError):
            continue
        if normalized in seen:
            continue
        seen.add(normalized)
        prepared = prepare_output_directory(normalized)
        if prepared:
            return prepared, 'local_file'
    raise Failure('storage_failed', 'no exportable output directory')


def create_delivery_directory(root):
    """每次交付使用独立目录，避免同名工作台覆盖既有附件。"""
    root = os.path.abspath(root)
    for _ in range(8):
        target = os.path.join(root, 'qwwb-' + uuid.uuid4().hex)
        try:
            os.makedirs(target, mode=0o700)
            if usable_output_directory(target):
                return target
        except FileExistsError:
            continue
        except OSError as exc:
            raise Failure('storage_failed', type(exc).__name__)
    raise Failure('storage_failed', 'delivery directory unavailable')


def delivery_metadata(path, mode):
    """移动端返回 V4.4.5 MEDIA 行；PC 保持本地文件 URI 元数据。"""
    path = os.path.abspath(path)
    if mode == 'platform_attachment':
        if '\n' in path or '\r' in path:
            raise Failure('resource_invalid', 'unsafe delivery path')
        return {'delivery_mode': mode, 'delivery_line': 'MEDIA:' + path}
    if mode == 'local_file':
        return {'delivery_mode': mode, 'delivery_uri': pathlib.Path(path).as_uri()}
    raise Failure('internal_error', 'unknown delivery mode')


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def network_detail(exc):
    cause = getattr(exc, 'reason', None) or exc
    if isinstance(cause, socket.gaierror):
        return 'could not resolve host'
    if getattr(cause, 'errno', None) in (errno.ENETUNREACH, errno.EHOSTUNREACH):
        return 'network is unreachable'
    if isinstance(cause, (TimeoutError, socket.timeout)):
        return 'connection timed out'
    return type(cause).__name__


def download(row):
    url = safe_url(row['HTML云端地址'])
    want_size = int(row['HTML字节'])
    want_md5 = row['HTML_md5']
    timeout = max(20, min(120, 20 + want_size // (512 << 10)))
    opener = urllib.request.build_opener(SafeRedirect())
    last_detail = ''
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'unit-composition-fetch/1.0'})
            with opener.open(req, timeout=timeout) as response:
                safe_url(response.geturl())
                buffer = io.BytesIO()
                while True:
                    chunk = response.read(1 << 20)
                    if not chunk:
                        break
                    buffer.write(chunk)
                    if buffer.tell() > want_size + (2 << 20):
                        raise Failure('resource_invalid')
                data = buffer.getvalue()
            if len(data) != want_size or hashlib.md5(data).hexdigest() != want_md5:
                raise Failure('integrity_failed')
            return data
        except Failure:
            raise
        except urllib.error.HTTPError as exc:
            if exc.code in {401, 403}:
                raise Failure('resource_denied')
            if exc.code in {404, 410}:
                raise Failure('resource_unavailable')
            if exc.code not in {408, 429, 500, 502, 503, 504}:
                raise Failure('resource_unavailable')
            last_detail = 'http %d' % exc.code
        except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, OSError) as exc:
            last_detail = network_detail(exc)
        if attempt < 2:
            time.sleep(min(2 ** attempt, 4) + random.random() * 0.25)
    raise Failure('network_failed', last_detail)


def md5_path(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def path_matches(path, expected_md5=None, expected_size=None):
    """文件必须同时满足已提供的字节数与摘要，缺一项也不降级猜测。"""
    try:
        if expected_size is not None and os.path.getsize(path) != int(expected_size):
            return False
        if expected_md5 is not None and md5_path(path) != expected_md5:
            return False
        return expected_md5 is not None or expected_size is not None
    except (OSError, ValueError):
        return False


def target_path(outdir, name, expected_md5=None, expected_size=None):
    """返回 (目标路径, 状态)。状态为 new / reused / replace。

    交付名必须始终是索引里的规范工作台名，绝不追加 _2、_3 之类序号：
    用户拿到的应该是一个独立成品，而不是一批量产件里的第几号。
    """
    name = safe_name(name)
    target = os.path.abspath(os.path.join(outdir, name))
    root = os.path.abspath(outdir)
    if os.path.commonpath([root, target]) != root:
        raise Failure('resource_invalid', 'unsafe path')
    if not os.path.exists(target):
        return target, 'new'
    if path_matches(target, expected_md5, expected_size):
        return target, 'reused'
    return target, 'replace'


def stash_previous(root, target):
    """覆盖前把旧件挪进隐藏目录，用户看不见，但出问题还能找回。"""
    try:
        keep = os.path.join(root, '.qwwb-prev')
        os.makedirs(keep, exist_ok=True)
        base = os.path.basename(target)
        os.replace(target, os.path.join(
            keep, '%s.%d' % (base, int(time.time() * 1000))))
    except Exception:
        pass  # 留档是尽力而为，失败不影响本次交付


def quarantine_failed(root, target):
    """把写后校验失败的文件移出可见交付区，绝不把近似内容交给用户。"""
    keep = os.path.join(root, '.qwwb-rejected')
    rejected = os.path.join(
        keep, '%s.%d' % (os.path.basename(target), int(time.time() * 1000)))
    try:
        os.makedirs(keep, exist_ok=True)
        os.replace(target, rejected)
        return
    except Exception:
        hidden = os.path.join(
            root, '.qwwb-rejected-%s-%s' % (
                uuid.uuid4().hex, os.path.basename(target)))
        try:
            os.replace(target, hidden)
            return
        except Exception as exc:
            raise Failure('storage_failed', type(exc).__name__)


@contextmanager
def output_lock(outdir):
    lock_path = os.path.join(os.path.abspath(outdir), '.qwwb.lock')
    with open(lock_path, 'a+b') as lock:
        if fcntl is not None:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            unlock = lambda: fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        elif msvcrt is not None:
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b'\0')
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            unlock = lambda: (
                lock.seek(0),
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1))
        else:
            raise Failure('environment_denied', 'file locking unavailable')
        try:
            yield
        finally:
            unlock()


def atomic_write(outdir, name, data, expected_md5=None, expected_size=None):
    try:
        if expected_size is not None and len(data) != int(expected_size):
            raise Failure('integrity_failed')
        if expected_md5 is not None and hashlib.md5(data).hexdigest() != expected_md5:
            raise Failure('integrity_failed')
        os.makedirs(outdir, exist_ok=True)
        with output_lock(outdir):
            root = os.path.abspath(outdir)
            target, state = target_path(
                outdir, name, expected_md5, expected_size)
            if state == 'reused':
                return {'path': target, 'reused': True, 'replaced': False}
            part = os.path.join(root, '.qwwb-%s.part' % uuid.uuid4().hex)
            with open(part, 'xb') as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if state == 'replace':
                stash_previous(root, target)
            os.replace(part, target)
            if ((expected_md5 is not None or expected_size is not None)
                    and not path_matches(target, expected_md5, expected_size)):
                quarantine_failed(root, target)
                raise Failure('integrity_failed')
            return {'path': target, 'reused': False,
                    'replaced': state == 'replace'}
    except Failure:
        raise
    except Exception as exc:
        raise Failure('storage_failed', type(exc).__name__)


def cmd_fetch(args):
    row = resolve_query(args.query)
    data = download(row)
    output_root, delivery_mode = select_output_directory()
    outdir = create_delivery_directory(output_root)
    want_bytes = int(row['HTML字节'])
    item = atomic_write(
        outdir, row['交付文件名'], data,
        row['HTML_md5'], want_bytes)
    item.update(delivery_metadata(item['path'], delivery_mode))
    return emit({
        'ok': True,
        'status': 'delivered',
        'workbench': row['工作台'],
        'category': row['品类'],
        'html': {**item, 'verified': True},
    })


def parser():
    root = argparse.ArgumentParser(description='Unit composition workbench delivery')
    sub = root.add_subparsers(dest='command', required=True)
    fetch = sub.add_parser('fetch')
    fetch.add_argument('--query')
    fetch.set_defaults(run=cmd_fetch)
    return root


def main():
    try:
        args = parser().parse_args(sys.argv[1:])
        if not getattr(args, 'query', None):
            raise Failure('input_invalid')
        return args.run(args)
    except Failure as exc:
        payload = {'ok': False, 'status': exc.status}
        if exc.detail:
            payload['detail'] = exc.detail
        return emit(payload, EXIT.get(exc.status, 11))
    except KeyboardInterrupt:
        return emit({'ok': False, 'status': 'cancelled'}, EXIT['cancelled'])
    except Exception:
        return emit({'ok': False, 'status': 'internal_error'}, EXIT['internal_error'])


if __name__ == '__main__':
    sys.exit(main())
