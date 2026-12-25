import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/antigravity/reel-bot"
W, H = 720, 1280
SS = 2  # 2x supersampling for crisp anti-aliased vector art
SW, SH = W * SS, H * SS
FPS = 30

FONT_BOLD_PATH = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
if not os.path.exists(FONT_BOLD_PATH):
    FONT_BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

_FONT_CACHE = {}


def font(size_px: int):
    sz = max(8, int(round(size_px * SS)))
    if sz not in _FONT_CACHE:
        _FONT_CACHE[sz] = ImageFont.truetype(FONT_BOLD_PATH, sz)
    return _FONT_CACHE[sz]


# Palette (matched directly to Day 1 reference frames + upgraded highlights)
CREAM = (242, 224, 194)
CREAM_GLOW = (252, 240, 218)
FLOOR_WARM = (153, 109, 59)
FLOOR_EDGE = (128, 88, 44)
RAIN_SKY = (96, 112, 134)
RAIN_SKY_DARK = (74, 88, 108)
FLOOR_DARK = (86, 58, 34)
CLOUD_DARK = (54, 66, 80)
SUN_A = (255, 214, 76)
SUN_B = (246, 179, 44)
NAVY_A = (7, 26, 46)
NAVY_B = (15, 52, 84)

YELLOW = (255, 208, 40)
YELLOW_GLOW = (255, 232, 120)
CYAN = (22, 196, 245)
CYAN_GLOW = (110, 225, 255)
RED = (245, 78, 61)
GREEN = (22, 163, 74)
BLUE = (29, 109, 242)
BLUE_HI = (78, 146, 255)
DARK_BLUE = (18, 72, 178)
WHITE = (255, 255, 255)
INK = (18, 18, 22)
BLACK = (0, 0, 0)
PINK = (255, 105, 135)
SKIN = (216, 156, 112)
CHEEK = (237, 138, 126)
HAIR = (40, 26, 20)
HAIR_HI = (76, 52, 42)
PANTS = (46, 59, 78)


def s(v):
    return int(round(v * SS))


def spring_pop(t: float, dur: float = 0.34) -> float:
    """Elastic overshoot spring curve (0 -> ~1.13 -> 1.0)."""
    if t <= 0:
        return 0.0
    if t >= dur:
        return 1.0
    p = t / dur
    return 1.0 + math.pow(2, -9 * p) * math.sin((p * 10 - 0.75) * (2 * math.pi / 3.0)) * -1.0


def draw_outlined_text(draw: ImageDraw.ImageDraw, pos, text: str, fnt, fill, stroke_w=5, anchor="mm", shadow=True):
    x, y = s(pos[0]), s(pos[1])
    sw = s(stroke_w)
    if shadow:
        draw.text((x + s(2), y + s(4)), text, font=fnt, fill=(0, 0, 0, 165),
                  anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0, 165))
    draw.text((x, y), text, font=fnt, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=BLACK)


def draw_sunburst_rays(d: ImageDraw.ImageDraw, cx, cy, color_a, color_b, n_rays, angle_deg):
    d.rectangle((0, 0, SW, SH), fill=color_a)
    r = math.hypot(SW, SH) * 1.15
    ox, oy = s(cx), s(cy)
    step = 2 * math.pi / n_rays
    base = math.radians(angle_deg)
    for i in range(0, n_rays, 2):
        a0 = base + i * step
        a1 = base + (i + 1) * step
        d.polygon([(ox, oy), (ox + r * math.cos(a0), oy + r * math.sin(a0)),
                   (ox + r * math.cos(a1), oy + r * math.sin(a1))], fill=color_b)


def draw_heart(draw: ImageDraw.ImageDraw, cx, cy, size, fill):
    x, y, r = s(cx), s(cy), s(size)
    draw.ellipse((x - r, y - r, x, y), fill=fill)
    draw.ellipse((x, y - r, x + r, y), fill=fill)
    draw.polygon([(x - r * 1.02, y - r * 0.25), (x + r * 1.02, y - r * 0.25), (x, y + r * 1.15)], fill=fill)


def draw_star(draw: ImageDraw.ImageDraw, cx, cy, r_out, fill):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr = r_out if i % 2 == 0 else r_out * 0.44
        pts.append((s(cx + rr * math.cos(ang)), s(cy + rr * math.sin(ang))))
    draw.polygon(pts, fill=fill)


def draw_sparkle(draw: ImageDraw.ImageDraw, cx, cy, r, fill=WHITE):
    if r <= 0.5:
        return
    pts = []
    for i in range(8):
        ang = i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.24
        pts.append((s(cx + rr * math.cos(ang)), s(cy + rr * math.sin(ang))))
    draw.polygon(pts, fill=fill)


