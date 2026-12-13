# -*- coding: utf-8 -*-
"""示例图 2：T0101 填料吸收塔 设备工艺条件图（竖版 A2，1:40）。

版式参照教材里的"塔设备工艺条件图"：左侧塔体立面（尺寸链、管口字母、内件
编号引出线），右侧自上而下依次为管口方位示意图、技术特性表、管口表、
设备组成一览表、图签与图号。

这张图的特点是"信息密度高但几何必须与比例一致"：
- 塔径、封头深度、各段高度全部按 1:S 由真实尺寸换算，不许拍脑袋；
- 管口位置要从真实标高换算到图上，并让字母与管口表一一对应；
- 内件用编号引出线（斜线 + 水平段 + 编号压在水平段上方），不要直接写长文字。

改图流程：改下面 CONFIG 与几何常量 → `python draw_equip.py` 出图 → `python verify_dxf.py` 自检。
"""
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cad_common as cc

cc.W, cc.H = 420.0, 594.0
cc.LM, cc.RM, cc.TM, cc.BM = 25.0, 10.0, 10.0, 10.0

CONFIG = {
    "college": "化工学院",
    "year": "20XX",
    "major": "XX工程",
    "grade": "20XX级XX工程专业",
    "project": "课程设计  T0101",
    "dwg_no": "05-EQP-01",
    "scale": "1:40",
    "sheet": "第 2 张   共 2 张",
}

from cad_common import (
    OUT, L, PL, RECT, CIRC, ARC, TXT, DASH, ARROW,
    HALF_ELLIPSE, FLANGE, DIM_V, DIM_H, TABLE,
    render_preview, save_and_audit,
)

DXF = os.path.join(OUT, "02_T0101填料吸收塔_设备工艺条件图.dxf")
PNG = os.path.join(OUT, "02_T0101填料吸收塔_设备工艺条件图.png")
PDF = os.path.join(OUT, "02_T0101填料吸收塔_设备工艺条件图.pdf")

# ---------------------------------------------------------------- 比例 1:40
S = 40.0
CX, R = 88.0, 1400.0 / 2 / S        # 88 / 17.5
XL, XR = CX - R, CX + R             # 70.5 / 105.5
HEAD = 350.0 / S                    # 8.75
YB = 185.0
YT = YB + 11500.0 / S               # 472.5
Y_TOP, Y_BOT = YT + HEAD, YB - HEAD  # 481.25 / 176.25

# 竖向分段（真实 mm / 40）
SEG = [
    ("2000", YB, YB + 2000 / S),
    ("3750", YB + 2000 / S, YB + 5750 / S),
    ("500", YB + 5750 / S, YB + 6250 / S),
    ("3750", YB + 6250 / S, YB + 10000 / S),
    ("1500", YB + 10000 / S, YT),
]


def RIGHT_TAG(msp, start, x_tail, y_tail, label, tail=9.0):
    """内件编号引出线：斜段指向内件，末端接水平段，编号写在水平段正上方。"""
    L(msp, start, (x_tail, y_tail), "DIM")
    ARROW(msp, start, (start[0] - x_tail, start[1] - y_tail), 1.5, "DIM")
    L(msp, (x_tail, y_tail), (x_tail + tail, y_tail), "DIM")
    TXT(msp, x_tail + tail / 2.0, y_tail + 3.2, label, 2.8, "c", "TEXT")


def NOZZLE_R(msp, y, code, x_end=126.0):
    L(msp, (XR, y), (x_end, y), "EQUIP")
    FLANGE(msp, (x_end - 3.0, y), horizontal=True, size=2.2)
    TXT(msp, x_end + 1.8, y, code, 2.6, "l", "TEXT")


def NOZZLE_L(msp, y, code, x_end=52.0):
    L(msp, (XL, y), (x_end, y), "EQUIP")
    FLANGE(msp, (x_end + 3.0, y), horizontal=True, size=2.2)
    TXT(msp, x_end - 2.2, y, code, 2.8, "r", "TEXT")


def FILLING(msp, y0, y1, n=2):
    RECT(msp, XL + 1.2, y0, XR - 1.2, y1, "HATCH")
    step = (y1 - y0) / n
    for k in range(n):
        yy = y0 + k * step
        L(msp, (XL + 1.5, yy), (XR - 1.5, yy + step), "HATCH")
        L(msp, (XR - 1.5, yy), (XL + 1.5, yy + step), "HATCH")


