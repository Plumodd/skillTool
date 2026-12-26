#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 motion_report.html，并把运镜标签回填进主报告 report.html"""
import os, json, re, math
import _env

BASE = _env.workdir()
M = json.load(open(os.path.join(BASE, "motion", "shots_motion.json"), encoding="utf-8"))
S = M["summary"]; SHOT_LIST = M["shots"]
ORIG = json.load(open(os.path.join(BASE, "shots", "shots.json"), encoding="utf-8"))["shots"]
orig_by_id = {s["idx"]: s for s in ORIG}

def esc(x):
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def label_by_time(t):
    for r in SHOT_LIST:
        if r["start"] <= t < r["end"]:
            return r
    return None

# ---------- 典型运镜镜头 ----------
ranked = sorted([r for r in SHOT_LIST if r["metrics"]["n"] >= 10 and r["metrics"]["ppx"] < 15],
                key=lambda r: r["metrics"]["ppx"], reverse=True)[:12]

TIPS = {
    "横向摇/移": "摇（机位不动、机身水平转）与移（机位平移）在二维帧间位移上都表现为全局水平位移，需借前景/远景视差区分；功能多为跟随人物或横向展开空间。",
    "纵向摇/升降": "纵摇与升降同理，二维上表现为垂直位移；常用于从人物上摇至建筑，或由全景降至细节。",
    "推（Push in）": "画幅持续放大，景别由大变小，用于逼近人物情绪、强调关键道具。",
    "拉（Pull out）": "画幅持续缩小，景别由小变大，用于揭示环境、收束段落或形成疏离感。",
    "手持抖动": "高频小幅不规则位移，制造纪实感与现场紧张感；与刻意设计的稳定推轨形成对比。",
    "跟拍/复合运动": "运动量大且方向不集中，通常为跟拍、甩镜或含多次方向调整，需看胶片带确认。",
    "轻微推近": "缓慢推近，帧间缩放很小但持续同向，常在长镜头中渐进强化注意力。",
    "轻微拉远": "缓慢拉远，常用于段落收尾。",
    "轻微旋转": "画面存在小幅 roll 旋转，多为手持或轻微机身倾斜。",
    "固定机位（Static）": "机位锁定，画面变化来自人物/物体运动而非摄影机运动。",
    "微动/轻手持": "位移量介于静态与显著运镜之间，多为轻微手持呼吸感或画面内局部运动。",
    "缓移/不规则运动": "存在运动但方向不够集中，建议结合胶片带判读。",
}

def gen_interpret(r):
    m = r["metrics"]
    pct = m["ppx"] / 160 * 100
    sx = "画面内容右移（相机向左）" if m["med_dx"] > 0.3 else ("画面内容左移（相机向右）" if m["med_dx"] < -0.3 else "水平基本稳定")
    sy = "画面内容下移（相机向上）" if m["med_dy"] > 0.3 else ("画面内容上移（相机向下）" if m["med_dy"] < -0.3 else "垂直基本稳定")
    zoom = math.exp(m["scale_med"])
    ztxt = "持续放大（推近）" if zoom > 1.003 else ("持续缩小（拉远）" if zoom < 0.997 else "无明显推拉")
    tip = ""
    for k in r["label"].split(" + "):
        if k in TIPS:
            tip = TIPS[k]; break
    return (f"中位每帧位移 <b>{m['ppx']:.2f} px</b>（160 宽分析尺度，约合画幅宽 {pct:.2f}%/帧）；"
            f"{sx}，{sy}；中位缩放 <b>{zoom:.4f}×</b>，{ztxt}；"
            f"方向一致性 <b>{m['consistency']:.2f}</b>（越接近 1 越接近单向匀速运动），"
            f"抖动 <b>{m['jitter']:.2f}</b>，RANSAC 内点率 <b>{m['inlier_mean']:.2f}</b>，"
            f"有效样本 {m['n']} 帧。<br><span class='tip'>教学提示：{esc(tip)}</span>")

