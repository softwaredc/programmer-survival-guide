"""生成公众号首图（900x383 PNG），每篇文章一张。

用法:
    python 封面/make_covers.py            # 生成全部
    python 封面/make_covers.py 02-卷二-在场/04-谈薪话术.md   # 只生成指定篇目

依赖: Pillow（pip install pillow），字体用 Windows 自带的微软雅黑。
改标题后重跑即可覆盖。
"""
import glob
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 900, 383
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAPER = (245, 240, 230)
INK = (26, 24, 22)
MUTED = (138, 128, 112)
RULE = (214, 205, 188)

VOLUMES = {
    "01-卷一-入场": ("卷一 · 入场", (46, 107, 79)),
    "02-卷二-在场": ("卷二 · 在场", (31, 74, 107)),
    "03-卷三-离场": ("卷三 · 离场", (158, 59, 46)),
    "04-通用-工具箱": ("通用 · 工具箱", (106, 90, 58)),
    "05-热点-新增": ("2026 · 增补", (74, 59, 107)),
}

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"

NO_HEAD = "，。、；：？！）》”’,.;:?!)"
NO_TAIL = "（《“‘("


def font(path, size):
    return ImageFont.truetype(path, size)


BREAK_AFTER = "，。、；：？！,.;:?!）》”’"
BREAK_BEFORE = "（《“‘"


def _is_ascii_alnum(ch):
    return ch.isascii() and (ch.isalnum() or ch == "%")


def _tokens(text):
    """切成不可再分的片段：断点只在标点、破折号、空格和开引号/括号之前。"""
    out, cur, i = [], "", 0
    while i < len(text):
        ch = text[i]
        # 破折号整体作为一个可断片段，不能从中间劈开
        if ch == "—" and text[i : i + 2] == "——":
            if cur:
                out.append(cur)
                cur = ""
            out.append("——")
            i += 2
            continue
        if ch in BREAK_BEFORE and cur:
            out.append(cur)
            cur = ch
            i += 1
            continue
        cur += ch
        if ch in BREAK_AFTER:
            out.append(cur)
            cur = ""
        i += 1
    if cur:
        out.append(cur)
    return out


def wrap(text, fnt, max_w):
    """返回 (lines, hard)：hard=True 表示为了塞进宽度把某个词从中间硬断了。"""
    lines, cur, hard = [], "", False
    for tk in _tokens(text):
        if fnt.getlength((cur + tk).rstrip()) <= max_w:
            cur += tk
            continue
        if cur.strip():
            lines.append(cur.rstrip())
            cur = ""
        if fnt.getlength(tk.rstrip()) <= max_w:
            cur = tk.lstrip()
        else:
            hard = True
            for ch in tk:
                if fnt.getlength(cur + ch) > max_w and cur:
                    lines.append(cur)
                    cur = ch
                else:
                    cur += ch
    if cur.strip():
        lines.append(cur.rstrip())
    return lines, hard


def _cost(lines, hard, size, max_w, fnt):
    """越大越差：硬断 > 中英文之间断 > 尾行过短 > 三行 > 字号偏小。"""
    c = 0.0
    if hard:
        c += 40
    if len(lines) == 3:
        c += 1.5
    c += (62 - size) * 0.08
    if len(lines) > 1 and fnt.getlength(lines[-1]) < max_w * 0.32:
        c += 3
    for a, b in zip(lines, lines[1:]):
        # 中英文交界处断开读起来容易憋气，两头都罚
        if a and _is_ascii_alnum(a[-1]) and b and not b[0].isascii():
            c += 4
        if a and not a[-1].isascii() and b and b[0].isascii():
            c += 4
        # 破折号挂在上一句尾巴上，别掉到行首
        if b.startswith("——"):
            c += 6
        # 英文词组中间（比如 Plan B）别断开
        if a and _is_ascii_alnum(a[-1]) and b and b[0].isascii() and b[0].isalnum():
            c += 8
    if len(lines) == 1 and size < 44:
        c += 3
    return c


def pick_layout(title, max_w, max_h=192):
    best = None
    for size in range(62, 33, -2):
        fnt = font(FONT_BOLD, size)
        lines, hard = wrap(title, fnt, max_w)
        line_h = int(size * 1.34)
        fits = len(lines) <= 3 and line_h * len(lines) - (line_h - size) <= max_h
        fits = fits and all(fnt.getlength(l) <= max_w + 6 for l in lines)
        if not fits:
            continue
        c = _cost(lines, hard, size, max_w, fnt)
        if best is None or c < best[0]:
            best = (c, fnt, size, lines)
    if best:
        return best[1], best[2], best[3]
    fnt = font(FONT_BOLD, 34)
    return fnt, 34, wrap(title, fnt, max_w)[0][:3]


def draw_cover(title, vol_dir, out_path):
    label, accent = VOLUMES[vol_dir]
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 左侧色条
    d.rectangle([0, 0, 13, H], fill=accent)

    # 页眉
    d.text((52, 36), "程序员生存指南", font=font(FONT_BOLD, 21), fill=accent)
    t = "程序员生存指南"
    w = font(FONT_BOLD, 21).getlength(t)
    d.text((52 + w + 14, 36), "·", font=font(FONT_BOLD, 21), fill=MUTED)
    d.text((52 + w + 34, 36), "从入场到离场", font=font(FONT_REG, 21), fill=MUTED)

    fl = font(FONT_REG, 19)
    lw = fl.getlength(label)
    d.text((W - 52 - lw, 38), label, font=fl, fill=MUTED)

    # 标题区
    max_w = W - 52 - 52
    fnt, size, lines = pick_layout(title, max_w)
    line_h = int(size * 1.34)
    block_h = line_h * len(lines) - (line_h - size)
    y = 96 + max(0, (196 - block_h) // 2)
    for ln in lines:
        d.text((52, y), ln, font=fnt, fill=INK)
        y += line_h

    # 页脚
    rule_y = 312
    d.line([(52, rule_y), (W - 52, rule_y)], fill=RULE, width=1)
    d.text((52, rule_y + 16), "草丛后端架构", font=font(FONT_BOLD, 20), fill=INK)
    fr = font(FONT_REG, 16)
    u = "github.com/softwaredc/programmer-survival-guide"
    d.text((W - 52 - fr.getlength(u), rule_y + 20), u, font=fr, fill=MUTED)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, optimize=True)


def main(argv):
    targets = argv[1:]
    files = []
    for d in VOLUMES:
        for f in sorted(glob.glob(os.path.join(ROOT, d, "*.md"))):
            files.append(f)
    if targets:
        files = [os.path.join(ROOT, t.replace("/", os.sep)) for t in targets]

    for f in files:
        vol = os.path.basename(os.path.dirname(f))
        name = os.path.splitext(os.path.basename(f))[0]
        title = open(f, encoding="utf-8").read().splitlines()[0].lstrip("# ").strip()
        out = os.path.join(ROOT, "封面", vol, name + ".png")
        draw_cover(title, vol, out)
        print("ok", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main(sys.argv)
