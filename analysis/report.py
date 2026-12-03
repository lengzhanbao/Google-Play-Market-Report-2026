import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

NAVY, INK, MUTED = "#172D30", "#253B3D", "#506363"
ACCENT, TEAL, SAND = "#A64C30", "#23746C", "#F1E6DA"
PAPER, LINE, WHITE = "#F9F7F2", "#D9DEDA", "#FFFFFF"
W, H, MARGIN = 1000, 640, 51
CONTENT = W - 2 * MARGIN
TITLE = "全球移动应用市场洞察与商业化策略分析报告"
SECTIONS = [
    ("执行摘要", "EXECUTIVE SUMMARY", "市场、变现与运营的核心发现", 3),
    ("数据来源与质量", "DATA & MEASUREMENT", "样本范围、指标准则与缺失影响", 5),
    ("市场全景", "MARKET LANDSCAPE", "供给、安装档位、评分与维护", 8),
    ("竞争与集中度", "COMPETITIVE STRUCTURE", "头部产品、发行主体与发布队列", 13),
    ("商业化与市场表现", "MONETIZATION", "广告、内购、付费标价与评分", 18),
    ("开发商与产品组合", "PUBLISHER PORTFOLIOS", "组合广度、单品依赖与 12 个案例", 24),
    ("市场机会与产品策略", "PRODUCT STRATEGY", "候选品类、策略和后续验证", 29),
]
PAGES = 32
WIDE_FIGURES = {4, 5, 9, 13, 15, 16, 18, 23}
SOURCE_URL = "https://huggingface.co/datasets/fliarbi/google-play-apps-2026#method"
REPO_URL = "https://github.com/lengzhanbao/Google-Play-Market-Report-2026"


def font_path(selected):
    font = selected or os.getenv("REPORT_CJK_FONT")
    if font:
        path = Path(font)
        if path.is_file():
            return path
        raise FileNotFoundError(path)
    win_fonts = Path(os.getenv("WINDIR", r"C:\Windows")) / "Fonts"
    for path in [win_fonts / "msyh.ttc", win_fonts / "simhei.ttf",
                 Path("/usr/share/fonts/truetype/arphic/uming.ttc")]:
        if path.is_file():
            return path
    raise FileNotFoundError("Pass --font or set REPORT_CJK_FONT to an embeddable Simplified Chinese TrueType font.")


def n(value):
    return f"{value:,.0f}" if pd.notna(value) else "—"


def p(value):
    return f"{value:.1%}" if pd.notna(value) else "—"


def f(value, digits=2):
    return f"{value:.{digits}f}" if pd.notna(value) else "—"


