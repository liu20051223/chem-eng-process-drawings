"""手机拍照 / 截图的手写稿 → 一本 A4 PDF（按传入顺序）。

这是本 skill 里"看起来最歪"那件事的完整解法，六步都要做，缺一步都会觉得歪：

1. 找纸边：Otsu + 腐蚀得纸面掩膜 → 逐行/逐列取边界点 → 3σ 剔离群 → 拟合四条边 → 求交得四角；
2. 透视校正：由四角解 8 元线性方程得单应矩阵，PIL 做逆映射重采样；
3. 去光照不均：大半径背景估计后相除，再 LUT 拉伸，手写页变白、字变实；
4. 清掉"纸面上的假线"：叠纸边、折痕、胶装阴影这类 200~252 灰度的长直线，
   会被眼睛当成页面基准，必须先擦掉；
5. 逐页纠偏：用文字行带按 x 分箱求 y 质心再回归，取中位角把整页旋转回水平；
6. 按墨迹包围盒居中贴到 A4，消除"内容偏一边"造成的歪斜感。

用法：
    python make_report_pdf.py 封面.jpg p1.jpg p2.jpg ... -o 说明书.pdf
    python make_report_pdf.py *.jpg -o 说明书.pdf --shot 4 --crop 3:0.02,0.02,0.21,0.02
"""
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageOps

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(BASE, "_pages")
os.makedirs(WORK, exist_ok=True)

SRC = []        # 由命令行传入

DPI = 200
MARGIN = 48
A4W = A4H = BODY_W = BODY_H = OFF_Y = 0
OUT_PDF = os.path.join(BASE, "说明书.pdf")


def setup_geometry(dpi=200, margin=48):
    """A4 200 dpi = 1654×2339，页边 48 px（≈6 mm），正文区按 A4 宽高比。"""
    global DPI, MARGIN, A4W, A4H, BODY_W, BODY_H, OFF_Y
    DPI, MARGIN = dpi, margin
    A4W, A4H = int(210 / 25.4 * dpi), int(297 / 25.4 * dpi)
    BODY_W = A4W - 2 * margin
    BODY_H = int(round(BODY_W * 297.0 / 210.0))
    OFF_Y = (A4H - BODY_H) // 2


setup_geometry()


def load_rgb(path):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    return im.convert("RGB")


def otsu(gray_np):
    hist = np.bincount(gray_np.ravel(), minlength=256).astype(float)
    total = hist.sum()
    if total == 0:
        return 128
    idx = np.arange(256)
    w = np.cumsum(hist)
    m = np.cumsum(hist * idx)
    sum_all = m[-1]
    wF = total - w
    mB = np.divide(m, w, out=np.zeros_like(m), where=w > 0)
    mF = np.divide(sum_all - m, wF, out=np.zeros_like(m), where=wF > 0)
    var = w * wF * (mB - mF) ** 2
    return int(np.argmax(var))


def erode(mask, times=2):
    m = mask
    for _ in range(times):
        m = (m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1]
             & m[1:-1, :-2] & m[1:-1, 2:])
    return m


