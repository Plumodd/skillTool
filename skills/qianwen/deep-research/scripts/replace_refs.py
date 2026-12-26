#!/usr/bin/env python3
"""
引用标签清洗脚本：将 <sup>[ID]</sup> 标签替换为溯源标记 @@REF_<id>@@。

将 main_agent_context 中的引用标签（如 <sup>[22]</sup>、
<sup>[32],[34]</sup>）解析，并查询 url_to_doc 映射文件获取对应的 url，
替换为 @@REF_<id>@@ 形式的溯源标记（不再内联完整链接）。

标记格式 @@REF_<id>@@ 说明：
    - 纯 ASCII、不含任何 Markdown/HTML 特殊字符，渲染器不会解释它
    - 回填时用正则 @@REF_(\\d+)@@ 精确匹配
    - id 按 URL 引用次数倒序分配（1 = 被引用最多）

同时统计每个 URL 的被引用次数，输出 cited_urls.md 文件，
按被引用次数倒序排列，每行格式为：

    @@REF_<id>@@.[标题](url)\t站点名

（标记、标题链接、站点名，其中标题链接与站点名之间以 TAB 分隔）

配套工作流：文章生成阶段直接书写 @@REF_<id>@@ 标记；文章完成后，
由回填脚本按 cited_urls.md 中的映射把标记替换为 [站点名](url)。

用法：
    python3 replace_refs.py <main_agent_context路径> <url_to_doc路径> [输出路径]

    - main_agent_context路径：包含引用标签的主上下文文件
    - url_to_doc路径：ID → {title, url, ...} 的 JSON 映射文件
    - 输出路径（可选）：清洗后的文件输出位置，默认为 <main_agent_context路径>（原地覆盖）

    同时输出 <输出路径同目录>/cited_urls.md。

示例：
    python3 replace_refs.py ./output/main_agent_context ./output/url_to_doc
    python3 replace_refs.py ./output/main_agent_context ./output/url_to_doc ./output/main_agent_context_clean
"""
import sys
import os
import re
import json
from collections import Counter
from urllib.parse import urlparse

# ─────────────────────────────────────────────────────────────
# 站点名解析：以下映射表与 get_site_name 从 site_name.py 整段复制而来，
# 保持解析结果一致；需要更新时整段替换，不要单点手改。
# 缺少 tldextract 时降级为主机名，不影响整体清洗流程。
# ─────────────────────────────────────────────────────────────
import tldextract

# 只用 tldextract 内置的公共后缀快照，不在运行时联网更新
_extractor = tldextract.TLDExtract(suffix_list_urls=())
# try:
#     import tldextract

#     # 只用 tldextract 内置的公共后缀快照，不在运行时联网更新
#     _extractor = tldextract.TLDExtract(suffix_list_urls=())
# except Exception:
#     _extractor = None

# HOST 级别：需要区分到"子产品"的站点，key 用完整主机名
HOST_LEVEL = {
    # 谷歌系
    "scholar.google.com": "谷歌学术",
    "news.google.com": "谷歌新闻",
    "translate.google.com": "谷歌翻译",
    "maps.google.com": "谷歌地图",
    "mail.google.com": "Gmail",
    "drive.google.com": "谷歌云端硬盘",
    "docs.google.com": "谷歌文档",
    "play.google.com": "Google Play",
    "cloud.google.com": "谷歌云",
    # 百度系
    "xueshu.baidu.com": "百度学术",
    "baike.baidu.com": "百度百科",
    "tieba.baidu.com": "百度贴吧",
    "zhidao.baidu.com": "百度知道",
    "map.baidu.com": "百度地图",
    "fanyi.baidu.com": "百度翻译",
    "pan.baidu.com": "百度网盘",
    "wenku.baidu.com": "百度文库",
    # 学术权威子站(registered_domain 会撞主站，需 host 区分)
    "pubmed.ncbi.nlm.nih.gov": "PubMed",
    "link.springer.com": "SpringerLink",
    "onlinelibrary.wiley.com": "Wiley Online Library",
    "ieeexplore.ieee.org": "IEEE Xplore",
    "dl.acm.org": "ACM 数字图书馆",
    "developer.mozilla.org": "MDN Web Docs",
    "hub.docker.com": "Docker Hub",
    # 政府权威子站(gov.cn 是公共后缀，政府门户实为 www.gov.cn，必须按 host 登记)
    "www.gov.cn": "中国政府网",
    "wenshu.court.gov.cn": "中国裁判文书网",
    "weather.com.cn": "中国天气网",
}