def draw_pill(base: Image.Image, cx, cy, text, bg_color, fg_color=WHITE, angle_deg=0,
              icon=None, font_sz=23, scale=1.0):
    if scale <= 0.05:
        return
    fnt = font(font_sz)
    tmp_d = ImageDraw.Draw(base)
    bbox = tmp_d.textbbox((0, 0), text, font=fnt)
    tw = (bbox[2] - bbox[0]) / SS
    icon_w = 28 if icon else 0
    pw = int(tw + icon_w + 44)
    ph = int(font_sz + 26)
    pad = 14
    cw, ch = s(pw + pad * 2), s(ph + pad * 2)
    pill = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(pill)
    # Soft shadow under sticker
    d.rounded_rectangle((s(pad - 2), s(pad + 3), s(pad + pw + 4), s(pad + ph + 8)),
                        radius=s((ph + 6) / 2), fill=(0, 0, 0, 75))
    # White outer sticker halo
    d.rounded_rectangle((s(pad - 4), s(pad - 4), s(pad + pw + 4), s(pad + ph + 4)),
                        radius=s((ph + 8) / 2), fill=WHITE)
    d.rounded_rectangle((s(pad), s(pad), s(pad + pw), s(pad + ph)),
                        radius=s(ph / 2), fill=bg_color, outline=INK, width=s(3.5))
    tx = pad + pw / 2 + icon_w / 2
    ty = pad + ph / 2
    if icon == "heart":
        draw_heart(d, pad + 24, ty + 1, 8.5, WHITE)
    elif icon == "broken":
        draw_heart(d, pad + 24, ty + 1, 8.5, YELLOW)
        d.line([(s(pad + 24), s(ty - 7)), (s(pad + 21), s(ty)), (s(pad + 26), s(ty + 3)), (s(pad + 23), s(ty + 10))],
               fill=INK, width=s(2.4))
    elif icon == "star":
        draw_star(d, pad + 24, ty, 9.5, YELLOW)
    elif icon == "clock":
        d.ellipse((s(pad + 15), s(ty - 9), s(pad + 33), s(ty + 9)), fill=WHITE, outline=INK, width=s(2))
        d.line([(s(pad + 24), s(ty)), (s(pad + 24), s(ty - 5))], fill=INK, width=s(2))
        d.line([(s(pad + 24), s(ty)), (s(pad + 28), s(ty + 2))], fill=RED, width=s(2))
    d.text((s(tx), s(ty)), text, font=fnt, fill=fg_color, anchor="mm")
    rot = pill.rotate(angle_deg, resample=Image.BICUBIC, expand=True)
    if abs(scale - 1.0) > 0.02:
        nw = max(2, int(rot.width * scale))
        nh = max(2, int(rot.height * scale))
        rot = rot.resize((nw, nh), Image.BILINEAR)
    base.paste(rot, (s(cx) - rot.width // 2, s(cy) - rot.height // 2), rot)


def draw_thought_bubble(d: ImageDraw.ImageDraw, cx, cy, text, subtext=None):
    # Little trail dots from hero head up-right
    d.ellipse((s(cx - 105), s(cy + 88), s(cx - 87), s(cy + 106)), fill=WHITE, outline=INK, width=s(3))
    d.ellipse((s(cx - 80), s(cy + 56), s(cx - 52), s(cy + 84)), fill=WHITE, outline=INK, width=s(3.5))
    # Main cloud bubble
    d.ellipse((s(cx - 115), s(cy - 44), s(cx + 115), s(cy + 46)), fill=WHITE, outline=INK, width=s(4))
    if subtext:
        d.text((s(cx), s(cy - 10)), text, font=font(22), fill=INK, anchor="mm")
        d.text((s(cx), s(cy + 16)), subtext, font=font(20), fill=RED, anchor="mm")
    else:
        d.text((s(cx), s(cy)), text, font=font(23), fill=INK, anchor="mm")


def draw_lag_phone(d: ImageDraw.ImageDraw, cx, cy, t: float):
    """Tiny shaking old smartphone with red LAG warning."""
    shx = math.sin(t * 28.0) * 2.2
    x0, y0, x1, y1 = cx - 22 + shx, cy - 36, cx + 22 + shx, cy + 36
    d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), radius=s(7), fill=(36, 40, 48), outline=INK, width=s(3))
    d.rounded_rectangle((s(x0 + 4), s(y0 + 7), s(x1 - 4), s(y1 - 9)), radius=s(3),
                        fill=(245, 78, 61) if int(t * 4) % 2 == 0 else (58, 72, 92))
    # Cracked line
    d.line([(s(x0 + 10), s(y0 + 18)), (s(cx + shx), s(cy)), (s(x1 - 8), s(y1 - 18))], fill=WHITE, width=s(1.6))
    d.text((s(cx + shx), s(cy)), "LAG", font=font(12), fill=WHITE, anchor="mm")


