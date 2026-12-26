"""生成 v2 / v3 / v4 三个视频的保真动效合成。"""
import sys
import math
sys.path.insert(0, '.')
from base import build

# ============================================================ v2
CSS2 = r'''
.v2blue{position:absolute;background:#2f3ff5;border-radius:18px;color:#fff}
.v2note{position:absolute;width:150px;height:150px;border-radius:8px;box-shadow:0 14px 30px rgba(30,20,90,.16);padding:16px;font-size:14px;font-weight:600}
.v2wave{position:absolute;bottom:0;width:8px;background:#6a7bff;border-radius:4px}
.v2ui{position:absolute;background:#fff;border:1px solid #e9e7f0;border-radius:12px;box-shadow:0 20px 46px rgba(30,20,90,.14);overflow:hidden}
.v2dark{position:absolute;inset:0;background:radial-gradient(circle at 60% 40%,#14205a,#070b22 70%)}
.v2node{position:absolute;border-radius:50%;background:#3350ff;box-shadow:0 0 18px rgba(80,110,255,.8)}
.v2ttl{position:absolute;font-size:74px;line-height:1.18;font-weight:700;letter-spacing:-.045em}
'''

# 便签
notes = ''
cols = ['#fff1a8', '#ffd7e4', '#d9f5c8', '#dcd2ff', '#ffe1b8', '#c8f2f5']
for i, (x, y, r) in enumerate([(150, 90, -8), (430, 130, 5), (720, 80, -4), (990, 150, 9),
                                (250, 350, 6), (560, 370, -7), (880, 360, 4)]):
    notes += '<div class="v2note" id="n%d" style="left:%dpx;top:%dpx;background:%s;transform:rotate(%ddeg)">灵感<br />速记 %d</div>' % (i, x, y, cols[i % len(cols)], r, i + 1)

waves = ''.join('<div class="v2wave" id="vw%d" style="left:%dpx;height:%dpx"></div>'
                % (i, 180 + i * 22, 20 + int(60 * abs(math.sin(i * 0.7)))) for i in range(40))

nodes = ''
for i in range(12):
    a = i / 12 * 2 * math.pi
    x, y = 640 + 330 * math.cos(a), 350 + 190 * math.sin(a)
    nodes += '<div class="v2node" id="nd%d" style="left:%.0fpx;top:%.0fpx;width:26px;height:26px"></div>' % (i, x, y)