# REGISTERED_DOMAIN 级别：绝大多数站点登记到这一级即可，子域名自动归并
REGISTERED_DOMAIN_LEVEL = {
    # ── 国内头部:电商/生活/出行 ──
    "taobao.com": "淘宝网",
    "tmall.com": "天猫",
    "jd.com": "京东",
    "pinduoduo.com": "拼多多",
    "yangkeduo.com": "拼多多",
    "1688.com": "阿里巴巴(1688)",
    "alibaba.com": "阿里巴巴",
    "aliyun.com": "阿里云",
    "alipay.com": "支付宝",
    "meituan.com": "美团",
    "dianping.com": "大众点评",
    "ele.me": "饿了么",
    "ctrip.com": "携程",
    "qunar.com": "去哪儿",
    "12306.cn": "中国铁路12306",
    "ke.com": "贝壳找房",
    "lianjia.com": "链家",
    "58.com": "58同城",
    "xiaohongshu.com": "小红书",
    # ── 国内头部:社交/内容/视频 ──
    "qq.com": "腾讯网",
    "weixin.qq.com": "微信",
    "weibo.com": "微博",
    "zhihu.com": "知乎",
    "douban.com": "豆瓣",
    "bilibili.com": "哔哩哔哩",
    "douyin.com": "抖音",
    "kuaishou.com": "快手",
    "iqiyi.com": "爱奇艺",
    "youku.com": "优酷",
    "toutiao.com": "今日头条",
    "163.com": "网易",
    "sina.com.cn": "新浪",
    "sohu.com": "搜狐",
    # ── 国内:开发者/技术 ──
    "csdn.net": "CSDN",
    "cnblogs.com": "博客园",
    "gitee.com": "码云 Gitee",
    "juejin.cn": "掘金",
    "segmentfault.com": "思否",
    "oschina.net": "开源中国",
    # ── 国内:金融 ──
    "xueqiu.com": "雪球",
    "eastmoney.com": "东方财富",
    # ── 国内权威:政府/媒体/学术 ──
    "miit.gov.cn": "工业和信息化部",
    "moe.gov.cn": "教育部",
    "stats.gov.cn": "国家统计局",
    "pbc.gov.cn": "中国人民银行",
    "customs.gov.cn": "海关总署",
    "people.com.cn": "人民网",
    "xinhuanet.com": "新华网",
    "cctv.com": "央视网",
    "chinadaily.com.cn": "中国日报网",
    "cnki.net": "中国知网",
    "wanfangdata.com.cn": "万方数据",
    "cqvip.com": "维普网",
    # ── 国外头部:搜索/社交/内容 ──
    "google.com": "谷歌",
    "bing.com": "必应",
    "yahoo.com": "雅虎",
    "duckduckgo.com": "DuckDuckGo",
    "youtube.com": "YouTube",
    "facebook.com": "脸书 Facebook",
    "twitter.com": "推特 X",
    "x.com": "推特 X",
    "instagram.com": "Instagram",
    "reddit.com": "Reddit",
    "linkedin.com": "领英",
    "pinterest.com": "Pinterest",
    "quora.com": "Quora",
    "medium.com": "Medium",
    "tiktok.com": "TikTok",
    "telegram.org": "Telegram",
    "whatsapp.com": "WhatsApp",
    "wikipedia.org": "维基百科",
    # ── 国外头部:电商/科技公司 ──
    "amazon.com": "亚马逊",
    "ebay.com": "eBay",
    "microsoft.com": "微软",
    "apple.com": "苹果",
    "adobe.com": "Adobe",
    "oracle.com": "甲骨文",
    "ibm.com": "IBM",
    "intel.com": "英特尔",
    "nvidia.com": "英伟达",
    "salesforce.com": "Salesforce",
    "cloudflare.com": "Cloudflare",
    # ── 国外:AI / 生产力工具 ──
    "openai.com": "OpenAI",
    "chatgpt.com": "ChatGPT",
    "anthropic.com": "Anthropic",
    "huggingface.co": "Hugging Face",
    "notion.so": "Notion",
    "figma.com": "Figma",
    "slack.com": "Slack",
    "discord.com": "Discord",
    "zoom.us": "Zoom",
    "dropbox.com": "Dropbox",
    "spotify.com": "Spotify",
    "netflix.com": "奈飞 Netflix",
    "twitch.tv": "Twitch",
    "paypal.com": "PayPal",
    # ── 国外:开发者/技术 ──
    "github.com": "GitHub",
    "gitlab.com": "GitLab",
    "stackoverflow.com": "Stack Overflow",
    "npmjs.com": "npm",
    "pypi.org": "PyPI",
    "docker.com": "Docker",
    "kubernetes.io": "Kubernetes",
    "python.org": "Python 官网",
    "nodejs.org": "Node.js 官网",
    "kaggle.com": "Kaggle",
    "readthedocs.io": "Read the Docs",
    "mvnrepository.com": "Maven 仓库",
    # ── 国际权威:学术出版/数据库 ──
    "arxiv.org": "arXiv",
    "biorxiv.org": "bioRxiv",
    "ncbi.nlm.nih.gov": "NCBI",
    "researchgate.net": "ResearchGate",
    "semanticscholar.org": "Semantic Scholar",
    "sciencedirect.com": "ScienceDirect",
    "springer.com": "施普林格 Springer",
    "nature.com": "自然 Nature",
    "science.org": "科学 Science",
    "ieee.org": "IEEE",
    "acm.org": "ACM",
    "wiley.com": "Wiley",
    "jstor.org": "JSTOR",
    "ssrn.com": "SSRN",
    "mdpi.com": "MDPI",
    "tandfonline.com": "Taylor & Francis",
    "elsevier.com": "爱思唯尔 Elsevier",
    "doi.org": "DOI",
    "orcid.org": "ORCID",
    # ── 国际权威:组织/标准 ──
    "who.int": "世界卫生组织",
    "un.org": "联合国",
    "worldbank.org": "世界银行",
    "imf.org": "国际货币基金组织",
    "oecd.org": "经合组织 OECD",
    "europa.eu": "欧盟",
    "nih.gov": "美国国立卫生研究院",
    "nasa.gov": "美国国家航空航天局",
    "cdc.gov": "美国疾病控制与预防中心",
    "w3.org": "W3C",
    "ietf.org": "IETF",
    "iso.org": "国际标准化组织 ISO",
    "mozilla.org": "Mozilla",
    # ── 新增登记批次 ──
    "ems.com.cn": "中国邮政速递物流",
    "10jqka.com.cn": "同花顺财经",
    "cngold.org": "金投网",
    "cls.cn": "财联社",
    "stcn.com": "证劵时报官方网站",
    "zimgs.cn": "CFMOTO 春风动力",
    "sina.cn": "新浪",
    "shmet.com": "上海金属网",
    "cnstock.com": "上海证券报·中国证券网",
    "futunn.com": "富途牛牛",
    "mysteel.com": "Mysteel",
    "stockstar.com": "证券之星",
    "quheqihuo.com": "曲合网",
    "yicai.com": "第一财经",
    "jrj.com.cn": "金融界",
    "nbd.com.cn": "每日经济新闻",
    "sm.cn": "神马",
    "zol.com.cn": "中关村在线",
    "cneb.gov.cn": "国家应急广播",
    "tianyancha.com": "天眼查新闻",
    "17500.cn": "乐彩网",
    "jiemian.com": "界面新闻",
    "nmc.cn": "中央气象台",
    "78500.cn": "彩宝贝",
    "ydniu.com": "一定牛",
    "thepaper.cn": "澎湃新闻",
    "fx678.com": "汇通网",
    "wallstreetcn.com": "华尔街见闻",
    "chinagrain.cn": "中国粮食经济学会",
    "gelonghui.com": "格隆汇",
    "36kr.com": "36氪",
    "eeo.com.cn": "经济观察网",
    "hexun.com": "和讯网",
    "icbc.com.cn": "中国工商银行",
    "china.com.cn": "中国网",
    "sfccn.com": "南方财经网",
    "bendibao.com": "本地宝",
    "ce.cn": "中国经济网",
    "sse.com.cn": "上海证券交易所",
    "cnhnb.com": "惠农网",
    "chaindd.net": "链得得",
    "cwl.gov.cn": "中国福彩网",
    "cctv.cn": "央视网",
    "guandian.cn": "观点网",
    "panewslab.com": "PANews",
    "800820.net": "天齐网",
    "taptap.cn": "TapTap",
    "tmtpost.com": "钛媒体",
    "cfi.net.cn": "中财网",
    "cnr.cn": "央广网",
    "aigupiao.com": "爱股票",
    "gxzf.gov.cn": "广西壮族自治区人民政府",
    "hnxmsyzz.com": "河南畜牧兽医信息网",
    "eastday.com": "东方咨询",
    "gdfc.org.cn": "广东省福利彩票发行中心",
    "sxdygbjy.com": "三晋红e",
    "yt1998.com": "药通网",
    "233leyuan.com": "233乐园",
    "autohome.com.cn": "汽车之家",
    "ggzy.gov.cn": "全国公共资源交易平台",
    "haeea.cn": "河南省教育考试院",
    "leisu.com": "雷速体育",
    "ncss.cn": "国家大学生就业服务平台",
    "xinjiang.gov.cn": "新疆维吾尔自治区人民政府网",
    "xuexili.com": "学习力",
    "allqi.cn": "全旗玩具",
    "btc38.com": "比特时代",
    "mof.gov.cn": "中华人民共和国财政部",
    "shenpowang.com": "神婆网",
    "jwview.com": "中新经纬",
    "cnfol.com": "中金在线",
    "100ppi.com": "生意社",
    "ifnews.com": "国际金融报社",
    "3dmgame.com": "3DM网游",
    "tianqi.com": "天气网",
    "cninfo.com.cn": "中国证券监督管理委员会",
    "gmw.cn": "光明网",
    "zhibo8.com": "直播吧",
    "500.com": "500彩票",
    "smm.cn": "上海有色金属",
    "cfi.cn": "中财网",
    "china.com": "中华网",
    "danjuanfunds.com": "雪球基金",
    "huatu.com": "华图教育",
    "ctfmall.com": "周大福官方商城",
    "zhaopin.com": "智联招聘",
    "zhcw.com": "中彩网",
    "chemall.com.cn": "中国石油和化工网",
    "baike.com": "快懂百科",
    "qiumiwu.com": "球迷屋",
    "henan.gov.cn": "河南省人力资源和社会保障",
    "caixin.com": "财新网",
    "n8n8.cn": "经传多赢股票网",
    "pai.com.cn": "电商派",
    "tvmao.com": "电视猫",
    "cnki.com.cn": "中国知网",
    "metalsinfo.com": "中金网",
    "zj.gov.cn": "浙江省人民政府",
    "dongqiudi.com": "懂球帝",
    "gd.gov.cn": "广东省人民政府",
    "p5w.net": "全景网",
    "zijing.com.cn": "紫荆网",
    "ifeng.com": "凤凰网",
    "huangjinjiage.cn": "金价查询网",
    "ssqzj.com": "过滤工具",
    "ccmn.cn": "长江有色金属",
    "cea.gov.cn": "中国地震局",
    "lottery.gov.cn": "中国体育彩票",
    "wuxi.gov.cn": "无锡市人民政府",
    "hstong.com": "华盛通",
    "9game.cn": "九游网",
    "myzaker.com": "ZAKER新闻",
    "yna.co.kr": "韩联社",
    "yuque.com": "语雀",
    "yw11.com": "起名网",
    "ywrcjt.com": "就在义务",
    "yyszx.gov.cn": "岳阳政协",
    "sseinfo.com": "上证所信息网络有限公司",
    "youlai.cn": "有来医生",
    "so.com": "360搜索",
    "chinaamc.com": "华夏基金",
    "earthquake.cn": "国家地震科学数据中心",
    "iqilu.com": "齐鲁网",
    "55125.cn": "彩吧",
    "gitcode.com": "GitCode",
    "quark.cn": "夸克",
    "zhuaniao.com": "抓鸟",
    "zhuzhou.gov.cn": "株洲市政府",
    "zime.edu.cn": "浙江机电职业技术大学",
    "zisha.com": "紫砂之家",
    "ziyang.gov.cn": "资阳市人民政府",
    "zjjks.com": "红师教育",
    "zjrsks.cn": "江苏省网上报名系统",
    "zjtt.gov.cn": "天台县人民政府",
    "zjzyyy.cn": "诸暨市中医医院",
    "zmdnews.cn": "驻马店网",
    "znj.com": "智能家",
    "lushu.com": "路书云",
    "air-level.com": "空气知音",
    "istrongcloud.com": "知灾害风险管理平台",
    "weibanzhushou.com": "微伴助手",
}

