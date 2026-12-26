"""xhs_video（37.0s）矢量动效复刻：文字动效 + 粒子环 + 手机 UI 卡片。"""
import sys
import math
sys.path.insert(0, '.')
from base import build

CSS = r'''
#xroot{position:absolute;inset:0;background:#fbf7f4}
.logoF{position:absolute;width:74px;height:74px;border-radius:50%;
  background:conic-gradient(from 20deg,#ff8fb0,#ffcf81,#9fd8ff,#c6a0ff,#ff8fb0);
  box-shadow:0 8px 22px rgba(200,120,180,.28)}
.logoF::after{content:"";position:absolute;left:50%;top:50%;width:26px;height:26px;margin:-13px;
  border-radius:50%;background:#fff;opacity:.85}
.xk{position:absolute;font-family:var(--serif);font-style:italic;font-weight:700;font-size:104px;color:#211c2b}
.xhelp{position:absolute;font-size:104px;font-weight:400;color:#211c2b;letter-spacing:-.04em}
.xmeet{position:absolute;font-size:96px;font-weight:400;color:#211c2b;letter-spacing:-.045em}
.xphone{position:absolute;left:470px;top:60px;width:340px;height:640px;border-radius:44px;
  background:#fff;box-shadow:inset 0 0 0 8px #22202a,0 30px 70px rgba(120,80,130,.22);overflow:hidden}
.xisland{position:absolute;left:50%;top:13px;width:82px;height:22px;margin-left:-41px;border-radius:12px;background:#1c1b22}
.xdots{position:absolute;left:22px;top:92px;display:flex;gap:8px}
.xdots i{width:9px;height:9px;border-radius:50%;background:#e5dce8}
.xmsg{position:absolute;padding:18px;border-radius:18px;font-size:13px;line-height:1.6}
.xkey{position:absolute;left:0;bottom:0;width:340px;height:190px;background:#efe9ee;padding-top:12px}
.xkey div{display:flex;justify-content:center;gap:5px;margin-bottom:6px}
.xkey span{width:30px;height:30px;border-radius:6px;background:#fff;display:block}
.xcap{position:absolute;font-size:60px;line-height:78px;font-weight:400;letter-spacing:-.035em;color:#2b2636}
.xlearn{position:absolute;font-size:52px;letter-spacing:-.04em;color:#e79ab4}
#xdust circle{transform-box:fill-box;transform-origin:center}
'''

parts = []
for i in range(48):
    a = i / 48 * 2 * math.pi
    sx, sy = 640 + 620 * math.cos(a + 1.2), 360 + 460 * math.sin(a + 1.2)
    hue = ['#f6a1b8', '#b6a2f7', '#8fd7ef', '#f3c98b'][i % 4]
    parts.append('<circle id="pd%d" cx="%.1f" cy="%.1f" r="%d" fill="%s" opacity="0"/>'
                 % (i, sx, sy, 7 + (i % 3) * 2, hue))

clips = [
'''<div class="clip" id="x1" data-start="0" data-duration="2.4" data-track-index="1">
  <div id="xwhat" class="xk" style="left:120px;top:66px">What if</div>
  <div id="xline" style="position:absolute;left:120px;top:186px;width:520px;height:5px;background:#211c2b;border-radius:3px;transform-origin:0 50%"></div>
  <div id="xhelp" class="xhelp" style="left:120px;top:212px">help</div>
  <div id="xlogo1" class="logoF" style="left:700px;top:52px"></div>
</div>''',
'''<div class="clip" id="x2" data-start="2.4" data-duration="2.0" data-track-index="2">
  <div id="xmeet" class="center" style="top:300px">Meet Aiko</div>
  <div id="xlogo2" class="logoF" style="left:770px;top:288px"></div>
</div>''',
'''<div class="clip" id="x3" data-start="9.8" data-duration="9.4" data-track-index="3">
  <div id="xphone" class="xphone">
    <div class="xisland"></div><div class="xdots"><i></i><i></i><i></i></div>
    <div class="xmsg" style="left:20px;top:150px;width:270px;background:#f7f2f5">Hi, what would you like to talk about today?</div>
    <div class="xmsg" style="left:20px;top:268px;width:270px;background:#e9e2fb">An AI that speaks calmly and stays with you.</div>
    <div class="xkey"><div><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div><div><span></span><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div><div><span></span><span></span><span></span><span></span><span></span><span></span><span></span></div></div>
  </div>
  <div id="xcap1" class="xcap" style="left:60px;top:118px;width:390px">An AI that<br />speaks <span class="acc">calmly</span></div>
  <div id="xcap2" class="xcap" style="left:840px;top:250px;width:390px">and stays<br />with you.</div>
</div>''',
'''<div class="clip" id="x4" data-start="19.2" data-duration="7.0" data-track-index="4">
  <div id="xtoowarm" class="center" style="top:470px;font-size:48px;letter-spacing:-.03em">too warm?</div>
  <div id="xthermo" class="card" style="left:520px;top:250px;width:240px;height:170px;padding:22px;text-align:center">
    <div style="font-size:12px;color:#8a859c">Current temp</div>
    <div style="font-size:52px;font-weight:700;margin:8px 0">22°</div>
    <svg width="120" height="16" viewBox="0 0 120 16"><rect x="0" y="3" width="120" height="10" rx="5" fill="#eee"/><rect id="xthermoBar" x="0" y="3" width="20" height="10" rx="5" fill="#b79cf7"/></svg>
  </div>
</div>''',
'''<div class="clip" id="x5" data-start="26.2" data-duration="7.4" data-track-index="5">
  <div id="xyoucan" class="center" style="top:230px;font-size:34px;letter-spacing:-.03em">You can</div>
  <div id="xlearn" class="xlearn center" style="top:300px">learn</div>
  <svg id="xdust" width="1280" height="720" style="position:absolute;inset:0">' + ''.join(parts) + '</svg>
</div>''',
'''<div class="clip" id="x6" data-start="33.6" data-duration="3.4" data-track-index="6">
  <div id="xfinalLogo" style="position:absolute;left:440px;top:270px;font-family:var(--round);font-weight:900;font-size:110px;letter-spacing:-.05em">Aiko</div>
  <div id="xfinalIcon" class="logoF" style="left:660px;top:250px;width:110px;height:110px"></div>
</div>''',
]