# ---------- 人工复核案例 ----------
VERIFY = [
    (97, "判定吻合", "ok", "窗棂、人物、灯笼构图随时间连续横向位移，系统判定「拉（Pull out）＋横向摇/移」与画面一致，是连续运镜识别有效的样本。"),
    (87, "异常提示有效", "warn", "系统自动标注「位移异常大、疑似甩镜或估计失真，需人工核对」。胶片带显示绿色窗棂、红门、街道等多个不同画面，实为镜头边界漏检导致多镜头合并——异常告警准确指出了问题。"),
    (17, "边界局限", "bad", "系统判定「固定机位（ppx=0）」，实际该段依次出现人群画面 → 黑底白字字幕卡 → 另一场景。字幕卡本身确为静止，但标签不应覆盖整段，说明暗场切换漏检会污染镜头级结论。"),
    (29, "转场误判", "bad", "系统判定「手持抖动」，胶片带显示叠化转场与多个不同画面（人物特写、灰绿虚化、台灯图纸）。叠化造成的帧间亮度/结构剧变被误读为相机抖动。"),
    (8, "淡入淡出误判", "bad", "系统判定「推（Push in）＋纵向摇/升降」，实际是书法字幕的淡入、焦点变化与淡出。亮度与清晰度渐变被仿射估计误读为缩放与位移。"),
]

# ---------- 表格 ----------
rows = []
for r in SHOT_LIST:
    m = r["metrics"]
    badge = {"高": "hi", "中": "mid", "低": "low"}.get(r["confidence"], "low")
    cv = esc(r["caveat"]) if r["caveat"] else "—"
    cls = "warn" if r["caveat"] else ""
    rows.append(
        f'<tr data-label="{esc(r["label"])}" data-conf="{r["confidence"]}">'
        f'<td class="num">{r["idx"]:03d}</td>'
        f'<td class="mono">{r["start_fmt"]}</td>'
        f'<td class="num">{r["dur"]:.2f}</td>'
        f'<td class="lab">{esc(r["label"])}</td>'
        f'<td>{esc(r["direction"])}</td>'
        f'<td><span class="badge {badge}">{r["confidence"]}</span></td>'
        f'<td class="num">{m["ppx"]:.2f}</td>'
        f'<td class="num">{math.exp(m["scale_med"]):.4f}</td>'
        f'<td class="num">{m["consistency"]:.2f}</td>'
        f'<td class="num">{m["inlier_mean"]:.2f}</td>'
        f'<td class="num">{m["n"]}</td>'
        f'<td class="cav {cls}">{cv}</td>'
        f'<td><a class="lnk" href="filmstrip/f_{r["idx"]:03d}.jpg" target="_blank">胶片带</a></td>'
        f'</tr>')
TABLE = "\n".join(rows)

cards = []
for r in ranked:
    i = r["idx"]
    cards.append(f'''
  <div class="card">
    <span class="tag">#{i:03d}</span><span class="tag">{r["start_fmt"]}</span>
    <span class="tag">{esc(r["label"])}</span><span class="tag">置信 {r["confidence"]}</span>
    <img src="filmstrip/f_{i:03d}.jpg" alt="镜头 {i} 胶片带">
    <img class="chart" src="charts/shot_{i:03d}.png" alt="运动曲线">
    <div class="interp">{gen_interpret(r)}</div>
    {"<div class='note warnbox'>复核提示：" + esc(r["caveat"]) + "</div>" if r["caveat"] else ""}
  </div>''')
CARDS = "\n".join(cards)

verify_html = []
for idx, verdict, kind, text in VERIFY:
    r = next((x for x in SHOT_LIST if x["idx"] == idx), None)
    lab = r["label"] if r else "—"
    verify_html.append(f'''
  <div class="card vcard">
    <span class="tag">#{idx:03d}</span><span class="tag v-{kind}">{verdict}</span>
    <div class="vlabel">自动判定：{esc(lab)}</div>
    <img src="filmstrip/f_{idx:03d}.jpg" alt="复核 {idx}">
    <div class="interp">{text}</div>
  </div>''')
