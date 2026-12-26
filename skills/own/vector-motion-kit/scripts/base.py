"""共享合成骨架 —— 生成 4 个视频的保真动效合成。"""

HEAD = r'''<!doctype html>
<html lang="zh">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1280, height=720" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
@font-face{font-family:"Urbanist";src:url("../assets/fonts/urbanist.ttf") format("truetype");font-weight:100 900;font-style:normal}
@font-face{font-family:"Nunito";src:url("../assets/fonts/nunito.ttf") format("truetype");font-weight:100 900;font-style:normal}
@font-face{font-family:"Poppins";src:url("../assets/fonts/poppins-v24-latin-regular.ttf") format("truetype");font-weight:400;font-style:normal}
@font-face{font-family:"Poppins";src:url("../assets/fonts/poppins-v24-latin-700.ttf") format("truetype");font-weight:700;font-style:normal}
@font-face{font-family:"Playfair";src:url("../assets/fonts/playfair-display-v40-latin-700.ttf") format("truetype");font-weight:700;font-style:normal}
:root{--ink:#1a1627;--lav:#c9b6fb;--accent:#8a6bf0;--sans:"Urbanist",sans-serif;--round:"Nunito",sans-serif;--serif:"Playfair",serif}
*{box-sizing:border-box}
html,body{margin:0;width:1280px;height:720px;overflow:hidden;background:transparent}
#root{position:relative;width:1280px;height:720px;overflow:hidden;background:#f7f5fb;color:var(--ink);font-family:var(--sans)}
.clip{position:absolute;inset:0;overflow:hidden}
.center{position:absolute;left:0;width:1280px;text-align:center}
.acc{font-family:var(--serif);font-style:italic;font-weight:700;color:var(--accent)}
.screen{position:absolute;background:#fff;border-radius:26px;box-shadow:0 26px 60px rgba(60,40,130,.22);overflow:hidden}
.card{position:absolute;background:#fff;border-radius:16px;box-shadow:0 12px 30px rgba(60,40,130,.13)}
.pill{position:absolute;background:#fff;border-radius:999px;box-shadow:0 5px 16px rgba(60,40,130,.13);font-size:12px;padding:7px 14px;color:#39334d}
.rowline{height:12px;border-radius:6px;background:#ece9f5;margin-bottom:9px}
'''

TAIL = r'''
</div>
<script>
window.__timelines = window.__timelines || {};
const tl = gsap.timeline({ paused: true });
__BODY__
tl.to("#root", { opacity: 1, duration: 0.02, ease: "none" }, __DURATION__);
tl.seek(0);
window.__timelines["main"] = tl;
</script>
</body>
</html>
'''


def build(path, css, clips, body, duration):
    """css: str, clips: list[str], body: JS 段, duration: 占位时间"""
    head = HEAD + '\n' + css + '\n</style>\n</head>\n<body>\n' + \
        '<div id="root" data-composition-id="main" data-width="1280" data-height="720" data-fps="30">\n'
    # HEAD 已含 <style> 起始与 :root，需要去掉重复结构
    head = head.replace('<style>\n@font-face', '<style>\n@font-face', 1)
    out = head + '\n'.join(clips) + '\n' + TAIL.replace('__BODY__', body).replace('__DURATION__', str(duration))
    # HEAD 末尾已含 root 起始标签，TAIL 有 </div>
    open(path, 'w', encoding='utf8').write(out)
    return path
