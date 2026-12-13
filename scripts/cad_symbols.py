# -*- coding: utf-8 -*-
"""工艺流程图（PFD / 带控制点流程图）专用符号库。

这些符号是按国内高校课程设计通用的教材画法手工标定的几何，全部只用
LINE / ARC / CIRCLE，打印出来线条干净、缩放不失真：

- pump_centrifugal  离心泵：圆壳 + 两条向下张开的斜腿 + 底座横线
- blower_fan        风机：圆壳 + 内部转子梯形
- reboiler_h        卧式管壳式再沸器：两端半圆封头 + 两条管板线
- condenser_h       卧式冷凝器：同上，可带冷却水接口提示
- thermometer       温度计：开口朝下的矩形套框 + 中心测温杆
- jump_bridge       管线跨越（不连通）的半圆跨桥
- tag_band          设备标签带：位号 / 名称 + 下划线，全图同一条水平线

用法见 draw_pfd.py。所有坐标单位为图纸 mm。
"""
import math

from cad_common import (
    L, PL, RECT, CIRC, ARC, TXT, HALF_ELLIPSE,
)

# 所有设备标签带统一落在这一条水平线上（"名称不要画在图里"的规范做法）
TAG_Y = 88.0


def pump_centrifugal(msp, c, r=9.0, layer="EQUIP", leg=1.0):
    """离心泵 / 风机通用符号：圆壳 + 两条斜腿 + 底座横线。

    接管规则（教材画法）：
      吸入管自圆壳左侧水平接入；
      排出管自圆壳右侧切点（x+r, y）垂直向上引出，再折向目的地。
    这样出料管与圆相切，看起来"长在泵上"，不会悬空。
    """
    x, y = c
    CIRC(msp, c, r, layer)
    ax, ay = r * 0.58, r * 0.81                       # 腿根（圆周下方）
    bx, by = r * 1.42 * leg, r * 2.05 * leg           # 腿脚
    L(msp, (x - ax, y - ay), (x - bx, y - by), layer)
    L(msp, (x + ax, y - ay), (x + bx, y - by), layer)
    L(msp, (x - bx - r * 0.40, y - by),
      (x + bx + r * 0.40, y - by), layer)             # 底座横线（两端各伸出）


def blower_fan(msp, c, r=9.0, layer="EQUIP"):
    """罗茨 / 离心风机：圆壳 + 内部梯形转子。"""
    x, y = c
    CIRC(msp, c, r, layer)
    PL(msp, [(x - r * 0.50, y - r * 0.35), (x + r * 0.50, y - r * 0.62),
             (x + r * 0.50, y + r * 0.62), (x - r * 0.50, y + r * 0.35)],
       layer, True)


def reboiler_h(msp, x0, x1, cy, r=9.0, baffle=12.0, layer="EQUIP",
               baffles=True):
    """卧式管壳式再沸器 / 冷凝器：两端半圆封头 + 上下母线 + 管板竖线。

    x0 / x1 为筒体直段两端的半圆圆心，cy 为轴线高度，r 为筒体半径，
    baffle 为管板距封头的距离。长径比建议 3.5~4:1（例如长 82、径 22）。
    """
    ARC(msp, (x0, cy), r, 90.0, 270.0, layer)          # 左封头
    ARC(msp, (x1, cy), r, -90.0, 90.0, layer)          # 右封头
    L(msp, (x0, cy + r), (x1, cy + r), layer)
    L(msp, (x0, cy - r), (x1, cy - r), layer)
    if baffles:
        for xx in (x0 + baffle, x1 - baffle):          # 管板
            L(msp, (xx, cy - r), (xx, cy + r), layer)


def condenser_h(msp, x0, x1, cy, r=8.0, baffle=10.0, layer="EQUIP"):
    """卧式冷凝器（壳体 + 管板），接口由外部管线决定。"""
    reboiler_h(msp, x0, x1, cy, r, baffle, layer)


