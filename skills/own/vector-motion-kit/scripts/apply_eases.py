#!/usr/bin/env python3
"""把原片实测运动包络注入合成：所有预设 ease 的 tween 改为继承镜头节奏。"""
import json
import sys
from pathlib import Path

MARK = "<!-- __ENVELOPE_EASE__ -->"

TEMPLATE = r"""
__MARK__
<script>
(function(){
  var DATA = __DATA__;
  var tl = window.__timelines && window.__timelines.main;
  if(!tl || window.__envEaseApplied) return;
  window.__envEaseApplied = true;
  function ev(P,q){
    if(q<=0) return 0; if(q>=1) return 1;
    for(var i=1;i<P.length;i++){
      if(q<=i/(P.length-1)){
        var a=(i-1)/(P.length-1), b=i/(P.length-1), k=(q-a)/(b-a);
        return P[i-1]+(P[i]-P[i-1])*k;
      }
    }
    return 1;
  }
  var segs = DATA.segments.map(function(d){
    return { s:d.start, e:d.end, p:d.points, acc:d.acc };
  });
  var kids = tl.getChildren(true,true,true);
  // 第一遍：把挤在镜头开头的入场事件铺开到整个镜头（淡出 tween 不动）
  if(DATA.spread){
    kids.forEach(function(c){
      if(typeof c.startTime !== 'function') return;
      var v = c.vars || {};
      if(v.opacity === 0) return;
      var t0 = c.startTime();
      var seg = null;
      for(var i=0;i<segs.length;i++){ if(t0>=segs[i].s-0.02 && t0<segs[i].e){ seg=segs[i]; break; } }
      if(!seg || seg.skip) return;
      var span = seg.e - seg.s;
      if(span < 0.5) return;
      var rel = (t0 - seg.s) / Math.min(span, 1.0);
      if(rel < -0.02 || rel > 1.3) return;
      var dur = typeof c.duration === 'function' ? c.duration() : 0;
      var nt = seg.s + 0.10 + Math.min(Math.max(rel,0),1) * span * 0.70;
      if(nt + dur > seg.e - 0.04) nt = Math.max(seg.s, seg.e - 0.04 - dur);
      c.startTime(nt);
    });
    // 重排完成后重新取一次（startTime 变化不影响数组引用）
  }
  // 第二遍：用原片实测包络替换预设 ease
  kids.forEach(function(c){
    if(typeof c.startTime !== 'function') return;
    var v = c.vars || {};
    if(typeof v.ease !== 'string' && v.ease !== undefined) return;  // 保留已手工拟合的 ease 函数
    if(v.opacity !== undefined && v.x === undefined && v.y === undefined &&
       v.scale === undefined && v.rotation === undefined && v.width === undefined &&
       v.height === undefined && v.scaleX === undefined && v.scaleY === undefined) return;
    var t0 = c.startTime(), t1 = t0 + (typeof c.duration === 'function' ? c.duration() : 0);
    if(t1 <= t0) return;
    var seg = null;
    for(var i=0;i<segs.length;i++){ if(t0 >= segs[i].s-0.02 && t0 < segs[i].e){ seg=segs[i]; break; } }
    if(!seg || seg.acc < 8 || seg.e - seg.s < 0.15) return;
    var lo = Math.max(0,Math.min(1,(t0-seg.s)/(seg.e-seg.s)));
    var hi = Math.max(0,Math.min(1,(t1-seg.s)/(seg.e-seg.s)));
    var base = ev(seg.p,lo), span = ev(seg.p,hi)-base;
    if(span < 0.008) return;
    var fn = (function(P,a,b,base,span){
      return function(q){ return (ev(P,a+(b-a)*q)-base)/span; };
    })(seg.p,lo,hi,base,span);
    c.vars.ease = fn;
    c.invalidate();
  });
  // 第三遍：为每个镜头包一层缓慢运动的环境层，避免入场后画面完全静止
  if(DATA.spread){
    document.querySelectorAll('.clip').forEach(function(clip){
      var s = parseFloat(clip.dataset.start || '0');
      var d = parseFloat(clip.dataset.duration || '0');
      if(d < 1.2 || !clip.children.length) return;
      var skipSeg = false;
      for(var i=0;i<segs.length;i++){ if(s>=segs[i].s-0.02 && s<segs[i].e){ skipSeg=segs[i].skip; break; } }
      if(skipSeg) return;
      var kids = Array.prototype.slice.call(clip.children);
      var wrap = document.createElement('div');
      wrap.style.cssText = 'position:absolute;inset:0;will-change:transform;';
      clip.insertBefore(wrap, kids[0]);
      kids.forEach(function(el){ wrap.appendChild(el); });
      var amp = 14 + Math.min(16, d * 1.6);
      tl.fromTo(wrap, { y: 0, scale: 1 },
        { y: -amp, scale: 1.018, duration: d * 0.88, ease: 'sine.inOut' }, s + 0.02);
      tl.to(wrap, { y: 0, scale: 1, duration: d * 0.12, ease: 'none' }, s + 0.02 + d * 0.88);
    });
  }
})();
</script>
""".replace("__MARK__", MARK)


def apply(name):
    p = Path("replica/compositions/%s.html" % name)
    s = p.read_text(encoding="utf8")
    if MARK in s:
        return "already"
    data = json.loads(Path("eases/%s.json" % name).read_text(encoding="utf8"))
    skip = set(data.get("skip_env", []))
    segs = [{"start": x["start"], "end": x["end"], "points": x["points"],
             "acc": x["acc"], "skip": x["i"] in skip}
            for x in data["segments"]]
    payload = {"spread": name != "v5", "segments": segs}
    js = TEMPLATE.replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    idx = s.find('id="hfPlayer"')
    if idx < 0:
        raise RuntimeError("player not found in " + name)
    pos = s.rfind("</script>", 0, idx) + len("</script>")
    s = s[:pos] + "\n" + js + s[pos:]
    p.write_text(s, encoding="utf8")
    return "ok"


for n in (sys.argv[1:] or ["v5", "xhs", "v2", "v3", "v4"]):
    print(n, apply(n))