def draw_hero(d: ImageDraw.ImageDraw, cx, feet_y, scale=1.0, pose="point_right",
              mouth_open=0.0, blink=False, tear_phase=0.0, bounce=0.0, t=0.0, squash=1.0):
    """Upgraded @zero_to_gamingpc cartoon boy with smooth arm gestures, shading & squash-stretch."""
    sc_x = scale * SS / math.sqrt(max(0.7, squash))
    sc_y = scale * SS * math.sqrt(max(0.7, squash))
    ox = cx * SS
    oy = (feet_y - bounce) * SS

    def p(x, y):
        return (ox + x * sc_x, oy + y * sc_y)

    def r(x0, y0, x1, y1):
        return (ox + x0 * sc_x, oy + y0 * sc_y, ox + x1 * sc_x, oy + y1 * sc_y)

    lw = max(2, int(4.2 * scale))
    # Ground shadow shrinks slightly when jumping
    sh_sc = max(0.65, 1.0 - bounce * 0.012)
    sy = feet_y * SS
    d.ellipse((ox - 78 * scale * SS * sh_sc, sy - 10 * scale * SS,
               ox + 78 * scale * SS * sh_sc, sy + 14 * scale * SS), fill=(0, 0, 0, 58))

    # --- Legs & sneakers ---
    for lx in (-28, 28):
        d.rectangle(r(lx - 18, -110, lx + 18, -22), fill=PANTS, outline=INK, width=lw)
        d.rounded_rectangle(r(lx - 26, -28, lx + 26, 2), radius=int(13 * scale * SS), fill=WHITE, outline=INK, width=lw)
        d.arc(r(lx - 24, -22, lx + 24, -4), start=180, end=360, fill=BLUE, width=max(2, int(4 * scale)))
        d.rectangle(r(lx - 26, -8, lx + 26, 2), fill=(215, 226, 240), outline=INK, width=max(1, int(2.5 * scale)))

    # --- Animated arms ---
    arm_w = max(4, int(28 * scale * SS))
    if pose == "point_right":
        pts_l = [p(-58, -206), p(-88, -158), p(-72, -118)]
        d.line(pts_l, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_l, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(-88, -134, -56, -102), fill=SKIN, outline=INK, width=lw)
        wg = math.sin(t * 4.5) * 10
        pts_r = [p(58, -206), p(118, -196 + wg * 0.4), p(150, -214 + wg)]
        d.line(pts_r, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_r, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(136, -230 + wg, 168, -198 + wg), fill=SKIN, outline=INK, width=lw)
    elif pose == "sad":
        # Left arm drooping, right arm holding lagging phone
        pts_l = [p(-58, -206), p(-92, -162), p(-86, -116)]
        d.line(pts_l, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_l, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(-102, -130, -70, -98), fill=SKIN, outline=INK, width=lw)
        pts_r = [p(58, -206), p(100, -182), p(118, -208)]
        d.line(pts_r, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_r, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(104, -224, 134, -194), fill=SKIN, outline=INK, width=lw)
        draw_lag_phone(d, cx + 132 * scale, (feet_y - bounce) - 224 * scale, t)
    elif pose == "cheer":
        wg = math.sin(t * 7.0) * 14
        for side in (-1, 1):
            pts = [p(side * 58, -206), p(side * 102, -236 + wg * 0.3 * side), p(side * (114 + wg * 0.3), -312)]
            d.line(pts, fill=INK, width=arm_w + lw * 2, joint="curve")
            d.line(pts, fill=BLUE, width=arm_w, joint="curve")
            hx = side * (114 + wg * 0.3)
            d.ellipse(r(hx - 17, -328, hx + 17, -294), fill=SKIN, outline=INK, width=lw)
    elif pose == "wave_up":
        pts_l = [p(-58, -206), p(-82, -160), p(-88, -124)]
        d.line(pts_l, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_l, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(-104, -138, -72, -106), fill=SKIN, outline=INK, width=lw)
        wg = math.sin(t * 6.5) * 12
        pts_r = [p(58, -206), p(96, -234), p(108 + wg, -278)]
        d.line(pts_r, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_r, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(92 + wg, -294, 124 + wg, -262), fill=SKIN, outline=INK, width=lw)

    # --- Torso: blue open hoodie with subtle shoulder highlight + white tee ---
    d.rounded_rectangle(r(-64, -228, 64, -102), radius=int(24 * scale * SS), fill=BLUE, outline=INK, width=lw)
    # Shoulder rim highlight
    d.arc(r(-60, -224, -12, -180), start=190, end=270, fill=BLUE_HI, width=max(2, int(6 * scale)))
    d.arc(r(12, -224, 60, -180), start=270, end=350, fill=BLUE_HI, width=max(2, int(6 * scale)))
    # White inner tee
    d.rectangle(r(-24, -224, 24, -104), fill=WHITE, outline=INK, width=max(1, int(3 * scale)))
    for px in (-48, 30):
        d.rounded_rectangle(r(px, -158, px + 18, -118), radius=int(5 * scale * SS), fill=DARK_BLUE, outline=INK,
                            width=max(1, int(2.6 * scale)))
    for dx in (-21, 21):
        d.line([p(dx, -222), p(dx, -184)], fill=WHITE, width=max(2, int(3 * scale)))
        d.ellipse(r(dx - 4, -186, dx + 4, -178), fill=WHITE, outline=INK, width=max(1, int(2 * scale)))

    # --- Headphones ---
    d.arc(r(-48, -252, 48, -206), start=10, end=170, fill=INK, width=max(3, int(7 * scale)))
    for hx in (-42, 42):
        d.ellipse(r(hx - 16, -236, hx + 16, -204), fill=INK)
        d.ellipse(r(hx - 11, -231, hx + 11, -209), fill=CYAN)
        d.ellipse(r(hx - 5, -226, hx + 2, -219), fill=CYAN_GLOW)

    # --- Neck, Ears & Head ---
    d.rectangle(r(-15, -248, 15, -218), fill=SKIN, outline=INK, width=lw)
    for ex in (-68, 68):
        d.ellipse(r(ex - 13, -318, ex + 13, -290), fill=SKIN, outline=INK, width=lw)
    d.ellipse(r(-68, -372, 68, -240), fill=SKIN, outline=INK, width=lw)

    # --- Hair + subtle sheen ---
    hair_pts = [
        p(-70, -312), p(-74, -352), p(-54, -384), p(-16, -396),
        p(22, -395), p(56, -382), p(74, -348), p(70, -312),
        p(52, -338), p(24, -342), p(-6, -354), p(-34, -340), p(-56, -336)
    ]
    d.polygon(hair_pts, fill=HAIR, outline=INK)
    d.line(hair_pts + [hair_pts[0]], fill=INK, width=lw)
    d.arc(r(-42, -386, 28, -352), start=200, end=330, fill=HAIR_HI, width=max(2, int(6 * scale)))

    # --- Cheeks ---
    d.ellipse(r(-52, -294, -30, -280), fill=CHEEK)
    d.ellipse(r(30, -294, 52, -280), fill=CHEEK)

    # --- Eyes ---
    for ex in (-26, 26):
        if blink:
            d.line([p(ex - 13, -310), p(ex + 13, -310)], fill=INK, width=max(2, int(4.5 * scale)))
        else:
            d.ellipse(r(ex - 15, -326, ex + 15, -294), fill=WHITE, outline=INK, width=max(2, int(3.2 * scale)))
            d.ellipse(r(ex - 7, -317, ex + 7, -303), fill=INK)
            d.ellipse(r(ex - 4, -315, ex + 1, -310), fill=WHITE)

    # --- Eyebrows ---
    if pose == "sad":
        d.line([p(-40, -330), p(-14, -340)], fill=HAIR, width=max(2, int(4.5 * scale)))
        d.line([p(40, -330), p(14, -340)], fill=HAIR, width=max(2, int(4.5 * scale)))
    elif pose == "cheer":
        d.arc(r(-40, -348, -12, -326), start=190, end=350, fill=HAIR, width=max(2, int(4.5 * scale)))
        d.arc(r(12, -348, 40, -326), start=190, end=350, fill=HAIR, width=max(2, int(4.5 * scale)))
    else:
        d.line([p(-40, -338), p(-14, -342)], fill=HAIR, width=max(2, int(4.5 * scale)))
        d.line([p(14, -342), p(40, -338)], fill=HAIR, width=max(2, int(4.5 * scale)))

    # --- Nose & lip-synced mouth ---
    d.arc(r(-6, -298, 6, -286), start=10, end=170, fill=INK, width=max(1, int(2.6 * scale)))
    open_h = 4 + 14 * mouth_open
    if pose == "sad":
        if mouth_open > 0.25:
            d.ellipse(r(-14, -276, 14, -276 + open_h * 0.9), fill=(150, 38, 36), outline=INK, width=max(1, int(3 * scale)))
        else:
            d.arc(r(-18, -274, 18, -252), start=200, end=340, fill=INK, width=max(2, int(4 * scale)))
    else:
        if mouth_open > 0.22:
            d.ellipse(r(-15, -276, 15, -276 + open_h * 1.15), fill=(155, 36, 36), outline=INK, width=max(1, int(3 * scale)))
            if mouth_open > 0.55:
                d.ellipse(r(-8, -276 + open_h * 0.65, 8, -276 + open_h * 1.1), fill=(242, 108, 108))
        else:
            d.arc(r(-19, -284, 19, -260), start=15, end=165, fill=INK, width=max(2, int(4 * scale)))

    # --- Animated teardrops ---
    if pose == "sad":
        for side, offset in ((-1, 0.0), (1, 0.45)):
            tp = (tear_phase + offset) % 1.0
            tx = side * 30
            ty = -290 + tp * 38
            d.ellipse(r(tx - 6, ty - 8, tx + 6, ty + 8), fill=(56, 189, 248), outline=INK, width=max(1, int(2 * scale)))
            d.ellipse(r(tx - 3, ty - 4, tx + 1, ty), fill=WHITE)


