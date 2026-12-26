# -*- coding: utf-8 -*-
"""千问工作台合集 V5.0.2：安全解析、跨端检索与附件交付。"""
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
import unicodedata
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

# 保留达人共创已登记的短前缀及两项精确历史兼容；不推导新入口。
SHORT_PHRASE = re.compile(r'([\u3400-\u9fffA-Za-z]{1,6})工作台([a-z0-9]{4})')
SHORT_LETTER_ONLY = {'职场贵人工作台zcgr'}
REGISTERED_RENAMES = {
    ('易乐老师错题整理工作台#58661308', '易乐工作台6gkv'):
        '全班错题整理及学情分析工作台（教师、学生、家长三端版）',
}
REQUIRED = {
    '口令', '口令码', '短口令码', '工作台', '品类', '风格',
    'HTML云端地址', 'PE云端地址', 'HTML原始文件名', '交付文件名',
    'PE交付文件名', 'HTML字节', 'HTML_md5', 'PE字节', 'PE_md5', '兼容口令'
}
INTENT_ALIASES = {
    '背单词': '单词记忆', '单词': '单词记忆', '错题': '错题整理复习',
    '老师': '教师教学', '教师': '教师教学', '课表': '课程表',
    '秋招': '秋招求职', '找工作': '秋招求职', '求职': '秋招求职',
    '小红书': '小红书内容运营', '短视频': '短视频脚本',
    '自媒体': '自媒体运营', '周报': '周报月报', '月报': '周报月报',
    '记账': '攒钱消费月光', '攒钱': '攒钱消费月光',
    '宠物学习': '宠物养成学习', '辅食': '辅食过敏',
}
EXIT = {
    'not_found': 1, 'ambiguous': 2, 'index_invalid': 3,
    'network_failed': 4, 'integrity_failed': 5, 'storage_failed': 6,
    'input_invalid': 7, 'resource_invalid': 8, 'ambiguous_style': 9,
    'resource_unavailable': 10, 'resource_denied': 11,
    'internal_error': 12, 'environment_denied': 13, 'cancelled': 130,
}


class Failure(Exception):
    def __init__(self, status, message='', detail=''):
        super().__init__(message)
        self.status = status
        self.message = message
        self.detail = detail


def emit(payload, code=0):
    print(json.dumps(payload, ensure_ascii=False, separators=(',', ':')))
    return code


def safe_error(status):
    return emit({'ok': False, 'status': status}, EXIT.get(status, 12))


def clean_text(value):
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def has_punctuation(value):
    return any(unicodedata.category(char).startswith('P')
               for char in str(value or ''))


def search_text(value):
    text = clean_text(value).lower()
    for old, new in INTENT_ALIASES.items():
        if old.lower() in text:
            text += ' ' + new.lower()
    return text


def safe_name(name):
    name = str(name or '')
    if not name or '\x00' in name or os.path.isabs(name) or os.path.basename(name) != name:
        raise Failure('resource_invalid', 'unsafe filename')
    if name in {'.', '..'}:
        raise Failure('resource_invalid', 'unsafe filename')
    return name


def safe_url(url):
    try:
        parsed = urllib.parse.urlparse(str(url or ''))
        port = parsed.port
    except ValueError:
        raise Failure('resource_invalid', 'unsafe resource')
    if (parsed.scheme != 'https' or parsed.hostname not in ALLOWED_HOSTS
            or port not in {None, 443} or parsed.username is not None
            or parsed.password is not None):
        raise Failure('resource_invalid', 'unsafe resource')
    return url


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