clips2 = [
'<div class="clip" id="a1" data-start="0" data-duration="3.75" data-track-index="1">'
'<div id="a1t" class="v2ttl" style="left:220px;top:280px">随记<span style="font-size:24px;font-weight:400;color:#6d6880">随时记录每一个想法</span></div>'
'<div id="a1l1" style="position:absolute;left:80px;top:190px;width:480px;height:5px;background:#8d88a5"></div>'
'<div id="a1l2" style="position:absolute;left:720px;top:470px;width:480px;height:5px;background:#8d88a5"></div></div>',
'<div class="clip" id="a2" data-start="3.75" data-duration="2.0" data-track-index="2">'
'<div class="v2blue" style="inset:0;border-radius:0;background:#2f3ff5"></div>'
'<div id="a2t" class="center" style="top:90px;color:#fff;font-size:62px;font-weight:700">思路，自然成形</div>'
+ ''.join('<div class="v2card" id="ac%d" style="position:absolute;left:%dpx;top:%dpx;width:190px;height:120px;background:#fff;border-radius:12px;box-shadow:0 16px 30px rgba(0,0,0,.18);padding:14px"><div class="rowline d"></div><div class="rowline"></div><div class="rowline"></div></div>' % (i, 120 + (i % 4) * 265, 210 + (i // 4) * 155) for i in range(8))
+ '</div>',
'<div class="clip" id="a3" data-start="5.75" data-duration="4.25" data-track-index="3">'
'<div id="a3t" class="center" style="top:72px;font-size:58px;font-weight:700">灵感闪现，一起速记</div>' + notes + '</div>',
'<div class="clip" id="a4" data-start="10.0" data-duration="4.0" data-track-index="4">'
'<div style="position:absolute;inset:0;background:#0d1130"></div>'
'<div id="a4t" class="center" style="top:90px;color:#fff;font-size:58px;font-weight:700">开口说，自动成文</div>'
'<div class="v2ui" id="a4u" style="left:180px;top:210px;width:920px;height:330px;background:#121a48;border-color:#26306e">' + waves + '</div></div>',
'<div class="clip" id="a5" data-start="14.0" data-duration="7.88" data-track-index="5">'
'<div id="a5t" class="center" style="top:70px;font-size:56px;font-weight:700">一键归档，并井有条</div>'
'<div class="v2ui" id="a5u" style="left:150px;top:170px;width:980px;height:470px"><div style="padding:18px;font-size:14px;color:#777">我的笔记</div>'
+ ''.join('<div style="height:34px;margin:8px 18px;background:#f4f2fa;border-radius:7px"></div>' for _ in range(9))
+ '</div></div>',
'<div class="clip" id="a6" data-start="21.88" data-duration="10.0" data-track-index="6">'
'<div class="v2dark"></div><div id="a6t" class="center" style="top:60px;color:#fff;font-size:54px;font-weight:700">笔记之间，自有脉络</div>'
'<svg id="a6svg" style="position:absolute;inset:0" width="1280" height="720">'
+ ''.join('<line id="ln%d" x1="640" y1="350" x2="%.0f" y2="%.0f" stroke="#5f7bff" stroke-width="2" opacity=".45"/>' % (i, 640 + 330 * math.cos(i / 12 * 2 * math.pi), 350 + 190 * math.sin(i / 12 * 2 * math.pi)) for i in range(12))
+ '</svg>' + nodes + '</div>',
'<div class="clip" id="a7" data-start="31.88" data-duration="8.0" data-track-index="7">'
'<div class="v2dark"></div><div id="a7t" class="center" style="top:240px;color:#fff;font-size:88px;font-weight:700">担心隐私？</div>'
'<div id="a7s" class="center" style="top:370px;color:#9fb3ff;font-size:46px">纯本地 · 零广告</div></div>',
'<div class="clip" id="a8" data-start="39.88" data-duration="6.0" data-track-index="8">'
'<div id="a8t" class="center" style="top:70px;font-size:54px;font-weight:700">让每个想法，都有归处</div>'
'<div class="v2node" id="a8c" style="left:590px;top:310px;width:100px;height:100px;background:#5a6cff"></div>'
+ ''.join('<div class="v2node" id="an%d" style="left:%.0fpx;top:%.0fpx;width:54px;height:54px;background:%s"></div>' % (i, 640 + 380 * math.cos(i / 10 * 2 * math.pi), 370 + 220 * math.sin(i / 10 * 2 * math.pi), ['#8b6bf5', '#4a9cf5', '#f58b6b', '#57c99a'][i % 4]) for i in range(10))
+ '</div>',
'<div class="clip" id="a9" data-start="45.88" data-duration="4.12" data-track-index="9">'
'<div id="a9t" class="center" style="top:80px;font-size:54px;font-weight:700">多模型自由切换</div>'
+ ''.join('<div class="card" id="am%d" style="left:%dpx;top:240px;width:230px;height:220px;padding:22px"><div style="font-size:32px">%s</div><div class="rowline" style="margin-top:26px"></div><div class="rowline d"></div></div>' % (i, 110 + i * 275, ['🧠', '✍️', '💬', '🎨'][i]) for i in range(4))
+ '</div>',
'<div class="clip" id="a10" data-start="50.0" data-duration="10.0" data-track-index="10">'
'<div id="a10w" class="v2ttl" style="left:430px;top:280px">随记</div>'
'<div id="a10s" class="center" style="top:390px;font-size:26px;color:#777">随时记录每一个想法</div></div>',
]

b2 = []
b2.append('''tl.fromTo("#a1t",{opacity:0,x:-70},{opacity:1,x:0,duration:.5,ease:"power3.out"},.2);
tl.fromTo("#a1l1",{scaleX:0},{scaleX:1,duration:.6,ease:"power2.inOut"},.35);
tl.fromTo("#a1l2",{scaleX:0},{scaleX:1,duration:.6,ease:"power2.inOut"},.45);
tl.to("#a1",{opacity:0,duration:.2},3.55);
tl.fromTo("#a2t",{opacity:0,y:30},{opacity:1,y:0,duration:.4,ease:"power3.out"},3.9);''')
for i in range(8):
    b2.append('tl.fromTo("#ac%d",{scale:0,rotation:%d},{scale:1,rotation:0,duration:.42,ease:"back.out(1.5)"},%.2f);'
              % (i, -18 + i * 5, 4.0 + i * 0.055))
b2.append('tl.to("#a2",{opacity:0,duration:.2},5.55);')
b2.append('tl.fromTo("#a3t",{opacity:0,y:26},{opacity:1,y:0,duration:.4,ease:"power3.out"},5.9);')
for i in range(7):
    b2.append('tl.fromTo("#n%d",{scale:0,y:120,rotation:%d},{scale:1,y:0,rotation:0,duration:.5,ease:"back.out(1.4)"},%.2f);'
              % (i, -14 + i * 4, 6.0 + i * 0.11))
b2.append('tl.to("#a3",{opacity:0,duration:.2},9.85);')
b2.append('''tl.fromTo("#a4t",{opacity:0,y:26},{opacity:1,y:0,duration:.4,ease:"power3.out"},10.2);
tl.fromTo("#a4u",{opacity:0,scale:.94},{opacity:1,scale:1,duration:.5,ease:"power3.out"},10.3);''')
for i in range(40):
    b2.append('tl.fromTo("#vw%d",{scaleY:0},{scaleY:1,duration:.5,ease:"power2.out"},%.3f);' % (i, 10.5 + i * 0.018))
b2.append('tl.to("#a4",{opacity:0,duration:.2},13.8);')
b2.append('''tl.fromTo("#a5t",{opacity:0,y:28},{opacity:1,y:0,duration:.4,ease:"power3.out"},14.2);
tl.fromTo("#a5u",{opacity:0,y:90},{opacity:1,y:0,duration:.6,ease:"power3.out"},14.3);
tl.to("#a5",{opacity:0,duration:.2},21.68);
tl.fromTo("#a6t",{opacity:0,y:26},{opacity:1,y:0,duration:.5,ease:"power3.out"},22.1);''')
for i in range(12):
    b2.append('tl.fromTo("#nd%d",{scale:0},{scale:1,duration:.34,ease:"back.out(1.6)"},%.2f);' % (i, 22.4 + i * 0.09))
    b2.append('tl.fromTo("#ln%d",{opacity:0},{opacity:.45,duration:.4},%.2f);' % (i, 22.6 + i * 0.09))
b2.append('tl.to("#a6",{opacity:0,duration:.2},31.68);')
b2.append('''tl.fromTo("#a7t",{opacity:0,scale:.86},{opacity:1,scale:1,duration:.5,ease:"back.out(1.3)"},32.1);
tl.fromTo("#a7s",{opacity:0,y:26},{opacity:1,y:0,duration:.4,ease:"power3.out"},33.0);
tl.to("#a7",{opacity:0,duration:.2},39.68);
tl.fromTo("#a8t",{opacity:0,y:24},{opacity:1,y:0,duration:.4,ease:"power3.out"},40.1);
tl.fromTo("#a8c",{scale:0},{scale:1,duration:.5,ease:"back.out(1.5)"},40.3);''')
for i in range(10):
    b2.append('tl.fromTo("#an%d",{scale:0,x:0,y:0},{scale:1,x:0,y:0,duration:.44,ease:"back.out(1.6)"},%.2f);' % (i, 40.5 + i * 0.11))
b2.append('tl.to("#a8",{opacity:0,duration:.2},45.68);')
b2.append('tl.fromTo("#a9t",{opacity:0,y:24},{opacity:1,y:0,duration:.4,ease:"power3.out"},46.1);')
for i in range(4):
    b2.append('tl.fromTo("#am%d",{opacity:0,y:70},{opacity:1,y:0,duration:.42,ease:"power3.out"},%.2f);' % (i, 46.3 + i * 0.16))
b2.append('tl.to("#a9",{opacity:0,duration:.2},49.8);')
b2.append('''tl.fromTo("#a10w",{opacity:0,scale:.82},{opacity:1,scale:1,duration:.5,ease:"back.out(1.4)"},50.2);
tl.fromTo("#a10s",{opacity:0,y:18},{opacity:1,y:0,duration:.4,ease:"power2.out"},50.8);''')
build('compositions/v2.html', CSS2, clips2, '\n'.join(b2), 59.95)
print('v2 built')

# ============================================================ v3
CSS3 = r'''
.b3phone{position:absolute;width:390px;height:640px;background:#fff;border-radius:40px;box-shadow:inset 0 0 0 7px #1e2430,0 30px 70px rgba(20,40,90,.25);overflow:hidden}
.b3bub{position:absolute;max-width:240px;padding:12px 16px;border-radius:18px;background:#f2f4ff;font-size:13px;line-height:1.5;box-shadow:0 6px 18px rgba(20,40,90,.1)}
.b3card{position:absolute;width:210px;height:130px;background:#fff;border-radius:16px;box-shadow:0 16px 40px rgba(20,40,90,.14);padding:16px}
.b3ttl{position:absolute;font-size:70px;line-height:1.14;font-weight:400;letter-spacing:-.05em;color:#1d2433}
.b3feat{position:absolute;font-size:84px;font-family:var(--serif);font-style:italic;color:#1d2433}
.b3app{position:absolute;width:180px;height:180px;border-radius:40px;background:linear-gradient(145deg,#2340d8,#0b1a63);box-shadow:0 24px 50px rgba(20,40,90,.3)}
.b3app::after{content:"";position:absolute;left:48px;top:48px;width:84px;height:84px;border:14px solid #fff;border-radius:50%;border-right-color:transparent;transform:rotate(-28deg)}
'''
clips3 = [
'<div class="clip" id="b1" data-start="0" data-duration="3.5" data-track-index="1">'
'<div id="b1t" class="center" style="top:110px;font-size:44px;color:#667">Because you</div>'
+ ''.join('<div class="b3bub" id="bb%d" style="left:%dpx;top:%dpx">%s</div>' % (i, x, y, t) for i, (x, y, t) in enumerate([(140, 220, 'Good morning'), (820, 260, 'How can I help?'), (300, 390, 'Pay my bills'), (760, 450, 'Done ✓')]))
+ '<div class="b3card" id="bc1" style="left:200px;top:240px"><div class="rowline d"></div></div>'
'<div class="b3card" id="bc2" style="left:900px;top:380px"><div class="rowline"></div></div></div>',
'<div class="clip" id="b2" data-start="3.5" data-duration="0.75" data-track-index="2">'
'<div id="b2p" class="b3phone" style="left:445px;top:40px"><div style="padding:24px;font-size:16px;font-weight:700">Payments and benefits</div>'
+ ''.join('<div class="rowline" style="margin:14px 20px"></div>' for _ in range(12)) + '</div>'
'<div id="b2t" class="b3ttl" style="left:60px;top:290px">This is<br />modern banking</div></div>',
'<div class="clip" id="b3" data-start="4.25" data-duration="9.75" data-track-index="3">'
'<div id="b3p" class="b3phone" style="left:170px;top:40px"><div style="padding:24px;font-size:15px;font-weight:700">Home</div>'
+ ''.join('<div class="rowline" style="margin:12px 20px"></div>' for _ in range(14)) + '</div>'
'<div class="b3phone" id="b3p2" style="left:720px;top:90px;transform:scale(.86);transform-origin:top left"><div style="padding:24px;font-size:15px;font-weight:700">My account</div>'
+ ''.join('<div class="rowline" style="margin:12px 20px"></div>' for _ in range(12)) + '</div>'
'<div class="b3feat" id="b3f1" style="left:620px;top:110px">Sleek</div>'
'<div class="b3feat" id="b3f2" style="left:620px;top:250px">Intuitive</div>'
'<div class="b3feat" id="b3f3" style="left:620px;top:390px">Enjoyable</div></div>',
'<div class="clip" id="b4" data-start="14.0" data-duration="2.75" data-track-index="4">'
'<div id="b4t" class="center" style="top:290px;font-size:62px;letter-spacing:-.04em">Converse Bank <span class="acc">breaks</span> the standards</div></div>',
'<div class="clip" id="b5" data-start="16.75" data-duration="3.71" data-track-index="5">'
'<div id="b5t" class="center" style="top:120px;font-size:36px;color:#667">Download Converse Mobile</div>'
'<div id="b5a" class="b3app" style="left:550px;top:200px"></div>'
'<div id="b5w" class="center" style="top:420px;font-size:48px;font-weight:700;letter-spacing:-.04em">CONVERSE<span style="color:#e15c4a">BANK</span></div></div>',
]
b3 = []
b3.append('tl.fromTo("#b1t",{opacity:0,y:20},{opacity:1,y:0,duration:.4},.15);')
for i in range(4):
    b3.append('tl.fromTo("#bb%d",{opacity:0,scale:.7,y:20},{opacity:1,scale:1,y:0,duration:.4,ease:"back.out(1.5)"},%.2f);' % (i, .4 + i * .22))
for i in (1, 2):
    b3.append('tl.fromTo("#bc%d",{opacity:0,y:40},{opacity:1,y:0,duration:.4,ease:"power3.out"},%.2f);' % (i, .8 + i * .2))
b3.append('tl.to("#b1",{opacity:0,duration:.15},3.35);')
b3.append('tl.fromTo("#b2p",{y:760,rotation:-8},{y:40,rotation:0,duration:.6,ease:"power3.out"},3.55);')
b3.append('tl.fromTo("#b2t",{opacity:0,x:-50},{opacity:1,x:0,duration:.5,ease:"power3.out"},3.7);')
b3.append('tl.to("#b2",{opacity:0,duration:.12},4.13);')
b3.append('tl.fromTo("#b3p",{opacity:0,y:60},{opacity:1,y:0,duration:.5,ease:"power3.out"},4.35);')
b3.append('tl.fromTo("#b3p2",{opacity:0,x:120},{opacity:1,x:0,duration:.5,ease:"power3.out"},4.55);')
for i in (1, 2, 3):
    b3.append('tl.fromTo("#b3f%d",{opacity:0,y:36},{opacity:1,y:0,duration:.42,ease:"power3.out"},%.2f);' % (i, 5.0 + i * 2.4))
b3.append('tl.to("#b3",{opacity:0,duration:.16},13.84);')
b3.append('tl.fromTo("#b4t",{opacity:0,scale:.92},{opacity:1,scale:1,duration:.5,ease:"back.out(1.2)"},14.15);')
b3.append('tl.to("#b4",{opacity:0,duration:.16},16.59);')
b3.append('tl.fromTo("#b5t",{opacity:0,y:20},{opacity:1,y:0,duration:.4},16.9);')
b3.append('tl.fromTo("#b5a",{scale:0,rotation:-18},{scale:1,rotation:0,duration:.55,ease:"back.out(1.5)"},17.2);')
b3.append('tl.fromTo("#b5w",{opacity:0,y:26},{opacity:1,y:0,duration:.5,ease:"power3.out"},18.0);')
build('compositions/v3.html', CSS3, clips3, '\n'.join(b3), 20.4)
print('v3 built')

# ============================================================ v4
CSS4 = r'''
.c4arc{position:absolute;border-radius:50%;border-width:34px;border-style:solid;transform-origin:center}
.c4phone{position:absolute;width:350px;height:650px;background:#fff;border-radius:42px;box-shadow:inset 0 0 0 7px #23212b,0 30px 66px rgba(40,30,80,.22);overflow:hidden}
.c4bub{position:absolute;padding:12px 16px;border-radius:18px;background:#fff;box-shadow:0 8px 22px rgba(40,30,80,.13);font-size:13px;line-height:1.5;max-width:250px}
.c4ttl{position:absolute;font-size:72px;line-height:1.12;font-weight:700;letter-spacing:-.045em;color:#24202c}
.c4bar{position:absolute;bottom:0;width:46px;border-radius:14px 14px 0 0}
.c4mascot{position:absolute;width:112px;height:112px;border-radius:50% 50% 46% 46%;box-shadow:inset -8px -12px 18px rgba(0,0,0,.12),0 12px 24px rgba(40,30,80,.16)}
.c4mascot::before,.c4mascot::after{content:"";position:absolute;top:38px;width:14px;height:18px;border-radius:50%;background:#1d1a26}
.c4mascot::before{left:29px}.c4mascot::after{right:29px}
'''
arcs = ''
for i, (col, x, y, w, h, rot) in enumerate([
    ('#ffcf3f', -120, -160, 620, 620, 20), ('#ff4f9a', 780, 340, 560, 560, -30),
    ('#7c4dff', -160, 380, 500, 500, 40), ('#39d9a0', 830, -180, 480, 480, -15),
    ('#49b9ff', 400, 250, 680, 680, 60)]):
    arcs += '<div class="c4arc" id="ca%d" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx;border-color:%s;transform:rotate(%ddeg)"></div>' % (i, x, y, w, h, col, rot)

bubbles = ''.join('<div class="c4bub" id="cb%d" style="left:%dpx;top:%dpx">%s</div>' % (i, x, y, t)
                  for i, (x, y, t) in enumerate([(80, 110, 'Good morning!'), (820, 170, '45 mins breaking news'), (110, 250, '10 mins workout'), (790, 300, 'Lunch break 🍜')]))

bars = ''.join('<div class="c4bar" id="cbar%d" style="left:%dpx;height:%dpx;background:%s"></div>'
               % (i, 170 + i * 92, 40 + (i * 71) % 210, ['#ffb63f', '#ff5c8a', '#7b5cf5', '#39d0a5', '#4fb8ff'][i % 5]) for i in range(10))

mascots = ''.join('<div class="c4mascot" id="cm%d" style="left:%dpx;top:%dpx;background:%s"></div>'
                  % (i, 250 + i * 190, 280 + (i % 2) * 40, ['#5edb78', '#ff6a8b', '#9b7bf5', '#ffc94d', '#5ec8f0'][i]) for i in range(5))

clips4 = [
'<div class="clip" id="c1" data-start="0" data-duration="3.0" data-track-index="1">' + arcs +
'<div id="c1t" class="c4ttl center" style="top:170px">小小日常，<br />大大改变</div></div>',
'<div class="clip" id="c2" data-start="3.0" data-duration="3.0" data-track-index="2">'
'<div id="c2p" class="c4phone" style="left:465px;top:30px"><div style="padding:22px;font-size:16px;font-weight:700">Doti</div>'
+ ''.join('<div class="rowline" style="margin:14px 20px"></div>' for _ in range(12)) + '</div>'
'<div id="c2t" class="center" style="top:100px;font-size:44px">A life well planned</div></div>',
'<div class="clip" id="c3" data-start="6.0" data-duration="5.0" data-track-index="3">'
'<div id="c3p" class="c4phone" style="left:465px;top:30px"><div style="padding:22px;font-size:16px;font-weight:700">Doti</div>'
+ ''.join('<div class="rowline" style="margin:14px 20px"></div>' for _ in range(14)) + '</div>' + bubbles + '</div>',
'<div class="clip" id="c4" data-start="11.0" data-duration="4.0" data-track-index="4">'
'<div id="c4t" class="c4ttl" style="left:80px;top:130px;width:470px">Unlock Sleep Insights <span class="acc">With Daily Reports</span></div>'
'<div class="c4phone" id="c4p" style="left:760px;top:50px;transform:scale(.9);transform-origin:top left"><div style="padding:20px;font-size:14px;font-weight:700">Sleep report</div>'
+ ''.join('<div class="rowline" style="margin:12px 18px"></div>' for _ in range(12)) + '</div></div>',
'<div class="clip" id="c5" data-start="15.0" data-duration="9.0" data-track-index="5">'
'<div id="c5t" class="c4ttl" style="left:70px;top:90px;width:470px">Make Every Bite Count <span class="acc">With Doti</span></div>'
'<div id="c5bars" style="position:absolute;left:100px;top:220px;width:1080px;height:420px">' + bars + '</div></div>',
'<div class="clip" id="c6" data-start="24.0" data-duration="6.0" data-track-index="6">'
'<div id="c6t" class="center" style="top:90px;font-size:46px">HRV Quality</div>'
'<svg id="c6ring" width="420" height="420" viewBox="0 0 420 420" style="position:absolute;left:430px;top:170px">'
'<circle cx="210" cy="210" r="170" fill="none" stroke="#ece9f4" stroke-width="26"/>'
'<circle id="c6arc" cx="210" cy="210" r="170" fill="none" stroke="url(#hg)" stroke-width="26" stroke-linecap="round" stroke-dasharray="1068" stroke-dashoffset="1068" transform="rotate(-90 210 210)"/>'
'<defs><linearGradient id="hg"><stop offset="0" stop-color="#ffd24a"/><stop offset=".5" stop-color="#ff5c8a"/><stop offset="1" stop-color="#7b5cf5"/></linearGradient></defs></svg>'
'<div id="c6s" class="center" style="top:330px;font-size:30px">Pay Attention To Stress</div></div>',
'<div class="clip" id="c7" data-start="30.0" data-duration="5.0" data-track-index="7">'
'<div class="c4arc" style="left:420px;top:-180px;width:640px;height:640px;border-color:#9b7bf5;border-width:40px"></div>'
'<div id="c7t" class="center" style="top:280px;font-size:70px;font-weight:700">Habit Tracker</div>'
'<div id="c7s" class="center" style="top:370px;font-size:30px">Daily Planner</div></div>',
'<div class="clip" id="c8" data-start="35.0" data-duration="11.0" data-track-index="8">'
'<div id="c8t" class="center" style="top:80px;font-size:66px;font-weight:700;line-height:1.12">Make Every Day<br />Better With DOTI</div>' + mascots + '</div>',
'<div class="clip" id="c9" data-start="46.0" data-duration="11.0" data-track-index="9">'
'<div id="c9p" class="c4phone" style="left:465px;top:30px"><div style="padding:20px;font-size:15px;font-weight:700">Daily tasks</div>'
+ ''.join('<div style="margin:14px 18px;padding:14px;background:#f7f5fb;border-radius:12px;font-size:12px">%s</div>' % t for t in ['Read for 1 hour', 'Eat an apple', 'Workout 45 mins', 'Skin care'])
+ '</div>'
'<div class="c4bub" id="c9b1" style="left:100px;top:180px">Read for 1 hour</div>'
'<div class="c4bub" id="c9b2" style="left:870px;top:330px">Eat an apple</div></div>',
'<div class="clip" id="c10" data-start="57.0" data-duration="12.0" data-track-index="10">'
'<div id="c10t" class="center" style="top:70px;font-size:60px;font-weight:700">All Habit Tracker<br />&amp; Daily Planner</div>'
'<div id="c10p" class="c4phone" style="left:465px;top:180px;transform:scale(.72);transform-origin:top center"><div style="padding:20px;font-size:15px;font-weight:700">Doti</div>'
+ ''.join('<div class="rowline" style="margin:12px 18px"></div>' for _ in range(12)) + '</div></div>',
]
b4 = []
b4.append('tl.fromTo("#c1t",{opacity:0,y:36},{opacity:1,y:0,duration:.5,ease:"power3.out"},.2);')
for i in range(5):
    b4.append('tl.fromTo("#ca%d",{scale:.5,opacity:0,rotation:%d},{scale:1,opacity:1,rotation:0,duration:.8,ease:"power3.out"},%.2f);' % (i, 30 - i * 11, .15 + i * .12))
b4.append('tl.to("#c1",{opacity:0,duration:.2},2.8);')
b4.append('tl.fromTo("#c2p",{y:720,rotation:-10},{y:30,rotation:0,duration:.7,ease:"power3.out"},3.1);')
b4.append('tl.fromTo("#c2t",{opacity:0,y:24},{opacity:1,y:0,duration:.4},3.5);')
b4.append('tl.to("#c2",{opacity:0,duration:.2},5.8);')
b4.append('tl.fromTo("#c3p",{opacity:0,scale:.9},{opacity:1,scale:1,duration:.5},6.1);')
for i in range(4):
    b4.append('tl.fromTo("#cb%d",{opacity:0,x:%d,y:30},{opacity:1,x:0,y:0,duration:.42,ease:"back.out(1.4)"},%.2f);' % (i, -80 if i % 2 == 0 else 80, 6.4 + i * .42))
b4.append('tl.to("#c3",{opacity:0,duration:.2},10.8);')
b4.append('tl.fromTo("#c4t",{opacity:0,x:-50},{opacity:1,x:0,duration:.5,ease:"power3.out"},11.15);')
b4.append('tl.fromTo("#c4p",{opacity:0,x:120},{opacity:1,x:0,duration:.5,ease:"power3.out"},11.3);')
b4.append('tl.to("#c4",{opacity:0,duration:.2},14.8);')
b4.append('tl.fromTo("#c5t",{opacity:0,y:28},{opacity:1,y:0,duration:.5,ease:"power3.out"},15.15);')
for i in range(10):
    b4.append('tl.fromTo("#cbar%d",{scaleY:0},{scaleY:1,duration:.55,ease:"back.out(1.3)",transformOrigin:"50%% 100%%"},%.2f);' % (i, 15.5 + i * .16))
b4.append('tl.to("#c5",{opacity:0,duration:.2},23.8);')
b4.append('tl.fromTo("#c6t",{opacity:0,y:20},{opacity:1,y:0,duration:.4},24.15);')
b4.append('tl.fromTo("#c6arc",{strokeDashoffset:1068},{strokeDashoffset:250,duration:1.6,ease:"power2.out"},24.5);')
b4.append('tl.fromTo("#c6s",{opacity:0,y:18},{opacity:1,y:0,duration:.4},25.2);')
b4.append('tl.to("#c6",{opacity:0,duration:.2},29.8);')
b4.append('tl.fromTo("#c7t",{opacity:0,scale:.8},{opacity:1,scale:1,duration:.5,ease:"back.out(1.3)"},30.15);')
b4.append('tl.fromTo("#c7s",{opacity:0,y:20},{opacity:1,y:0,duration:.4},30.6);')
b4.append('tl.to("#c7",{opacity:0,duration:.2},34.8);')
b4.append('tl.fromTo("#c8t",{opacity:0,y:32},{opacity:1,y:0,duration:.5,ease:"power3.out"},35.15);')
for i in range(5):
    b4.append('tl.fromTo("#cm%d",{scale:0,y:120},{scale:1,y:0,duration:.55,ease:"back.out(1.6)"},%.2f);' % (i, 35.6 + i * .3))
b4.append('tl.to("#c8",{opacity:0,duration:.2},45.8);')
b4.append('tl.fromTo("#c9p",{opacity:0,x:100},{opacity:1,x:0,duration:.5,ease:"power3.out"},46.15);')
b4.append('tl.fromTo("#c9b1",{opacity:0,x:-60},{opacity:1,x:0,duration:.4},46.7);')
b4.append('tl.fromTo("#c9b2",{opacity:0,x:60},{opacity:1,x:0,duration:.4},47.4);')
b4.append('tl.to("#c9",{opacity:0,duration:.2},56.8);')
b4.append('tl.fromTo("#c10t",{opacity:0,y:28},{opacity:1,y:0,duration:.5,ease:"power3.out"},57.15);')
b4.append('tl.fromTo("#c10p",{opacity:0,scale:.6},{opacity:1,scale:.72,duration:.6,ease:"back.out(1.3)"},57.5);')
build('compositions/v4.html', CSS4, clips4, '\n'.join(b4), 68.95)
print('v4 built')
