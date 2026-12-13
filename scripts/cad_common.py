# -*- coding: utf-8 -*-
"""化工类课程设计 CAD 图纸公共绘图模块（单位 mm）。

生成 AutoCAD / 中望 / 浩辰都能直接打开的 DXF。只使用 LINE / LWPOLYLINE /
CIRCLE / ARC / SOLID / TEXT 这几种最基础实体，不依赖自定义线型、形文件和
字体文件（中文字体缺失时 CAD 会自动替换），因此兼容性最好、不会掉字。

坐标约定：原点在图纸左下角，单位 mm，1:1 建模，靠图框比例标注说明出图比例。
输出目录由环境变量 CAD_OUT 指定，默认 <repo>/out。
"""
import math
import os

import ezdxf
from ezdxf.enums import TextHAlign, TextVAlign

# ---------------------------------------------------------------- 图幅常量
W, H = 594.0, 420.0                 # A2 横幅
LM, RM, TM, BM = 25.0, 10.0, 10.0, 10.0   # 左装订边 25，其余 10
TB_W, TB_H = 180.0, 56.0           # 标题栏
TB_X0, TB_Y0 = W - RM - TB_W, BM

_BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("CAD_OUT") or os.path.join(os.path.dirname(_BASE), "out")
os.makedirs(OUT, exist_ok=True)

LAYERS = [
    ("FRAME",  7, 18),   # 幅面线（纸边细实线）
    ("BORDER", 7, 50),   # 图框 / 标题栏
    ("EQUIP",  7, 35),   # 设备轮廓
    ("PIPE",   7, 50),   # 主要物料管线
    ("VALVE",  7, 25),   # 阀门
    ("INSTR",  3, 25),   # 仪表
    ("SIGNAL", 8, 18),   # 仪表信号线（虚线）
    ("DIM",    2, 18),   # 尺寸标注
    ("TEXT",   7, 25),   # 文字
    ("TABLE",  7, 25),   # 表格
    ("CENTER", 1, 18),   # 中心线
    ("HATCH",  8, 13),   # 剖面 / 填充线
]

# 图签默认信息，出图前按自己的学校/专业改掉，或调用 FRAME() 时传参覆盖
ORG = ["XX大学  化学与化学工程学院", "XX专业  20XX 级  任务 X"]
SCHOOL = "XX大学"
MAJOR = "XX工程"


# ---------------------------------------------------------------- 文档与样式
def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4      # mm
    doc.header["$LTSCALE"] = 1.0
    doc.header["$MEASUREMENT"] = 1   # 公制
    for name, color, lw in LAYERS:
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"color": color, "lineweight": lw})
    # 中文样式：黑体用于正文，宋体用于表格（本机字体缺失时 CAD 会自动替换）
    for nm, font in (("HZ", "simhei.ttf"), ("HZS", "simsun.ttc")):
        if nm not in doc.styles:
            doc.styles.new(nm, dxfattribs={"font": font})
    return doc


# ---------------------------------------------------------------- 基础图元
def L(msp, p1, p2, layer="EQUIP"):
    return msp.add_line(p1, p2, dxfattribs={"layer": layer})


def PL(msp, pts, layer="EQUIP", close=False):
    return msp.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})


def RECT(msp, x0, y0, x1, y1, layer="EQUIP"):
    return PL(msp, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, True)


def CIRC(msp, c, r, layer="EQUIP"):
    return msp.add_circle(c, r, dxfattribs={"layer": layer})


def ARC(msp, c, r, a0, a1, layer="EQUIP"):
    return msp.add_arc(c, r, a0, a1, dxfattribs={"layer": layer})


def SOLID(msp, pts, layer="EQUIP"):
    pts = list(pts)
    if len(pts) == 3:
        pts.append(pts[-1])
    return msp.add_solid(pts, dxfattribs={"layer": layer})


_HA = {"l": TextHAlign.LEFT, "c": TextHAlign.CENTER, "r": TextHAlign.RIGHT}


