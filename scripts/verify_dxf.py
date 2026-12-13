# -*- coding: utf-8 -*-
"""DXF 交付前自检：把"老师一眼能看出来的错"在出图前抓掉。

检查项（任何一项不通过都会打印并返回非 0 退出码）：

1. PIPE 层交叉未画跨桥 —— 两条互不连通的管线直接穿过对方，是流程图最常见的错；
2. PIPE 端点悬空 —— 两段管线差 0.4~8 mm 没搭上（改坐标时最容易漏）；
3. 超出图框 —— 实体或文字跑到图框线以外，打印会被裁掉；
4. 图层与线宽 —— 有实体画在 0 层 / 未定义层，或线宽为 0（打出来一样粗）；
5. 图框 —— 必须有幅面线（细）+ 图框线（粗）两圈，缺一圈打印就"只有一个框"。

用法：
    python verify_dxf.py out/01_xxx.dxf
    python verify_dxf.py out/*.dxf --tol 0.35 --gap 8
"""
import argparse
import glob
import math
import os
import sys

import ezdxf

# 这些图层的实体不参与"管线交叉 / 悬空"检查
PIPE_LAYERS = ("PIPE",)
JOIN_LAYERS = ("PIPE", "EQUIP", "VALVE", "INSTR", "TABLE", "BORDER")


def seg_list(msp, layers):
    """把指定图层的 LINE / LWPOLYLINE 拆成线段列表 [(p1, p2, layer)]。"""
    out = []
    for e in msp:
        if e.dxf.layer not in layers:
            continue
        t = e.dxftype()
        if t == "LINE":
            s, d = e.dxf.start, e.dxf.end
            out.append(((s.x, s.y), (d.x, d.y), e.dxf.layer))
        elif t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            if getattr(e, "closed", False) and len(pts) > 2:
                pts = pts + [pts[0]]
            for a, b in zip(pts, pts[1:]):
                out.append((a, b, e.dxf.layer))
    return out


def inter(p1, p2, p3, p4):
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    d1x, d1y = x2 - x1, y2 - y1
    d2x, d2y = x4 - x3, y4 - y3
    den = d1x * d2y - d1y * d2x
    if abs(den) < 1e-12:
        return None
    t = ((x3 - x1) * d2y - (y3 - y1) * d2x) / den
    u = ((x3 - x1) * d1y - (y3 - y1) * d1x) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (x1 + t * d1x, y1 + t * d1y)
    return None