def paper_quad(img):
    """由纸面掩膜拟合四条边线、求交点，返回 左上/右上/右下/左下（原图坐标）。

    比"取四个极值点"稳：右下角常有阴影，极值点会跑偏，而直线拟合可以把
    偏内的一批点当离群值剔除掉。
    """
    small = img.copy()
    small.thumbnail((900, 900), Image.BOX)
    gi = small.convert("L")
    g = np.asarray(gi, dtype=np.float32)
    # 先做一次大尺度光照归一化，抵消下半页阴影，再阈值分割
    bg = np.asarray(gi.filter(ImageFilter.GaussianBlur(45)), dtype=np.float32)
    norm = np.clip(g / np.maximum(bg, 1.0) * 200.0, 0, 255).astype(np.uint8)
    mask = norm > otsu(norm)
    mask[:2, :] = False
    mask[-2:, :] = False
    mask[:, :2] = False
    mask[:, -2:] = False
    mask = erode(mask, 3)
    H, W = mask.shape

    rows = np.where(mask.sum(axis=1) > 0.35 * W)[0]
    cols = np.where(mask.sum(axis=0) > 0.35 * H)[0]
    if len(rows) < 20 or len(cols) < 20:
        return None

    left_x = np.array([np.argmax(mask[r]) for r in rows], dtype=np.float64)
    right_x = np.array([W - 1 - np.argmax(mask[r][::-1]) for r in rows], dtype=np.float64)
    top_y = np.array([np.argmax(mask[:, c]) for c in cols], dtype=np.float64)
    bot_y = np.array([H - 1 - np.argmax(mask[:, c][::-1]) for c in cols], dtype=np.float64)

    def fit(u, v):
        u0, v0 = u.astype(float), v.astype(float)
        for _ in range(3):
            a, b = np.polyfit(u0, v0, 1)
            res = v0 - (a * u0 + b)
            s = np.median(np.abs(res)) * 1.4826 + 1e-6
            keep = np.abs(res) < 3.0 * s + 1.5
            if keep.sum() < 15:
                break
            u0, v0 = u0[keep], v0[keep]
        return np.polyfit(u0, v0, 1)

    al, bl = fit(rows, left_x)          # x = a*y + b
    ar, br = fit(rows, right_x)
    ct, dt = fit(cols, top_y)           # y = c*x + d
    cb, db = fit(cols, bot_y)

    def cross_x(a, b, c, d):            # x=a*y+b 与 y=c*x+d 的交点
        x = (a * d + b) / (1.0 - a * c)
        return (x, c * x + d)

    tl = cross_x(al, bl, ct, dt)
    tr = cross_x(ar, br, ct, dt)
    rb = cross_x(ar, br, cb, db)
    lb = cross_x(al, bl, cb, db)

    sx = img.width / float(small.width)
    sy = img.height / float(small.height)
    q = np.array([[p[0] * sx, p[1] * sy] for p in (tl, tr, rb, lb)], dtype=np.float64)
    q[:, 0] = np.clip(q[:, 0], 0, img.width - 1)
    q[:, 1] = np.clip(q[:, 1], 0, img.height - 1)
    return q


def shrink_quad(q, k=0.010):
    c = q.mean(axis=0)
    return (q - c) * (1.0 - k) + c


def homography_to_src(dst_pts, src_pts):
    """解 输出(u,v) -> 输入(x,y) 的单应系数（PIL PERSPECTIVE 用）。"""
    A, b = [], []
    for (u, v), (x, y) in zip(dst_pts, src_pts):
        A.append([u, v, 1, 0, 0, 0, -u * x, -v * x]); b.append(x)
        A.append([0, 0, 0, u, v, 1, -u * y, -v * y]); b.append(y)
    A = np.array(A, dtype=np.float64)
    b = np.array(b, dtype=np.float64)
    return np.linalg.solve(A, b)