def TXT(msp, x, y, s, h=3.0, align="c", layer="TEXT", style="HZS", rot=0.0):
    """以 (x, y) 为对齐基准写单行文字。"""
    return msp.add_text(
        str(s),
        dxfattribs={
            "height": h, "style": style, "layer": layer, "rotation": rot,
            "insert": (x, y), "align_point": (x, y),
            "halign": _HA[align], "valign": TextVAlign.MIDDLE,
        },
    )


def DASH(msp, p1, p2, dash=3.0, gap=1.8, layer="SIGNAL"):
    """用短线段模拟虚线，避免依赖线型表。"""
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy)
    if ln < 1e-9:
        return
    ux, uy = dx / ln, dy / ln
    s = 0.0
    while s < ln:
        e = min(s + dash, ln)
        L(msp, (x1 + ux * s, y1 + uy * s), (x1 + ux * e, y1 + uy * e), layer)
        s = e + gap


def ARROW(msp, tip, direction, size=2.0, layer="PIPE"):
    """实心箭头，tip 为尖端，direction 为箭头前进方向。"""
    x, y = tip
    n = math.hypot(direction[0], direction[1])
    if n < 1e-9:
        return
    ux, uy = direction[0] / n, direction[1] / n
    px, py = -uy, ux
    bx, by = x - ux * size * 1.7, y - uy * size * 1.7
    SOLID(msp, [
        tip,
        (bx + px * size * 0.55, by + py * size * 0.55),
        (bx - px * size * 0.55, by - py * size * 0.55),
    ], layer)


def FLOW_ARROW(msp, p, direction, layer="PIPE", size=2.0):
    """在管线中间画流向箭头。"""
    ARROW(msp, p, direction, size, layer)


def HALF_ELLIPSE(msp, cx, cy, a, b, orient="top", n=16, layer="EQUIP"):
    """半椭圆折线近似，用于封头。"""
    pts = []
    for i in range(n + 1):
        t = math.pi * i / n
        if orient == "top":
            pts.append((cx + a * math.cos(t), cy + b * math.sin(t)))
        elif orient == "bottom":
            pts.append((cx + a * math.cos(t), cy - b * math.sin(t)))
        elif orient == "left":
            pts.append((cx - a * math.sin(t), cy + b * math.cos(t)))
        elif orient == "right":
            pts.append((cx + a * math.sin(t), cy + b * math.cos(t)))
    PL(msp, pts, layer)


# ---------------------------------------------------------------- 设备符号
def VESSEL_H(msp, cx, cy, w, hgt, layer="EQUIP"):
    """卧式椭圆封头储罐。"""
    r = hgt / 2.0
    a = r * 0.62
    L(msp, (cx - w / 2 + a, cy - r), (cx + w / 2 - a, cy - r), layer)
    L(msp, (cx - w / 2 + a, cy + r), (cx + w / 2 - a, cy + r), layer)
    HALF_ELLIPSE(msp, cx - w / 2 + a, cy, a, r, "left", 14, layer)
    HALF_ELLIPSE(msp, cx + w / 2 - a, cy, a, r, "right", 14, layer)


def TOWER(msp, cx, ybot, ytop, dia, layer="EQUIP"):
    """立式椭圆封头塔体轮廓。"""
    r = dia / 2.0
    eh = dia * 0.22
    L(msp, (cx - r, ybot + eh), (cx - r, ytop - eh), layer)
    L(msp, (cx + r, ybot + eh), (cx + r, ytop - eh), layer)
    HALF_ELLIPSE(msp, cx, ytop - eh, r, eh, "top", 16, layer)
    HALF_ELLIPSE(msp, cx, ybot + eh, r, eh, "bottom", 16, layer)


def PUMP(msp, c, r, layer="EQUIP"):
    """离心泵（圆内叶轮符号，进出口由外部管线决定）。"""
    CIRC(msp, c, r, layer)
    x, y = c
    PL(msp, [(x - r * 0.55, y - r * 0.5), (x + r * 0.5, y),
             (x - r * 0.55, y + r * 0.5)], layer, False)