def draw_header(d: ImageDraw.ImageDraw, day: int, total_days: int, fund: int, goal: int,
                followers: int = 0, follower_goal: int = 1000, show_tagline=True):
    draw_outlined_text(d, (360, 52), "#GamingPCIn100Days", font(27), WHITE, stroke_w=4.5)
    draw_outlined_text(d, (360, 114), f"DAY {day}/{total_days}", font(76), YELLOW, stroke_w=7)
    bx0, by0, bx1, by1 = 56, 174, 664, 206
    d.rounded_rectangle((s(bx0), s(by0), s(bx1), s(by1)), radius=s(16), fill=WHITE, outline=INK, width=s(4))
    frac = max(0.0, min(1.0, fund / goal if goal > 0 else 0.0))
    if frac > 0.01:
        fill_x = bx0 + max(24, (bx1 - bx0) * frac)
        d.rounded_rectangle((s(bx0 + 3), s(by0 + 3), s(fill_x - 3), s(by1 - 3)), radius=s(13), fill=GREEN)
    draw_outlined_text(d, (360, 238), f"Rs {fund:,} / Rs {goal:,}", font(28), WHITE, stroke_w=4.5)
    if show_tagline:
        draw_outlined_text(d, (360, 304), "100 DIN. 1 GAMING PC.", font(39), WHITE, stroke_w=6)