VERIFY_HTML = "\n".join(verify_html)

lc = S["label_counts"]
lc_rows = "\n".join(f'<tr><td>{esc(k)}</td><td class="num">{v}</td>'
                    f'<td><div class="bar" style="width:{v/max(lc.values())*220:.0f}px"></div></td></tr>'
                    for k, v in lc.items())

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>《我和我的祖国》片段 · 密集帧与运镜识别报告</title>
<style>
 :root{{--bg:#0f1115;--panel:#171a21;--panel2:#1d212b;--line:#2a2f3a;
 --txt:#e6e8ee;--sub:#9aa3b2;--acc:#f5c518;--acc2:#5cc8ff;--red:#e0564f;--ok:#4fbf85}}
 *{{box-sizing:border-box}}
 body{{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,"PingFang SC","Microsoft YaHei",Segoe UI,Roboto,Arial,sans-serif;line-height:1.7;font-size:15px}}
 .wrap{{max-width:1240px;margin:0 auto;padding:32px 22px 80px}}
 h1{{font-size:27px;margin:0 0 6px}} h2{{font-size:21px;margin:44px 0 14px;padding-left:12px;border-left:4px solid var(--acc)}}
 h3{{font-size:17px;margin:26px 0 8px;color:var(--acc2)}}
 .sub{{color:var(--sub);font-size:14px}}
 .meta{{display:grid;grid-template-columns:repeat(auto-fit,minmax(148px,1fr));gap:10px;margin:18px 0}}
 .meta div{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 12px}}
 .meta b{{display:block;color:var(--acc);font-size:12px;margin-bottom:3px}} .meta span{{font-size:16px}}
 .card{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px;margin:16px 0;overflow:hidden}}
 .card img{{width:100%;border-radius:8px;display:block;background:#000}}
 .card img.chart{{margin-top:10px}}
 .tag{{display:inline-block;background:var(--panel2);border:1px solid var(--line);color:var(--acc);border-radius:999px;padding:2px 10px;font-size:12px;margin:0 6px 8px 0}}
 .tag.v-ok{{color:var(--ok)}} .tag.v-warn{{color:var(--acc)}} .tag.v-bad{{color:var(--red)}}
 .note{{background:var(--panel2);border-left:3px solid var(--acc2);padding:12px 14px;border-radius:8px;color:var(--sub);font-size:14px;margin:12px 0}}
 .warnbox{{border-left-color:var(--red);color:#e8b4b0;margin-top:10px}}
 .interp{{font-size:14px;color:var(--sub);margin-top:12px}} .tip{{color:var(--acc2)}}
 .vlabel{{font-size:13px;color:var(--sub);margin:-2px 0 8px}}
 table{{width:100%;border-collapse:collapse;font-size:13px}} th,td{{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}
 th{{color:var(--acc);font-weight:600;position:sticky;top:0;background:var(--panel);z-index:2}}
 td.num{{text-align:right;font-variant-numeric:tabular-nums}} td.mono{{font-family:Consolas,monospace;color:var(--acc2)}}
 td.lab{{color:var(--txt);min-width:150px}} td.cav{{color:var(--sub);font-size:12px;max-width:210px}}
 td.cav.warn{{color:#e0a09c}}
 .badge{{padding:1px 8px;border-radius:999px;font-size:12px}} .badge.hi{{background:#1e3a2c;color:#6fd39c}}
 .badge.mid{{background:#3a321a;color:#e8c86a}} .badge.low{{background:#3a2222;color:#e2908c}}
 .lnk{{color:var(--acc2);text-decoration:none}} .lnk:hover{{text-decoration:underline}}
 .bar{{height:9px;background:linear-gradient(90deg,#f5c518,#5cc8ff);border-radius:5px}}
 .scroll{{max-height:640px;overflow:auto;border:1px solid var(--line);border-radius:10px}}
 .ctl{{display:flex;gap:10px;margin:12px 0;flex-wrap:wrap}}
 input,select{{background:var(--panel2);border:1px solid var(--line);color:var(--txt);padding:7px 10px;border-radius:8px;font-size:14px}}
 input{{min-width:240px}}
 .flow{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin:14px 0}}
 .flow div{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px;font-size:13px}}
 .flow b{{color:var(--acc);display:block;margin-bottom:4px}}
 .end{{margin-top:50px;color:var(--sub);font-size:13px;text-align:center}}
 code{{background:var(--panel2);padding:1px 6px;border-radius:5px;color:var(--acc2);font-size:13px}}
 a.back{{display:inline-block;color:var(--acc);border:1px solid var(--line);padding:5px 12px;border-radius:999px;text-decoration:none;font-size:13px}}
</style></head><body><div class="wrap">

<a class="back" href="report.html">← 返回构图／景别／灯光精讲报告</a>
<h1>《我和我的祖国》片段 · 密集帧与运镜识别报告</h1>
<div class="sub">全片序列帧库 · 帧间全局运动估计 · 172 个镜头运镜判定 · 人工复核与方法论局限</div>

<div class="meta">
 <div><b>可见序列帧</b><span>{S["dense_frames"]} 张</span></div>
 <div><b>抽帧密度</b><span>{S["dense_fps"]} fps / 960×400</span></div>
 <div><b>运动矢量</b><span>{S["vector_count"]} 个</span></div>
 <div><b>分析采样</b><span>{S["vector_fps"]} fps（0.167s）</span></div>
 <div><b>镜头数</b><span>{S["orig_shots"]} → {S["refined_shots"]}</span></div>
 <div><b>仿射解算成功</b><span>{S["affine_ratio"]*100:.2f}%</span></div>
 <div><b>RANSAC 内点率</b><span>{S["inlier_mean"]:.3f}</span></div>
 <div><b>胶片带</b><span>{S["refined_shots"]} 条</span></div>
</div>

<div class="note">
相对上一版（152 张代表帧），本版可见帧提升到 <b>{S["dense_frames"]} 张</b>（约 35 倍），并新增 <b>{S["vector_count"]} 个帧间运动矢量</b>与 <b>{S["refined_shots"]} 条镜头胶片带</b>。运镜是时间维度信息，必须从连续帧解算，单张代表帧无法还原。
</div>

<h2>一、技术流程</h2>
<div class="flow">
 <div><b>① 一次解码 · 两路输出</b>ffmpeg split：3fps 输出 960×400 可见序列帧；6fps 输出 160×66 灰度流，经管道实时送入 Python，不落盘中间帧。</div>
 <div><b>② 帧间全局运动估计</b>goodFeaturesToTrack 取角点 → calcOpticalFlowPyrLK 跟踪 → estimateAffinePartial2D（RANSAC）求相似变换，解出 dx、dy、缩放、旋转与内点率。</div>
 <div><b>③ 边界与偏置校正</b>剔除每个镜头前后各 2 帧（避免跨镜头帧对虚假位移）；缩放减去全局中位数偏置；用密集帧帧差尖峰补出 20 个暗场/叠化切换点。</div>
 <div><b>④ 稳健聚合</b>以<b>中位数</b>而非累计值聚合，杜绝长镜头内切换帧把缩放累积成虚假「推/拉」；阈值由全片指标分位数校准并设绝对下限。</div>
 <div><b>⑤ 人工复核</b>逐镜头生成胶片带（6–8 帧），对高运动/异常镜头回看画面，标注误判与边界局限。</div>
</div>
<div class="note">
独立校验：同时运行了 ffmpeg <code>vidstabdetect</code>（输出 <code>motion/vidstab.trf</code>）。但其结果为 TRF1 私有二进制格式，且测量的是「稳定化反向变换」，符号约定与相机运动相反，故<b>未纳入主判定</b>；主判定采用可解释的仿射参数 + RANSAC 内点置信度。角点不足的帧以 FFT 相位相关回退（本次 {S["affine_ratio"]*100:.2f}% 的帧成功走仿射路径）。
</div>

<h2>二、全片运动时间轴</h2>
<p class="sub">横轴为时间（0–30:08），纵轴为每 2 秒窗口的中位值。缩放曲线已去除全局偏置 {S["scale_bias_removed"]:.6f}。</p>
<div class="card"><img src="charts/timeline_magnitude.png" alt="运动强度"><div class="interp">运动强度峰值对应快速运镜、甩镜或剪辑切换密集段；低谷对应固定机位、字幕卡与静场。</div></div>
<div class="card"><img src="charts/timeline_pan.png" alt="水平位移"></div>
<div class="card"><img src="charts/timeline_scale.png" alt="缩放趋势"><div class="interp">正值表示持续推近（画幅放大），负值表示拉远；接近 0 表示无明显推拉。</div></div>

<h2>三、运镜类型分布</h2>
<div class="card"><table><tr><th>标签（可叠加）</th><th>镜头数</th><th>分布</th></tr>{lc_rows}</table>
<div class="interp">标签可叠加（如「推＋横向摇/移」为复合运镜），故合计大于镜头总数。</div></div>

<h2>四、人工复核：自动判定的有效性与误判情形</h2>
<p class="sub">以下 5 例从胶片带逐帧回看，用于说明结论的适用边界。这是本报告最重要的使用须知。</p>
{VERIFY_HTML}
<div class="note warnbox">
<b>结论：</b>对<b>连续真实运镜</b>（如 #097 横摇）判定可靠；但以下三类会失真，已在上表「复核提示」列标注：<br>
① <b>字幕卡／黑场／叠化转场</b>——画面结构剧变被误读为抖动或位移；<br>
② <b>淡入淡出／焦点变化</b>——亮度与清晰度渐变被误读为推拉；<br>
③ <b>镜头边界漏检</b>——暗调对话段的切换帧差极小，多个真实镜头被合并，此时应<b>以胶片带为准</b>。<br>
此外，二维仿射只能给出「全局位移与缩放」，<b>无法区分摇（机位不动、机身转）与移（机位平移）</b>，二者都表现为画面内容整体平移；严格区分需视差/景深信息或人工判读。
</div>

<h2>五、{S["refined_shots"]} 个镜头运镜总表</h2>
<p class="sub">可搜索或按置信度筛选；点击「胶片带」查看该镜头 6–8 帧序列。单位说明：位移为 160 宽分析尺度下的像素/帧（换算画幅宽百分比请 ÷160）；缩放为每帧中位倍率；一致性 0–1，越接近 1 越接近单向匀速运动。</p>
<div class="ctl">
 <input id="q" placeholder="搜索镜头号 / 运镜标签 / 时间码…">
 <select id="cf"><option value="">全部置信度</option><option>高</option><option>中</option><option>低</option></select>
 <span class="sub" id="cnt"></span>
</div>
<div class="scroll"><table id="tb"><thead><tr>
<th>#</th><th>时间码</th><th>时长s</th><th>运镜标签</th><th>方向</th><th>置信</th>
<th>位移</th><th>缩放×</th><th>一致性</th><th>内点</th><th>帧数</th><th>复核提示</th><th>序列</th>
</tr></thead><tbody>{TABLE}</tbody></table></div>
<script>
const q=document.getElementById('q'),cf=document.getElementById('cf'),tb=document.getElementById('tb');
const trs=[...tb.querySelectorAll('tbody tr')],cnt=document.getElementById('cnt');
function flt(){{let k=q.value.trim().toLowerCase(),c=cf.value,n=0;
trs.forEach(tr=>{{let ok=(!k||tr.innerText.toLowerCase().includes(k))&&(!c||tr.dataset.conf===c);
tr.style.display=ok?'':'none';if(ok)n++;}});cnt.textContent='显示 '+n+' / '+trs.length+' 个镜头';}}
q.addEventListener('input',flt);cf.addEventListener('change',flt);flt();
</script>

<h2>六、典型运镜镜头精讲（12 个）</h2>
<p class="sub">按中位运动强度排序，排除已标注失真的异常段。每条含胶片带、该镜头运动曲线与量化解读。</p>
{CARDS}

<h2>七、文件与方法局限</h2>
<div class="note">
<b>产出：</b><code>dense/</code>（{S["dense_frames"]} 张序列帧）· <code>filmstrip/</code>（{S["refined_shots"]} 条胶片带）· <code>charts/</code>（15 张曲线）· <code>motion/frame_motion.json</code>（{S["vector_count"]} 条帧级矢量）· <code>motion/shots_motion.json</code>（镜头级指标与标签）· <code>shots/shots_refined.json</code>（二次切分后镜头表）。<br><br>
<b>局限：</b>① 帧率 6fps 的运动采样对极快甩镜可能欠采样；② 画面内大面积运动物体（人群、火焰、挥动的手臂）可能进入 RANSAC 内点，被当作相机运动；③ 暗场/低照度镜头角点少，置信度已降级；④ 镜头边界依赖阈值检测，暗调对话段仍可能漏检（已在表中以长段与复核提示标出）；⑤ 分类阈值含分位数相对成分，标签是<b>相对倾向</b>，绝对数值列才是判读依据。<br><br>
<b>使用建议：</b>先读「运镜标签 + 置信度」定位感兴趣镜头 → 打开胶片带回看起幅与落幅 → 用「位移/缩放/一致性」三列定量核对 → 高置信且无复核提示的镜头可直接用于课堂作业举例；低置信或带提示的镜头务必人工确认。
</div>

<div class="end">由 WorkBuddy 完成密集抽帧、帧间运动估计与运镜分析 · 2026-11-05</div>
</div></body></html>'''

out = os.path.join(BASE, "motion_report.html")
open(out, "w", encoding="utf-8").write(html)
print(f"[info] wrote {out} ({len(html)} chars)")

# ---------- 回填主报告 ----------
rp = os.path.join(BASE, "report.html")
txt = open(rp, encoding="utf-8").read()

banner = ('<a class="back" style="display:inline-block;color:#f5c518;border:1px solid #2a2f3a;'
          'padding:6px 14px;border-radius:999px;text-decoration:none;font-size:14px;margin-bottom:14px" '
          'href="motion_report.html">→ 打开「密集帧与运镜识别报告」（5425 帧 · 172 镜头运镜判定）</a>')
if "motion_report.html" not in txt:
    txt = txt.replace('  <div class="sub">影视课程作业',
                      '  ' + banner + '\n  <div class="sub">影视课程作业', 1)

def add_motion(mo):
    sid = int(mo.group(2))
    sh = orig_by_id.get(sid)
    if not sh:
        return mo.group(0)
    r = label_by_time(sh["start"] + sh["dur"] / 2.0)
    if not r:
        return mo.group(0)
    extra = ""
    if r["caveat"]:
        extra = f' <span style="color:#e0564f">（复核提示：{esc(r["caveat"])}）</span>'
    row = (f'<tr><th style="color:#5cc8ff">运镜</th><td><b style="color:#f5c518">{esc(r["label"])}</b>'
           f'　方向 {esc(r["direction"])}　置信 {r["confidence"]}　'
           f'中位位移 {r["metrics"]["ppx"]:.2f}px/帧　中位缩放 {math.exp(r["metrics"]["scale_med"]):.4f}×'
           f'{extra}　<a style="color:#5cc8ff" href="filmstrip/f_{r["idx"]:03d}.jpg" target="_blank">查看胶片带</a></td></tr>')
    return mo.group(1) + row

new_txt, n = re.subn(r'(<img src="frames/shot_(\d{4})\.jpg">\s*<table>\s*)', add_motion, txt)
open(rp, "w", encoding="utf-8").write(new_txt)
print(f"[info] backfilled motion rows into {n} cards of report.html")
print("[info] DONE")