def BLOWER(msp, c, r, layer="EQUIP"):
    """罗茨 / 离心风机。"""
    CIRC(msp, c, r, layer)
    x, y = c
    PL(msp, [(x - r * 0.5, y - r * 0.35), (x + r * 0.5, y - r * 0.62),
             (x + r * 0.5, y + r * 0.62), (x - r * 0.5, y + r * 0.35)],
        layer, True)


def VALVE(msp, c, size=3.0, layer="VALVE", horizontal=True):
    """截止阀 / 闸阀（蝴蝶结 + 阀杆）。"""
    x, y = c
    if horizontal:
        PL(msp, [(x - size, y + size * 0.6), (x, y),
                 (x - size, y - size * 0.6), (x - size, y + size * 0.6)], layer, True)
        PL(msp, [(x + size, y + size * 0.6), (x, y),
                 (x + size, y - size * 0.6), (x + size, y + size * 0.6)], layer, True)
        L(msp, (x, y), (x, y + size * 1.15), layer)
        L(msp, (x - size * 0.55, y + size * 1.15), (x + size * 0.55, y + size * 1.15), layer)
    else:
        PL(msp, [(x - size * 0.6, y - size), (x, y),
                 (x + size * 0.6, y - size), (x - size * 0.6, y - size)], layer, True)
        PL(msp, [(x - size * 0.6, y + size), (x, y),
                 (x + size * 0.6, y + size), (x - size * 0.6, y + size)], layer, True)
        L(msp, (x, y), (x + size * 1.15, y), layer)
        L(msp, (x + size * 1.15, y - size * 0.55), (x + size * 1.15, y + size * 0.55), layer)


def CONTROL_VALVE(msp, c, size=3.0, layer="VALVE", horizontal=True):
    """气动薄膜调节阀。"""
    VALVE(msp, c, size, layer, horizontal)
    x, y = c
    if horizontal:
        hy = y + size * 1.65
        ARC(msp, (x, hy), size * 0.85, 0, 180, layer)
        L(msp, (x - size * 0.85, hy), (x + size * 0.85, hy), layer)
        L(msp, (x, hy), (x, y + size * 0.2), layer)
    else:
        hx = x + size * 1.65
        ARC(msp, (hx, y), size * 0.85, 90, 270, layer)
        L(msp, (hx, y - size * 0.85), (hx, y + size * 0.85), layer)
        L(msp, (hx, y), (x + size * 0.2, y), layer)


def INSTR(msp, c, func, num, r=5.0, layer="INSTR"):
    """仪表圆圈：上半功能字母，下半位号。"""
    x, y = c
    CIRC(msp, c, r, layer)
    L(msp, (x - r, y), (x + r, y), layer)
    TXT(msp, x, y + r * 0.46, func, 2.2, "c", "INSTR")
    TXT(msp, x, y - r * 0.46, num, 2.0, "c", "INSTR")


def FLANGE(msp, p, horizontal=True, size=2.6, layer="EQUIP"):
    """法兰短节示意。"""
    x, y = p
    if horizontal:
        L(msp, (x, y - size), (x, y + size), layer)
        L(msp, (x + 1.0, y - size), (x + 1.0, y + size), layer)
    else:
        L(msp, (x - size, y), (x + size, y), layer)
        L(msp, (x - size, y + 1.0), (x + size, y + 1.0), layer)


# ---------------------------------------------------------------- 标注与表格
def TAG(msp, cx, y, code, name, layer="TEXT"):
    """设备位号：两行文字 + 下划线（模板样式）。"""
    TXT(msp, cx, y, code, 3.2, "c", layer)
    TXT(msp, cx, y - 5.0, name, 2.9, "c", layer)
    L(msp, (cx - 17, y - 8.0), (cx + 17, y - 8.0), layer)


def LEADER(msp, start, end, label=None, layer="DIM", tail=7.0, h=2.6):
    """引出线：start 在设备上（带箭头），end 为折点，右侧写文字。"""
    L(msp, start, end, layer)
    ARROW(msp, start, (start[0] - end[0], start[1] - end[1]), 1.6, layer)
    e2 = (end[0] + tail, end[1])
    L(msp, end, e2, layer)
    if label:
        TXT(msp, e2[0] + 1.2, e2[1], label, h, "l", "TEXT")