def thermometer(msp, x, y, frame_h=7.5, w=3.0, stem=4.5, layer="INSTR"):
    """温度计：开口朝下的矩形套框 + 中心测温杆。

    (x, y) 为测温杆插在管线上的那一点；套框底边开口，顶部封口，
    杆穿过开口向上伸到框顶下方 1.6 mm。
    """
    hw = w / 2.0
    yb = y + stem                                      # 套框底边（开口）
    yt = yb + frame_h                                  # 套框顶边
    L(msp, (x, y), (x, yt - 1.6), layer)               # 测温杆
    L(msp, (x - hw, yt), (x + hw, yt), layer)          # 框顶
    L(msp, (x - hw, yb), (x - hw, yt), layer)          # 框左侧
    L(msp, (x + hw, yb), (x + hw, yt), layer)          # 框右侧


def pressure_gauge(msp, x, y, r=2.6, layer="INSTR"):
    """就地压力表：小圆 + 引压短管。"""
    CIRC(msp, (x, y + r * 2.0), r, layer)
    L(msp, (x, y), (x, y + r), layer)


def jump_bridge(msp, x, y, r=3.0, layer="PIPE", down=False):
    """管线跨越（互不连通）的半圆跨桥。

    竖管连续、水平管在 x±r 处断开，用半圆把断口连起来，表示"跨过去但没接通"。
    调用顺序必须是：先画断开的水平管各段，再画 JUMP；
    若半圆会顶到上方设备，用 down=True 往下跨。
    """
    if down:
        ARC(msp, (x, y), r, 180.0, 360.0, layer)
    else:
        ARC(msp, (x, y), r, 0.0, 180.0, layer)


def tee(msp, x, y, r=1.2, layer="PIPE"):
    """管线三通点：实心小圆点，表示"这里确实接通"。"""
    CIRC(msp, (x, y), r, layer)


def tag_band(msp, cx, code, name, y=None, w=24.0,
             code_h=3.2, name_h=3.0, gap=6.0, under=4.0, layer="TEXT"):
    """设备标签带：位号 / 名称 + 下划线。

    课程设计图里设备名称不写在图形内部，统一排在下方标签带，
    所有标签放在同一水平线（TAG_Y）上，图面才整齐。
    """
    y = TAG_Y if y is None else y
    if code:
        TXT(msp, cx, y + gap, code, code_h, "c", layer)
    TXT(msp, cx, y, name, name_h, "c", layer)
    L(msp, (cx - w / 2.0, y - under), (cx + w / 2.0, y - under), layer)


def filled_bed(msp, x0, x1, y0, y1, layer="HATCH"):
    """填料段：矩形内画交叉斜线（大 X），是填料层的标准示意。"""
    RECT(msp, x0, y0, x1, y1, layer)
    L(msp, (x0, y0), (x1, y1), layer)
    L(msp, (x1, y0), (x0, y1), layer)


def distributor(msp, x0, x1, y, layer="HATCH", drop=3.0, step=5.0):
    """液体分布器 / 再分布器：一根横管 + 一排向下短管。"""
    L(msp, (x0, y), (x1, y), layer)
    L(msp, (x0, y), (x0, y - drop * 0.6), layer)
    L(msp, (x1, y), (x1, y - drop * 0.6), layer)
    n = max(2, int((x1 - x0) / step))
    for i in range(n + 1):
        xx = x0 + (x1 - x0) * i / n
        L(msp, (xx, y), (xx, y - drop), layer)


def liquid_level(msp, x0, x1, y, amp=1.2, n=5, layer="HATCH"):
    """塔釜液面：一段波纹线。"""
    pts = []
    for i in range(2 * n + 1):
        xx = x0 + (x1 - x0) * i / (2 * n)
        pts.append((xx, y + (amp if i % 2 else -amp * 0.4)))
    PL(msp, pts, layer)


def demister(msp, x0, x1, y0, y1, layer="HATCH", step=6.0):
    """丝网除沫器：矩形 + 斜网格。"""
    RECT(msp, x0, y0, x1, y1, layer)
    xx = x0
    while xx <= x1 - step:
        L(msp, (xx, y0), (xx + step * 0.55, y1), layer)
        xx += step * 0.55


def centrifugal_pump_ruler(r):
    """返回泵符号的关键几何，供外部对齐管线用（避免手工写死错位）。"""
    return {
        "inlet": (-r, 0.0),          # 相对圆心的吸入点
        "outlet_right": (r, 0.0),    # 右切点（排出管向上）
        "outlet_left": (-r, 0.0),    # 左切点（进口在右时用）
        "leg_bottom": (0.0, -r * 2.05),
    }