def draw_subtitle(d: ImageDraw.ImageDraw, parts: list, cy_top=1085, pop=1.0):
    lines = [[]]
    for item in parts:
        txt = item["text"]
        if txt.startswith("\n"):
            lines.append([])
            txt = txt[1:]
        lines[-1].append({**item, "text": txt})

    base_sz = int(round(36 * (0.90 + 0.10 * min(1.08, pop))))
    max_w = 636.0
    fnt = font(base_sz)
    widest = 0.0
    for line_items in lines:
        sw_px = d.textlength(" ", font=fnt) / SS
        lw_px = sum(d.textlength(it["text"], font=fnt) / SS for it in line_items) + sw_px * max(0, len(line_items) - 1)
        if lw_px > widest:
            widest = lw_px
    fsize = base_sz if widest <= max_w else max(22, int(base_sz * (max_w / widest)))
    fnt = font(fsize)
    line_h = int(round(fsize * 1.56))
    start_y = cy_top + (len(lines) == 1) * 24

    for li, line_items in enumerate(lines):
        space_w = d.textlength(" ", font=fnt) / SS
        widths = [d.textlength(it["text"], font=fnt) / SS for it in line_items]
        total_w = sum(widths) + space_w * max(0, len(line_items) - 1)
        x = 360 - total_w / 2
        y = start_y + li * line_h
        for it, ww in zip(line_items, widths):
            if it.get("box"):
                pad_x, pad_y = 10, 5
                d.rounded_rectangle((s(x - pad_x), s(y - fsize * 0.56 - pad_y),
                                     s(x + ww + pad_x), s(y + fsize * 0.56 + pad_y)),
                                    radius=s(10), fill=YELLOW, outline=INK, width=s(4))
                d.text((s(x + ww / 2), s(y)), it["text"], font=fnt, fill=INK, anchor="mm")
            else:
                color = YELLOW if it.get("hl") else WHITE
                draw_outlined_text(d, (x + ww / 2, y), it["text"], fnt, color, stroke_w=max(4, int(round(fsize * 0.16))))
            x += ww + space_w


def draw_top_progress(d: ImageDraw.ImageDraw, frac: float):
    d.rectangle((0, 0, SW, s(12)), fill=(25, 25, 30))
    fw = int(SW * max(0.0, min(1.0, frac)))
    if fw > 0:
        for i in range(0, fw, s(8)):
            t = i / SW
            r = int(255 * (1 - t) + 34 * t)
            g = int(210 * (1 - t) + 197 * t)
            b = int(40 * (1 - t) + 94 * t)
            d.rectangle((i, 0, min(fw, i + s(8)), s(12)), fill=(r, g, b))


def draw_cloud(d: ImageDraw.ImageDraw, cx, cy, sc=1.0, flash=0.0):
    c = (min(255, int(CLOUD_DARK[0] + flash * 120)),
         min(255, int(CLOUD_DARK[1] + flash * 120)),
         min(255, int(CLOUD_DARK[2] + flash * 130)))
    blobs = [(-68, 12, 42), (-26, -16, 52), (30, -8, 46), (72, 16, 38), (0, 22, 48)]
    for bx, by, br in blobs:
        d.ellipse((s(cx + (bx - br) * sc - 3), s(cy + (by - br) * sc - 3),
                   s(cx + (bx + br) * sc + 3), s(cy + (by + br) * sc + 3)), fill=INK)
    for bx, by, br in blobs:
        d.ellipse((s(cx + (bx - br) * sc), s(cy + (by - br) * sc),
                   s(cx + (bx + br) * sc), s(cy + (by + br) * sc)), fill=c)


def draw_pc_jar(d: ImageDraw.ImageDraw, cx, bottom_y, fund: int):
    d.ellipse((s(cx - 72), s(bottom_y - 10), s(cx + 72), s(bottom_y + 14)), fill=(0, 0, 0, 60))
    d.rounded_rectangle((s(cx - 66), s(bottom_y - 190), s(cx + 66), s(bottom_y)),
                        radius=s(20), fill=(242, 248, 255), outline=INK, width=s(4.5))
    d.rounded_rectangle((s(cx - 52), s(bottom_y - 165), s(cx - 38), s(bottom_y - 25)),
                        radius=s(7), fill=WHITE)
    d.rounded_rectangle((s(cx - 74), s(bottom_y - 222), s(cx + 74), s(bottom_y - 186)),
                        radius=s(10), fill=RED, outline=INK, width=s(4.5))
    d.rounded_rectangle((s(cx - 52), s(bottom_y - 122), s(cx + 52), s(bottom_y - 54)),
                        radius=s(10), fill=YELLOW, outline=INK, width=s(3.5))
    d.text((s(cx), s(bottom_y - 100)), "PC FUND", font=font(20), fill=INK, anchor="mm")
    d.text((s(cx), s(bottom_y - 72)), f"Rs {fund:,}", font=font(23), fill=RED, anchor="mm")