def DIM_V(msp, x, y0, y1, label, ext_x=None, layer="DIM", h=2.6):
    """竖向尺寸链（文字水平写在尺寸线左侧）。"""
    L(msp, (x, y0), (x, y1), layer)
    ARROW(msp, (x, y0), (0, -1), 1.5, layer)
    ARROW(msp, (x, y1), (0, 1), 1.5, layer)
    if ext_x is not None:
        L(msp, (ext_x, y0), (x + 2.0, y0), layer)
        L(msp, (ext_x, y1), (x + 2.0, y1), layer)
    TXT(msp, x - 1.5, (y0 + y1) / 2.0, label, h, "r", layer)


def DIM_H(msp, y, x0, x1, label, ext_y=None, layer="DIM", h=2.6):
    L(msp, (x0, y), (x1, y), layer)
    ARROW(msp, (x0, y), (-1, 0), 1.5, layer)
    ARROW(msp, (x1, y), (1, 0), 1.5, layer)
    if ext_y is not None:
        L(msp, (x0, ext_y), (x0, y + 2.0), layer)
        L(msp, (x1, ext_y), (x1, y + 2.0), layer)
    TXT(msp, (x0 + x1) / 2.0, y + 3.2, label, h, "c", layer)


def TABLE(msp, x, ytop, widths, rowh, rows, header=None,
          aligns=None, h=2.6, layer="TABLE", head_h=3.4):
    """画表格。ytop 为表格顶边，rows[0] 为第一行。"""
    total = sum(widths)
    n = len(rows)
    if header:
        TXT(msp, x + total / 2.0, ytop + 5.5, header, head_h, "c", "TEXT")
    ys = [ytop - i * rowh for i in range(n + 1)]
    xs = [x]
    for w in widths:
        xs.append(xs[-1] + w)
    for yy in ys:
        L(msp, (x, yy), (x + total, yy), layer)
    for xx in xs:
        L(msp, (xx, ytop), (xx, ys[-1]), layer)
    for i, row in enumerate(rows):
        cy = (ys[i] + ys[i + 1]) / 2.0
        for j, cell in enumerate(row):
            al = aligns[j] if aligns else "c"
            if al == "l":
                tx = xs[j] + 1.6
            elif al == "r":
                tx = xs[j + 1] - 1.6
            else:
                tx = (xs[j] + xs[j + 1]) / 2.0
            TXT(msp, tx, cy, cell, h, al, "TEXT", "HZS")


