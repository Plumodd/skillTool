#!/bin/bash
# Resume-capable ISO fetcher with mirror rotation.
set -u
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # ISO downloads next to this script
# Per-release constants: override via environment when fetching a different ISO.
ISO="${ISO:-linuxmint-22.3-cinnamon-64bit.iso}"
OUT="$DIR/$ISO"
EXPECT="${EXPECT:-3091660800}"

MIRRORS=(
  "https://mirrors.bfsu.edu.cn/linuxmint-cd/stable/22.3/"
  "https://mirrors.ustc.edu.cn/linuxmint-cd/stable/22.3/"
  "https://mirror.sjtu.edu.cn/linuxmint-cd/stable/22.3/"
  "https://mirrors.nju.edu.cn/linuxmint-cd/stable/22.3/"
  "https://mirrors.tuna.tsinghua.edu.cn/linuxmint-cd/stable/22.3/"
  "https://mirrors.kernel.org/linuxmint/stable/22.3/"
)

attempt=0
mi=0
HAVE_BEFORE=0
while [ $attempt -lt 60 ]; do
  attempt=$((attempt + 1))
  size=$(stat -c %s "$OUT" 2>/dev/null || echo 0)
  if [ "$size" -ge "$EXPECT" ]; then
    echo "COMPLETE size=$size attempt=$attempt"
    exit 0
  fi
  base="${MIRRORS[$((mi % ${#MIRRORS[@]}))]}"
  echo "[$attempt] $(date +%H:%M:%S) mirror=$base have=$size/$EXPECT"
  curl -L -sS -C - --max-time 900 \
       --speed-limit 40000 --speed-time 60 \
       -o "$OUT" "${base}${ISO}"
  rc=$?
  size=$(stat -c %s "$OUT" 2>/dev/null || echo 0)
  echo "[$attempt] curl_rc=$rc size=$size"
  if [ "$size" -ge "$EXPECT" ]; then
    echo "COMPLETE size=$size attempt=$attempt"
    exit 0
  fi
  # rotate mirror if this attempt added less than 20 MB
  gained=$((size - HAVE_BEFORE))
  HAVE_BEFORE=$size
  if [ $((attempt % 3)) -eq 0 ]; then
    mi=$((mi + 1))
  fi
  sleep 3
done
echo "GAVE_UP size=$(stat -c %s "$OUT" 2>/dev/null || echo 0)"
exit 1