b = []
b.append('''tl.fromTo("#xwhat",{opacity:0,y:34},{opacity:1,y:0,duration:.42,ease:"power3.out"},.10);
tl.fromTo("#xline",{scaleX:0},{scaleX:1,duration:.5,ease:"power2.inOut"},.22);
tl.fromTo("#xhelp",{opacity:0,y:26},{opacity:1,y:0,duration:.4,ease:"power3.out"},.52);
tl.fromTo("#xlogo1",{scale:0,rotation:-24},{scale:1,rotation:0,duration:.5,ease:"back.out(1.7)"},.6);
tl.to("#x1",{opacity:0,duration:.16},2.24);
tl.fromTo("#xmeet",{opacity:0,y:30},{opacity:1,y:0,duration:.45,ease:"power3.out"},2.5);
tl.fromTo("#xlogo2",{scale:0,rotation:20},{scale:1,rotation:0,duration:.5,ease:"back.out(1.7)"},2.6);
tl.to("#x2",{opacity:0,duration:.18},4.25);
tl.fromTo("#xphone",{y:760,rotation:-8,scale:.9},{y:60,rotation:-4,scale:1,duration:1.0,ease:"power3.out"},9.9);
tl.fromTo(".xmsg",{opacity:0,y:24},{opacity:1,y:0,duration:.34,stagger:.18,ease:"power2.out"},10.6);
tl.fromTo("#xcap1",{opacity:0,x:-42},{opacity:1,x:0,duration:.44,ease:"power3.out"},11.5);
tl.fromTo("#xcap2",{opacity:0,x:42},{opacity:1,x:0,duration:.44,ease:"power3.out"},12.1);
tl.to("#x3",{opacity:0,duration:.2},19.0);
tl.fromTo("#xtoowarm",{opacity:0,y:22},{opacity:1,y:0,duration:.4,ease:"power3.out"},19.4);
tl.fromTo("#xthermo",{scale:.86,opacity:0},{scale:1,opacity:1,duration:.5,ease:"back.out(1.3)"},19.8);
tl.fromTo("#xthermoBar",{width:20},{width:96,duration:1.3,ease:"power2.inOut"},20.3);
tl.to("#x4",{opacity:0,duration:.2},26.0);
tl.fromTo("#xyoucan",{opacity:0,y:20},{opacity:1,y:0,duration:.5,ease:"power2.out"},26.4);
tl.fromTo("#xlearn",{opacity:0,scale:.9},{opacity:1,scale:1,duration:.6,ease:"power3.out"},26.8);''')
for i in range(48):
    a = i / 48 * 2 * math.pi
    ex, ey = 640 + 250 * math.cos(a), 360 + 90 * math.sin(a)
    t = 27.0 + i * 0.012
    b.append('tl.to("#pd%d",{opacity:1,duration:.2},%.3f);' % (i, t))
    b.append('tl.fromTo("#pd%d",{attr:{cx:0,cy:0}},{attr:{cx:%.1f,cy:%.1f},duration:1.2,ease:"power3.out"},%.3f);'
             % (i, ex, ey, t + 0.1))
b.append('''tl.to("#x5",{opacity:0,duration:.2},33.4);
tl.fromTo("#xfinalLogo",{opacity:0,scale:.9},{opacity:1,scale:1,duration:.44,ease:"back.out(1.3)"},33.7);
tl.fromTo("#xfinalIcon",{scale:0,rotation:-20},{scale:1,rotation:0,duration:.5,ease:"back.out(1.7)"},33.8);''')

build('compositions/xhs.html', CSS, clips, '\n'.join(b), 36.95)
print('xhs built')
