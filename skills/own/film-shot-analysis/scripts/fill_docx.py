# -*- coding: utf-8 -*-
"""把 8 个镜头按 #003 的格式追加进 docx（用 editor_sdk 链式插入）。"""
import subprocess, json, os
import _env

SKILL = _env.env_path("EDS_SKILL_DIR")  # editor_sdk 插件目录，由调用方指定
FID = _env.env_path("PULL_DOCX")
DOCIMGS = _env.env_path("PULL_DOCIMGS")

SHOTS = [
    {
        "title": "俯瞰屋脊院落（大全景 · 垂直上摇）",
        "film": "008_sub_008_2.png.jpg",
        "pair": "008_pair_008.png.jpg",
        "fields": {
            "景别": "大全景（远景），屋脊、院落与人物一并纳入，交代前夜筹备的宫苑空间全貌。",
            "角度": "高空俯拍，近乎垂直下视，以建筑的规整衬托人的渺小。",
            "构图": "屋脊横向铺陈、院落纵向纵深，红柱灯笼点缀其间，形成稳重的几何分割；镜头沿垂直方向缓缓上移，红墙黄瓦在框内徐徐展开。",
            "光线": "日景自然散射光，明暗过渡柔和，瓦面反光温润，无明显阴影。",
            "色彩影调": "红墙、黄瓦、青灰屋脊，高饱和暖色主导，庄严肃穆。",
            "作用": "以俯瞰全景建立故事发生的地理与时代坐标，缓慢的上摇引出片名「前夜」，完成从空间到叙事的过渡。",
        },
    },
    {
        "title": "长廊红柱与车流（横摇）",
        "film": "009_sub_009_2.png.jpg",
        "pair": "009_pair_009.png.jpg",
        "fields": {
            "景别": "全景，红柱长廊为固定背景，人物与自行车在其中穿行。",
            "角度": "平视，镜头沿长廊方向水平横扫。",
            "构图": "朱红立柱以等距竖线重复排列，形成强烈的节奏与透视牵引；骑行者自一侧进入、横向掠过画面，运动线与柱列平行，制造时代奔涌向前的动势。",
            "光线": "日景明亮自然光，红柱受光均匀，明暗分明。",
            "色彩影调": "朱红立柱、灰砖地面、天空浅蓝，高饱和暖色调，明朗积极。",
            "作用": "以横摇扫过车流，用视觉上的「向前」隐喻新生政权即将到来的匆忙与希望，是一段欢快的行进过场。",
        },
    },
    {
        "title": "门洞推向城楼（推轨 · 框式）",
        "film": "010_sub_010_2.png.jpg",
        "pair": "010_pair_010.png.jpg",
        "fields": {
            "景别": "由中景推至近景，门洞为前景框，城楼为远景主体。",
            "角度": "平视略低，沿门洞中轴向前推进。",
            "构图": "以拱形门洞作框，门外城楼居中，剪影人群散布台阶；镜头持续推进，门框渐被推出画外、城楼由小变大，框式构图自然收束为对城楼的凝视。",
            "光线": "门外强逆光，门内暗、门外亮，人物与城楼呈剪影，明暗反差强烈。",
            "色彩影调": "门洞内幽暗、门外天光青白、城楼暖红，冷暖与明暗对比鲜明，仪式感强。",
            "作用": "用推进的框式镜头把视线由「门内的人」引向「门外的国」，是情感由私向公、由个体向历史转折的视觉隐喻。",
        },
    },
    {
        "title": "工作台上的筹备（俯拍 · 近锁定）",
        "film": "024_sub_024_2.png.jpg",
        "pair": "024_pair_024.png.jpg",
        "fields": {
            "景别": "近景（桌面特写），聚焦图纸、台灯与人物背影。",
            "角度": "俯拍，垂直下视工作台面。",
            "构图": "图纸居中铺展，绿色双灯台灯居右，三角尺与工具沿对角线排布，形成稳定的平面构成；人物背影入画上缘，提示「人正在操作」。",
            "光线": "台灯为唯一实用光源，暖黄窄光打亮图纸局部，四周压暗，低调而专注。",
            "色彩影调": "图纸米白、台灯翠绿、环境暗褐，暖绿点光点缀，沉静克制。",
            "作用": "以俯视工作台交代技术攻关的「现场」，窄光聚焦暗示精密与压力，为后续升旗装置的制作埋下伏笔。",
        },
    },
    {
        "title": "院落里的忙乱筹备（叠化蒙太奇）",
        "film": "037_sub_037_2.png.jpg",
        "pair": "037_pair_037.png.jpg",
        "fields": {
            "景别": "中景为主，多机位切换人物搬箱、拉绳、挥臂等动作。",
            "角度": "平视，机位随人物调度而变。",
            "构图": "以红柱绿瓦的院落为统一背景，人物在不同景深与位置活动；镜头以叠化而非硬切连接，把多个劳作瞬间叠合成连续的「忙」，而非单一长镜。",
            "光线": "日景自然光，背景红柱明亮，人物略有遮挡阴影。",
            "色彩影调": "红柱、绿瓦、灰地，暖色主导，明快而紧张。",
            "作用": "用叠化蒙太奇压缩时间、堆叠动作，营造开国前夜争分夺秒、群策群力的集体紧迫感。",
        },
    },
    {
        "title": "技术负责人的特写（固定近景 · 正反打）",
        "film": "045_sub_045_2.png.jpg",
        "pair": "045_pair_045.png.jpg",
        "fields": {
            "景别": "近景，人物面部与肩部填满画面。",
            "角度": "平视略正面，视线朝向画外（对话对象）。",
            "构图": "人物居中偏置，背景红柱与红旗虚化为色块，前景实、后景虚，突出面部表情与口型。",
            "光线": "柔和正面光，面部受光均匀，无硬阴影，背景压暗以突出主体。",
            "色彩影调": "人物肤色中性、背景红柱红旗暖红，整体温润、聚焦。",
            "作用": "固定近景锁定人物情绪，配合正反打交代对话关系，把技术焦虑与责任感凝在表情上。",
        },
    },
    {
        "title": "模型推近与伸来的手（推近 · 叠化）",
        "film": "053_sub_053_2.png.jpg",
        "pair": "053_pair_053.png.jpg",
        "fields": {
            "景别": "前半为模型近景，后半转入人物手部大特写。",
            "角度": "前半俯拍微缩模型，后半平视人物。",
            "构图": "前半以低角度推近微缩天安门，金属构件与旗杆充满画面；后半一只手由画外伸向镜头、占据前景，形成「从物到人」的视觉跳跃。",
            "光线": "前半冷调实用光打亮模型金属，后半暖光落在手部与面部。",
            "色彩影调": "模型灰蓝金属、背景暗，手部暖肤色，冷暖过渡。",
            "作用": "以「推近模型—手伸来」的转场，把观众注意力从「物」（升旗装置）拉回「人」（制造者的手），衔接技术细节与人物情感。",
        },
    },
    {
        "title": "夜奔广场（锁定机位）",
        "film": "124_sub_124_2.png.jpg",
        "pair": "124_pair_124.png.jpg",
        "fields": {
            "景别": "全景，城楼、路灯与奔跑的两人在同一画面。",
            "角度": "平视略仰拍城楼。",
            "构图": "城楼居后、路灯列于两侧形成纵深引导线，两名奔跑者自画面一侧横向穿过；机位锁定不动，运动完全来自人物，反而凸显广场的空旷与紧迫。",
            "光线": "夜景，城楼与路灯暖黄点光，地面湿反光形成倒影，明暗分区明显。",
            "色彩影调": "夜空深蓝、灯光暖黄、地面冷反光，冷暖交织，紧张而浪漫。",
            "作用": "锁定机位拍奔逃，以「人在静场中疾走」的对比强化送达升旗装置前最后一搏的焦灼与希望。",
        },
    },
]