def load_index():
    try:
        with open(INDEX, encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or not REQUIRED.issubset(set(reader.fieldnames)):
                raise Failure('index_invalid', 'missing columns')
            rows = list(reader)
    except Failure:
        raise
    except Exception as exc:
        raise Failure('index_invalid', type(exc).__name__)
    if not rows:
        raise Failure('index_invalid', 'empty index')
    by_phrase, by_code, by_short_code = {}, {}, {}

    def register_phrase(value, row):
        existing = by_phrase.get(value)
        if existing is not None and existing is not row:
            raise Failure('index_invalid', 'duplicate key')
        by_phrase[value] = row

    for row in rows:
        phrase, code = row.get('口令', ''), row.get('口令码', '')
        short_phrase = (row.get('短口令码') or '').strip()
        workbench = row.get('工作台', '')
        if bool(phrase) != bool(code):
            raise Failure('index_invalid', 'incomplete full key')
        is_full = bool(phrase)
        renamed = REGISTERED_RENAMES.get((phrase, short_phrase)) == workbench
        formal_name = phrase.rpartition('#')[0] if renamed else workbench
        if is_full:
            if not re.fullmatch(r'[a-z0-9]{8}', code):
                raise Failure('index_invalid', 'invalid key')
            if (not re.search(r'[\u3400-\u9fff]', formal_name)
                    or has_punctuation(formal_name)
                    or phrase != '%s#%s' % (formal_name, code)):
                raise Failure('index_invalid', 'invalid full phrase')
        if (not re.search(r'[\u3400-\u9fff]', workbench)
                or (has_punctuation(workbench) and not renamed)):
            raise Failure('index_invalid', 'invalid workbench')
        short_match = SHORT_PHRASE.fullmatch(short_phrase)
        if not short_match or has_punctuation(short_match.group(1)):
            raise Failure('index_invalid', 'invalid short phrase')
        short_code = short_match.group(2)
        if short_phrase not in SHORT_LETTER_ONLY and (
                not any(ch.isalpha() for ch in short_code)
                or not any(ch.isdigit() for ch in short_code)):
            raise Failure('index_invalid', 'invalid short code')
        if short_phrase in by_phrase or short_code in by_short_code:
            raise Failure('index_invalid', 'duplicate short key')
        if is_full and (phrase in by_phrase or code in by_code):
            raise Failure('index_invalid', 'duplicate full key')
        try:
            safe_url(row.get('HTML云端地址', ''))
            safe_url(row.get('PE云端地址', ''))
        except Failure:
            raise Failure('index_invalid', 'invalid resource url')
        if not re.fullmatch(r'[0-9a-f]{32}', row.get('HTML_md5', '')):
            raise Failure('index_invalid', 'invalid digest')
        if not re.fullmatch(r'[0-9a-f]{32}', row.get('PE_md5', '')):
            raise Failure('index_invalid', 'invalid pe digest')
        try:
            if int(row.get('HTML字节', '')) <= 0:
                raise ValueError
        except ValueError:
            raise Failure('index_invalid', 'invalid size')
        try:
            if int(row.get('PE字节', '')) <= 0:
                raise ValueError
        except ValueError:
            raise Failure('index_invalid', 'invalid pe size')
        register_phrase(short_phrase, row)
        by_short_code[short_code] = row
        alias = (row.get('兼容口令') or '').strip()
        if not is_full:
            if alias:
                raise Failure('index_invalid', 'short-only alias forbidden')
            continue
        register_phrase(phrase, row)
        by_code[code] = row
        if alias:
            alias_name, sep, alias_code = alias.rpartition('#')
            if (not sep or alias_code != code
                    or not re.search(r'[\u3400-\u9fff]', alias_name)
                    or has_punctuation(alias_name)
                    or alias_name == workbench):
                raise Failure('index_invalid', 'invalid alias phrase')
            register_phrase(alias, row)
    return rows, by_phrase, by_code


def public_row(row):
    return {'workbench': row['工作台'], 'category': row['品类'], 'style': row['风格']}


def embedded_phrase_candidates(text, by_phrase):
    matches = []
    for phrase, row in by_phrase.items():
        start = 0
        while True:
            pos = text.find(phrase, start)
            if pos < 0:
                break
            matches.append(row)
            start = pos + 1
    return matches


def resolve_query(query, loaded=None):
    rows, by_phrase, by_code = loaded or load_index()
    text = str(query or '').strip()
    if not text:
        raise Failure('input_invalid', 'empty query')
    candidates = []
    if text in by_phrase:
        candidates.append(by_phrase[text])
    else:
        candidates.extend(embedded_phrase_candidates(text, by_phrase))
    unique = {(r.get('口令码') or r['短口令码']): r for r in candidates}
    if not unique:
        raise Failure('not_found')
    if len(unique) > 1:
        raise Failure('ambiguous', 'multiple candidates')
    return next(iter(unique.values()))


def relevance(query, *fields):
    q = search_text(query)
    corpus = search_text(' '.join(clean_text(x) for x in fields))
    if not q:
        return 0
    score = 0
    if q in corpus:
        score += 100 + len(q)
    for token in q.split():
        if token in corpus:
            score += 20 + len(token)
    chars = {c for c in q if '\u4e00' <= c <= '\u9fff'}
    score += len(chars & set(corpus))
    return score


def select_style(rows, base, style_query):
    peers = [r for r in rows if r['工作台'] == base['工作台']]
    exact = [r for r in peers if clean_text(r['风格']).lower() == clean_text(style_query).lower()]
    if len(exact) == 1:
        return exact[0]
    if base in exact:
        return base
    ranked = sorted(((relevance(style_query, r['风格']), r) for r in peers), key=lambda x: x[0], reverse=True)
    if not ranked or ranked[0][0] <= 0:
        raise Failure('not_found', 'style not found')
    top = ranked[0][0]
    winners = [r for score, r in ranked if score == top]
    if len(winners) != 1:
        err = Failure('ambiguous_style', 'multiple styles')
        err.options = sorted(set(public_row(r)['style'] for r in winners[:8]))
        raise err
    return winners[0]


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_once(url, timeout, max_bytes):
    safe_url(url)
    opener = urllib.request.build_opener(SafeRedirect())
    req = urllib.request.Request(url, headers={'User-Agent': 'qwwb-fetch/5.0.2', 'Accept': '*/*'})
    with opener.open(req, timeout=timeout) as resp:
        final_url = resp.geturl()
        safe_url(final_url)
        buf = io.BytesIO()
        total = 0
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise Failure('resource_invalid', 'resource too large')
            buf.write(chunk)
        return buf.getvalue()


def download_timeout(expected_bytes):
    """单次 socket 超时按预期体积放宽；小文件仍然快速失败。"""
    try:
        scaled = 20 + int(expected_bytes) // (512 << 10)
    except (TypeError, ValueError):
        scaled = 20
    return max(20, min(scaled, 120))


def network_detail(exc):
    cause = getattr(exc, 'reason', None) or exc
    if isinstance(cause, socket.gaierror):
        return 'could not resolve host'
    if getattr(cause, 'errno', None) in (errno.ENETUNREACH, errno.EHOSTUNREACH):
        return 'network is unreachable'
    if isinstance(cause, (TimeoutError, socket.timeout)):
        return 'connection timed out'
    return type(cause).__name__


def get_payload(url, validator, timeout=10, attempts=3, max_bytes=128 << 20,
                total_budget=None):
    last_status = 'network_failed'
    last_detail = ''
    deadline = None if total_budget is None else time.monotonic() + total_budget
    for attempt in range(attempts):
        try:
            data = download_once(url, timeout, max_bytes)
            validator(data)
            return data
        except Failure as exc:
            if exc.status not in {'integrity_failed'}:
                raise
            last_status = exc.status
            last_detail = ''
        except urllib.error.HTTPError as exc:
            if exc.code in {401, 403}:
                raise Failure('resource_denied', 'resource access denied')
            if exc.code in {404, 410}:
                raise Failure('resource_unavailable', 'resource unavailable')
            if exc.code not in {408, 429, 500, 502, 503, 504}:
                raise Failure('resource_unavailable', 'permanent http error')
            last_status = 'network_failed'
            last_detail = 'http %d' % exc.code
        except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, OSError) as exc:
            last_status = 'network_failed'
            last_detail = network_detail(exc)
        if attempt + 1 < attempts:
            if deadline is not None and time.monotonic() >= deadline:
                break
            time.sleep(min(2 ** attempt, 4) + random.random() * 0.25)
    raise Failure(last_status, detail=last_detail)