# ---------------------------------------------------------------- 图框标题栏
def FRAME(msp, title1, title2, scale, dwg_no, sheet_no, total=2, org=ORG,
          designer="", year="20XX", college="化工学院",
          school=SCHOOL, major=MAJOR):
    """标准课程设计标题栏（180×56，贴图框右下角）。

    顶部：学校 | 年份 | 学院
    左侧：职责 / 签字 / 日期 三列（设计、制图、校对、审核、审定）
    中部：图名（两行）
    右侧：设计项目、设计阶段、图号
    底部：比例 | 专业 | 第 n 张 共 N 张
    """
    x0, y0, x1, y1 = LM, BM, W - RM, H - TM
    RECT(msp, 0.2, 0.2, W - 0.2, H - 0.2, "FRAME")   # 幅面线（纸边，细实线）
    RECT(msp, x0, y0, x1, y1, "BORDER")              # 图框线（粗实线）
    bx0, by0 = TB_X0, TB_Y0
    bx1, by1 = bx0 + TB_W, by0 + TB_H
    RECT(msp, bx0, by0, bx1, by1, "BORDER")

    # 标题栏统一用宋体（HZS），与参考图字体一致
    def t(x, y, s, h=2.6, align="c"):
        TXT(msp, x, y, s, h, align, "TEXT", style="HZS")

    # 列边界（按参考图比例：左签署区 81，图名 59，右侧 40）
    c_resp = bx0 + 20.0            # 职责 | 签字
    c_sign = bx0 + 44.0            # 签字 | 日期
    c_date = bx0 + 81.0            # 日期 | 图名
    c_name = bx0 + 140.0           # 图名 | 设计项目
    c_proj = bx0 + 158.0           # 设计项目 | 右格
    # 行边界
    y_top = by0 + TB_H             # 66
    y_head = y_top - 10.0          # 顶行下边：56
    y_bot = by0                    # 10

    # 顶行：学校 / 年份 / 学院（年份右边界与右侧栏左边线对齐）
    for xx in (bx0 + 110, c_name):
        L(msp, (xx, y_head), (xx, y_top), "BORDER")
    L(msp, (bx0, y_head), (bx1, y_head), "BORDER")
    t((bx0 + bx0 + 110) / 2.0, (y_head + y_top) / 2.0,
      school, 3.6)
    t((bx0 + 110 + c_name) / 2.0, (y_head + y_top) / 2.0,
      f"{year}年", 3.0)
    t((c_name + bx1) / 2.0, (y_head + y_top) / 2.0,
      college, 3.0)

    # 签署区：职责 / 签字 / 日期 三列，整列贯通到标题栏底边
    for xx in (c_resp, c_sign, c_date):
        L(msp, (xx, y_bot), (xx, y_head), "BORDER")
    nrow = 6
    rh = (y_head - y_bot) / nrow
    for i in range(1, nrow):
        yy = y_bot + i * rh
        L(msp, (bx0, yy), (c_date, yy), "BORDER")
    heads = ["职责", "签字", "日期"]
    for j, s in enumerate(heads):
        cx = (bx0 + c_resp) / 2.0 if j == 0 else (
            (c_resp + c_sign) / 2.0 if j == 1 else (c_sign + c_date) / 2.0)
        t(cx, y_head - rh / 2.0, s, 2.6)
    # 签字、日期留空，打印后由本人手签
    sign_rows = [("设计", designer, ""),
                 ("制图", "", ""),
                 ("校对", "", ""),
                 ("审核", "", ""),
                 ("审定", "", "")]
    for i, (role, name, date) in enumerate(sign_rows):
        cy = y_head - (i + 1.5) * rh
        t((bx0 + c_resp) / 2.0, cy, role, 2.6)
        if name:
            t((c_resp + c_sign) / 2.0, cy, name, 2.6)
        if date:
            t((c_sign + c_date) / 2.0, cy, date, 2.6)

    # 中部图名（两行）+ 右侧设计项目/阶段/图号
    y_brow = y_bot + rh            # 底栏上边，与“审定”行同高
    L(msp, (c_name, y_brow), (c_name, y_head), "BORDER")
    L(msp, (c_proj, y_brow), (c_proj, y_head), "BORDER")
    L(msp, (c_date, y_brow), (bx1, y_brow), "BORDER")
    t((c_date + c_name) / 2.0, (y_head + y_brow) / 2.0 + 4.0,
      title1, 3.0)
    t((c_date + c_name) / 2.0, (y_head + y_brow) / 2.0 - 4.0,
      title2, 3.0)
    L(msp, (c_name, y_head - 8.0), (bx1, y_head - 8.0), "BORDER")
    L(msp, (c_name, y_head - 16.0), (bx1, y_head - 16.0), "BORDER")
    t(c_name + 2.0, y_head - 4.0, "设计项目", 2.4, "l")
    t(c_name + 2.0, y_head - 12.0, "设计阶段", 2.4, "l")
    t((c_proj + bx1) / 2.0, (y_head - 16.0 + y_brow) / 2.0,
      dwg_no, 3.0)

    # 底栏：比例 | 专业 | 第 n 张 共 N 张（张数两格合并为一个大格）
    b1 = c_date + 12.5
    b2 = b1 + 19.2
    b3 = b2 + 9.6
    b4 = c_name                  # 与上方图名/右侧栏分隔线对齐
    b5 = c_proj                  # 与上方设计项目/图号栏分隔线对齐（底栏不再画，张数合并）
    for xx in (b1, b2, b3, b4):
        L(msp, (xx, y_bot), (xx, y_brow), "BORDER")
    bottom = [
        ((c_date + b1) / 2.0, "比例"),
        ((b1 + b2) / 2.0, scale),
        ((b2 + b3) / 2.0, "专业"),
        ((b3 + b4) / 2.0, major),
        ((b4 + bx1) / 2.0, f"第 {sheet_no} 张   共 {total} 张"),
    ]
    for cx, s in bottom:
        t(cx, (y_bot + y_brow) / 2.0, s, 2.3)


