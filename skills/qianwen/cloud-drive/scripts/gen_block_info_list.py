#!/usr/bin/env python3
"""微云上传参数生成：生成 block_sha_list、file_sha、check_sha、check_data 等。

与微云 FTN 预上传请求中的分块信息一致。哈希在客户端本地完成，服务端不接收
原始文件来计算哈希。

用法：
    python3 gen_block_info_list.py <文件路径>

输出：file_sha / file_md5 / check_sha / check_data / block_sha_list，以及可直接
用于 MCP 预上传的 JSON 片段。本脚本不含任何凭据；token 由调用方在 MCP 调用时
当场提供，不落盘、不写入技能目录。

算法要点：
  1. 共享一个流式 SHA1 对象处理整个文件；
  2. 非最后块通过 get_state() 取内部寄存器 h0-h4（小端序）；
  3. 最后一块为标准 SHA1 hexdigest（含 finalization，大端序）；
  4. check_sha 为最后一块去掉 checkBlockSize 后的内部状态；
  5. check_data 为文件末尾 checkBlockSize 字节的 Base64。
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import struct
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _left_rotate(n: int, b: int) -> int:
    return ((n << b) | (n >> (32 - b))) & 0xFFFFFFFF


class SHA1:
    """纯 Python SHA1，支持读取未 finalization 的内部状态。"""

    def __init__(self) -> None:
        self.h0 = 0x67452301
        self.h1 = 0xEFCDAB89
        self.h2 = 0x98BADCFE
        self.h3 = 0x10325476
        self.h4 = 0xC3D2E1F0
        self._message_byte_length = 0
        self._unprocessed = b""

    def update(self, data: bytes) -> None:
        self._unprocessed += data
        self._message_byte_length += len(data)
        while len(self._unprocessed) >= 64:
            self._process_chunk(self._unprocessed[:64])
            self._unprocessed = self._unprocessed[64:]

    def _process_chunk(self, chunk: bytes) -> None:
        assert len(chunk) == 64
        w = [0] * 80
        for i in range(16):
            w[i] = struct.unpack(">I", chunk[i * 4:(i + 1) * 4])[0]
        for i in range(16, 80):
            w[i] = _left_rotate(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1)
        a, b, c, d, e = self.h0, self.h1, self.h2, self.h3, self.h4
        for i in range(80):
            if 0 <= i <= 19:
                f = (b & c) | ((~b) & d)
                k = 0x5A827999
            elif 20 <= i <= 39:
                f = b ^ c ^ d
                k = 0x6ED9EBA1
            elif 40 <= i <= 59:
                f = (b & c) | (b & d) | (c & d)
                k = 0x8F1BBCDC
            else:
                f = b ^ c ^ d
                k = 0xCA62C1D6
            temp = (_left_rotate(a, 5) + f + e + k + w[i]) & 0xFFFFFFFF
            e = d
            d = c
            c = _left_rotate(b, 30)
            b = a
            a = temp
        self.h0 = (self.h0 + a) & 0xFFFFFFFF
        self.h1 = (self.h1 + b) & 0xFFFFFFFF
        self.h2 = (self.h2 + c) & 0xFFFFFFFF
        self.h3 = (self.h3 + d) & 0xFFFFFFFF
        self.h4 = (self.h4 + e) & 0xFFFFFFFF

    def get_state(self) -> str:
        """h0-h4 小端序 20 字节 hex；调用时未处理缓冲必须为空（64 字节对齐）。"""
        assert len(self._unprocessed) == 0
        result = b""
        for h in (self.h0, self.h1, self.h2, self.h3, self.h4):
            result += struct.pack("<I", h)
        return result.hex()

    def hexdigest(self) -> str:
        message_byte_length = self._message_byte_length
        unprocessed = self._unprocessed
        h0, h1, h2, h3, h4 = self.h0, self.h1, self.h2, self.h3, self.h4
        unprocessed += b"\x80"
        unprocessed += b"\x00" * ((56 - len(unprocessed) % 64) % 64)
        unprocessed += struct.pack(">Q", message_byte_length * 8)
        tmp = SHA1.__new__(SHA1)
        tmp.h0, tmp.h1, tmp.h2, tmp.h3, tmp.h4 = h0, h1, h2, h3, h4
        tmp._unprocessed = b""
        tmp._message_byte_length = message_byte_length
        while len(unprocessed) >= 64:
            tmp._process_chunk(unprocessed[:64])
            unprocessed = unprocessed[64:]
        return "{:08x}{:08x}{:08x}{:08x}{:08x}".format(
            tmp.h0, tmp.h1, tmp.h2, tmp.h3, tmp.h4)


BLOCK_SIZE = 524288  # 512KB


def gen_upload_params(file_path: str, block_size: int) -> tuple[list[dict], str, str, str]:
    file_size = os.path.getsize(file_path)
    last_block_size = file_size % block_size
    if last_block_size == 0:
        last_block_size = block_size
    check_block_size = last_block_size % 128
    if check_block_size == 0:
        check_block_size = 128
    before_block_size = file_size - last_block_size

    block_info_list: list[dict] = []
    sha1 = SHA1()
    with open(file_path, "rb") as f:
        for offset in range(0, before_block_size, block_size):
            data = f.read(block_size)
            sha1.update(data)
            block_info_list.append({
                "sha": sha1.get_state(),
                "offset": offset,
                "size": block_size,
            })
        between_data = f.read(last_block_size - check_block_size)
        sha1.update(between_data)
        check_sha = sha1.get_state()
        check_data_bytes = f.read(check_block_size)
        sha1.update(check_data_bytes)
        file_sha = sha1.hexdigest()
        check_data = base64.b64encode(check_data_bytes).decode("utf-8")
        block_info_list.append({
            "sha": file_sha,
            "offset": before_block_size,
            "size": last_block_size,
        })
    return block_info_list, file_sha, check_sha, check_data


def gen_file_md5(file_path: str) -> str:
    md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        while True:
            data = f.read(65536)
            if not data:
                break
            md5.update(data)
    return md5.hexdigest()


def main() -> int:
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <file_path>")
        return 1
    file_path = sys.argv[1]
    if not os.path.isfile(file_path):
        print(f"Error: file not found: {file_path}")
        return 1

    block_info_list, file_sha, check_sha, check_data = gen_upload_params(file_path, BLOCK_SIZE)
    file_md5 = gen_file_md5(file_path)
    block_sha_list = [b["sha"] for b in block_info_list]

    mcp_req = {
        "filename": os.path.basename(file_path),
        "file_size": os.path.getsize(file_path),
        "file_sha": file_sha,
        "file_md5": file_md5,
        "block_sha_list": block_sha_list,
        "check_sha": check_sha,
        "check_data": check_data,
    }
    print(json.dumps({
        "file_path": file_path,
        "file_sha": file_sha,
        "file_md5": file_md5,
        "check_sha": check_sha,
        "check_data": check_data,
        "block_size": BLOCK_SIZE,
        "block_count": len(block_info_list),
        "block_sha_list": block_sha_list,
        "block_info_list": block_info_list,
        "mcp_preupload": mcp_req,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