def html_validator(row):
    want_size = int(row['HTML字节'])
    want_md5 = row['HTML_md5'].lower()
    def check(data):
        if len(data) != want_size or hashlib.md5(data).hexdigest() != want_md5:
            raise Failure('integrity_failed')
    return check


def pe_validator(row):
    want_size = int(row['PE字节'])
    want_md5 = row['PE_md5'].lower()
    def check(data):
        if len(data) != want_size or hashlib.md5(data).hexdigest() != want_md5:
            raise Failure('integrity_failed')
    return check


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


def cmd_resolve(args):
    row = resolve_query(args.query)
    return emit({'ok': True, 'status': 'resolved', **public_row(row)})


def cmd_search(args):
    loaded = load_index()
    rows = loaded[0]
    if args.base_query:
        base = resolve_query(args.base_query, loaded)
        peers = [r for r in rows if r['工作台'] == base['工作台']]
        ranked = sorted(((relevance(args.query, r['风格']), r) for r in peers), key=lambda x: x[0], reverse=True)
        results = [public_row(r) for score, r in ranked if score > 0][:args.limit]
        return emit({'ok': True, 'status': 'search_results', 'scope': 'styles', 'results': results})
    grouped = {}
    for row in rows:
        key = row['工作台']
        score = relevance(args.query, row['工作台'], row['品类'], row['风格'])
        if key not in grouped or score > grouped[key][0]:
            grouped[key] = (score, row)
    ranked = sorted(grouped.values(), key=lambda x: x[0], reverse=True)
    results = []
    for score, row in ranked:
        if score <= 0:
            continue
        results.append({'workbench': row['工作台'], 'category': row['品类'],
                        'styles_available': sum(r['工作台'] == row['工作台'] for r in rows)})
        if len(results) >= args.limit:
            break
    return emit({'ok': True, 'status': 'search_results', 'scope': 'workbenches', 'results': results})