def flatten_shadow(img):
    """背景估光相除：去掉拍照阴影，纸张变白。"""
    w, h = img.size
    g = img.convert("L")
    small = g.resize((max(1, w // 10), max(1, h // 10)), Image.BOX)
    bg = small.filter(ImageFilter.GaussianBlur(6)).resize((w, h), Image.BICUBIC)
    gv = np.asarray(g, dtype=np.float32)
    bv = np.asarray(bg, dtype=np.float32)
    bv = np.maximum(bv, 1.0)
    out = np.clip(gv * 255.0 / bv, 0, 255)
    # 对比拉伸：白场 248，黑场 45
    out = np.clip((out - 45.0) * 255.0 / (248.0 - 45.0), 0, 255)
    return Image.fromarray(out.astype(np.uint8), "L").convert("RGB")


def trim_dark_border(im, thresh=205.0):
    """把纸外的暗边裁掉：纸白行中位亮度接近 255，桌面/叠纸行明显偏低。"""
    a = np.asarray(im.convert("L"), dtype=np.float32)
    h, w = a.shape
    top, bot, left, right = 0, h - 1, 0, w - 1
    while bot > top + int(0.02 * h) and np.median(a[bot]) < thresh:
        bot -= 1
    while top < bot - int(0.02 * h) and np.median(a[top]) < thresh:
        top += 1
    while right > left + int(0.02 * w) and np.median(a[:, right]) < thresh:
        right -= 1
    while left < right - int(0.02 * w) and np.median(a[:, left]) < thresh:
        left += 1
    if (top, bot, left, right) != (0, h - 1, 0, w - 1):
        im = im.crop((left, top, right + 1, bot + 1))
    return im


def erase_bottom_lines(im, frac=0.12, min_ratio=0.35):
    """擦掉页面下部那条贯穿的细横线（纸张叠层边缘），但不动表格线。"""
    a = np.array(im, dtype=np.uint8)
    g = np.asarray(im.convert("L"), dtype=np.float32)
    h, w = g.shape
    dark = (g < 205).mean(axis=1)
    med = np.median(g, axis=1)
    y0 = int(h * (1.0 - frac))
    for y in range(h - 2, y0, -1):
        if dark[y] < min_ratio:
            continue
        up = med[max(0, y - 14):y]
        dn = med[y + 1:min(h, y + 15)]
        if up.size and dn.size and up.mean() > 232 and dn.mean() > 232:
            a[max(0, y - 2):y + 4, :] = 255
    return Image.fromarray(a)


def clean_corners(im, frac=0.09, dark=195, ratio=0.22):
    """四角若有大片暗块（桌面 / 纸边阴影），整块刷白；小面积（页码等）不动。"""
    a = np.array(im, dtype=np.uint8)
    g = np.asarray(im.convert("L"), dtype=np.uint8)
    h, w = g.shape
    gh, gw = max(1, int(h * frac)), max(1, int(w * frac))
    for y0, y1, x0, x1 in [(0, gh, 0, gw), (0, gh, w - gw, w),
                           (h - gh, h, 0, gw), (h - gh, h, w - gw, w)]:
        gs = g[y0:y1, x0:x1]
        if gs.size == 0:
            continue
        m = gs < dark
        if m.mean() > ratio:
            a[y0:y1, x0:x1][m] = 255
    return Image.fromarray(a)


__LSD = cv2.createLineSegmentDetector() if cv2 is not None else None


def _lsd_lines(gray):
    """返回 [(x1,y1,x2,y2,长度,角度deg)]；LSD 基于梯度，连极淡的纸边也能检出。"""
    if __LSD is None:
        return []
    res = __LSD.detect(gray)
    if res[0] is None:
        return []
    out = []
    for x1, y1, x2, y2 in res[0].reshape(-1, 4):
        L = float(math.hypot(x2 - x1, y2 - y1))
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        out.append((float(x1), float(y1), float(x2), float(y2), L, ang))
    return out


def _merge_lines(segs, min_len=25.0, d_ang=4.0, d_off=14.0):
    """把 LSD 的碎线段按“共线”合并成整条直线。

    纸边往往被字迹打断成若干段，单段长度不足，合并后才能判断它是否贯穿整页。
    返回 [dict(x1,y1,x2,y2,span,ang,len)]，ang 归一化到 [0,180)。
    """
    groups = []
    for x1, y1, x2, y2, L, ang in segs:
        if L < min_len:
            continue
        dx, dy = x2 - x1, y2 - y1
        n = max(1e-9, math.hypot(dx, dy))
        ux, uy = dx / n, dy / n
        if uy < 0:
            ux, uy = -ux, -uy
        th = math.degrees(math.atan2(uy, ux))            # [0,180)
        rho = -uy * x1 + ux * y1
        placed = False
        for g in groups:
            dt = abs(g["th"] - th)
            dt = min(dt, 180.0 - dt)
            if dt <= d_ang and abs(g["rho"] - rho) <= d_off:
                g["segs"].append((x1, y1, x2, y2, L))
                g["th"] = (g["th"] * (len(g["segs"]) - 1) + th) / len(g["segs"])
                g["rho"] = (g["rho"] * (len(g["segs"]) - 1) + rho) / len(g["segs"])
                placed = True
                break
        if not placed:
            groups.append({"th": th, "rho": rho, "segs": [(x1, y1, x2, y2, L)]})

    out = []
    for g in groups:
        if len(g["segs"]) == 1 and g["segs"][0][4] < 60:
            continue
        th = math.radians(g["th"])
        ux, uy = math.cos(th), math.sin(th)
        pts = []
        for x1, y1, x2, y2, L in g["segs"]:
            pts.append((x1, y1))
            pts.append((x2, y2))
        ts = [ux * p[0] + uy * p[1] for p in pts]
        i0, i1 = int(np.argmin(ts)), int(np.argmax(ts))
        # 用各段中点到法线上的均值作偏移，避免斜率误差放大
        nx, ny = -uy, ux
        off = float(np.mean([nx * ((x1 + x2) / 2) + ny * ((y1 + y2) / 2)
                             for x1, y1, x2, y2, L in g["segs"]]))
        # 沿方向投影 -> 还原两端点
        t0, t1 = ts[i0], ts[i1]
        px, py = off * nx, off * ny        # 原点在直线上的垂足
        x1_, y1_ = px + ux * t0, py + uy * t0
        x2_, y2_ = px + ux * t1, py + uy * t1
        out.append({"x1": x1_, "y1": y1_, "x2": x2_, "y2": y2_,
                    "span": float(t1 - t0), "ang": g["th"],
                    "len": float(sum(s[4] for s in g["segs"]))})
    return out


def _line_ink(gray, ln, n=60):
    """沿合并后的直线采样，返回 25% 分位灰度（判断这条线是墨迹还是纸边阴影）。"""
    h, w = gray.shape
    ts = np.linspace(0, 1, n)
    xs = np.clip((ln["x1"] + (ln["x2"] - ln["x1"]) * ts).astype(int), 0, w - 1)
    ys = np.clip((ln["y1"] + (ln["y2"] - ln["y1"]) * ts).astype(int), 0, h - 1)
    return float(np.percentile(gray[ys, xs], 25))


def erase_faint_lines(im, ink=205, min_len=0.10, band=3):
    """擦掉纸面上极淡的直线（叠纸边缘 / 折痕 / 装订阴影）。

    这类线只有 205~252 灰度，却往往贯穿整页而且还是斜的，是"看着歪"的主因。
    判据：合并后的长线上取 25% 分位灰度，没有墨迹就判为淡线，重画白线擦掉。
    真正的图线（表格、图框、尺寸线）是墨迹，灰度远低于 205，不会误伤。
    """
    g = np.asarray(im.convert("L"), dtype=np.uint8)
    h, w = g.shape
    a = np.array(im, dtype=np.uint8)
    n = 0
    for ln in _merge_lines(_lsd_lines(g)):
        if ln["len"] < min_len * max(h, w):
            continue
        if _line_ink(g, ln) < ink:
            continue
        cv2.line(a, (int(round(ln["x1"])), int(round(ln["y1"]))),
                 (int(round(ln["x2"])), int(round(ln["y2"]))), (255, 255, 255), band)
        n += 1
    if n:
        print(f"    淡线擦除 {n} 条")
    return Image.fromarray(a)


def erase_strip_lines(im, lo=150, hi=252, min_frac=0.42, support=0.80, thick=3):
    """擦掉纸面上的"长条状非墨线"：斜纸边、叠纸边缘、折痕、装订阴影。

    用霍夫变换找"无限长直线"，再沿直线采样验证：
      - 落在 150~252 灰度（灰但不黑）的采样点比例 >= support；
      - 直线在页内的长度 >= min_frac * 页面长边。
    手写笔画和表格线是墨迹（<150），且长度远达不到这个尺度，所以不会误伤；
    实测同一位置即使有几处墨迹压线，也只擦掉像素本身灰度 >= lo 的那部分。
    """
    g = np.asarray(im.convert("L"), dtype=np.uint8)
    h, w = g.shape
    long_side = max(h, w)
    edges = cv2.Canny(g, 35, 110)
    need = int(min_frac * long_side)
    lines = cv2.HoughLines(edges, 1, np.pi / 720.0, threshold=max(60, int(need * 0.30)))
    if lines is None:
        return im
    mask = np.zeros((h, w), np.uint8)
    n_erase = 0
    for rho, theta in lines[:80, 0]:
        ct, st = math.cos(theta), math.sin(theta)
        # 直线与图像边框的两个交点
        pts = []
        if abs(st) > 1e-6:
            for x in (0, w - 1):
                y = (rho - x * ct) / st
                if 0 <= y <= h - 1:
                    pts.append((x, y))
        if abs(ct) > 1e-6:
            for y in (0, h - 1):
                x = (rho - y * st) / ct
                if 0 <= x <= w - 1:
                    pts.append((x, y))
        if len(pts) < 2:
            continue
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < need:
            continue
        k = max(8, int(L / 2))
        ts = np.linspace(0, 1, k)
        xs = np.clip((x1 + (x2 - x1) * ts).astype(int), 0, w - 1)
        ys = np.clip((y1 + (y2 - y1) * ts).astype(int), 0, h - 1)
        v = g[ys, xs].astype(np.int32)
        if ((v >= lo) & (v <= hi)).mean() < support:
            continue
        cv2.line(mask, (int(x1), int(y1)), (int(x2), int(y2)), 1, thick)
        n_erase += 1
    if not n_erase:
        return im
    kill = (mask > 0) & (g.astype(np.int32) >= lo) & (g.astype(np.int32) <= hi)
    if not kill.any():
        return im
    a = np.array(im, dtype=np.uint8)
    a[kill] = 255
    print(f"    长线擦除 {n_erase} 条 / {int(kill.sum())} px")
    return Image.fromarray(a)


def erase_ghost_lines(im, ang_max=10.0, step=1.0, min_frac=0.30, lo=200, hi=252):
    """擦掉"近白色"的虚影直线（叠纸边缘 / 折痕 / 装订阴影）。

    这类线只有 200~252 灰度，肉眼却看得很清楚，而且多半是斜的，是"照片歪"的
    最大来源。判据：把页面按若干角度剪切后逐行统计——
      浅灰像素数 > 30% 页宽，且这一行上的墨迹像素数 < 浅灰数的 3%。
    手写文字行不满足（墨迹比例远高于 3%），故不会误伤；真正的图表线是墨迹，
    灰度 < 200，也被排除。
    """
    g = np.asarray(im.convert("L"), dtype=np.int32)
    h, w = g.shape
    # 2 倍下采样（取 2x2 最小值，保住 1px 细线），控制运算量
    hs, ws = h // 2 * 2, w // 2 * 2
    gs = g[:hs, :ws].reshape(hs // 2, 2, ws // 2, 2).min(axis=(1, 3))
    H, W = gs.shape
    L = max(60, int(min_frac * W))
    kill_s = np.zeros((H, W), bool)
    xs = np.arange(W)
    cx = W / 2.0
    for ang in np.arange(-ang_max, ang_max + 1e-6, step):
        k = math.tan(math.radians(ang))
        shift = np.round(k * (xs - cx)).astype(np.int32)
        yi = np.arange(H)[:, None] - shift[None, :]
        valid = (yi >= 0) & (yi < H)
        yc = np.clip(yi, 0, H - 1)
        v = gs[yc, xs[None, :]]
        gray = valid & (v >= lo) & (v <= hi)
        ink = valid & (v < lo)
        gsum = gray.sum(axis=1)
        isum = ink.sum(axis=1)
        rows = (gsum >= L) & (isum < np.maximum(4, 0.03 * gsum))
        if not rows.any():
            continue
        for r in np.flatnonzero(rows):
            kill_s[yc[r][gray[r]], xs[gray[r]]] = True
    if not kill_s.any():
        return im
    kill = np.repeat(np.repeat(kill_s, 2, axis=0), 2, axis=1)
    kill = np.pad(kill, ((0, h - kill.shape[0]), (0, w - kill.shape[1])), mode="edge")
    kill &= (g >= lo) & (g <= hi)
    a = np.array(im, dtype=np.uint8)
    a[kill] = 255
    print(f"    虚影线擦除 {int(kill.sum())} px")
    return Image.fromarray(a)


def estimate_skew_lines(im):
    """按“文字行带”估计整页平均倾斜：每条带按 x 分箱求 y 质心再回归，取中位数。"""
    a = np.asarray(im.convert("L"), dtype=np.uint8)
    m = a < 190
    if m.mean() > 0.5:
        m = ~m
    H, W = m.shape
    m = m[int(H * 0.10):int(H * 0.90)]
    H2 = m.shape[0]
    p = m.sum(axis=1).astype(np.float32)
    if p.max() < 5:
        return 0.0
    thr = max(6.0, float(p.max()) * 0.30)
    bands, y = [], 0
    while y < H2:
        if p[y] > thr:
            y0 = y
            while y < H2 and p[y] > thr * 0.6:
                y += 1
            if 12 < y - y0 < H2 * 0.05:
                bands.append((y0, y))
        else:
            y += 1

    angs = []
    for y0, y1 in bands:
        ys, xs = np.nonzero(m[y0:y1])
        if len(xs) < 300:
            continue
        xs = xs.astype(np.float64)
        ys = ys.astype(np.float64)
        qs = np.linspace(5, 95, 16)
        edges = np.percentile(xs, qs)
        bx, by = [], []
        for i in range(len(edges) - 1):
            sel = (xs >= edges[i]) & (xs < edges[i + 1])
            if sel.sum() > 40:
                bx.append(xs[sel].mean())
                by.append(ys[sel].mean())
        if len(bx) >= 6:
            k, _ = np.polyfit(bx, by, 1)
            ang = np.degrees(np.arctan(k))
            if abs(ang) < 2.5:
                angs.append(ang)
    if not angs:
        return 0.0
    return float(np.median(angs))


# 逐页裁边（左, 上, 右, 下，占整页宽/高的比例）。默认 2%；某页有深灰纸边、
# 叠纸边残留时在此加裁。这些值是一次性目检核定的，稳定可复现。
# 逐页人工核定的裁边比例 {页码: (左, 上, 右, 下)}，默认四周各内裁 2%。
# 当某页纸外有叠纸边 / 胶装阴影，通用检测会误伤正文，就在命令行用 --crop 指定。
CROP_SPEC = {}
SHOT_IDX = set()


def ink_bbox(im, th=175, min_col=4):
    """内容（墨迹）包围盒，用来把页面摆正到 A4 中央。"""
    g = np.asarray(im.convert("L"), dtype=np.int32)
    h, w = g.shape
    ink = g < th
    cc = ink.sum(axis=0)
    rc = ink.sum(axis=1)
    cols = np.flatnonzero(cc >= max(min_col, int(0.006 * h)))
    rows = np.flatnonzero(rc >= max(min_col, int(0.006 * w)))
    if cols.size < 2 or rows.size < 2:
        return None
    return int(cols[0]), int(rows[0]), int(cols[-1]), int(rows[-1])


def paste_centered(canvas, page):
    """按内容包围盒居中粘贴，避免"内容偏在一边"造成的歪斜感。"""
    box = ink_bbox(page)
    pw, ph = page.size
    if box is None:
        canvas.paste(page, ((A4W - pw) // 2, (A4H - ph) // 2))
        return
    cx = (box[0] + box[2]) / 2.0
    cy = (box[1] + box[3]) / 2.0
    x = int(round(A4W / 2.0 - cx))
    y = int(round(A4H / 2.0 - cy))
    x = max(0, min(x, A4W - pw))
    y = max(0, min(y, A4H - ph))
    canvas.paste(page, (x, y))


def build_page(img, idx, is_shot=False):
    canvas = Image.new("RGB", (A4W, A4H), (255, 255, 255))
    if is_shot:
        w, h = img.size
        s = min(1400.0 / w, BODY_H / h, 1.3)
        pic = img.resize((int(w * s), int(h * s)), Image.LANCZOS)
        canvas.paste(pic, ((A4W - pic.width) // 2, (A4H - pic.height) // 2))
        print(f"  [{idx:2d}] 截图页 -> {pic.width}x{pic.height}")
        return canvas

    quad = paper_quad(img)
    if quad is None:
        print(f"  [{idx:2d}] 未识别纸边，按整幅缩放")
        quad = np.array([[0, 0], [img.width, 0],
                         [img.width, img.height], [0, img.height]], dtype=np.float64)
    else:
        quad = shrink_quad(quad)
    dst = [(0, 0), (BODY_W, 0), (BODY_W, BODY_H), (0, BODY_H)]
    coeffs = homography_to_src(dst, quad.tolist())
    warped = img.transform((BODY_W, BODY_H), Image.PERSPECTIVE,
                           tuple(coeffs), Image.BICUBIC)
    page = flatten_shadow(warped)
    page = erase_ghost_lines(page)
    page = erase_strip_lines(page, lo=160, min_frac=0.50, support=0.75)
    page = trim_dark_border(page)
    page = clean_corners(page)
    page = erase_bottom_lines(page)

    # 逐页纠偏：手写行本身不齐，只能把"平均倾斜"拉回水平
    ang = estimate_skew_lines(page)
    if abs(ang) > 0.10:
        big = page.rotate(ang, resample=Image.BICUBIC, fillcolor=(255, 255, 255))
        shrink = int(min(page.width, page.height) * 0.010)
        page = big.crop((shrink, shrink, big.width - shrink, big.height - shrink))

    # 纸边常有 1~3mm 的卷边 / 阴影条，透视校正后仍会留一条斜线。
    # CROP_SPEC 里人工核定的边按核定值裁掉，其余边统一内裁 2%。
    w0, h0 = page.size
    spec = CROP_SPEC.get(idx, (0.0, 0.0, 0.0, 0.0))
    dxl = int(w0 * max(0.020, spec[0]))
    dyt = int(h0 * max(0.020, spec[1]))
    dxr = int(w0 * max(0.020, spec[2]))
    dyb = int(h0 * max(0.020, spec[3]))
    page = page.crop((dxl, dyt, w0 - dxr, h0 - dyb))
    # 居中裁到 A4 画幅尺寸
    lx, ty = max(0, (page.width - BODY_W) // 2), max(0, (page.height - BODY_H) // 2)
    page = page.crop((lx, ty, lx + min(BODY_W, page.width), ty + min(BODY_H, page.height)))
    # 裁完重新按 A4 宽高比缩放居中，避免长宽比例走样
    s = min((A4W - 2 * MARGIN) / page.width, BODY_H / page.height)
    pw, ph = int(page.width * s), int(page.height * s)
    page = page.resize((pw, ph), Image.LANCZOS)
    paste_centered(canvas, page)
    print(f"  [{idx:2d}] 四角 {np.round(quad, 0).astype(int).tolist()} 纠偏 {ang:+.2f}° -> 页内 {pw}x{ph}")
    return canvas


def main():
    import argparse

    ap = argparse.ArgumentParser(description="拍照稿 -> A4 PDF")
    ap.add_argument("images", nargs="+", help="按顺序排列的图片路径")
    ap.add_argument("-o", "--out", default=None, help="输出 PDF 路径")
    ap.add_argument("--shot", default="",
                    help="按 1 起算的页码，逗号分隔；这些页当截图处理（不做纸边校正、不旋转）")
    ap.add_argument("--crop", action="append", default=[],
                    help="按页裁边，格式 页码:左,上,右,下（比例），可重复")
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--margin", type=int, default=48)
    ap.add_argument("--work", default=None, help="中间图存放目录")
    a = ap.parse_args()

    global WORK, OUT_PDF, CROP_SPEC, SHOT_IDX
    setup_geometry(a.dpi, a.margin)
    OUT_PDF = a.out or OUT_PDF
    WORK = a.work or (os.path.splitext(OUT_PDF)[0] + "_pages")
    os.makedirs(WORK, exist_ok=True)
    SHOT_IDX = {int(x) for x in a.shot.replace("，", ",").split(",") if x.strip()}
    for spec in a.crop:
        k, v = spec.split(":", 1)
        CROP_SPEC[int(k)] = tuple(float(t) for t in v.split(","))
    CROP_SPEC = dict(CROP_SPEC)

    pages = []
    for i, src in enumerate(a.images, 1):
        if not os.path.exists(src):
            print(f"  缺少文件：{src}")
            continue
        img = load_rgb(src)
        page = build_page(img, i, is_shot=(i in SHOT_IDX))
        out = os.path.join(WORK, f"p{i:02d}.jpg")
        page.save(out, "JPEG", quality=90)
        pages.append(out)

    if not pages:
        print("没有任何可用页面")
        return 1
    ims = [Image.open(p).convert("RGB") for p in pages]
    ims[0].save(OUT_PDF, save_all=True, append_images=ims[1:],
                resolution=DPI, quality=92)
    print("PDF:", OUT_PDF, round(os.path.getsize(OUT_PDF) / 1024 / 1024, 2), "MB",
          len(ims), "页")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
