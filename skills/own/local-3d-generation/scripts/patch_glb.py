import json, struct, sys
p = sys.argv[1]
raw = open(p, "rb").read()
clen = struct.unpack("<I", raw[12:16])[0]
js = json.loads(raw[20:20 + clen])
binchunk = raw[20 + clen:]
for m in js.get("materials", []):
    pr = m.setdefault("pbrMetallicRoughness", {})
    pr["metallicFactor"] = 0.0
    pr["roughnessFactor"] = 0.62
    m["doubleSided"] = True
nj = json.dumps(js, separators=(",", ":")).encode()
nj += b" " * ((4 - len(nj) % 4) % 4)
body = struct.pack("<II", len(nj), 0x4E4F534A) + nj + binchunk
open(p, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)
print("patched", p, round(len(body) / 1048576, 2), "MB")