# DOMAIN 级兜底：同一主体、不同后缀且未单独登记（google.cn -> 谷歌）
DOMAIN_FALLBACK = {
    "google": "谷歌",
    "baidu": "百度",
    "youtube": "YouTube",
    "amazon": "亚马逊",
    "wikipedia": "维基百科",
    "microsoft": "微软",
    "apple": "苹果",
}

# url → 站点名缓存（同一 url 常被反复引用）
_site_name_cache: dict = {}


def _hostname_fallback(url: str) -> str:
    """无 tldextract 时的兜底：取主机名并去掉 www. 前缀。"""
    host = urlparse(url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def get_site_name(url: str) -> str:
    """把一个 URL 映射为中文站点名。

    降级顺序: 完整host -> registered_domain -> domain(兜底) -> 回退到域名本身。
    """
    # if _extractor is None:
    #     return _hostname_fallback(url)

    ext = _extractor(url)

    # 兼容新旧 tldextract:新版把 registered_domain 改名为 top_domain_under_public_suffix
    if hasattr(ext, "top_domain_under_public_suffix"):
        reg_domain = ext.top_domain_under_public_suffix  # 新版属性
    else:
        reg_domain = ext.registered_domain  # 旧版属性

    # a. 完整 host 精确匹配(区分子产品)
    if ext.fqdn and ext.fqdn in HOST_LEVEL:
        return HOST_LEVEL[ext.fqdn]

    # b. 去掉 www. 前缀后再试一次 host 级(容错)
    if ext.fqdn:
        stripped = ext.fqdn[4:] if ext.fqdn.startswith("www.") else ext.fqdn
        if stripped in HOST_LEVEL:
            return HOST_LEVEL[stripped]

    # c. registered_domain 匹配(www./m./子域名自动归并到这里)
    if reg_domain and reg_domain in REGISTERED_DOMAIN_LEVEL:
        return REGISTERED_DOMAIN_LEVEL[reg_domain]

    # d. domain 兜底(同主体不同后缀)
    if ext.domain and ext.domain in DOMAIN_FALLBACK:
        return DOMAIN_FALLBACK[ext.domain]

    # e. 回退:优先主域名，其次纯主体，最后原始输入
    return reg_domain or ext.domain or url


def resolve_site_name(url: str) -> str:
    """带缓存与异常兜底的站点名解析（供引用格式化调用）。"""
    if url in _site_name_cache:
        return _site_name_cache[url]
    try:
        name = get_site_name(url)
    except Exception:
        name = ""
    name = name or _hostname_fallback(url) or "来源"
    _site_name_cache[url] = name
    return name


def load_url_to_doc(path: str) -> dict:
    """加载 url_to_doc 映射文件，返回 {id: {title, url}} 字典。"""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    mapping = {}
    for key, value in data.items():
        mapping[key] = {
            "title": value.get("title", ""),
            "url": value.get("url", ""),
        }
    return mapping


# 合法引用内容的精确匹配模式
# 直接匹配: [ID]、[ID][ID]、[ID],[ID]、[ID] [ID] 及其组合
# 在正则中精确约束内容，避免 (.*?) 跨标签误匹配
VALID_INNER_PATTERN = r'\[\w+\](?:[, ]?\[\w+\])*'

# 两种存储形式的完整标签模式（带捕获组，计数与替换共用，保证口径一致）
PATTERN_UNICODE = r"\\u003[Cc]sup\\u003[Ee](" + VALID_INNER_PATTERN + r")\\u003[Cc]/sup\\u003[Ee]"
PATTERN_LITERAL = r"<sup>(" + VALID_INNER_PATTERN + r")</sup>"

# ─────────────────────────────────────────────────────────────
# 溯源标记：@@REF_<id>@@
#   - @ 不是 Markdown 语法字符（标题#/强调*_/链接[]()/代码`/引用>/表格|/图片!/HTML<> 均不涉及），
#     也不是 {{}}（模板）、[[]]（wiki 链接），渲染器不会解释
#   - 纯 ASCII，模型转写不易丢字；"@@REF_" 前缀在自然文本和 URL 中几乎不可能出现
#   - 回填正则：@@REF_(\d+)@@
# ─────────────────────────────────────────────────────────────
REF_MARKER_TEMPLATE = "@@REF_{id}@@"


def collect_url_counts(content: str, mapping: dict) -> Counter:
    """第一遍扫描：只统计各 URL 被引用次数，不修改文本。

    计数口径与替换阶段解析逻辑一致：组内每个可映射且带 URL 的 ID 各计一次
    （替换阶段每组只保留第一个标记，但计数反映全部引用，用于排序）。
    """
    counter: Counter = Counter()
    for pattern in (PATTERN_UNICODE, PATTERN_LITERAL):
        for inner in re.findall(pattern, content):
            for ref_id in re.findall(r"\[(\w+)\]", inner):
                info = mapping.get(ref_id)
                if info and info["url"]:
                    counter[info["url"]] += 1
    return counter


def format_citation(ref_id: str, mapping: dict, url_to_refid: dict) -> str:
    """将单个引用 ID 格式化为溯源标记 @@REF_<id>@@（真实链接由回填脚本替换）。"""
    if ref_id in mapping:
        url = mapping[ref_id]["url"]
        if not url:
            return ""  # 无 URL 的引用直接丢弃
        refid = url_to_refid.get(url)
        if refid is None:
            return ""  # 防御：计数阶段未见过的 URL（正常不应发生）
        return REF_MARKER_TEMPLATE.format(id=refid)
    else:
        return ""  # 未找到映射，静默删除


def _build_replacer(mapping: dict, url_to_refid: dict):
    """构建通用的替换函数，直接处理正则精确匹配到的合法引用内容。"""

    def replacer(match):
        inner = match.group(1)  # 标签之间的内容（已由正则保证格式合法）

        # 提取所有 [XXX] 格式的 ID
        ids = re.findall(r"\[(\w+)\]", inner)

        if not ids:
            return match.group(0)  # 不应发生，但防御性保留原文

        # 生成替换文本
        citations = [format_citation(ref_id, mapping, url_to_refid) for ref_id in ids]
        # 过滤空字符串（无 URL 或未找到映射的引用）
        #citations = [c for c in citations if c]
        #只保留一个引用
        citations = citations[:1]

        if not citations:
            # 所有 ID 都无法映射，保留原始文本
            return match.group(0)
        #return ""
        return " ".join(citations)

    return replacer


def replace_sup_tags(text: str, mapping: dict, url_to_refid: dict) -> str:
    """
    替换文本中的 <sup>[...]</sup> 引用标签为溯源标记。

    同时处理两种存储形式：
    - 字面形式：<sup>[22]</sup>
    - JSON Unicode 转义形式：\u003Csup\u003E[22]\u003C/sup\u003E

    只处理合法格式的引用：
    - 单引用：<sup>[22]</sup>
    - 逗号分隔：<sup>[32],[34]</sup>
    - 紧邻：<sup>[7][8]</sup>
    - 空格分隔：<sup>[7] [8]</sup>

    正则中直接精确匹配合法内容，不使用 (.*?) 泛匹配，
    从而避免半边标签导致跨标签误匹配。
    """
    replacer = _build_replacer(mapping, url_to_refid)

    # 模式1：JSON Unicode 转义形式 \u003Csup\u003E...\u003C/sup\u003E
    text = re.sub(PATTERN_UNICODE, replacer, text)

    # 模式2：字面形式 <sup>...</sup>
    text = re.sub(PATTERN_LITERAL, replacer, text)

    return text


def write_cited_urls(url_counter: Counter, url_to_refid: dict, mapping: dict, output_path: str):
    """将被引用的 URL 按引用次数倒序写入文件。

    每行格式：@@REF_<id>@@.[标题](url)\t站点名
    （id 按引用次数倒序分配，与排序一致，即首行为 @@REF_1@@）
    """
    # 构建 url → title 的反向映射
    url_to_title = {}
    for info in mapping.values():
        url = info["url"]
        title = info["title"]
        if url and url not in url_to_title:
            url_to_title[url] = title if title else url

    # 按引用次数倒序排列
    sorted_urls = url_counter.most_common()

    lines = []
    for url, count in sorted_urls:
        title = url_to_title.get(url, url)
        marker = REF_MARKER_TEMPLATE.format(id=url_to_refid[url])
        site = resolve_site_name(url)
        lines.append(f"{marker}.[{title}]({url})\t{site}")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"✓ 引用 URL 统计: {len(sorted_urls)} 个 URL 被引用", file=sys.stderr)
    print(f"✓ 输出引用 URL 列表: {output_path}", file=sys.stderr)


