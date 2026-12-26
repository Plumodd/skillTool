"""
为 HyperFrames 合成页注入本地 GSAP + 时间轴播放器。
不改任何动画代码；播放器默认暂停，不干扰 HyperFrames 的 seek 渲染。
"""
import os
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP = HERE / "compositions"
VENDOR = COMP / "vendor"
VENDOR.mkdir(exist_ok=True)

SRC = Path(os.environ.get(
    "LOCALAPPDATA", ""
)) / "npm-cache/_npx/42dfcf3ac96bdaaa/node_modules/hyperframes/dist/vendor/npm/gsap@3.15.0/dist/gsap.min.js"
if not SRC.exists():
    SRC = Path("/tmp/gsap.min.js")
shutil.copyfile(SRC, VENDOR / "gsap.min.js")

PLAYER = r"""
<div id="hfPlayer" style="position:fixed;left:0;right:0;bottom:0;z-index:99999;display:flex;align-items:center;gap:10px;padding:8px 14px;background:rgba(18,18,28,.94);color:#fff;font:13px/1.4 system-ui,sans-serif;box-shadow:0 -2px 12px rgba(0,0,0,.35)">
  <button id="hfPlay" style="width:74px;padding:6px 0;border:0;border-radius:5px;background:#7c5cff;color:#fff;font-weight:700;cursor:pointer">播放</button>
  <button id="hfPrev" title="上一帧" style="width:30px;padding:6px 0;border:0;border-radius:5px;background:#333;color:#fff;cursor:pointer">&#9664;|</button>
  <button id="hfNext" title="下一帧" style="width:30px;padding:6px 0;border:0;border-radius:5px;background:#333;color:#fff;cursor:pointer">|&#9654;</button>
  <input id="hfSeek" type="range" min="0" max="1000" value="0" style="flex:1;accent-color:#7c5cff;cursor:pointer">
  <span id="hfTime" style="width:118px;text-align:right;font-variant-numeric:tabular-nums">0.00 / 0.00</span>
  <span style="opacity:.6;font-size:11px">空格播放 · &#8592;&#8594;逐帧</span>
</div>
<script>
(function(){
  var tl = window.__timelines && window.__timelines["main"];
  if (!tl || window.__hfPlayerInstalled) return;
  window.__hfPlayerInstalled = true;
  var bar = document.getElementById("hfPlayer");
  if (navigator.webdriver) bar.style.display = "none";
  var btn = document.getElementById("hfPlay");
  var seek = document.getElementById("hfSeek");
  var lab = document.getElementById("hfTime");
  var dur = tl.duration();
  var fps = 30, dragging = false;
  var m = document.getElementById("root");
  if (m && m.getAttribute("data-fps")) fps = +m.getAttribute("data-fps");
  function fmt(t){ return t.toFixed(2); }
  function sync(){
    if (dragging) return;
    var t = tl.time();
    seek.value = dur ? Math.round(t / dur * 1000) : 0;
    lab.textContent = fmt(t) + " / " + fmt(dur);
  }
  function play(){
    if (tl.time() >= dur - 0.001) tl.time(0);
    tl.timeScale(1).play();
    btn.textContent = "暂停";
  }
  function pause(){ tl.pause(); btn.textContent = "播放"; }
  btn.addEventListener("click", function(){ tl.paused() ? play() : pause(); });
  document.getElementById("hfPrev").addEventListener("click", function(){ pause(); tl.time(Math.max(0, tl.time() - 1/fps)); sync(); });
  document.getElementById("hfNext").addEventListener("click", function(){ pause(); tl.time(Math.min(dur, tl.time() + 1/fps)); sync(); });
  seek.addEventListener("pointerdown", function(){ dragging = true; pause(); });
  seek.addEventListener("input", function(){ tl.time(dur * (seek.value/1000)); lab.textContent = fmt(tl.time()) + " / " + fmt(dur); });
  seek.addEventListener("pointerup", function(){ dragging = false; });
  document.addEventListener("keydown", function(e){
    if (["INPUT","TEXTAREA"].indexOf(e.target.tagName) >= 0) return;
    if (e.code === "Space"){ e.preventDefault(); tl.paused() ? play() : pause(); }
    else if (e.code === "ArrowLeft"){ e.preventDefault(); pause(); tl.time(Math.max(0, tl.time()-1/fps)); sync(); }
    else if (e.code === "ArrowRight"){ e.preventDefault(); pause(); tl.time(Math.min(dur, tl.time()+1/fps)); sync(); }
  });
  tl.eventCallback("onUpdate", sync);
  sync();
})();
</script>
"""

for name in ["v5.html", "xhs.html", "v2.html", "v3.html", "v4.html"]:
    p = COMP / name
    if not p.exists():
        continue
    s = p.read_text(encoding="utf8")
    s = re.sub(
        r'<script src="https://cdn\.jsdelivr\.net/npm/gsap@[^"]*/dist/gsap\.min\.js"></script>',
        '<script src="vendor/gsap.min.js"></script>', s)
    s = re.sub(
        r'<script src="[^\"]*gsap[^\"]*gsap\.min\.js"></script>',
        '<script src="vendor/gsap.min.js"></script>', s, count=1)
    if 'id="hfPlayer"' not in s:
        s = s.replace("</body>", PLAYER + "\n</body>")
    p.write_text(s, encoding="utf8")
    print("patched", name)