# ---------------------------------------------------------------- 预览渲染
# 自己遍历 DXF 实体绘制，中文用系统黑体（TrueType），避免 ezdxf 内置渲染后端
# 对中文 TTF 解析不全造成的方块字；同时输出矢量 PDF 便于按 A2 打印。
_LW = {
    "BORDER": 1.40, "EQUIP": 1.20, "PIPE": 1.50, "VALVE": 0.85,
    "INSTR": 0.85, "SIGNAL": 0.70, "DIM": 0.75, "TEXT": 0.85,
    "TABLE": 0.85, "CENTER": 0.60, "HATCH": 0.55,
}
_HA_TXT = {0: "left", 1: "center", 2: "right", 3: "center", 4: "center", 5: "center"}


def render_preview(doc, png_path, dpi=160, pdf_path=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Arc, Polygon

    plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "SimSun", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig = plt.figure(figsize=(W / 25.4, H / 25.4), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")

    for e in doc.modelspace():
        kind = e.dxftype()
        layer = e.dxf.layer
        lw = _LW.get(layer, 0.6)
        if kind == "LINE":
            s, t = e.dxf.start, e.dxf.end
            ax.plot([s.x, t.x], [s.y, t.y], color="black", lw=lw,
                    solid_capstyle="round", solid_joinstyle="round")
        elif kind == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            if e.closed and pts:
                pts.append(pts[0])
            if len(pts) > 1:
                ax.plot([p[0] for p in pts], [p[1] for p in pts],
                        color="black", lw=lw, solid_joinstyle="round")
        elif kind == "CIRCLE":
            c, r = e.dxf.center, e.dxf.radius
            ax.add_patch(Circle((c.x, c.y), r, fill=False, ec="black", lw=lw))
        elif kind == "ARC":
            c, r = e.dxf.center, e.dxf.radius
            a0, a1 = e.dxf.start_angle, e.dxf.end_angle
            if a1 < a0:
                a1 += 360.0
            ax.add_patch(Arc((c.x, c.y), 2 * r, 2 * r, angle=0,
                            theta1=a0, theta2=a1, ec="black", lw=lw))
        elif kind == "SOLID":
            try:
                vs = [e.dxf.get(f"vtx{i}") for i in range(4)]
                vs = [v for v in vs if v is not None]
                poly = [(v.x, v.y) for v in vs[:3]]
                if len(poly) == 3:
                    ax.add_patch(Polygon(poly, closed=True, fc="black", ec="none"))
            except Exception:
                pass
        elif kind == "TEXT":
            p = e.dxf.insert
            h = float(e.dxf.height)
            ha = _HA_TXT.get(int(e.dxf.get("halign", 0)), "center")
            style_name = str(e.dxf.get("style", "HZS")).upper()
            family = "Noto Serif SC" if style_name == "HZS" else "SimHei"
            weight = 200 if style_name == "HZS" else "normal"
            ax.text(p.x, p.y, e.dxf.text, fontsize=h * 72.0 / 25.4,
                    ha=ha, va="center", color="black",
                    fontfamily=family, fontweight=weight,
                    rotation=float(e.dxf.get("rotation", 0)))

    fig.savefig(png_path, dpi=dpi, facecolor="white")
    if pdf_path:
        fig.savefig(pdf_path, facecolor="white")
    plt.close(fig)
    return png_path


def save_and_audit(doc, path):
    doc.saveas(path)
    chk = ezdxf.readfile(path)
    auditor = chk.audit()
    return len(chk.modelspace()), len(auditor.errors), len(auditor.fixes)