def DISTRIBUTOR(msp, y, nn=9):
    L(msp, (XL + 1.5, y), (XR - 1.5, y), "HATCH")
    L(msp, (XL + 1.5, y - 2.2), (XR - 1.5, y - 2.2), "HATCH")
    for i in range(nn):
        xx = XL + 1.5 + (XR - XL - 3) * i / (nn - 1)
        L(msp, (xx, y - 2.2), (xx, y - 4.0), "HATCH")


def build():
    doc = cc.new_doc()
    msp = doc.modelspace()
    RECT(msp, 0.2, 0.2, 419.8, 593.8, "FRAME")   # 幅面线（纸边，细实线）
    RECT(msp, 25, 10, 410, 584, "BORDER")        # 图框线（粗实线，左装订边 25）

    # ---------------------------------------------------------- 塔体轮廓
    L(msp, (XL, YB), (XL, YT), "EQUIP")
    L(msp, (XR, YB), (XR, YT), "EQUIP")
    HALF_ELLIPSE(msp, CX, YT, R, HEAD, "top", 18, "EQUIP")
    HALF_ELLIPSE(msp, CX, YB, R, HEAD, "bottom", 18, "EQUIP")
    DASH(msp, (CX, 128), (CX, 490), 8.0, 3.0, "CENTER")

    # ---------------------------------------------------------- 塔内件
    RECT(msp, XL + 1.5, 458, XR - 1.5, 464, "HATCH")     # 除沫器
    for xx in (73, 79, 85, 91, 97, 103):
        L(msp, (xx, 458), (xx + 2.5, 464), "HATCH")
    DISTRIBUTOR(msp, 442)                                 # 液体分布器
    for yy in (435, 341.25):                              # 填料压紧
        L(msp, (XL + 1, yy), (XR - 1, yy), "EQUIP")
    FILLING(msp, 235, 328.75)                             # 两段填料
    FILLING(msp, 341.25, 435)
    for yy in (235, 328.75):                              # 填料支承
        L(msp, (XL + 1, yy), (XR - 1, yy), "EQUIP")
    DISTRIBUTOR(msp, 335, nn=7)                           # 再分布器
    L(msp, (XL + 1.5, 258), (XR - 1.5, 258), "EQUIP")     # 气体入口分布管
    for xx in (74, 80, 86, 92, 98):
        L(msp, (xx, 258), (xx, 254), "HATCH")
    PL(msp, [(XL + 1, 204), (76, 205.2), (82, 203.5), (88, 205.2),
             (94, 203.5), (XR - 1, 204)], "HATCH")        # 塔底液面
    TXT(msp, CX, 199, "氨水", 2.3, "c", "TEXT")

    # ---------------------------------------------------------- 裙座
    L(msp, (XL, YB), (XL, 141.5), "EQUIP")                 # 裙座与筒体等径，壁线连续
    L(msp, (XR, YB), (XR, 141.5), "EQUIP")
    RECT(msp, XL - 2.5, 140.3, XR + 2.5, 141.5, "EQUIP")   # 基础环
    CIRC(msp, (CX, 151.0), 2.0, "EQUIP")                   # 检查孔（背面，简化画法）
    L(msp, (CX - 2.6, 151.0), (CX + 2.6, 151.0), "EQUIP")
    TXT(msp, XL + 3.5, 158, "裙座", 2.3, "l", "TEXT")

    # ---------------------------------------------------------- 管口
    L(msp, (CX, Y_TOP), (CX, 489), "EQUIP")                # a
    FLANGE(msp, (CX, 486), horizontal=False, size=3.0)
    TXT(msp, CX + 5, 487, "a", 2.8, "l", "TEXT")
    # d：塔底液体出口，自封头引出折向右侧，水平穿出裙座后在外部带法兰
    xd, rc, y_run = CX - 3.0, 2.2, 166.5

    def head_y(x):
        return YB - HEAD * math.sqrt(max(0.0, 1 - ((CX - x) / R) ** 2))

    for s in (-1, 1):
        xw = xd + s * 0.7
        yw = y_run + s * 0.7
        L(msp, (xw, head_y(xw)), (xw, y_run + rc), "EQUIP")
        ARC(msp, (xd + rc, y_run + rc), rc - s * 0.7, 180, 270, "EQUIP")
        L(msp, (xd + rc, yw), (XR + 4.0, yw), "EQUIP")
    DASH(msp, (xd, head_y(xd)), (xd, y_run), 2.0, 1.2, "CENTER")
    DASH(msp, (xd, y_run), (XR + 6.5, y_run), 2.0, 1.2, "CENTER")
    FLANGE(msp, (XR + 4.0, y_run), horizontal=True, size=2.6)
    TXT(msp, XR + 7.5, y_run, "d", 2.8, "l", "TEXT")
    for y, code in ((476, "j"), (445, "b"), (425, "f1"),
                    (341, "f2"), (255, "f3"), (182, "i")):
        NOZZLE_R(msp, y, code)
    for y, code in ((222, "c"), (208, "h1"), (199, "h2")):
        NOZZLE_L(msp, y, code)

    # ---------------------------------------------------------- 尺寸链
    # 尺寸文字写在尺寸线左侧，所以尺寸线不能太靠左，否则字会压出图框（打印被裁）
    DIM_V(msp, 42, YB, YT, "11500", ext_x=XL, layer="DIM", h=2.8)
    for val, y1, y0 in SEG:
        DIM_V(msp, 58, y0, y1, val, layer="DIM", h=2.5)
    DIM_H(msp, 450, XL, XR, "φ1400", layer="DIM", h=2.8)

    # ---------------------------------------------------------- 内件编号（折线引出，编号压在水平段上方）
    for start, y_tail, num in [
        ((XR - 1.5, 461), 467, "1"),
        ((XR - 1.5, 442), 438, "2"),
        ((XR - 1.5, 435), 429, "3"),
        ((XR - 1.5, 335), 330, "5"),
        ((XR - 1.5, 328.75), 320, "4"),
        ((XR - 1.5, 258), 270, "6"),
    ]:
        RIGHT_TAG(msp, start, 116.0, y_tail, num)

    # ---------------------------------------------------------- 管口方位（技术特性表正上方，直径同塔径）
    OC, OR = (239.0, 532.0), R
    TXT(msp, OC[0], 566, "管口方位示意图", 4.0, "c", "TEXT")
    CIRC(msp, OC, OR, "EQUIP")
    DASH(msp, (OC[0] - OR - 7, OC[1]), (OC[0] + OR + 7, OC[1]), 5, 2, "CENTER")
    DASH(msp, (OC[0], OC[1] - OR - 7), (OC[0], OC[1] + OR + 7), 5, 2, "CENTER")
    for ang, code in [(90, "b"), (0, "f1～f3"), (180, "c"),
                      (270, "d(h1,h2)"), (60, "j"), (300, "i")]:
        r_ = math.radians(ang)
        px = OC[0] + OR * math.cos(r_)
        py = OC[1] + OR * math.sin(r_)
        CIRC(msp, (px, py), 1.6, "EQUIP")
        off = OR + (14.0 if ang in (0, 180) else 8.0)      # 左右两侧文字较长，外移
        TXT(msp, OC[0] + off * math.cos(r_),
            OC[1] + off * math.sin(r_), code, 2.5, "c", "TEXT")
    CIRC(msp, OC, 2.0, "EQUIP")
    TXT(msp, OC[0] + 4, OC[1] + 4, "a", 2.5, "l", "TEXT")

    # ---------------------------------------------------------- 技术特性表
    TABLE(msp, 140, 483, [18, 80, 100], 9.0,
          [["序号", "名称", "指标"],
           ["1", "操作压力", "常压"],
           ["2", "操作温度", "20 ℃"],
           ["3", "工作介质", "尾气、清水"],
           ["4", "填料型式", "聚丙烯阶梯环"],
           ["5", "填料高度", "7.5 m"],
           ["6", "填料段数", "2 段"],
           ["7", "填料塔径", "φ1400 mm"]],
          header="技术特性表", aligns=["c", "l", "l"], h=2.8)

    # ---------------------------------------------------------- 管口表
    TABLE(msp, 140, 396, [24, 62, 72, 40], 9.5,
          [["符号", "规格", "用途", "连接方式"],
           ["a", "DN500（φ530×12）", "气体出口", "法兰连接"],
           ["b", "DN50（φ57×3.5）", "液体入口", "法兰连接"],
           ["c", "DN500（φ530×12）", "气体入口", "法兰连接"],
           ["d", "DN50（φ57×3.5）", "液体出口", "法兰连接"],
           ["f1～f3", "DN450", "人孔", "法兰连接"],
           ["h1,h2", "DN20", "液位计接口", "螺纹连接"],
           ["i", "M20×1.5", "塔底压力接口", "螺纹连接"],
           ["j", "M20×1.5", "塔顶压力接口", "螺纹连接"],
           ["—", "—", "取样口", "螺纹连接"]],
          header="管口表", aligns=["c", "l", "l", "l"], h=2.6)

    # ---------------------------------------------------------- 设备组成表
    tbl_x, tbl_w = 140.0, [16, 22, 80, 20, 28, 32]
    TABLE(msp, tbl_x, 288, tbl_w, 10.0,
          [["序号", "图号", "名称", "数量", "材料", "备注"],
           ["6", "", "气体入口分布管", "1", "碳钢", "—"],
           ["5", "", "液体再分布器", "1", "聚丙烯", "段间"],
           ["4", "", "填料支撑装置", "2", "碳钢", "—"],
           ["3", "", "填料压紧及限位装置", "2", "碳钢", "—"],
           ["2", "", "液体分布器", "1", "聚丙烯", "261点/φ4.5"],
           ["1", "", "除沫器", "1", "不锈钢", "—"]],
          header="设备组成一览表", aligns=["c", "c", "l", "c", "c", "l"], h=2.6)

    # ---------------------------------------------------------- 标题栏（国标 180×46，贴图框右下角）
    # 尺寸取自参考件（02_精馏筛板塔T0101）：宽 180、高 46；上栏 9.0，下 5 行各 7.4；
    # 列 68 | 60 | 52；签署区 16 | 24 | 28；底栏 12 | 14 | 12 | 22 | 52。
    BX0, BX1 = 410.0 - 180.0, 410.0     # 230 ~ 410，右边缘与图框重合
    y_bot = 10.0                        # 与图框底边重合
    y_r5, y_r4, y_r3 = y_bot + 7.4, y_bot + 14.8, y_bot + 22.2
    y_r2, y_str = y_bot + 29.6, y_bot + 37.0        # 39.6 / 47.0
    y_top = y_str + 9.0                             # 56.0
    xc1, xc2, xc3 = BX0 + 16.0, BX0 + 40.0, BX0 + 68.0    # 职责|签字|日期
    xg = BX0 + 128.0                                     # 图名|右栏

    for yy in (y_top, y_str, y_r5, y_bot):
        L(msp, (BX0, yy), (BX1, yy), "TABLE")
    for yy in (y_r2, y_r3, y_r4):
        L(msp, (BX0, yy), (xc3, yy), "TABLE")
    L(msp, (xg, y_r2), (BX1, y_r2), "TABLE")            # 课程设计 / 图号 分界

    for xx in (BX0, xc3, xg, BX1):
        L(msp, (xx, y_bot), (xx, y_top), "TABLE")
    L(msp, (xc1, y_bot), (xc1, y_str), "TABLE")
    L(msp, (xc2, y_bot), (xc2, y_str), "TABLE")
    for xx in (BX0 + 80.0, BX0 + 94.0, BX0 + 106.0):    # 比例|值|专业|值
        L(msp, (xx, y_bot), (xx, y_r5), "TABLE")

    def T(x, y, s, h):
        TXT(msp, x, y, s, h, "c", "TEXT")

    # 上栏：化工学院 | 年份 | 专业
    T(BX0 + 34.0, 51.5, CONFIG["college"], 5.3)
    T(BX0 + 98.0, 51.5, CONFIG["year"], 4.5)
    T(BX0 + 154.0, 51.5, CONFIG["grade"], 3.6)

    # 签署栏
    T(BX0 + 8.0, 43.3, "职责", 3.5)
    T(BX0 + 28.0, 43.3, "签字", 3.5)
    T(BX0 + 54.0, 43.3, "日期", 3.2)
    for i, s in enumerate(("设计", "制图", "审核", "批准")):
        T(BX0 + 8.0, 35.9 - i * 7.4, s, 3.5)

    # 图名（三行）与课程设计、图号
    T(BX0 + 98.0, 39.2, "氨水吸收", 4.1)
    T(BX0 + 98.0, 32.0, "填料吸收塔", 4.1)
    T(BX0 + 98.0, 24.8, "设备工艺条件图", 4.3)
    T(BX0 + 154.0, 43.3, CONFIG["project"], 3.5)
    T(BX0 + 154.0, 28.5, CONFIG["dwg_no"], 6.1)

    # 底栏：比例 | 值 | 专业 | 值 | 张数
    T(BX0 + 74.0, 13.7, "比例", 3.3)
    T(BX0 + 87.0, 13.7, CONFIG["scale"], 3.5)
    T(BX0 + 100.0, 13.7, "专业", 3.3)
    T(BX0 + 117.0, 13.7, CONFIG["major"], 3.1)
    T(BX0 + 154.0, 13.7, CONFIG["sheet"], 3.5)

    return doc


if __name__ == "__main__":
    doc = build()
    n, errs, fixes = save_and_audit(doc, DXF)
    print(f"DXF: {DXF}")
    print(f"entities={n} audit_errors={errs} audit_fixes={fixes}")
    try:
        render_preview(doc, PNG, dpi=170, pdf_path=PDF)
        print(f"PNG: {PNG}")
        print(f"PDF: {PDF}")
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print(f"PNG render failed: {type(exc).__name__}: {exc}")
