"""纯标准库 TTF 子集化：重建 glyf/loca/cmap/hmtx，保留指定字形。
用法: python subset.py <in.ttf> <keep_gids.txt> <out.ttf>
"""
import struct
import sys


def read_sfnt(path):
    d = open(path, 'rb').read()
    numT = struct.unpack('>H', d[4:6])[0]
    tabs = {}
    for i in range(numT):
        rec = d[12 + i * 16:12 + (i + 1) * 16]
        tag, csum, off, ln = struct.unpack('>4sIII', rec)
        tabs[tag] = d[off:off + ln]
    return tabs


def parse_cmap(cm):
    ntab = struct.unpack('>H', cm[2:4])[0]
    best = None
    for i in range(ntab):
        pid, eid, off = struct.unpack('>HHI', cm[4 + i * 8:12 + i * 8])
        fmt = struct.unpack('>H', cm[off:off + 2])[0]
        if fmt == 4 and (pid, eid) in ((3, 1), (0, 3), (3, 10)):
            best = off
            break
    segX2 = struct.unpack('>H', cm[best + 6:best + 8])[0]
    segN = segX2 // 2
    # format 4 布局：endCode[segN] + reserved(2B) + startCode[segN] + idDelta + idRangeOffset
    endPos = best + 14
    startPos = endPos + segN * 2 + 2
    deltaPos = startPos + segN * 2
    roffPos = deltaPos + segN * 2
    ends = struct.unpack('>%dH' % segN, cm[endPos:endPos + segN * 2])
    starts = struct.unpack('>%dH' % segN, cm[startPos:startPos + segN * 2])
    deltas = struct.unpack('>%dh' % segN, cm[deltaPos:deltaPos + segN * 2])
    roffs = struct.unpack('>%dH' % segN, cm[roffPos:roffPos + segN * 2])

    def gid(cp):
        for i in range(segN):
            if starts[i] <= cp <= ends[i]:
                if roffs[i] == 0:
                    return (cp + deltas[i]) & 0xffff
                gpos = roffPos + i * 2 + roffs[i] + (cp - starts[i]) * 2
                if gpos + 2 > len(cm):
                    return 0
                g = struct.unpack('>H', cm[gpos:gpos + 2])[0]
                return 0 if g == 0 else (g + deltas[i]) & 0xffff
        return 0

    return gid


def parse_loca(loca, numGlyphs, longFmt):
    if longFmt:
        return list(struct.unpack('>%dI' % (numGlyphs + 1), loca[:4 * (numGlyphs + 1)]))
    return [x * 2 for x in struct.unpack('>%dH' % (numGlyphs + 1), loca[:2 * (numGlyphs + 1)])]