def pt_seg(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def check_crossings(msp, tol=1e-6):
    """PIPE 层交叉但未画跨桥（跨桥处管线本来就是断开的，不会命中）。"""
    segs = seg_list(msp, PIPE_LAYERS)
    hits = []
    for i in range(len(segs)):
        a, b, _ = segs[i]
        for j in range(i + 1, len(segs)):
            c, d, _ = segs[j]
            q = inter(a, b, c, d)
            if not q:
                continue
            if any(math.hypot(q[0] - p[0], q[1] - p[1]) < tol
                   for p in (a, b, c, d)):
                continue                      # 共享端点 = 正常转角，不算交叉
            hits.append((round(q[0], 1), round(q[1], 1)))
    return hits


def circle_list(msp, layers):
    """CIRCLE / ARC 近似成"到圆周的距离"，用于判断管线是否搭在设备上。"""
    out = []
    for e in msp:
        if e.dxf.layer not in layers:
            continue
        t = e.dxftype()
        if t == "CIRCLE":
            c = e.dxf.center
            out.append((c.x, c.y, e.dxf.radius, None, None))
        elif t == "ARC":
            c = e.dxf.center
            out.append((c.x, c.y, e.dxf.radius,
                        e.dxf.start_angle % 360.0, e.dxf.end_angle % 360.0))
    return out


def dist_circle(p, circ):
    """点到圆/圆弧的距离（圆弧只在角度范围内才算，否则给一个大值）。"""
    cx, cy, r, a0, a1 = circ
    dx, dy = p[0] - cx, p[1] - cy
    d = math.hypot(dx, dy)
    if a0 is None:
        return abs(d - r)
    ang = math.degrees(math.atan2(dy, dx)) % 360.0
    inside = (a0 <= ang <= a1) if a0 <= a1 else (ang >= a0 or ang <= a1)
    if inside:
        return abs(d - r)
    # 不在弧范围内：到两个端点的距离
    return min(math.hypot(p[0] - (cx + r * math.cos(math.radians(t))),
                          p[1] - (cy + r * math.sin(math.radians(t))))
               for t in (a0, a1))


def check_dangling(msp, near=0.35, far=8.0, strict=False):
    """PIPE 端点"悬空"：附近有别的管线、却差一小段没搭上。

    只报告"既没接上管线、也没贴到设备轮廓"的端点，否则泵壳、封头、储罐侧壁
    上的正常接口会全部误报。加 --strict 可关掉贴设备豁免。
    """
    segs = seg_list(msp, JOIN_LAYERS)
    pipes = [s for s in segs if s[2] in PIPE_LAYERS]
    equip_seg = [s for s in segs if s[2] not in PIPE_LAYERS]
    equip_circ = circle_list(msp, JOIN_LAYERS)
    all_circ = circle_list(msp, ("EQUIP", "PIPE", "VALVE"))
    bad = []
    for i, (a, b, lay) in enumerate(pipes):
        for p in (a, b):
            d_pipe = 1e9
            for j, (c, d, _) in enumerate(pipes):
                if i == j:
                    continue
                d_pipe = min(d_pipe, pt_seg(p, c, d))
            if not (near < d_pipe < far):
                continue
            if not strict:
                d_eq = 1e9
                for c, d, _ in equip_seg:
                    d_eq = min(d_eq, pt_seg(p, c, d))
                for circ in equip_circ:
                    d_eq = min(d_eq, dist_circle(p, circ))
                if d_eq < far:
                    continue          # 贴在设备轮廓上，是正常接口
            bad.append((round(float(p[0]), 1), round(float(p[1]), 1),
                        round(float(d_pipe), 2)))
    return bad


def check_extents(doc, msp, margin=0.0):
    """实体 / 文字是否越出图框线。"""
    from ezdxf import bbox

    frame = None
    for e in msp:
        if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "BORDER":
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            if len(pts) == 4:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                bb = (min(xs), min(ys), max(xs), max(ys))
                if frame is None or (bb[2] - bb[0]) * (bb[3] - bb[1]) > \
                        (frame[2] - frame[0]) * (frame[3] - frame[1]):
                    frame = bb
    if frame is None:
        return None, []
    out = []
    for e in msp:
        if e.dxf.layer in ("FRAME", "BORDER"):
            continue
        try:
            bb = bbox.extents([e])
        except Exception:
            continue
        if not bb.has_data:
            continue
        if (bb.extmin.x < frame[0] - margin or bb.extmin.y < frame[1] - margin
                or bb.extmax.x > frame[2] + margin
                or bb.extmax.y > frame[3] + margin):
            label = e.dxf.text if e.dxftype() == "TEXT" else e.dxftype()
            out.append((e.dxf.layer, label,
                        (round(bb.extmin.x, 1), round(bb.extmin.y, 1),
                         round(bb.extmax.x, 1), round(bb.extmax.y, 1))))
    return frame, out


def check_layers(doc, msp):
    """0 层实体、未定义图层、线宽为 0（打印出来粗细不分）。"""
    problems = []
    for e in msp:
        lay = e.dxf.layer
        if lay == "0":
            problems.append(("0 层", e.dxftype()))
        elif lay not in doc.layers:
            problems.append(("未定义图层 " + lay, e.dxftype()))
    thin = []
    for lay in doc.layers:
        name = lay.dxf.name
        lw = lay.dxf.get("lineweight", -3)
        if name not in ("0", "Defpoints") and lw in (0, -3):
            thin.append(name)
    return problems, thin


def check_frame(msp):
    """幅面线 + 图框线两圈都要有（教材图例的双框）。"""
    rects = []
    for e in msp:
        if e.dxftype() == "LWPOLYLINE" and e.dxf.layer in ("FRAME", "BORDER"):
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            if len(pts) == 4 and getattr(e, "closed", False):
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                rects.append((e.dxf.layer, round(max(xs) - min(xs), 1),
                              round(max(ys) - min(ys), 1)))
    has_frame = any(r[0] == "FRAME" for r in rects)
    has_border = any(r[0] == "BORDER" for r in rects)
    return has_frame, has_border, rects


def verify(path, tol=1e-6, gap_far=8.0, margin=0.0, strict=False):
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    print(f"\n=== {os.path.basename(path)}")
    n = len(msp)
    print(f"实体数 {n}")

    has_frame, has_border, rects = check_frame(msp)
    size = [r for r in rects if r[0] == "BORDER"]
    if size:
        print(f"图框 {size[0][1]} x {size[0][2]} mm"
              "（A2 横向含 25 装订边 = 559 x 400，竖向 = 385 x 574）")
    print(f"幅面线 {'有' if has_frame else '缺'} / 图框线 {'有' if has_border else '缺'}")

    errs = 0
    if not has_frame:
        print("  [×] 缺幅面线：打印出来只有一条边框，教材图例要求「幅面线 + 图框线」双框")
        errs += 1
    if not has_border:
        print("  [×] 缺图框线")
        errs += 1

    hits = check_crossings(msp, tol)
    if hits:
        print(f"  [×] 管线交叉未画跨桥 {len(hits)} 处：{hits[:10]}")
        errs += 1
    else:
        print("  [√] 无未跨桥的管线交叉")

    bad = check_dangling(msp, far=gap_far, strict=strict)
    if bad:
        print(f"  [×] 管线端点悬空 {len(bad)} 处（坐标, 距最近实体 mm）：")
        for p in sorted(bad, key=lambda z: -z[2])[:12]:
            print("       ", p)
        errs += 1
    else:
        print("  [√] 无悬空管线端点")

    frame, outside = check_extents(doc, msp, margin)
    if outside:
        print(f"  [×] 超出图框 {len(outside)} 个实体：")
        for o in outside[:10]:
            print("       ", o)
        errs += 1
    else:
        print("  [√] 全部实体在图框内")

    layer_problems, thin = check_layers(doc, msp)
    if layer_problems:
        print(f"  [×] 图层问题 {len(layer_problems)} 处：{layer_problems[:8]}")
        errs += 1
    if thin:
        print(f"  [!] 线宽为 0 的图层：{thin}（打印会一样粗，建议按规范设 13/18/25/35/50）")
        errs += 1
    if not layer_problems and not thin:
        print("  [√] 图层与线宽正常")

    print(f"=> {'通过' if errs == 0 else f'{errs} 类问题待修'}")
    return errs


def main():
    ap = argparse.ArgumentParser(description="DXF 交付前自检")
    ap.add_argument("files", nargs="+", help="DXF 路径，支持通配符")
    ap.add_argument("--tol", type=float, default=1e-6, help="端点合并容差 mm")
    ap.add_argument("--gap", type=float, default=8.0, help="悬空判定上限 mm")
    ap.add_argument("--margin", type=float, default=0.0, help="允许越出图框的余量 mm")
    ap.add_argument("--strict", action="store_true",
                    help="悬空检测不豁免贴设备的接口（更严，误报也多）")
    a = ap.parse_args()

    paths = []
    for f in a.files:
        paths.extend(sorted(glob.glob(f)) or ([f] if os.path.exists(f) else []))
    if not paths:
        print("没有找到 DXF 文件")
        return 2

    total = 0
    for p in paths:
        try:
            total += verify(p, a.tol, a.gap, a.margin, a.strict)
        except Exception as exc:
            print(f"\n=== {p}\n  读取失败：{type(exc).__name__}: {exc}")
            total += 1
    print(f"\n合计 {len(paths)} 张图，{total} 类问题")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