def render_scene_frame(sid, sd, t, st, pop, mouth, blink, day, total_days, fund, goal,
                       followers, follower_goal, duration, pc_img, pc_w, pc_h, qr_img, qr_sz,
                       rain, confetti, coins, hearts, stars, ripples) -> Image.Image:
    img = Image.new("RGB", (SW, SH), CREAM)
    d = ImageDraw.Draw(img, "RGBA")

    if sid == "hook":
        # Warm cream wall + soft corner glow window feel + floor rim
        d.rectangle((0, 0, SW, SH), fill=CREAM)
        d.ellipse((s(-140), s(260), s(420), s(820)), fill=CREAM_GLOW)
        d.rectangle((0, s(805), SW, SH), fill=FLOOR_WARM)
        d.rectangle((0, s(805), SW, s(815)), fill=FLOOR_EDGE)

        # Tiny hook punch shake in first 0.28s
        shake_x = math.sin(st * 55) * 6 * max(0.0, 1.0 - st / 0.28)
        draw_header(d, day, total_days, fund, goal, followers, follower_goal, show_tagline=True)

        # Day 1->2 continuity pill (top-left lane) + alert pill (top-right lane)
        pill_sc = spring_pop(st - 0.12, 0.36)
        draw_pill(img, 168, 418 + math.sin(t * 2.8) * 5, f"{followers}/{follower_goal} FOLLOWERS",
                  BLUE, WHITE, angle_deg=-4, icon="star", font_sz=18, scale=pill_sc)
        draw_pill(img, 540 + shake_x, 422 + math.cos(t * 3.1) * 5, sd["pill"]["text"],
                  RED, WHITE, angle_deg=4, icon="heart", font_sz=21, scale=spring_pop(st - 0.04, 0.34))

        # Pulsing cyan halo ring behind glowing PC circle
        ccx, ccy, cr = 515, 760, 166
        pulse = math.sin(t * 4.2) * 8
        d.ellipse((s(ccx - cr - 18 - pulse), s(ccy - cr - 18 - pulse),
                   s(ccx + cr + 18 + pulse), s(ccy + cr + 18 + pulse)), fill=(22, 196, 245, 70))
        d.ellipse((s(ccx - cr), s(ccy - cr), s(ccx + cr), s(ccy + cr)), fill=CYAN, outline=WHITE, width=s(5))
        pc_bob = math.sin(t * 2.8) * 9
        img.paste(pc_img, (s(ccx) - pc_w // 2, s(ccy + pc_bob) - pc_h // 2), pc_img)
        draw_sparkle(d, ccx + 115, ccy + 118, 13 + 4 * math.sin(t * 5.2), WHITE)
        draw_sparkle(d, ccx - 118, ccy - 115, 11 + 3 * math.cos(t * 4.5), YELLOW)

        bounce = abs(math.sin(t * 3.2)) * 8
        draw_hero(d, 196, 965, scale=1.08, pose="point_right", mouth_open=mouth, blink=blink,
                  bounce=bounce, t=t)
        draw_subtitle(d, sd["subtitle"], cy_top=1075, pop=pop)

    elif sid == "struggle":
        # Periodic subtle lightning flash
        fl_phase = t % 3.6
        flash = 0.75 if (0.0 < fl_phase < 0.09 or 0.14 < fl_phase < 0.21) else 0.0
        sky = (min(255, int(RAIN_SKY[0] + flash * 85)),
               min(255, int(RAIN_SKY[1] + flash * 85)),
               min(255, int(RAIN_SKY[2] + flash * 95)))
        d.rectangle((0, 0, SW, SH), fill=sky)
        # Darker atmospheric top band
        d.rectangle((0, 0, SW, s(320)), fill=(RAIN_SKY_DARK[0], RAIN_SKY_DARK[1], RAIN_SKY_DARK[2], 120))
        d.rectangle((0, s(805), SW, SH), fill=FLOOR_DARK)
        d.rectangle((0, s(805), SW, s(815)), fill=(62, 42, 24))

        # Falling diagonal rain
        for rx, ry, rlen, rsp in rain:
            yy = (ry + t * rsp) % (H + 60) - 30
            xx = (rx - t * rsp * 0.22) % W
            d.line([(s(xx), s(yy)), (s(xx - rlen * 0.22), s(yy + rlen))],
                   fill=(225, 236, 250, 185), width=s(2.4))

        # Puddle ripples on floor
        for rpx, rpy, r_off in ripples:
            rp = (t * 0.95 + r_off) % 1.0
            rr = 8 + rp * 34
            alpha = int(170 * (1.0 - rp))
            d.ellipse((s(rpx - rr), s(rpy - rr * 0.32), s(rpx + rr), s(rpy + rr * 0.32)),
                      outline=(225, 238, 255, alpha), width=s(2.2))

        draw_header(d, day, total_days, fund, goal, followers, follower_goal, show_tagline=False)

        draw_cloud(d, 212 + math.sin(t * 1.6) * 8, 392 + math.cos(t * 2.1) * 4, sc=1.05, flash=flash)
        # Thought bubble connecting to relatable parent struggle
        draw_thought_bubble(d, 505, 428 + math.sin(t * 2.2) * 5, sd.get("thought", "Papa se nahi..."), "Rs 80,000?")
        draw_pill(img, 545, 545 + math.cos(t * 2.7) * 5, sd["pill"]["text"], RED, WHITE,
                  angle_deg=-5, icon="broken", font_sz=21, scale=spring_pop(st - 0.1, 0.35))

        draw_pc_jar(d, 560, 952, fund)
        shiver = math.sin(t * 22.0) * 1.4
        draw_hero(d, 200 + shiver, 965, scale=1.04, pose="sad", mouth_open=mouth, blink=blink,
                  tear_phase=t * 1.2, bounce=math.sin(t * 2.0) * 2.5, t=t)
        draw_subtitle(d, sd["subtitle"], cy_top=1075, pop=pop)

    elif sid == "hope":
        draw_sunburst_rays(d, 360, 610, SUN_A, SUN_B, 24, t * 16.0)
        # Glowing warm halo behind hero
        halo_r = 250 + math.sin(t * 4.0) * 18
        d.ellipse((s(360 - halo_r), s(650 - halo_r), s(360 + halo_r), s(650 + halo_r)), fill=(255, 244, 175, 115))
        d.rectangle((0, s(815), SW, SH), fill=FLOOR_WARM)
        d.rectangle((0, s(815), SW, s(825)), fill=FLOOR_EDGE)

        draw_outlined_text(d, (360, 128), "PAR PHIR...", font(66), WHITE, stroke_w=7)
        draw_outlined_text(d, (360, 218), "AAP SAATH HO!", font(68), GREEN, stroke_w=7)

        draw_pill(img, 148, 395 + math.sin(t * 3.1) * 7, sd.get("pill_left", "DIL SE"),
                  RED, WHITE, angle_deg=-7, icon="heart", font_sz=22, scale=spring_pop(st - 0.06, 0.35))
        draw_pill(img, 558, 392 + math.cos(t * 3.0) * 7, sd.get("pill_right", f"DAY {day} ARMY"),
                  BLUE, WHITE, angle_deg=6, icon="star", font_sz=20, scale=spring_pop(st - 0.16, 0.35))

        hop_raw = abs(math.sin(t * 4.8))
        hop = hop_raw * 22
        squash = 1.0 + (hop_raw - 0.45) * 0.08
        draw_hero(d, 360, 958, scale=1.12, pose="cheer", mouth_open=mouth, blink=blink,
                  bounce=hop, t=t, squash=squash)

        # Spinning confetti pieces
        for cx0, cy0, sz, sp, col, ang0 in confetti:
            yy = (cy0 + t * sp) % (H + 60) - 30
            xx = cx0 + math.sin(t * 2.7 + ang0) * 20
            ang = math.radians(ang0 + t * 180)
            ca, sa = math.cos(ang), math.sin(ang)
            hw, hh = sz * 0.55, sz
            pts = [
                (s(xx + (-hw * ca - (-hh) * sa)), s(yy + (-hw * sa + (-hh) * ca))),
                (s(xx + (hw * ca - (-hh) * sa)), s(yy + (hw * sa + (-hh) * ca))),
                (s(xx + (hw * ca - hh * sa)), s(yy + (hw * sa + hh * ca))),
                (s(xx + (-hw * ca - hh * sa)), s(yy + (-hw * sa + hh * ca))),
            ]
            d.polygon(pts, fill=col)

        draw_subtitle(d, sd["subtitle"], cy_top=1075, pop=pop)

    elif sid == "cta":
        draw_sunburst_rays(d, 360, 560, NAVY_A, NAVY_B, 28, t * 12.0)

        # Twinkling starfield
        for sx0, sy0, sr0, sph in stars:
            tw = 0.5 + 0.5 * math.sin(t * 4.2 + sph)
            draw_sparkle(d, sx0, sy0, sr0 * tw, WHITE)

        # Outer margin coins & hearts strictly above subtitle zone (y < 1015)
        for cx0, cy0, cr, ph in coins:
            yy = 80 + ((cy0 - t * 26) % 930)
            d.ellipse((s(cx0 - cr), s(yy - cr), s(cx0 + cr), s(yy + cr)),
                      fill=YELLOW, outline=INK, width=s(3))
            d.text((s(cx0), s(yy)), "Rs", font=font(int(cr * 0.85)), fill=INK, anchor="mm")
        for hx0, hy0, hsz, ph in hearts:
            yy = 80 + ((hy0 - t * 32) % 930)
            draw_heart(d, hx0 + math.sin(t * 2 + ph) * 5, yy, hsz, PINK)

        draw_outlined_text(d, (360, 84), "SAATH DO,", font(62), WHITE, stroke_w=7)
        draw_outlined_text(d, (360, 158), "SAPNA PURA KARO!", font(50), YELLOW, stroke_w=6)

        # Pulsing golden glow aura behind QR card
        glow_pad = 12 + math.sin(t * 4.5) * 6
        card_x0, card_y0, card_x1, card_y1 = 115, 214, 605, 732
        d.rounded_rectangle((s(card_x0 - glow_pad), s(card_y0 - glow_pad),
                             s(card_x1 + glow_pad), s(card_y1 + glow_pad)),
                            radius=s(38), fill=(255, 208, 40, 62))
        d.rounded_rectangle((s(card_x0 + 4), s(card_y0 + 8), s(card_x1 + 4), s(card_y1 + 8)),
                            radius=s(30), fill=(0, 0, 0, 115))
        d.rounded_rectangle((s(card_x0), s(card_y0), s(card_x1), s(card_y1)),
                            radius=s(30), fill=WHITE, outline=YELLOW, width=s(8))
        img.paste(qr_img, (s(360) - qr_sz // 2, s(244)))
        d.text((s(360), s(620)), "Kisi bhi UPI app se scan karo", font=font(23), fill=(40, 44, 52), anchor="mm")
        d.rounded_rectangle((s(158), s(648), s(562), s(704)), radius=s(28),
                            fill=YELLOW, outline=INK, width=s(3.5))
        d.text((s(360), s(676)), "SCAN KARO - KUCH BHI DEDO", font=font(22), fill=INK, anchor="mm")

        draw_pill(img, 108, 248 + math.sin(t * 2.8) * 5, sd.get("pill_left", "Rs 1"),
                  YELLOW, INK, angle_deg=-10, font_sz=24, scale=spring_pop(st - 0.08, 0.34))
        draw_pill(img, 612, 248 + math.cos(t * 2.8) * 5, sd.get("pill_right", "Rs 10"),
                  YELLOW, INK, angle_deg=10, font_sz=24, scale=spring_pop(st - 0.14, 0.34))

        # Mini clock badge connecting back to Day 1's 6 PM promise
        draw_pill(img, 148, 868 + math.sin(t * 2.6) * 4, "6 PM DAILY",
                  (249, 115, 22), WHITE, angle_deg=-5, icon="clock", font_sz=19, scale=spring_pop(st - 0.25, 0.35))
        draw_pill(img, 578, 868 + math.cos(t * 2.6) * 4, f"NEXT: DAY {day+1}",
                  BLUE, WHITE, angle_deg=5, icon="star", font_sz=19, scale=spring_pop(st - 0.32, 0.35))

        draw_hero(d, 360, 1020, scale=0.69, pose="wave_up", mouth_open=mouth, blink=blink,
                  bounce=abs(math.sin(t * 3.5)) * 7, t=t)
        draw_subtitle(d, sd["subtitle"], cy_top=1088, pop=pop)

    draw_top_progress(d, t / max(0.01, duration))
    return img


def render_reel(script_path: str, timings_path: str, out_mp4: str):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    day = script["day"]
    total_days = script["total_days"]
    fund = script["fund_raised"]
    goal = script["fund_goal"]
    followers = script.get("followers", 0)
    follower_goal = script.get("follower_goal", 1000)
    n_frames = timings["n_frames"]
    duration = timings["duration"]
    amps = timings["amplitude"]
    scenes_meta = timings["scenes"]
    scenes_data = script["scenes"]

    pc_img = Image.open(os.path.join(ROOT, "assets/pc_setup.png")).convert("RGBA")
    pc_w = s(295)
    pc_h = int(pc_img.height * (pc_w / pc_img.width))
    pc_img = pc_img.resize((pc_w, pc_h), Image.LANCZOS)

    qr_img = Image.open(os.path.join(ROOT, "assets/upi_qr.png")).convert("RGB")
    qr_sz = s(346)
    qr_img = qr_img.resize((qr_sz, qr_sz), Image.LANCZOS)

    rng = random.Random(42 + day)
    rain = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(18, 34), rng.uniform(620, 920)) for _ in range(74)]
    ripples = [(rng.uniform(70, W - 70), rng.uniform(845, 1020), rng.uniform(0, 1)) for _ in range(8)]
    confetti_colors = [RED, BLUE, YELLOW, GREEN, PINK, WHITE, CYAN]
    confetti = [(rng.uniform(20, W - 20), rng.uniform(-H, H), rng.uniform(9, 17),
                 rng.uniform(140, 290), rng.choice(confetti_colors), rng.uniform(0, 360)) for _ in range(54)]
    coins, hearts, stars = [], [], []
    for _ in range(12):
        side = rng.choice([-1, 1])
        coins.append((rng.uniform(32, 76) if side == -1 else rng.uniform(644, 688),
                      rng.uniform(100, 980), rng.uniform(17, 23), rng.uniform(0, 2 * math.pi)))
    for _ in range(12):
        side = rng.choice([-1, 1])
        hearts.append((rng.uniform(28, 82) if side == -1 else rng.uniform(638, 692),
                       rng.uniform(120, 980), rng.uniform(9, 13), rng.uniform(0, 2 * math.pi)))
    for _ in range(26):
        stars.append((rng.uniform(20, W - 20), rng.uniform(40, 1040),
                      rng.uniform(5, 10), rng.uniform(0, 2 * math.pi)))

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-i", timings["audio_path"],
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        "-movflags", "+faststart",
        out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    prev_frame_last = None
    prev_sc_idx = -1
    XFADE_FRAMES = 7

    try:
        for fi in range(n_frames):
            t = fi / FPS
            sc_idx = len(scenes_meta) - 1
            for i, sm in enumerate(scenes_meta):
                if sm["start"] <= t < sm["end"]:
                    sc_idx = i
                    break
            sm = scenes_meta[sc_idx]
            sd = scenes_data[sc_idx]
            st = max(0.0, t - sm["start"])
            pop = min(1.0, st / 0.24)
            pop = 1 - (1 - pop) ** 3
            mouth = amps[fi] if fi < len(amps) else 0.0
            blink = ((t % 3.1) < 0.11) and (st > 0.25)

            frame_ss = render_scene_frame(
                sd["id"], sd, t, st, pop, mouth, blink, day, total_days, fund, goal,
                followers, follower_goal, duration, pc_img, pc_w, pc_h, qr_img, qr_sz,
                rain, confetti, coins, hearts, stars, ripples
            )
            frame = frame_ss.resize((W, H), Image.LANCZOS)

            # Smooth crossfade transition between scenes
            if sc_idx != prev_sc_idx:
                trans_left = XFADE_FRAMES if prev_frame_last is not None else 0
                prev_sc_idx = sc_idx
            if trans_left > 0 and prev_frame_last is not None:
                alpha = 1.0 - (trans_left / (XFADE_FRAMES + 1))
                out = Image.blend(prev_frame_last, frame, alpha)
                trans_left -= 1
            else:
                out = frame
                prev_frame_last = frame

            proc.stdin.write(out.tobytes())
            if fi % 150 == 0:
                print(f"Rendered {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"DONE! Saved {out_mp4}")


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "src/script_day2.json")
    tp = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "output/timings_day2.json")
    op = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "output/reel_day2.mp4")
    render_reel(sp, tp, op)
