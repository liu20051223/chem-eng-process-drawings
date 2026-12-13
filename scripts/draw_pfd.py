# -*- coding: utf-8 -*-
"""示例图 1：水吸收氨气（填料吸收塔）生产工艺流程图，A2 横幅。

这是本 skill 的参考实现，同时演示了绘图规范里最容易踩的几处：

- 设备名称 / 位号不写在图形内部，统一排到下方标签带的同一水平线（TAG_Y）；
- 泵用"圆壳 + 斜腿 + 底座横线"，排出管自圆壳切点垂直引出，看起来是长在一起的；
- 再沸器用卧式管壳式（两端半圆封头 + 两条管板线），四条接管都要接上；
- 两条管线交叉且不连通时必须画半圆跨桥 JUMP，否则会被老师判"错接"；
- 交叉点若正好在半圆会顶到设备的位置，改成向下跨（down=True）。

位号：V0101/C0101 原料气 → T0101 吸收塔 → V0102 富液 → P0101/P0102/P0103 泵
      → T0102 解析塔 + E0101 再沸器 + E0102 冷凝器 → 贫液回吸收塔（氨循环）

改图流程：套用本文件，把 build() 里的设备坐标 / 管线路由 / 标注文字换成自己的工艺，
跑 `python draw_pfd.py` 出 DXF + PNG + PDF，再跑 `python verify_dxf.py` 自检。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cad_common import (
    OUT, W, H, new_doc, L, PL, RECT, CIRC, ARC, TXT, FLOW_ARROW,
    VESSEL_H, TOWER, PUMP, BLOWER, VALVE, FLANGE, LEADER,
    HALF_ELLIPSE, FRAME, render_preview, save_and_audit,
)

DXF = os.path.join(OUT, "01_水吸收氨气填料吸收塔_生产工艺流程图.dxf")
PNG = os.path.join(OUT, "01_水吸收氨气填料吸收塔_生产工艺流程图.png")
PDF = os.path.join(OUT, "01_水吸收氨气填料吸收塔_生产工艺流程图.pdf")


# 符号几何统一放在 cad_symbols.py，这里只做别名，方便对照教材叫法
from cad_symbols import (                      # noqa: E402
    pump_centrifugal as PUMP2,
    reboiler_h as REBOILER,
    thermometer as THERM,
    jump_bridge as JUMP,
    tag_band as TAGLINE,
    filled_bed as BED,
    liquid_level as LEVEL,
    TAG_Y,
)


def build():
    doc = new_doc()
    msp = doc.modelspace()
    FRAME(msp, "水吸收氨气过程填料吸收塔", "生产工艺流程图",
          "不按比例", "05-PFD-01", 1, designer="")

    # ============================================================ ① 原料气 V0101/C0101
    VESSEL_H(msp, 78, 150, 46, 26)                     # 卧式储罐
    TAGLINE(msp, 78, "V0101", "储罐")

    L(msp, (25, 150), (55, 150), "PIPE")               # 氨气进料
    FLOW_ARROW(msp, (42, 150), (1, 0))
    TXT(msp, 25, 160, "氨气", 3.0, "l", "TEXT")
    PL(msp, [(101, 150), (116, 150), (116, 228), (143, 228)], "PIPE")
    FLOW_ARROW(msp, (116, 205), (0, 1))
    THERM(msp, 128, 228)
    TXT(msp, 128, 242, "温度计", 2.6, "c", "TEXT")

    PUMP2(msp, (152, 228), 9)                           # C0101 风机（位号见底部标签带）
    TAGLINE(msp, 152, "C0101", "风机")
    # 泵（风机）出料管自圆右侧切点垂直向上出，再由管线折向塔
    PL(msp, [(161, 228), (161, 252), (210, 252), (210, 170), (233, 170)], "PIPE")
    FLOW_ARROW(msp, (185, 252), (1, 0))
    FLOW_ARROW(msp, (210, 200), (0, -1))

    # ============================================================ ② 吸收塔 T0101
    CX1, YB1, YT1, D1 = 250.0, 138.0, 356.0, 34.0
    TOWER(msp, CX1, YB1, YT1, D1)
    TAGLINE(msp, 245, "T0101", "填料塔")
    # 两段填料（大 X）
    for y0, y1 in ((178, 232), (255, 315)):
        RECT(msp, 233, y0, 267, y1, "HATCH")
        L(msp, (233, y0), (267, y1), "HATCH")
        L(msp, (267, y0), (233, y1), "HATCH")
    TXT(msp, 226, 288, "填料", 2.8, "r", "TEXT")
    # 液体再分布器 X0101（段间）
    L(msp, (234, 244), (266, 244), "HATCH")
    for xx in range(236, 267, 5):
        L(msp, (xx, 244), (xx, 241), "HATCH")
    TAGLINE(msp, 290, "X0101", "液体再分布器")
    LEADER(msp, (266, 244), (286, 244), "", "DIM", 5.0)
    # 塔底液面
    PL(msp, [(233, 155), (240, 156.2), (246, 154.5), (252, 156.2),
             (258, 154.5), (267, 155)], "HATCH")
    TXT(msp, 250, 149, "富氨水", 2.4, "c", "TEXT")

    # 塔顶尾气（在 x=210 与贫液立管交叉，水平管做跨桥）
    PL(msp, [(250, 356), (250, 372), (213, 372)], "PIPE")
    JUMP(msp, 210, 372)
    PL(msp, [(207, 372), (198, 372)], "PIPE")
    FLOW_ARROW(msp, (222, 372), (-1, 0))
    FLANGE(msp, (250, 362), horizontal=False)
    TXT(msp, 190, 380, "尾气", 3.0, "l", "TEXT")

    # ============================================================ ③ 富液罐 V0102
    PL(msp, [(267, 150), (288, 150), (288, 143), (302, 143)], "PIPE")
    FLOW_ARROW(msp, (277, 150), (1, 0))
    VESSEL_H(msp, 324, 143, 44, 24)
    TAGLINE(msp, 332, "V0102", "储罐")
    # 排地沟支管 + 塔底取样（取样竖管在 (324,128) 处穿越排地沟横管，横管向下跨桥，
    # 避免半圆顶到上方 V0102 罐底 y=131）
    L(msp, (310, 143), (310, 128), "PIPE")
    PL(msp, [(310, 128), (321.4, 128)], "PIPE")
    JUMP(msp, 324, 128, 2.6, down=True)
    PL(msp, [(326.6, 128), (345, 128)], "PIPE")
    FLOW_ARROW(msp, (338, 128), (1, 0))
    TXT(msp, 348, 128, "排入地沟", 2.6, "l", "TEXT")
    L(msp, (324, 131), (324, 120), "PIPE")
    TXT(msp, 324, 115, "塔底取样", 2.4, "c", "TEXT")

    # ============================================================ ④ 清水 V0103 / P0101
    VESSEL_H(msp, 546, 143, 44, 24)
    TAGLINE(msp, 548, "V0103", "储罐")
    L(msp, (582, 143), (568, 143), "PIPE")            # 清水进料
    FLOW_ARROW(msp, (576, 143), (-1, 0))
    TXT(msp, 576, 153, "清水", 2.8, "c", "TEXT")
    PUMP2(msp, (504, 143), 9)                           # P0101 离心泵（位号见底部标签带）
    TAGLINE(msp, 512, "P0101", "离心泵")
    PL(msp, [(524, 143), (513, 143)], "PIPE")
    FLOW_ARROW(msp, (518, 143), (-1, 0))
    # 泵出料管自圆左侧切点垂直向上（进口在右侧），折向左沿解析塔右侧上行，
    # 到 y=330（高于解析塔顶 322）折向左送入塔顶
    PL(msp, [(495, 143), (495, 157), (462, 157), (462, 330), (442.6, 330)], "PIPE")
    FLOW_ARROW(msp, (483, 157), (-1, 0))
    FLOW_ARROW(msp, (462, 250), (0, 1))
    JUMP(msp, 440, 330, 2.6)                            # 跨越塔顶氨气管，不连通
    PL(msp, [(437.4, 330), (267, 330)], "PIPE")
    FLOW_ARROW(msp, (350, 330), (-1, 0))
    FLANGE(msp, (269, 330), horizontal=True)

    # ============================================================ ⑤ 解析塔 T0102（氨回收）
    # 富液 P0102 送解析塔
    PUMP2(msp, (376, 143), 8)                           # P0102 离心泵（位号见底部标签带）
    TAGLINE(msp, 378, "P0102", "离心泵")
    PL(msp, [(346, 143), (368, 143)], "PIPE")
    FLOW_ARROW(msp, (358, 143), (1, 0))
    # 泵出料管自圆右侧切点垂直向上，到 y=235 折向右送入塔
    PL(msp, [(384, 143), (384, 235), (425, 235)], "PIPE")
    FLOW_ARROW(msp, (384, 195), (0, 1))
    FLOW_ARROW(msp, (406, 235), (1, 0))

    CX2, YB2, YT2, D2 = 440.0, 168.0, 322.0, 30.0
    TOWER(msp, CX2, YB2, YT2, D2)
    TAGLINE(msp, 456, "T0102", "解析塔")
    RECT(msp, 425, 205, 455, 285, "HATCH")
    L(msp, (425, 205), (455, 285), "HATCH")
    L(msp, (455, 205), (425, 285), "HATCH")
    TXT(msp, 440, 296, "填料", 2.6, "c", "TEXT")
    PL(msp, [(425, 180), (432, 181.2), (440, 179), (448, 181.2),
             (455, 179), (455, 180)], "HATCH")
    # 塔底再沸器 E0101：卧式管壳式，悬于解析塔正下方（名称见底部标签带）
    EBCY = 117.0
    REBOILER(msp, 415.0, 475.0, EBCY, 11.0, 14.0)
    TAGLINE(msp, 424, "E0101", "再沸器")
    L(msp, (435, 168.6), (435, 128.0), "PIPE")          # 塔釜液下料进入壳程（贴合塔底封头）
    FLOW_ARROW(msp, (435, 150), (0, -1))
    L(msp, (453, 171.4), (453, 128.0), "PIPE")          # 汽液混合物返塔（贴合塔底封头）
    FLOW_ARROW(msp, (453, 150), (0, 1))
    L(msp, (392, EBCY), (404, EBCY), "PIPE")            # 加热蒸汽进管程
    FLOW_ARROW(msp, (398, EBCY), (1, 0))
    TXT(msp, 390, EBCY - 8.0, "加热蒸汽", 2.4, "r", "TEXT")
    L(msp, (486, EBCY), (498, EBCY), "PIPE")            # 冷凝水出管程
    FLOW_ARROW(msp, (492, EBCY), (1, 0))
    TXT(msp, 500, EBCY - 1.0, "冷凝水", 2.4, "l", "TEXT")
    # 解析塔顶氨气冷凝回收（横管在 x=487 处跨越贫液立管）
    PL(msp, [(440, 322), (440, 342), (484, 342)], "PIPE")
    JUMP(msp, 487, 342)
    PL(msp, [(490, 342), (510, 342), (510, 300)], "PIPE")
    FLOW_ARROW(msp, (440, 332), (0, 1))
    FLOW_ARROW(msp, (494, 342), (1, 0))
    TXT(msp, 452, 352, "E0102 冷凝", 2.6, "l", "TEXT")
    L(msp, (510, 300), (510, 285), "PIPE")
    TXT(msp, 520, 300, "氨水回收", 2.8, "l", "TEXT")
    # 贫液返回吸收塔顶（P0103 放在解析塔底水平管上，立管从泵右侧上行）
    PL(msp, [(455, 175), (459.4, 175)], "PIPE")
    JUMP(msp, 462, 175, 2.6)                            # 跨越清水立管，不连通
    PL(msp, [(464.6, 175), (473, 175)], "PIPE")
    FLOW_ARROW(msp, (469, 175), (1, 0))
    PUMP2(msp, (480, 175), 7)                           # P0103 离心泵（位号见底部标签带）
    TAGLINE(msp, 484, "P0103", "离心泵")
    PL(msp, [(487, 175), (487, 388)], "PIPE")
    FLOW_ARROW(msp, (487, 300), (0, 1))
    PL(msp, [(487, 388), (210, 388), (210, 330), (233, 330)], "PIPE")
    FLOW_ARROW(msp, (340, 388), (-1, 0))
    FLOW_ARROW(msp, (210, 360), (0, -1))

    return doc


if __name__ == "__main__":
    doc = build()
    n, errs, fixes = save_and_audit(doc, DXF)
    print(f"DXF: {DXF}")
    print(f"entities={n} audit_errors={errs} audit_fixes={fixes}")
    try:
        render_preview(doc, PNG, pdf_path=PDF)
        print(f"PNG: {PNG}")
        print(f"PDF: {PDF}")
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print(f"PNG render failed: {type(exc).__name__}: {exc}")