def process_file(input_path: str, url_to_doc_path: str, output_path: str):
    """主处理流程：统计引用 → 分配标记 id → 替换引用 → 写出结果 + 引用 URL 列表。"""
    # 加载映射
    mapping = load_url_to_doc(url_to_doc_path)
    print(f"✓ 加载 url_to_doc 映射: {len(mapping)} 条记录", file=sys.stderr)

    # 读取主文件内容
    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 统计替换前的合法标签数量（两种形式）
    tags_unicode = len(re.findall(PATTERN_UNICODE, content))
    tags_literal = len(re.findall(PATTERN_LITERAL, content))
    tags_before = tags_unicode + tags_literal
    print(f"  发现 {tags_before} 个合法引用标签（Unicode转义: {tags_unicode}, 字面: {tags_literal}）", file=sys.stderr)

    # 第一遍：统计各 URL 引用次数；据此按倒序分配标记 id（1 = 被引用最多）
    url_counter = collect_url_counts(content, mapping)
    url_to_refid = {
        url: idx for idx, (url, _count) in enumerate(url_counter.most_common(), start=1)
    }

    # 第二遍：执行替换（引用标签 → @@REF_<id>@@）
    cleaned = replace_sup_tags(content, mapping, url_to_refid)

    # 统计替换后剩余的标签数量
    tags_after_u = len(re.findall(PATTERN_UNICODE, cleaned))
    tags_after_l = len(re.findall(PATTERN_LITERAL, cleaned))
    tags_after = tags_after_u + tags_after_l
    replaced_count = tags_before - tags_after

    # 写出结果
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(cleaned)

    print(f"✓ 替换完成: {replaced_count}/{tags_before} 个标签已替换为 @@REF_<id>@@ 标记", file=sys.stderr)
    if tags_after > 0:
        print(f"  ⚠ 剩余 {tags_after} 个标签未替换", file=sys.stderr)
    print(f"✓ 输出文件: {output_path}", file=sys.stderr)

    # 输出引用 URL 列表
    cited_urls_path = os.path.join(os.path.dirname(output_path), "cited_urls.md")
    write_cited_urls(url_counter, url_to_refid, mapping, cited_urls_path)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(f"用法: python3 {sys.argv[0]} <main_agent_context路径> <url_to_doc路径> [输出路径]")
        print(f"示例: python3 {sys.argv[0]} ./output/main_agent_context ./output/url_to_doc")
        sys.exit(1)

    input_path = sys.argv[1]
    url_to_doc_path = sys.argv[2]
    output_path = sys.argv[3] if len(sys.argv) > 3 else input_path

    if not os.path.isfile(input_path):
        print(f"错误: 文件不存在 - {input_path}", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(url_to_doc_path):
        print(f"错误: 文件不存在 - {url_to_doc_path}", file=sys.stderr)
        sys.exit(1)

    process_file(input_path, url_to_doc_path, output_path)