def build(src, keep_path, out):
    tabs = read_sfnt(src)
    head = tabs[b'head']
    longFmt = struct.unpack('>h', head[50:52])[0] == 1
    maxp = tabs[b'maxp']
    numGlyphs = struct.unpack('>H', maxp[4:6])[0]
    loca = parse_loca(tabs[b'loca'], numGlyphs, longFmt)
    glyf = tabs[b'glyf']
    hmtx = tabs[b'hmtx']
    numH = struct.unpack('>H', tabs[b'hhea'][34:36])[0]

    keep = [int(x) for x in open(keep_path).read().strip().split(',')]
    keep = [g for g in keep if 0 <= g < numGlyphs]
    if 0 not in keep:
        keep.insert(0, 0)
    keep = sorted(set(keep))

    old2new = {g: i for i, g in enumerate(keep)}

    # glyf + loca
    newglyf = b''
    newloca = [0]
    for g in keep:
        s, e = loca[g], loca[g + 1]
        blob = glyf[s:e]
        newglyf += blob + b'\x00' * ((4 - len(blob) % 4) % 4)
        newloca.append(len(newglyf))

    if longFmt:
        locaBin = struct.pack('>%dI' % len(newloca), *newloca)
    else:
        locaBin = struct.pack('>%dH' % len(newloca), *[x // 2 for x in newloca])

    # hmtx
    newhmtx = b''
    for g in keep:
        if g < numH:
            newhmtx += hmtx[g * 4:g * 4 + 4]
        else:
            newhmtx += hmtx[(numH - 1) * 4:(numH - 1) * 4 + 4]

    # cmap: 收集 cp -> newgid
    gidOf = parse_cmap(tabs[b'cmap'])
    pairs = []
    for cp in range(0x20, 0x10000):
        g = gidOf(cp)
        # gid 0 是 .notdef，未命中码位会回退到它，必须排除
        if g != 0 and g in old2new:
            pairs.append((cp, old2new[g]))
    pairs.sort()

    # 构造 format 4：只合并 gid 与 cp 同步递增的段，其余单独成段用 idDelta
    segs = []
    for cp, g in pairs:
        if segs and segs[-1][1] + 1 == cp and segs[-1][2] + (cp - segs[-1][0]) == g:
            segs[-1][1] = cp
        else:
            segs.append([cp, cp, g])
    segs.append([0xFFFF, 0xFFFF, 1])
    segN = len(segs)
    segX2 = segN * 2
    # searchRange = 2 * 2^entrySelector，必须 <= segX2
    es = 0
    while (2 << es) <= segX2:
        es += 1
    es -= 1
    sr = 2 << es
    rangeShift = segX2 - sr

    endsBin = struct.pack('>%dH' % segN, *[s[1] for s in segs])
    startsBin = struct.pack('>%dH' % segN, *[s[0] for s in segs])
    # idDelta = newgid - startCode（模 65536），全部用 delta，roffs 全 0
    deltasBin = struct.pack('>%dh' % segN, *[((s[2] - s[0]) & 0xffff) - (0x10000 if ((s[2] - s[0]) & 0xffff) > 0x7fff else 0) for s in segs])
    roffsBin = struct.pack('>%dH' % segN, *([0] * segN))

    subLen = 16 + segN * 8
    sub = struct.pack('>HHHHHHH', 4, subLen, 0, segX2, sr, es, rangeShift)
    sub += endsBin + b'\x00\x00' + startsBin + deltasBin + roffsBin
    cmapBin = struct.pack('>HH', 0, 1) + struct.pack('>HHI', 3, 1, 12) + sub

    # 修正 head/maxp/hhea/hmtx 计数
    newHead = bytearray(head)
    newHead[50:52] = struct.pack('>h', 1 if longFmt else 0)
    newMaxp = bytearray(maxp)
    newMaxp[4:6] = struct.pack('>H', len(keep))
    newHhea = bytearray(tabs[b'hhea'])
    newHhea[34:36] = struct.pack('>H', len(keep))

    outTabs = {
        b'head': bytes(newHead),
        b'maxp': bytes(newMaxp),
        b'hhea': bytes(newHhea),
        b'hmtx': newhmtx,
        b'cmap': cmapBin,
        b'loca': locaBin,
        b'glyf': newglyf,
    }
    for t in (b'name', b'OS/2', b'post', b'cvt ', b'fpgm', b'prep', b'gasp'):
        if t in tabs:
            outTabs[t] = tabs[t]

    keys = sorted(outTabs)
    nt = len(keys)
    sr = 1
    while sr * 2 <= nt:
        sr *= 2
    sr *= 16
    es = 0
    while (1 << (es + 1)) <= sr:
        es += 1
    hdr = struct.pack('>IHHHH', 0x00010000, nt, sr, es, nt * 16 - sr)
    off = 12 + nt * 16
    recs = b''
    body = b''
    for k in keys:
        data = outTabs[k]
        recs += struct.pack('>4sIII', k, 0, off, len(data))
        pad = (4 - len(data) % 4) % 4
        body += data + b'\x00' * pad
        off += len(data) + pad
    open(out, 'wb').write(hdr + recs + body)
    print('wrote %s: %d glyphs, %.1f KB' % (out, len(keep), len(hdr + recs + body) / 1024))


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2], sys.argv[3])