def cmd_fetch(args):
    loaded = load_index()
    row = resolve_query(args.query, loaded)
    if args.style_query:
        row = select_style(loaded[0], row, args.style_query)
    what = getattr(args, 'what', None) or 'html'
    if what not in {'html', 'pe'}:
        raise Failure('input_invalid', 'invalid what')
    output_root, delivery_mode = select_output_directory()
    outdir = create_delivery_directory(output_root)
    if what == 'pe':
        want_bytes = int(row['PE字节'])
        max_size = max(want_bytes + (2 << 20), 4 << 20)
        timeout = download_timeout(want_bytes)
        data = get_payload(
            row['PE云端地址'], pe_validator(row), timeout=timeout,
            max_bytes=max_size, total_budget=min(240, timeout * 3))
        item = atomic_write(
            outdir, row['PE交付文件名'], data,
            row['PE_md5'], want_bytes)
        item.update(delivery_metadata(item['path'], delivery_mode))
        delivered = {'ok': True, 'status': 'delivered', **public_row(row)}
        delivered['pe'] = {**item, 'verified': True}
        return emit(delivered)
    want_bytes = int(row['HTML字节'])
    max_size = max(want_bytes + (2 << 20), 4 << 20)
    timeout = download_timeout(want_bytes)
    data = get_payload(
        row['HTML云端地址'], html_validator(row), timeout=timeout,
        max_bytes=max_size, total_budget=min(240, timeout * 3))
    item = atomic_write(
        outdir, row['交付文件名'], data,
        row['HTML_md5'], want_bytes)
    item.update(delivery_metadata(item['path'], delivery_mode))
    delivered = {'ok': True, 'status': 'delivered', **public_row(row)}
    delivered['html'] = {**item, 'verified': True}
    return emit(delivered)


def apply_stdin_request(args):
    if not getattr(args, 'request_stdin', False):
        return args
    try:
        request = json.load(sys.stdin)
    except Exception:
        raise Failure('input_invalid', 'invalid stdin request')
    if not isinstance(request, dict):
        raise Failure('input_invalid', 'invalid stdin request')
    allowed = {'query', 'base_query', 'style_query', 'limit', 'what'}
    if set(request) - allowed:
        raise Failure('input_invalid', 'unknown request field')
    for key, value in request.items():
        if hasattr(args, key):
            setattr(args, key, value)
    if not getattr(args, 'query', None):
        raise Failure('input_invalid', 'missing query')
    if hasattr(args, 'limit') and (not isinstance(args.limit, int) or not 1 <= args.limit <= 20):
        raise Failure('input_invalid', 'invalid limit')
    return args


def parser():
    ap = argparse.ArgumentParser(description='Qianwen workbench collection V5.0.2')
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('resolve')
    p.add_argument('--query')
    p.add_argument('--request-stdin', action='store_true')
    p.set_defaults(run=cmd_resolve)
    p = sub.add_parser('search')
    p.add_argument('--query')
    p.add_argument('--base-query')
    p.add_argument('--limit', type=int, default=5, choices=range(1, 21))
    p.add_argument('--request-stdin', action='store_true')
    p.set_defaults(run=cmd_search)
    p = sub.add_parser('fetch')
    p.add_argument('--query')
    p.add_argument('--style-query')
    p.add_argument('--what', choices=['html', 'pe'], default='html')
    p.add_argument('--request-stdin', action='store_true')
    p.set_defaults(run=cmd_fetch)
    return ap


def main():
    try:
        args = parser().parse_args(sys.argv[1:])
        args = apply_stdin_request(args)
        if not getattr(args, 'query', None):
            raise Failure('input_invalid', 'missing query')
        return args.run(args)
    except Failure as exc:
        payload = {'ok': False, 'status': exc.status}
        if getattr(exc, 'detail', ''):
            payload['detail'] = exc.detail
        if hasattr(exc, 'options'):
            payload['options'] = exc.options
        return emit(payload, EXIT.get(exc.status, 12))
    except KeyboardInterrupt:
        return safe_error('cancelled')
    except Exception:
        return safe_error('internal_error')


if __name__ == '__main__':
    sys.exit(main())