def call(tool, **kw):
    kw["file_id"] = FID
    args = ["python3", "edsdk.py", "call", tool, "--json", json.dumps(kw, ensure_ascii=False)]
    r = subprocess.run(args, capture_output=True, text=True, cwd=SKILL)
    out = r.stdout.strip()
    # 提取最后一个 JSON 对象
    js = None
    for line in reversed(out.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                js = json.loads(line)
            except Exception:
                js = None
            break
    if js is None:
        # open_file 等工具返回的是流式提示而非 JSON，直接放行
        if tool in ("open_file",):
            return {}
        raise SystemExit("无法解析回包:\n" + out)
    return js


def end_pos():
    """始终取文档当前末尾可操作位置，作为下一次插入的 idx（稳健链式追加）。"""
    return call("doc_get_last_operable_pos")["position"]


def main():
    # 确保文档已在编辑器打开
    call("open_file", file_path=FID)
    print("起始末尾位置 =", end_pos())

    for i, s in enumerate(SHOTS, 1):
        print(f"\n===== 镜头 {i}/8: {s['title']} =====")
        # 标题（Heading 2）
        pos = end_pos()
        r = call("doc_insert_paragraph_with_text", idx=pos, level=2, text=s["title"])
        print(f"  标题 -> {r.get('next_index', r.get('position','?'))}")
        # 胶片带
        pos = end_pos()
        r = call("doc_insert_image", idx=pos, image_path=os.path.join(DOCIMGS, s["film"]))
        print(f"  胶片带 -> {r.get('next_index', r.get('position', r.get('image_url','ok')))}")
        # 起幅/落幅对比
        pos = end_pos()
        r = call("doc_insert_image", idx=pos, image_path=os.path.join(DOCIMGS, s["pair"]))
        print(f"  对比图 -> {r.get('next_index', r.get('position', r.get('image_url','ok')))}")
        # 六字段
        for k, v in s["fields"].items():
            pos = end_pos()
            r = call("doc_insert_paragraph_with_text", idx=pos, level=0, text=f"{k}：{v}")
        print(f"  六字段完成")

    # 落盘保存
    call("save_file")
    print("\n全部插入完成并已保存到原文件。末尾位置 =", end_pos())


if __name__ == "__main__":
    main()
