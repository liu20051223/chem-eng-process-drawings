# 化工课程设计出图工具包

用 Python 生成化工原理/化工设计课程设计的 **A2 图纸**（工艺流程图 + 设备工艺条件图），
再把手机拍的手写说明书**自动校正成 A4 PDF**。

不是截图工具，是能出 **DXF**（AutoCAD / 中望 / 浩辰直接打开可编辑）的绘图脚本。
也可以作为 AI Agent Skill 安装使用（见文末）。

![工艺流程图](assets/examples/01-pfd.png)

![设备工艺条件图](assets/examples/02-equipment.png)

## 解决的问题

课程设计最后卡人的往往不是计算，而是图纸细节。以下每一条都被老师打回过：

| 症状 | 原因 | 本工具的做法 |
|---|---|---|
| 打印出来边框只有一条 | 只画了图框线 | 幅面线 + 图框线双框，`FRAME()` 里已内置 |
| 线一样粗 | 图层线宽为 0 | 12 个图层预设 13/18/25/35/50 线宽 |
| 管线穿过另一根管线 | 漏画跨桥 | 半圆跨桥符号 + 自检脚本报警 |
| 管线差一小截没接上 | 改坐标只改了一头 | 自检脚本给出断开坐标与距离 |
| 设备名挤满图面 | 名字写进图形里 | 统一标签带，全图同一条水平线 |
| 泵像飘在空中 | 没有支腿、出口不在切点 | 圆壳 + 斜腿 + 底座横线，出口贴切线 |
| 照片看着歪 | 整页旋转 1° / 纸面淡斜线 | 透视校正 → 擦假线 → 逐页纠偏 → 包围盒居中 |

## 安装

```bash
pip install ezdxf matplotlib pillow numpy opencv-python-headless
```

## 快速开始

```bash
# 出图（默认输出到 ./out）
python scripts/draw_pfd.py          # 工艺流程图，A2 横版
python scripts/draw_equip.py        # 设备工艺条件图，A2 竖版

# 出图自检：交叉跨桥 / 悬空端点 / 越出图框 / 图层线宽 / 双线图框
python scripts/verify_dxf.py out/*.dxf

# 手写稿 → A4 PDF
python scripts/make_report_pdf.py cover.jpg p1.jpg p2.jpg -o 说明书.pdf
```

输出目录用环境变量改：`CAD_OUT=/tmp/dwg python scripts/draw_pfd.py`

## 目录

```
SKILL.md                      AI Agent 使用说明（可作为 skill 安装）
scripts/
  cad_common.py               图幅、图层、图元、尺寸、表格、标题栏、DXF→PNG/PDF 渲染
  cad_symbols.py              泵、风机、卧式再沸器、温度计、跨桥、标签带、填料层
  draw_pfd.py                 例：水吸收氨气工艺流程图（含解析塔氨循环）
  draw_equip.py               例：φ1400×11500 填料塔设备工艺条件图（1:40）
  verify_dxf.py               出图自检
  make_report_pdf.py          拍照稿 → A4 PDF
references/
  cad-conventions.md          规范细节、符号几何、标题栏坐标
  photo-to-pdf.md             图像校正算法与踩坑记录
  delivery-checklist.md       交图前逐项打勾
assets/examples/              成图预览
```

## 技术选择

- **只用 LINE / LWPOLYLINE / CIRCLE / ARC / SOLID / TEXT**，不写形文件、不嵌字体文件。
  换一台电脑打开不会掉字变问号——这是用 SHX 形文件最容易踩的坑。
- **1:1 建模**，比例只写在标题栏，量图上尺寸就是真实尺寸。
- **自己写渲染器**（matplotlib 遍历实体），不用 ezdxf 的渲染后端，因为后者对中文 TTF 支持不全，会出方块。
- **不用 OpenCV 的 LSD 检测直线**，对 200~252 灰度的淡纸边不敏感；改用霍夫 + 沿线段采样灰度。

## 作为 AI Skill 使用

仓库根目录就是 skill 目录。装到 WorkBuddy / Claude 的 skills 目录即可：

```bash
git clone <this-repo> ~/.workbuddy/skills/chem-eng-process-drawings
```

然后直接说「按任务书帮我画 A2 工艺流程图」或「把这些照片做成说明书 PDF」，
Agent 会读 `SKILL.md` 走完整流程，并用 `verify_dxf.py` 自检后再交付。

## 适用范围与限制

适用于填料塔吸收/解吸、精馏、换热等常见单元操作的流程图与塔类设备条件图。
其他设备（反应器、离心机、干燥器）需要自己在 `cad_symbols.py` 里补符号，几何按教材画法标定即可。

手机拍照的说明书校正对手写稿效果好；印刷体扫描件本来就正，可只跑 `--shot` 分支。

## License

MIT