class Report:
    def __init__(self, filename, figures, qa, font):
        pdfmetrics.registerFont(TTFont("CJK", str(font_path(font))))
        self.c = canvas.Canvas(str(filename), pagesize=(W, H), pageCompression=1, invariant=1)
        self.c.setTitle(f"{qa['snapshot_year']}年{TITLE}")
        self.c.setSubject("Global Mobile App Market Intelligence Report")
        self.c.setAuthor("lengzhanbao")
        self.c.showOutline()
        self.figures = figures
        self.q = qa
        self.page = 0
        self.section = None
        self.asset_checks = []

    def rect(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H-y-h, w, h, fill=1, stroke=0)

    def line(self, x, y, x2, y2, color=LINE, width=1):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(width)
        self.c.line(x, H-y, x2, H-y2)

    def text(self, s, x, y, size=13, color=INK, font="CJK", align="left"):
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        draw = self.c.drawRightString if align == "right" else self.c.drawString
        draw(x, H-y, str(s))

    def wrap(self, s, width, size):
        tokens = re.findall(r"[a-zA-Z0-9$≤≥+%.,–/_-]+|[^\n]|\n", str(s))
        lines, line = [], ""
        for token in tokens:
            if token == "\n":
                lines.append(line.strip())
                line = ""
            elif line and pdfmetrics.stringWidth(line + token, "CJK", size) > width:
                if token in "，。%；？！：）】、" and pdfmetrics.stringWidth(line + token, "CJK", size) <= width + size:
                    lines.append((line + token).strip())
                    line = ""
                else:
                    lines.append(line.strip())
                    line = token.lstrip()
            else:
                line += token
        if line:
            lines.append(line.strip())
        return lines

    def para(self, s, x, y, width, size=13, leading=20, color=INK, bottom=None):
        for text in self.wrap(s, width, size):
            if bottom is not None and y > bottom:
                raise ValueError(f"Text overflow on page {self.page}: {s}")
            self.text(text, x, y, size, color)
            y += leading
        return y

    def link(self, target, x, top, right, bottom, external=False):
        bounds = (x, H-bottom, right, H-top)
        if external:
            self.c.linkURL(target, bounds, relative=0, thickness=0)
        else:
            self.c.linkAbsolute("", target, Rect=bounds, thickness=0)

    def footer(self):
        self.line(MARGIN, 599, W-MARGIN, 599)
        self.text(f"Fliar Research  /  Google Play 美国店面  /  {self.q['as_of'][:7]}", MARGIN, 621, 10, MUTED)
        if self.page > 2:
            self.text("返回目录", 820, 621, 10, ACCENT)
            self.link("contents", 816, 605, 875, 628)
        self.text(f"{self.page:02d}  /  {PAGES}", W-MARGIN, 621, 11, NAVY, "Helvetica-Bold", "right")

    def standard(self, chapter, title, sub):
        self.page += 1
        self.rect(0, 0, W, H, PAPER)
        self.rect(MARGIN, 29, 23, 2, ACCENT)
        name, english, _, first = SECTIONS[chapter-1]
        if self.section != chapter:
            assert self.page == first, (name, self.page)
            anchor = f"chapter-{chapter}"
            self.c.bookmarkPage(anchor)
            self.c.addOutlineEntry(name, anchor)
            self.section = chapter
        self.text(f"{chapter:02} / {english}", MARGIN, 48, 10.5, ACCENT, "Helvetica-Bold")
        self.text(name, W-MARGIN, 48, 11, MUTED, align="right")
        heading_size = 33
        while pdfmetrics.stringWidth(title, "CJK", heading_size) > CONTENT:
            heading_size -= 1
        self.text(title, MARGIN, 99, heading_size, NAVY)
        self.para(sub, MARGIN, 127, CONTENT, 12, 15, MUTED, 144)
        self.line(MARGIN, 145, W-MARGIN, 145)
        self.footer()

    def image(self, name, x, y, width, height):
        self.rect(x, y, width, height, WHITE)
        image = ImageReader(str(self.figures / f"{name}.png"))
        iw, ih = image.getSize()
        scale = min((width-18)/iw, (height-14)/ih)
        w, h = iw*scale, ih*scale
        self.c.drawImage(image, x+(width-w)/2, H-y-(height+h)/2, width=w, height=h, mask="auto")

    def graphic(self, chapter, title, sub, figure, blocks, foot):
        self.standard(chapter, title, sub)
        figure_id = int(figure[:2])
        wide = figure_id in WIDE_FIGURES
        self.text(f"图 {figure_id:02d}", MARGIN, 167, 10.5, ACCENT)
        if wide:
            self.image(figure, MARGIN, 178, CONTENT, 277)
            col = (CONTENT-44)/3
            for index, (label, body) in enumerate(blocks):
                x = MARGIN + index*(col+22)
                self.line(x, 471, x+col, 471, ACCENT if index == 0 else LINE, 1.3)
                self.text(label, x, 493, 13.5, NAVY)
                self.para(body, x, 512, col-8, 11.3, 15, INK, 556)
            note_y = 575
        else:
            w = 610
            self.image(figure, MARGIN, 179, w, 344)
            x = MARGIN+w+23
            for index, (label, body) in enumerate(blocks):
                y = 196+index*110
                if index == 0:
                    self.rect(x, y-17, CONTENT-w-23, 90, SAND)
                    self.rect(x, y-17, 2, 90, ACCENT)
                else:
                    self.line(x, y-15, W-MARGIN, y-15)
                self.text(label, x+13, y+6, 14, ACCENT if index == 0 else NAVY)
                self.para(body, x+13, y+30, CONTENT-w-52, 11.7, 17, INK, y+83)
            note_y = 553
        self.para(foot, MARGIN, note_y, CONTENT, 10.5, 13, MUTED, 591)
        self.asset_checks.append(figure)
        self.c.showPage()

    def grid(self, chapter, title, sub, blocks, foot, kpis=None):
        self.standard(chapter, title, sub)
        col = (CONTENT-24)/2
        for index, (number, heading, body) in enumerate(blocks):
            x, y = MARGIN+(index%2)*(col+24), 168+(index//2)*182
            self.rect(x, y, col, 161, WHITE)
            self.line(x, y, x+col, y, ACCENT if index == 0 else LINE, 1.5)
            self.text(number, x+18, y+26, 10, ACCENT, "Helvetica-Bold")
            if kpis:
                value = kpis[index]
                self.text(value, x+17, y+76, 41, NAVY, "Helvetica-Bold")
                self.text(heading, x+18+pdfmetrics.stringWidth(value, "Helvetica-Bold", 41)+13,
                          y+74, 13, MUTED)
                paragraph_y = y+105
            else:
                self.text(heading, x+18, y+62, 21, NAVY)
                paragraph_y = y+90
            self.para(body, x+18, paragraph_y, col-38, 13, 19, INK, y+151)
        self.para(foot, MARGIN, 546, CONTENT, 11, 15, MUTED, 586)
        self.c.showPage()

    def table(self, chapter, title, sub, headers, rows, widths, foot, sources=False):
        self.standard(chapter, title, sub)
        widths = [width*CONTENT/sum(widths) for width in widths]
        numeric = [all(re.fullmatch(r"[\d,.%]+|—", str(row[i])) for row in rows) for i in range(len(headers))]
        self.rect(MARGIN, 167, CONTENT, 33, NAVY)
        x = MARGIN
        for value, width, is_num in zip(headers, widths, numeric):
            self.text(value, x+width-12 if is_num else x+12, 189, 11, WHITE, align="right" if is_num else "left")
            x += width
        y = 200
        row_height = min(45, 324/len(rows))
        for i, row in enumerate(rows):
            if i % 2 == 0:
                self.rect(MARGIN, y, CONTENT, row_height, WHITE)
            x = MARGIN
            for value, width, is_num in zip(row, widths, numeric):
                if is_num:
                    self.text(value, x+width-12, y+18, 11, INK, align="right")
                else:
                    self.para(value, x+12, y+18, width-23, 10.6, 13, INK, y+row_height-2)
                x += width
            self.line(MARGIN, y+row_height, W-MARGIN, y+row_height, LINE, .55)
            y += row_height
        self.para(foot, MARGIN, 547, CONTENT, 10.8, 15, MUTED, 570)
        if sources:
            self.text("发布方数据卡", MARGIN, 579, 11, ACCENT)
            self.link(SOURCE_URL, MARGIN, 565, 126, 587, external=True)
            self.text("GitHub 复现项目", 150, 579, 11, ACCENT)
            self.link(REPO_URL, 149, 565, 252, 587, external=True)
        self.c.showPage()

    def cover(self, bands):
        self.page = 1
        self.rect(0, 0, W, H, PAPER)
        self.rect(571, 0, W-571, H, NAVY)
        self.rect(MARGIN, 52, 40, 3, ACCENT)
        self.text("MARKET INTELLIGENCE", MARGIN, 80, 12, ACCENT, "Helvetica-Bold")
        self.text(self.q["snapshot_year"], MARGIN-4, 185, 96, NAVY, "Times-Roman")
        self.text("全球移动应用市场洞察", MARGIN-2, 252, 43, NAVY)
        self.text("与商业化策略分析报告", MARGIN-2, 307, 43, NAVY)
        self.text("Global Mobile App Market Intelligence Report", MARGIN, 351, 17, MUTED, "Helvetica")
        self.para("Google Play 公开样本  /  美国店面  /  安装档位 1,000 起", MARGIN, 391, 482, 13, 17, INK)
        self.line(MARGIN, 482, 526, 482)
        self.text("个人商业分析作品", MARGIN, 510, 13, NAVY)
        self.text("lengzhanbao", MARGIN, 540, 16, INK, "Helvetica-Bold")
        self.text("阅读目录", MARGIN, 600, 12, ACCENT)
        self.link("contents", MARGIN-3, 580, 135, 609)

        x, right, baseline = 622, 951, 451
        tint, soft = "#E7B395", "#BDD2CB"
        self.text("GOOGLE PLAY  /  SNAPSHOT", x, 80, 11, tint, "Helvetica-Bold")
        self.text(n(self.q["rows_raw"]), x-3, 155, 64, WHITE, "Helvetica-Bold")
        self.text("原始应用记录", x, 185, 15, soft)
        self.text("各安装档位的应用数占比", x, 239, 14, WHITE)
        ymax = max(.4, np.ceil(bands.app_share.max()*10)/10)
        for share in np.arange(0, ymax+.01, .1):
            y = baseline-174*share/ymax
            self.line(x+30, y, right, y, "#406360", .65)
            self.text(f"{share:.0%}", x+21, y+3, 8.5, soft, "Helvetica", "right")
        stride = (right-x-38)/len(bands)
        for index, record in enumerate(bands.itertuples()):
            bar = 174*record.app_share/ymax
            color = tint if record.install_floor < 10000 else "#65A195"
            self.rect(x+34+index*stride, baseline-bar, stride*.68, max(.4, bar), color)
        self.text("1K+", x+31, 471, 9, soft, "Helvetica")
        self.text(bands.iloc[-1].installs, right, 471, 9, soft, "Helvetica", "right")
        self.line(x, 520, right, 520, "#406360")
        self.text(f"{self.q['by_genre_count']} 个品类  /  {self.q['columns_raw']} 个原始字段", x, 552, 13, WHITE)
        self.text(f"数据快照  {self.q['as_of'][:7]}", x, 599, 12, soft)
        self.c.showPage()

    def contents(self):
        self.page += 1
        self.c.bookmarkPage("contents")
        self.c.addOutlineEntry("目录", "contents")
        self.rect(0, 0, W, H, PAPER)
        self.text("CONTENTS", MARGIN, 52, 11, ACCENT, "Helvetica-Bold")
        self.text("目录", MARGIN, 105, 45, NAVY)
        self.footer()
        self.line(MARGIN, 136, W-MARGIN, 136, NAVY, 1)
        for index, (name, english, description, page) in enumerate(SECTIONS, 1):
            y = 139+(index-1)*63
            self.text(f"{index:02d}", MARGIN, y+35, 15, ACCENT, "Helvetica-Bold")
            self.text(name, 104, y+28, 17, NAVY)
            self.text(english, 104, y+47, 9, MUTED, "Helvetica-Bold")
            self.text(description, 449, y+35, 13, INK)
            self.text(f"{page:02d}", W-MARGIN, y+35, 16, NAVY, "Helvetica-Bold", "right")
            self.line(MARGIN, y+62, W-MARGIN, y+62)
            self.link(f"chapter-{index}", MARGIN, y, W-MARGIN, y+61)
        self.c.showPage()


def overview(r, t, q):
    g, mode = t["genre"], t["mode"]
    supply = g.index[0]
    lead = g.floor_share.idxmax()
    lead_trimmed = g.floor_share_ex_top_app.idxmax()
    rated = q["rows_clean"]-q["score_missing"]
    mix = mode.loc["Ads + IAP"]
    ad = q["ad"]
    opp = t["opportunities"]
    finalist = opp.loc[opp.robust_shortlist].index.tolist()
    shortlisted = "、".join(finalist[:3]) or "本期暂无同时满足两种筛选口径的品类"
    r.cover(t["install_bands"])
    r.contents()
    r.grid(1, "样本的应用供给与规模落在不同位置", "四个数字概括本次快照，可直接定位到后续专题。", [
        ("SUPPLY", "有效应用",
         f"{supply} 以 {n(g.loc[supply,'apps'])} 款居供给首位，占应用 {p(g.loc[supply,'app_share'])}，占安装下界 {p(g.loc[supply,'floor_share'])}。"),
        ("SCALE", "头部约 1% 的安装下界份额",
         f"按安装档位下限排序，前 {n(q['top1pct_apps'])} 款贡献上述份额。观察到的应用安装下界合计 {q['install_sum']/1e8:,.1f} 亿。"),
        ("MONETIZATION", "免费混合变现占全样本",
         f"免费、含广告且提供内购的 {n(mix.apps)} 款应用中，{p(mix.reach_1m)} 达到百万安装档位。"),
        ("OPERATIONS", "可见评分覆盖率",
         f"可见评分 {n(rated)} 条，评分中位数 {f(q['score_median'])} 星。评估对标产品时，应同时看评分覆盖、安装档位和维护状态。"),
    ], "口径为美国店面公开样本。安装档位下界衡量观察规模。各品类与配置的规模可能受样本覆盖及超级应用影响。",
        kpis=[n(q['eligible_apps']), p(q['top1pct_share']), p(mix.app_share), p(rated/q['rows_clean'])])
    r.grid(1, "先选对标品类，再验证变现与维护假设", "面向产品、运营和商业化团队的研究顺序。", [
        ("CATEGORY", "检查榜首应用的影响",
         f"{lead} 当前安装下界占比最高。每品类剔除单一最大应用后，{lead_trimmed} 位居首位；进入评估应并列查看两套排名。"),
        ("COMPETITION", "双层识别竞争对手",
         f"全样本应用 CR4 为 {p(q['app_concentration']['cr4'])}，按开发商聚合为 {p(q['developer_concentration']['cr4'])}。用产品榜与发行商榜交叉识别对手。"),
        ("PRODUCT", "给广告实验加上体验指标",
         f"免费应用在品类和安装档位分层后，含广告的可见平均评分差为 {f(ad['weighted_gap'],3)} 星。上线前应实验验证广告位、频控与留存的关系。"),
        ("OPPORTUNITY", "把候选品类推进到桌面调研",
         f"两套集中度口径都达到筛选标准的优先样本包括 {shortlisted}。结合用户任务、渠道成本和制作能力逐一验证。"),
    ], "策略线索取自横截面样本。近年发布组仅纳入在本期仍被观察到且进入 1,000+ 安装档位的应用。")

    r.graphic(2, "样本边界明确，关键字段按用途处理", "Fliar Research 于 2026 年 6 月 7–8 日采集美国店面；快照由开发商键哈希抽取。", "01_missing_fields", [
        ("范围", f"当前文件 {n(q['rows_raw'])} 条，参考日期 {q['as_of']}。发布方母体含 1,101,050 款符合门槛的应用。"),
        ("身份", f"应用 ID 重复 {n(q['duplicate_ids'])} 条；采样按开发商簇进行，覆盖受入样开发商结构影响。"),
        ("日期", f"发布日期缺失 {n(q['released_missing'])} 条。另有 {n(q['update_before_release'])} 条更新日期早于发布日，维护指标留空。"),
    ], "图按原 CSV 空白比例绘制。原始 CSV 发布于 Hugging Face，数据归属 Fliar Research，许可 CC BY-NC 4.0。")
    r.table(2, "指标口径从原始商店字段逐项推导", "布尔标签显式解析。缺失记录留在可用分析中，涉及缺失字段的计算使用相应有效分母。", [
        "指标", "定义及使用边界", "处理与解释"],
        [
            ("产品年龄", "参考日 − 有效发布日期", "仅用于有发布日期的样本。"),
            ("维护间隔", "参考日 − 有效最近更新日", "最近 90 天含当天，倒序日期不计入。"),
            ("安装量下界", "安装档位字符串的下限，按应用求和", "例如 1M+ 记作 100 万。高档位范围较宽。"),
            ("评价参与代理", "可见评分人数 ÷ 安装档位下限", f"样本中 {q['rating_proxy_above_one']} 条结果超过 100%，保留原值。"),
            ("商业化配置", "免费标签 × 广告标签 × 内购标签", "付费下载单列，同时保留广告及内购标签。"),
            ("组合规模与多样性", "旗下应用数、类别数与 Shannon 信息熵", "按应用计权，另用 2 的熵次方表示有效类别数。"),
            ("头部集中度", "安装下界份额的 CR4、CR10、HHI 及基尼", "按应用与按样本开发商分别聚合。"),
        ], [151, 360, 353], "评分均值和中位数按应用计。未显示的评分保持缺失。付费价格只分析正值 USD 标价，保留高价分布。")
    rating = t["rating_band"]
    first, last = rating.visibility.dropna().iloc[[0, -1]]
    r.graphic(2, "评分可见性随安装档位显著分化", "按安装档位分组，分母为该档所有应用，分子为能读到星级的应用。", "02_rating_visibility", [
        ("低档位", f"最低分组的评分覆盖率为 {p(first)}，小规模应用的可见评分代表性有限。"),
        ("高档位", f"最高分组的评分覆盖率为 {p(last)}。跨组直接比星级，容易混入覆盖差异。"),
        ("应用方式", "报告同时给出可见评分样本数和覆盖率；评价参与代理用评分人数与安装下界核算。"),
    ], "商店可能不展示小样本或美国店面不可见应用的星级。缺失机制与应用规模、店面覆盖等因素相关。")

    r.graphic(3, f"{supply} 居样本供给首位", "以下按应用条数排列。供给规模用于描述观察到的商店上架结构。", "03_category_supply", [
        ("供给头部", f"前五大品类共 {n(g.apps.head(5).sum())} 款，占全部样本 {p(g.app_share.head(5).sum())}。"),
        ("应用类型", f"观察到游戏 {n(t['segment'].loc['Games','apps'])} 款，使用原始 is_game 标记。"),
        ("竞争含义", "选品时可将供给量与规模份额、达到高安装档位的产品比例及集中度一起看。"),
    ], "品类沿用商店标签。实际产品可能服务多个使用场景，同一应用在本报告按一个来源品类计数。")
    r.graphic(3, "应用数占比和安装下界占比差异明显", "对每个品类同时显示应用条数占比和安装档位下界占比。", "04_supply_vs_scale", [
        (lead, f"应用数占 {p(g.loc[lead,'app_share'])}，安装下界占 {p(g.loc[lead,'floor_share'])}；去除每品类的单一最大应用后占 {p(g.loc[lead,'floor_share_ex_top_app'])}。"),
        (supply, f"应用数占 {p(g.loc[supply,'app_share'])}，安装下界占 {p(g.loc[supply,'floor_share'])}。单款中位下界约 {n(g.loc[supply,'median_floor'])}。"),
        ("判断方式", "供给多与单款体量大可以同时出现。下界占比和剔除头部的结果应并列解读。"),
    ], "去头部情景同时移除每个品类的一款最大应用，再重算分母。该情景衡量榜首影响，保留同档其他应用。")
    r.graphic(3, "约半数应用落在 1,000 至 10,000 档", "同一批应用用应用数和安装下界两种权重展示。", "05_install_bands", [
        ("低档主体", f"{n(q['under_10k'])} 款低于万级安装档位，占 {p(q['under_10k']/q['eligible_apps'])}。"),
        ("百万档位", f"有 {n(q['reach_1m'])} 款达到 100 万及以上，占 {p(q['reach_1m']/q['eligible_apps'])}。"),
        ("规模基线", f"全样本安装档位下界中位数为 {n(q['median_floor'])}。建议按目标品类和同类产品规模分档对标。"),
    ], "档位记载累计安装规模下限。顶档开放，无法从公开字段推出精确下载量、独立用户数或期间增量。")
    g_rated = g.loc[g.rated.ge(200)].head(10)
    high = g_rated.median_score.idxmax() if len(g_rated) else supply
    low = g_rated.median_score.idxmin() if len(g_rated) else supply
    r.graphic(3, "评分对标需要同时看分布和覆盖率", "箱线图覆盖有充分可见评分的重点品类；中央线为中位数。", "06_genre_ratings", [
        (high, f"可见评分中位数 {f(g.loc[high,'median_score'])} 星，评分覆盖率 {p(g.loc[high,'rated_share'])}。"),
        (low, f"可见评分中位数 {f(g.loc[low,'median_score'])} 星，评分覆盖率 {p(g.loc[low,'rated_share'])}。"),
        ("评价参与", "可用评分人数与安装下界的比值观察评价参与，分母为区间下限，结果可能高估实际比值。"),
    ], "展示供给靠前、评分样本数至少 200 的品类，图中省略离群点；评分分布仅描述星级可见的应用。")
    maint = t["maintenance"]
    new = maint.loc["0–90d"]
    old = maint.loc["366d+"]
    r.graphic(3, "近期维护组中，百万档应用更常见", "产品年龄从发布日起计算；维护间隔从最近更新时间起计算。", "07_lifecycle", [
        ("近期维护", f"90 天内更新 {n(new.apps)} 款，组内百万档占 {p(new.reach_1m)}。"),
        ("长间隔", f"更新间隔超过 365 天的 {n(old.apps)} 款，百万档占 {p(old.reach_1m)}。"),
        ("产品含义", "维护计划可结合目标品类和版本能力制定。累计规模、应用年龄与资源投入均可能影响观察结果。"),
    ], "年龄按 365 天近似分组。维护图排除日期缺失和倒序行。更新频率、开发投入和下载增量需要跨期数据验证。")


def competition_monetization(r, t, q):
    g, mode = t["genre"], t["mode"]
    stable = g.loc[g.apps.ge(200)]
    app_top = stable.app_hhi.idxmax()
    dev_top = stable.dev_hhi.idxmax()
    r.graphic(4, "应用头部与发行商头部需要分别识别", "以安装档位下界的份额计算 HHI，同时保留 CR4 和 CR10。", "08_concentration", [
        ("应用 HHI", f"{app_top} 最高，约 {n(g.loc[app_top,'app_hhi'])}，前四款占 {p(g.loc[app_top,'app_cr4'])}。"),
        ("开发商 HHI", f"{dev_top} 最高，约 {n(g.loc[dev_top,'dev_hhi'])}，前四家占 {p(g.loc[dev_top,'dev_cr4'])}。"),
        ("度量方式", "HHI 用份额平方和乘 10,000；CR4 与 CR10 分别汇总前四及前十个主体。"),
    ], "图中品类至少 200 款应用，用于减少极小类别的影响。权重来自本样本观测下界，分析结果仅适用于本样本。")
    less = stable.app_gini.idxmin()
    more = stable.app_gini.idxmax()
    r.graphic(4, "头部产品集中大量安装下界", "洛伦兹曲线按安装下界从低到高排列，越远离对角线，观察分布越不均。", "09_lorenz", [
        ("头部十款", f"前十款占 {p(q['head10_share'])}，全样本应用基尼为 {f(q['app_concentration']['gini'],3)}。"),
        ("品类对照", f"{more} 基尼 {f(g.loc[more,'app_gini'],3)}；{less} 为 {f(g.loc[less,'app_gini'],3)}。"),
        ("策略含义", "评估头部较强的品类时，先明确可切入的垂直人群、使用场景和分发渠道。"),
    ], "基尼由离散安装下界计算，使用观测样本内的相对排序。对角线代表所有应用的下界规模相同。")
    cohorts = t["release_year"]
    year = q["snapshot_year"]
    prev = year - 1 if year - 1 in cohorts.index else cohorts.index[-1]
    yr = year if year in cohorts.index else cohorts.index[-1]
    r.graphic(4, "发布年份决定了累计规模的观察窗口", "分组观察仍可在店面发现的应用，以及其中跨过 100K、1M 安装档位的比例。", "10_release_cohorts", [
        (f"{prev} 年发布组", f"观察到 {n(cohorts.loc[prev,'apps'])} 款，达到 100K 档的占 {p(cohorts.loc[prev,'reach_100k'])}。"),
        (f"{yr} 年发布组", f"观察到 {n(cohorts.loc[yr,'apps'])} 款，达到 100K 档的占 {p(cohorts.loc[yr,'reach_100k'])}。"),
        ("分组规则", f"发布年缺失 {n(q['released_missing'])} 条。快照当年是部分年份，新品累积安装的时间更短。"),
    ], "发布组分母为当前在样本中、具有有效发布日期的应用。已下架应用和未进 1,000+ 安装档位的产品不在此分母。")
    a = t["portfolio_cases"].iloc[0]
    c = t["portfolio_cases"].loc[t["portfolio_cases"].selection.eq("Catalog size")].iloc[0]
    r.graphic(4, "产品数量榜与安装规模榜指向不同对手", "每个点是规则匹配的样本开发商主体。横轴与纵轴均使用对数刻度。", "11_developer_scale", [
        ("规模案例", f"{a.developer} 在所选案例中以 {n(a.apps)} 款贡献约 {a.install_floor/1e8:,.1f} 亿安装下界。"),
        ("目录案例", f"{c.developer} 在样本中有 {n(c.apps)} 款，主类为 {c.primary_genre}。"),
        ("身份敏感性", f"名称加域名口径的全样本开发商 CR4 为 {p(q['developer_concentration']['cr4'])}；仅名称对照为 {p(q['developer_name_only_concentration']['cr4'])}。"),
    ], "同一域名可有多个产品团队，同名也可代表不同账号。开发商统计使用可复核的匹配规则，身份由店面公开元数据推断。")
    differing = (g.dev_cr4-g.app_cr4).idxmax()
    row = g.loc[differing]
    r.graphic(4, "多产品经营可能抬高开发商集中度", "横轴看前四款产品，纵轴看前四家开发商，点大小反映品类样本量。", "12_competition_matrix", [
        ("差异最大品类", differing),
        ("两个视角", f"该品类应用 CR4 为 {p(row.app_cr4)}，开发商 CR4 为 {p(row.dev_cr4)}，差 {100*(row.dev_cr4-row.app_cr4):.1f} 个百分点。"),
        ("行业使用", "对手研究应把品牌、发行主体和同一开发商的交叉品类布局纳入验证清单。"),
    ], "采用本项目名称和域名聚合规则。上下界无法识别真实市场份额；多应用主体的档位下界按应用求和。")

    free = q["free_count"]
    r.graphic(5, "免费下载是主流，四种免费配置分布分化", "全部样本为分母，付费下载统一单列。", "13_monetization_mix", [
        ("免费下载", f"免费应用 {n(free)} 款，占 {p(free/q['eligible_apps'])}。其中免费基础型占免费应用 {p(mode.loc['Free basic','free_share'])}。"),
        ("广告与内购", f"免费应用中仅广告 {p(mode.loc['Ads only','free_share'])}、仅内购 {p(mode.loc['IAP only','free_share'])}、混合 {p(mode.loc['Ads + IAP','free_share'])}。"),
        ("标签范围", "免费基础型指未标注广告或内购，应用仍可能通过站外、订阅或其他未观察到的渠道商业化。"),
    ], "免费子样本比例以免费应用为分母。主图以全部样本为分母，收费不影响广告和内购原始标签的保留。")
    gm = t["genre_mode"]
    comparable = gm.loc[gm.genre.isin(g.head(12).index)]
    maxads = comparable.loc[comparable["mode"].eq("Ads only")].sort_values("share", ascending=False).iloc[0]
    maxmix = comparable.loc[comparable["mode"].eq("Ads + IAP")].sort_values("share", ascending=False).iloc[0]
    r.graphic(5, "不同品类对广告和内购的组合选择不同", "选取应用数最多的 12 个品类，按各品类内部样本量计算配置份额。", "14_genre_monetization", [
        ("仅广告", f"{maxads.genre} 在展示品类中占比较高，仅广告型占 {p(maxads.share)}。"),
        ("广告加内购", f"{maxmix.genre} 在展示品类中的混合型占 {p(maxmix.share)}。"),
        ("运营决策", "先选择同一内容类型和相近规模的竞品，再拆解付费墙、广告位与使用频次。"),
    ], "标签描述应用配置。应用商业模式可能还包含企业销售、订阅和线下交易，现有字段无法分别识别。")
    ad = q["ad"]
    r.graphic(5, "广告组的可见评分较高，覆盖差异同样明显", "仅比较免费应用。评分差定义为有广告组的应用均分减无广告组的应用均分。", "15_ads_score_gap", [
        ("分层比较", f"按品类 × 安装档位，{ad['strata']} 个有效层的加权差 {f(ad['weighted_gap'],3)} 星，{ad['lower_gap_strata']} 层为负。"),
        ("额外按内购分层", f"{q['ad_iap']['strata']} 个有效层，加权差 {f(q['ad_iap']['weighted_gap'],3)} 星。"),
        ("评分覆盖", f"广告组可见 {p(ad['coverage_ads'])}，无广告组 {p(ad['coverage_no_ads'])}；可见样本的粗差为 {f(ad['pooled_gap'],3)} 星。"),
    ], f"每层两组各至少 20 个可见评分，以两组较小有效样本量加权，纳入 {n(ad['rated_in_strata'])} 款。可见选择和其他混杂仍存在。")
    r.graphic(5, "免费混合变现组更常进入高安装档位", "横向比较各商业化配置的档位结构。每条横条分母为该配置的应用数。", "16_install_mix_by_mode", [
        ("广告加内购", f"免费混合组百万档占 {p(mode.loc['Ads + IAP','reach_1m'])}，安装下界中位数 {n(mode.loc['Ads + IAP','median_floor'])}。"),
        ("仅内购", f"免费仅内购组百万档占 {p(mode.loc['IAP only','reach_1m'])}；免费基础组为 {p(mode.loc['Free basic','reach_1m'])}。"),
        ("验证思路", "经营成熟度、品类结构和商业化上线时点都可能关联规模。优先验证转化漏斗与经济性。"),
    ], "同一安装档位覆盖多个真实安装水平。配置对比反映样本结构，可作为试验假设；数据不包含营收、广告单价或流水。")
    paid_dist = t["paid_price_distribution"]
    modal_bucket = paid_dist.apps.idxmax()
    r.graphic(5, "付费下载价格集中在低美元区间", "正值 USD 标价样本。右图给出付费样本数靠前品类的中位数与四分位区间。", "17_paid_prices", [
        ("价格中位数", f"有效样本 {n(q['paid_usd'])} 款，中位数 USD {f(q['paid_price_median'])}；中间 50% 为 USD {f(q['paid_price_q25'])}–{f(q['paid_price_q75'])}。"),
        ("主价格带", f"{modal_bucket} 是应用数最多的区间，占有效付费报价 {p(paid_dist.loc[modal_bucket,'share'])}。"),
        ("混合特征", f"全部付费下载应用中，{q['paid_ads']} 款含广告，{q['paid_iap']} 款标有内购，两组可交叠。"),
    ], f"{q['paid_zero_or_missing']} 款付费应用的价格空缺或零值。标价仅代表样本店面观察值，折扣、促销和实际成交价未记录。")
    seg = t["segment"]
    cm = t["cohort_mode"].set_index(["cohort", "mode"])
    earlier, recent = f"≤{year-4}", f"{year-3}–{year-1}"
    earlier_share = cm.share.get((earlier, "IAP only"), 0)
    recent_share = cm.share.get((recent, "IAP only"), 0)
    r.graphic(5, "游戏内购与广告标签比非游戏更常见", "左图按应用类型对比；右图按发布日期分组，快照当年是部分年份。", "18_segment_cohort_mix", [
        ("游戏", f"游戏含广告 {p(seg.loc['Games','ads'])}、提供内购 {p(seg.loc['Games','iap'])}。"),
        ("非游戏", f"非游戏含广告 {p(seg.loc['Non-games','ads'])}、提供内购 {p(seg.loc['Non-games','iap'])}。"),
        ("发行年对比", f"免费仅内购型在 {recent} 发布组占 {p(recent_share)}，更早组占 {p(earlier_share)}。"),
    ], "游戏对比采用原始标签，以各组全部应用为分母。按发布组比较的是快照中的当前配置，配置可能随生命周期改变。")


def portfolio_strategy(r, t, q):
    cases, types, opp = t["portfolio_cases"], t["portfolio_types"], t["opportunities"]
    one = q["developer_count"]-q["multi_app_developers"]
    size = cases.loc[cases.selection.eq("Catalog size")].iloc[0]
    r.graphic(6, "单品开发商占多数，大组合承载多款产品", "应用数按样本内开发商键聚合，并比较不同组合规模的安装下界贡献。", "19_portfolio_sizes", [
        ("单品主体", f"样本识别 {n(q['developer_count'])} 个开发商主体，{n(one)} 个仅观察到一款，占 {p(one/q['developer_count'])}。"),
        ("多产品", f"{n(q['multi_app_developers'])} 个主体至少有两款样本应用，目录领先案例为 {size.developer}。"),
        ("身份限制", f"{n(q['developer_rows_app_fallback'])} 条记录因通用名称且缺少可识别域名，按应用区分。"),
    ], "目录只统计公开样本及其应用门槛，且包含身份匹配误差。样本中的单品主体可能在店面拥有更多应用。")
    total = int(types.developers.sum())
    sp = int(types.loc[types.breadth.eq("Specialist"), "developers"].sum())
    di = int(types.loc[types.breadth.eq("Diversified"), "developers"].sum())
    dep = int(types.loc[types.dependency.eq("Hit-dependent"), "developers"].sum())
    r.graphic(6, "品类专注度与爆款依赖是两条独立分析轴", "只对至少 3 款观察应用的开发商贴组合标签，两条轴分别保留中间类别。", "20_portfolio_types", [
        ("品类布局", f"{n(total)} 家达到分型门槛，{n(sp)} 家属垂直专业化，{n(di)} 家属多元化。"),
        ("爆款依赖", f"{n(dep)} 家的最大应用占其安装下界 ≥70%；均衡组最大应用占比 ≤40%。"),
        ("多元定义", "主品类占比 ≥80% 为专业化；多元需要至少 3 品类且有效类别数 ≥2.5。"),
    ], "有效类别数为 2 的 Shannon 信息熵次方，按各类应用数份额计算。阈值用于统一描述样本组合，可按行业口径调整。")
    high = cases.loc[cases.top_app_share.idxmax()]
    low = cases.loc[cases.top_app_share.idxmin()]
    r.graphic(6, "代表案例显示规模与单品依赖并存", "按安装下界、产品数、多元组和均衡组分别选前三个互不重复案例。", "21_portfolio_cases", [
        ("高依赖案例", f"{high.developer} 有 {n(high.apps)} 款；最大应用占其安装下界 {p(high.top_app_share)}。"),
        ("分散案例", f"{low.developer} 有 {n(low.apps)} 款；最大应用占其安装下界 {p(low.top_app_share)}。"),
        ("经营含义", "同样的目录规模可能对应差异很大的单品风险。跟踪组合表现时可同时记录应用数、头部占比和有效类数。"),
    ], "案例为按经营特征选择的对照样本。两条虚线分别对应均衡和爆款依赖阈值。泡点大小与观察到的产品数有关。")
    heavy = cases.loc[cases.iap.idxmax()]
    active = cases.loc[cases.update90.idxmax()]
    r.graphic(6, "放在同一矩阵中比较变现标签与维护", "比率在各开发商自身可观测的产品组合内计算，右列为有效维护日期。", "22_case_operating_mix", [
        ("内购对照", f"{heavy.developer} 的观察组合内，{p(heavy.iap)} 的应用标注内购。"),
        ("维护对照", f"{active.developer} 的有效维护日期中，{p(active.update90)} 的应用在 90 天内更新。"),
        ("分析用途", "可区分同一发行主体的配置一致性与维护投入。不同类型应用的版本节奏需要单独核对。"),
    ], "广告、内购和更新时间各按对应可观测字段计算；样本内占比可回查 results/portfolio_cases.csv。")
    labels = {"Install scale":"安装规模", "Catalog size":"目录规模", "Diversified":"多元案例", "Balanced":"均衡案例"}
    rows = [(labels[row.selection], row.developer[:52], n(row.apps), row.primary_genre, n(row.genres),
             f(row.effective_genres, 1), p(row.top_app_share), p(row.update90)) for row in cases.itertuples()]
    r.table(6, f"{len(rows)} 个案例的产品组合对照", "相同案例按其进入样本的选择维度排列，详细广告和内购标签见前页。", [
        "入选依据", "样本开发商", "应用数", "主品类", "类数", "有效类数", "单品下界占比", "90 天更新"],
        rows, [80, 224, 56, 132, 52, 72, 116, 132],
        "产品组合保留连续指标，适合结合核心产品、团队品牌及发行主体复核。主品类按旗下应用数量定义。")

    recent = f"{q['snapshot_year']-3}–{q['snapshot_year']-1}"
    rob = opp.loc[opp.robust_shortlist]
    only_dev = opp.loc[opp.priority & ~opp.priority_app_concentration]
    only_app = opp.loc[~opp.priority & opp.priority_app_concentration]
    r.graphic(7, "四象限用来缩小品类调研范围", f"新版应用观察窗口为 {recent}；该组在样本中至少有 100 款的品类进入比较。", "23_opportunity_matrix", [
        ("规模信号", f"横轴为近期组达到 100K 档的比例。{len(opp)} 个入围品类的中位线为 {p(q['opportunity_x'])}。"),
        ("头部信号", f"纵轴为该品类全样本的开发商 CR4，中位线 {p(q['opportunity_y'])}，右下区域优先复核。"),
        ("敏感性", f"对照应用 CR4 中位线 {p(q['opportunity_y_app'])}；两种筛选交集有 {len(rob)} 个品类。"),
    ], "气泡大小为近期发布组观察样本量。历史发布样本仍在店面且达到入样门槛，筛选结果用于调研排序。")
    first_str = "；".join(f"{name} {p(row.reach_100k)}（{n(row.apps)} 款）" for name, row in rob.head(2).iterrows())
    non_games = rob.loc[rob.index.isin(["Photography", "Entertainment", "Tools", "Education", "Productivity"])]
    non_name = non_games.index[0] if len(non_games) else rob.index[min(2, len(rob)-1)]
    non_row = rob.loc[non_name]
    r.graphic(7, "跨两种集中度口径保留优先候选", "按近期发布组跨入 100K 档的比例排序，左图列规模指标，右图列开发商集中度。", "24_opportunity_shortlist", [
        ("优先调研", first_str + "。"),
        ("差异化对照", f"{non_name} 的近期组 100K+ 占 {p(non_row.reach_100k)}，开发商 CR4 为 {p(non_row.dev_cr4)}。"),
        ("口径变化", f"仅开发商口径保留 {len(only_dev)} 个品类，仅应用口径保留 {len(only_app)} 个品类；翻转项可作为第二批复核。"),
    ], "候选仅反映当前样本信号。不同品类的渠道成本、地区需求、冷启动门槛与投入回收需要单独核实。")
    first = rob.iloc[0]
    first_name = rob.index[0]
    m = t["mode"]
    r.grid(7, "四条策略分别对应可验证的产品动作", "每项建议以观察数据切入，以后续可收集的产品或经营指标验证。", [
        ("01 / CATEGORY", "优先做品类与用户任务拆解",
         f"{first_name} 的近期组 100K+ 为 {p(first.reach_100k)}，开发商 CR4 为 {p(first.dev_cr4)}。拆解头部和中腰部竞品，验证差异化核心任务与获客渠道。"),
        ("02 / MONETIZATION", "把免费入口与增值权益分开测",
         f"混合组百万档占 {p(m.loc['Ads + IAP','reach_1m'])}。先用免费入口验证激活，再试内购权益和广告频控，同步看 D7 留存、内购转化及单用户贡献。"),
        ("03 / EXPERIENCE", "用受控实验衡量广告体验",
         f"分层后可见均分差 {f(q['ad']['weighted_gap'],3)} 星，且可见覆盖不同。小流量按用户随机分流，联合检测投诉、退出、评分和留存。"),
        ("04 / OPERATIONS", "给核心产品设维护与风险监测",
         f"近期维护组百万档占 {p(t['maintenance'].loc['0–90d','reach_1m'])}。上线后按版本跟踪缺陷率、投诉和回访；组合看单品依赖与维护间隔。"),
    ], "样本没有流量、留存、收入或获客成本，策略动作及指标属于后续验证设计。预算门槛由目标市场和团队能力确定。")

    r.table(7, "持续更新依赖可信的新快照和同口径追踪", "本期先保留可审计的数据链路，再随着来源更新扩展对标。", [
        "需要继续核实", "现有证据", "后续可执行动作"],
        [
            ("样本范围", "美国店面，开发商簇入样，安装档位至少为 1,000。", "新增地区、iOS 或低安装门槛资料时分开记录来源与口径。"),
            ("商业化经济性", "观察广告、内购、免费和标价标签。", "用业务实测的收入、毛利、获客成本复核。"),
            ("评分可见性", "缺失集中于低安装档位，有广告与无广告组覆盖不同。", "后续报告并列追踪覆盖率、评分人数与星级。"),
            ("发行主体识别", "名称及域名规则依赖公开店面元数据。", "对关键选中开发商手工核验发行主体与品牌。"),
            ("快照更新", "发布方文档将月度更新列入 Radar API；免费样本更新频率尚未确认。", "获得新版后核验采集日期、哈希、样本机制及共同应用，再做跨期比较。"),
            ("复现链路", "源文件、分析代码、SQL、图表和汇总结果具有对应关系。", "重跑 run.py 并核验新的 audit.json、候选品类和正文。"),
        ], [141, 363, 360], "首期数据归属 Fliar Research，Google Play Apps 2026，CC BY-NC 4.0。GitHub 提供发布链接与哈希。", sources=True)


def write_report(tables, qa, out, font):
    destination = out / "report"
    destination.mkdir(parents=True, exist_ok=True)
    filename = destination / f"{qa['snapshot_year']}移动应用市场分析报告.pdf"
    report = Report(filename, out / "figures", qa, font)
    overview(report, tables, qa)
    competition_monetization(report, tables, qa)
    portfolio_strategy(report, tables, qa)
    assert report.page == PAGES, report.page
    assert len(set(report.asset_checks)) == len(report.asset_checks) == 24
    report.c.save()
    return filename
