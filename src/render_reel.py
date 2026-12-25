import json
import math
import os
import random
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/antigravity/reel-bot"
W, H = 720, 1280
SS = 2  # 2x supersampling for razor-sharp anti-aliased vector art
SW, SH = W * SS, H * SS
FPS = 30

# Fonts
FONT_BOLD_PATH = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
if not os.path.exists(FONT_BOLD_PATH):
    FONT_BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

_FONT_CACHE = {}


def font(size_px: int):
    sz = int(round(size_px * SS))
    if sz not in _FONT_CACHE:
        _FONT_CACHE[sz] = ImageFont.truetype(FONT_BOLD_PATH, sz)
    return _FONT_CACHE[sz]


# Palette (matched directly from Day 1 reference frames)
CREAM = (241, 222, 192)
FLOOR_WARM = (153, 109, 59)
RAIN_SKY = (110, 125, 144)
FLOOR_DARK = (99, 68, 39)
CLOUD_DARK = (63, 75, 88)
SUN_A = (255, 212, 73)
SUN_B = (247, 183, 51)
NAVY_A = (7, 29, 50)
NAVY_B = (14, 50, 81)

YELLOW = (255, 208, 40)
CYAN = (26, 194, 245)
RED = (245, 78, 61)
GREEN = (22, 163, 74)
BLUE = (29, 109, 242)
DARK_BLUE = (18, 72, 178)
WHITE = (255, 255, 255)
INK = (18, 18, 22)
BLACK = (0, 0, 0)
PINK = (255, 105, 135)
SKIN = (216, 156, 112)
CHEEK = (237, 138, 126)
HAIR = (40, 26, 20)
PANTS = (46, 59, 78)


def s(v):
    return int(round(v * SS))


def draw_outlined_text(draw: ImageDraw.ImageDraw, pos, text: str, fnt, fill, stroke_w=5, anchor="mm", shadow=True):
    x, y = s(pos[0]), s(pos[1])
    sw = s(stroke_w)
    if shadow:
        draw.text((x + s(2), y + s(4)), text, font=fnt, fill=(0, 0, 0, 160),
                  anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0, 160))
    draw.text((x, y), text, font=fnt, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=BLACK)


def make_sunburst(cx, cy, color_a, color_b, n_rays=20) -> Image.Image:
    """Create a large overscan sunburst image ready for smooth rotation."""
    diag = int(math.hypot(SW, SH) * 1.35)
    img = Image.new("RGB", (diag, diag), color_a)
    d = ImageDraw.Draw(img)
    mid = diag // 2
    step = 2 * math.pi / n_rays
    r = diag
    for i in range(0, n_rays, 2):
        a0 = i * step
        a1 = (i + 1) * step
        pts = [
            (mid, mid),
            (mid + r * math.cos(a0), mid + r * math.sin(a0)),
            (mid + r * math.cos(a1), mid + r * math.sin(a1)),
        ]
        d.polygon(pts, fill=color_b)
    return img


def paste_rotated_sunburst(canvas: Image.Image, sb: Image.Image, cx, cy, angle_deg):
    rot = sb.rotate(angle_deg, resample=Image.BILINEAR)
    px = s(cx) - rot.width // 2
    py = s(cy) - rot.height // 2
    canvas.paste(rot, (px, py))


def draw_heart(draw: ImageDraw.ImageDraw, cx, cy, size, fill):
    x, y, r = s(cx), s(cy), s(size)
    draw.ellipse((x - r, y - r, x, y), fill=fill)
    draw.ellipse((x, y - r, x + r, y), fill=fill)
    draw.polygon([(x - r * 1.02, y - r * 0.25), (x + r * 1.02, y - r * 0.25), (x, y + r * 1.15)], fill=fill)


def draw_star(draw: ImageDraw.ImageDraw, cx, cy, r_out, fill, outline=None):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr = r_out if i % 2 == 0 else r_out * 0.44
        pts.append((s(cx + rr * math.cos(ang)), s(cy + rr * math.sin(ang))))
    draw.polygon(pts, fill=fill, outline=outline)


def draw_sparkle(draw: ImageDraw.ImageDraw, cx, cy, r, fill=WHITE):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.25
        pts.append((s(cx + rr * math.cos(ang)), s(cy + rr * math.sin(ang))))
    draw.polygon(pts, fill=fill)


def draw_pill(base: Image.Image, cx, cy, text, bg_color, fg_color=WHITE, angle_deg=0, icon=None, font_sz=24):
    """Draw a sticker-style tilted pill with white outer halo + bold black border."""
    fnt = font(font_sz)
    tmp_d = ImageDraw.Draw(base)
    bbox = tmp_d.textbbox((0, 0), text, font=fnt)
    tw = (bbox[2] - bbox[0]) / SS
    icon_w = 30 if icon else 0
    pw = int(tw + icon_w + 46)
    ph = int(font_sz + 28)
    pad = 16
    cw, ch = s(pw + pad * 2), s(ph + pad * 2)
    pill = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(pill)
    # White outer sticker halo
    d.rounded_rectangle((s(pad - 4), s(pad - 4), s(pad + pw + 4), s(pad + ph + 4)),
                        radius=s((ph + 8) / 2), fill=WHITE)
    # Black border + colored fill
    d.rounded_rectangle((s(pad), s(pad), s(pad + pw), s(pad + ph)),
                        radius=s(ph / 2), fill=bg_color, outline=INK, width=s(3.5))
    tx = pad + pw / 2 + icon_w / 2
    ty = pad + ph / 2
    if icon == "heart":
        draw_heart(d, pad + 26, ty + 1, 9, WHITE)
    elif icon == "broken":
        draw_heart(d, pad + 26, ty + 1, 9, YELLOW)
        d.line([(s(pad + 26), s(ty - 8)), (s(pad + 23), s(ty)), (s(pad + 28), s(ty + 4)), (s(pad + 25), s(ty + 11))],
               fill=INK, width=s(2.5))
    elif icon == "star":
        draw_star(d, pad + 26, ty, 10, YELLOW)
    d.text((s(tx), s(ty)), text, font=fnt, fill=fg_color, anchor="mm")
    rot = pill.rotate(angle_deg, resample=Image.BICUBIC, expand=True)
    base.paste(rot, (s(cx) - rot.width // 2, s(cy) - rot.height // 2), rot)


def draw_hero(d: ImageDraw.ImageDraw, cx, feet_y, scale=1.0, pose="point_right",
              mouth_open=0.0, blink=False, tear_phase=0.0, bounce=0.0):
    """Draw @zero_to_gamingpc's signature flat 2D vector cartoon boy."""
    sc = scale * SS
    ox = cx * SS
    oy = (feet_y - bounce) * SS

    def p(x, y):
        return (ox + x * sc, oy + y * sc)

    def r(x0, y0, x1, y1):
        return (ox + x0 * sc, oy + y0 * sc, ox + x1 * sc, oy + y1 * sc)

    lw = max(2, int(4.2 * sc / SS))
    # Shadow on ground (stays anchored at feet_y)
    sy = feet_y * SS
    d.ellipse((ox - 78 * sc, sy - 10 * sc, ox + 78 * sc, sy + 14 * sc), fill=(0, 0, 0, 50))

    # --- Legs & sneakers ---
    for lx in (-28, 28):
        d.rectangle(r(lx - 18, -110, lx + 18, -22), fill=PANTS, outline=INK, width=lw)
        # Sneaker
        d.rounded_rectangle(r(lx - 26, -28, lx + 26, 2), radius=int(13 * sc), fill=WHITE, outline=INK, width=lw)
        d.arc(r(lx - 24, -22, lx + 24, -4), start=180, end=360, fill=BLUE, width=max(2, int(4 * sc / SS)))
        d.rectangle(r(lx - 26, -8, lx + 26, 2), fill=(215, 226, 240), outline=INK, width=max(1, int(2.5 * sc / SS)))

    # --- Arms (behind/beside torso depending on pose) ---
    arm_w = max(4, int(28 * sc))
    if pose == "point_right":
        # Left arm resting curved at hip
        pts_l = [p(-58, -206), p(-88, -158), p(-72, -118)]
        d.line(pts_l, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_l, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(-88, -134, -56, -102), fill=SKIN, outline=INK, width=lw)
        # Right arm pointing cheerfully toward PC
        pts_r = [p(58, -206), p(118, -196), p(150, -214)]
        d.line(pts_r, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_r, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(136, -230, 168, -198), fill=SKIN, outline=INK, width=lw)
    elif pose == "sad":
        # Both arms drooping slightly down and out
        for side in (-1, 1):
            pts = [p(side * 58, -206), p(side * 92, -162), p(side * 86, -116)]
            d.line(pts, fill=INK, width=arm_w + lw * 2, joint="curve")
            d.line(pts, fill=BLUE, width=arm_w, joint="curve")
            d.ellipse(r(side * 86 - 16, -130, side * 86 + 16, -98), fill=SKIN, outline=INK, width=lw)
    elif pose == "cheer":
        # Arms raised high in celebratory V!
        for side in (-1, 1):
            pts = [p(side * 58, -206), p(side * 102, -236), p(side * 116, -310)]
            d.line(pts, fill=INK, width=arm_w + lw * 2, joint="curve")
            d.line(pts, fill=BLUE, width=arm_w, joint="curve")
            d.ellipse(r(side * 116 - 17, -326, side * 116 + 17, -292), fill=SKIN, outline=INK, width=lw)
    elif pose == "wave_up":
        # Left arm relaxed, right arm pointing up toward QR card
        pts_l = [p(-58, -206), p(-82, -160), p(-88, -124)]
        d.line(pts_l, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_l, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(-104, -138, -72, -106), fill=SKIN, outline=INK, width=lw)
        pts_r = [p(58, -206), p(96, -234), p(108, -278)]
        d.line(pts_r, fill=INK, width=arm_w + lw * 2, joint="curve")
        d.line(pts_r, fill=BLUE, width=arm_w, joint="curve")
        d.ellipse(r(92, -294, 124, -262), fill=SKIN, outline=INK, width=lw)

    # --- Torso: blue open hoodie over white tee ---
    d.rounded_rectangle(r(-64, -228, 64, -102), radius=int(24 * sc), fill=BLUE, outline=INK, width=lw)
    # White inner tee
    d.rectangle(r(-24, -224, 24, -104), fill=WHITE, outline=INK, width=max(1, int(3 * sc / SS)))
    # Front hoodie pockets
    for px in (-48, 30):
        d.rounded_rectangle(r(px, -158, px + 18, -118), radius=int(5 * sc), fill=DARK_BLUE, outline=INK,
                            width=max(1, int(2.6 * sc / SS)))
    # Hoodie drawstrings
    for dx in (-21, 21):
        d.line([p(dx, -222), p(dx, -184)], fill=WHITE, width=max(2, int(3 * sc / SS)))
        d.ellipse(r(dx - 4, -186, dx + 4, -178), fill=WHITE, outline=INK, width=max(1, int(2 * sc / SS)))

    # --- Headphones resting on shoulders ---
    d.arc(r(-48, -252, 48, -206), start=10, end=170, fill=INK, width=max(3, int(7 * sc / SS)))
    for hx in (-42, 42):
        d.ellipse(r(hx - 16, -236, hx + 16, -204), fill=INK)
        d.ellipse(r(hx - 11, -231, hx + 11, -209), fill=CYAN)

    # --- Neck ---
    d.rectangle(r(-15, -248, 15, -218), fill=SKIN, outline=INK, width=lw)

    # --- Ears ---
    for ex in (-68, 68):
        d.ellipse(r(ex - 13, -318, ex + 13, -290), fill=SKIN, outline=INK, width=lw)

    # --- Head ---
    d.ellipse(r(-68, -372, 68, -240), fill=SKIN, outline=INK, width=lw)

    # --- Short dark hair ---
    hair_pts = [
        p(-70, -312), p(-74, -352), p(-54, -384), p(-16, -396),
        p(22, -395), p(56, -382), p(74, -348), p(70, -312),
        p(52, -338), p(24, -342), p(-6, -354), p(-34, -340), p(-56, -336)
    ]
    d.polygon(hair_pts, fill=HAIR, outline=INK)
    d.line(hair_pts + [hair_pts[0]], fill=INK, width=lw)

    # --- Rosy cheeks ---
    d.ellipse(r(-52, -294, -30, -280), fill=CHEEK)
    d.ellipse(r(30, -294, 52, -280), fill=CHEEK)

    # --- Eyes (with blink) ---
    for ex in (-26, 26):
        if blink:
            d.line([p(ex - 13, -310), p(ex + 13, -310)], fill=INK, width=max(2, int(4.5 * sc / SS)))
        else:
            d.ellipse(r(ex - 15, -326, ex + 15, -294), fill=WHITE, outline=INK, width=max(2, int(3.2 * sc / SS)))
            d.ellipse(r(ex - 7, -317, ex + 7, -303), fill=INK)
            d.ellipse(r(ex - 4, -315, ex + 1, -310), fill=WHITE)

    # --- Eyebrows ---
    if pose == "sad":
        d.line([p(-40, -330), p(-14, -340)], fill=HAIR, width=max(2, int(4.5 * sc / SS)))
        d.line([p(40, -330), p(14, -340)], fill=HAIR, width=max(2, int(4.5 * sc / SS)))
    elif pose == "cheer":
        d.arc(r(-40, -348, -12, -326), start=190, end=350, fill=HAIR, width=max(2, int(4.5 * sc / SS)))
        d.arc(r(12, -348, 40, -326), start=190, end=350, fill=HAIR, width=max(2, int(4.5 * sc / SS)))
    else:
        d.line([p(-40, -338), p(-14, -342)], fill=HAIR, width=max(2, int(4.5 * sc / SS)))
        d.line([p(14, -342), p(40, -338)], fill=HAIR, width=max(2, int(4.5 * sc / SS)))

    # --- Nose ---
    d.arc(r(-6, -298, 6, -286), start=10, end=170, fill=INK, width=max(1, int(2.6 * sc / SS)))

    # --- Animated lip-sync mouth ---
    open_h = 4 + 14 * mouth_open
    if pose == "sad":
        if mouth_open > 0.25:
            d.ellipse(r(-14, -276, 14, -276 + open_h * 0.9), fill=(150, 38, 36), outline=INK, width=max(1, int(3 * sc / SS)))
        else:
            d.arc(r(-18, -274, 18, -252), start=200, end=340, fill=INK, width=max(2, int(4 * sc / SS)))
    else:
        if mouth_open > 0.22:
            d.ellipse(r(-15, -276, 15, -276 + open_h * 1.15), fill=(155, 36, 36), outline=INK, width=max(1, int(3 * sc / SS)))
            # Cute teeth/tongue hint when wide open
            if mouth_open > 0.55:
                d.ellipse(r(-8, -276 + open_h * 0.65, 8, -276 + open_h * 1.1), fill=(242, 108, 108))
        else:
            d.arc(r(-19, -284, 19, -260), start=15, end=165, fill=INK, width=max(2, int(4 * sc / SS)))

    # --- Rolling teardrops in sad pose ---
    if pose == "sad":
        for side, offset in ((-1, 0.0), (1, 0.45)):
            tp = (tear_phase + offset) % 1.0
            tx = side * 30
            ty = -290 + tp * 34
            d.ellipse(r(tx - 6, ty - 8, tx + 6, ty + 8), fill=(56, 189, 248), outline=INK, width=max(1, int(2 * sc / SS)))
            d.ellipse(r(tx - 3, ty - 4, tx + 1, ty), fill=WHITE)


def draw_header(d: ImageDraw.ImageDraw, day: int, total_days: int, fund: int, goal: int, show_tagline=True):
    draw_outlined_text(d, (360, 52), "#GamingPCIn100Days", font(27), WHITE, stroke_w=4.5)
    draw_outlined_text(d, (360, 114), f"DAY {day}/{total_days}", font(76), YELLOW, stroke_w=7)
    # Progress bar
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
    """Render centered Hinglish subtitle with white/yellow keywords + optional box, auto-fitted inside safe margins."""
    lines = [[]]
    for item in parts:
        txt = item["text"]
        if txt.startswith("\n"):
            lines.append([])
            txt = txt[1:]
        lines[-1].append({**item, "text": txt})

    base_sz = int(round(36 * (0.88 + 0.12 * pop)))
    max_w = 640.0
    # Compute widest line at base_sz and shrink cleanly if needed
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
        # Smooth yellow → green progress bar
        for i in range(0, fw, s(8)):
            t = i / SW
            r = int(255 * (1 - t) + 34 * t)
            g = int(210 * (1 - t) + 197 * t)
            b = int(40 * (1 - t) + 94 * t)
            d.rectangle((i, 0, min(fw, i + s(8)), s(12)), fill=(r, g, b))


def draw_cloud(d: ImageDraw.ImageDraw, cx, cy, sc=1.0):
    c = CLOUD_DARK
    blobs = [(-68, 12, 42), (-26, -16, 52), (30, -8, 46), (72, 16, 38), (0, 22, 48)]
    for bx, by, br in blobs:
        d.ellipse((s(cx + (bx - br) * sc - 3), s(cy + (by - br) * sc - 3),
                   s(cx + (bx + br) * sc + 3), s(cy + (by + br) * sc + 3)), fill=INK)
    for bx, by, br in blobs:
        d.ellipse((s(cx + (bx - br) * sc), s(cy + (by - br) * sc),
                   s(cx + (bx + br) * sc), s(cy + (by + br) * sc)), fill=c)


def draw_pc_jar(d: ImageDraw.ImageDraw, cx, bottom_y, fund: int):
    # Shadow
    d.ellipse((s(cx - 72), s(bottom_y - 10), s(cx + 72), s(bottom_y + 14)), fill=(0, 0, 0, 55))
    # Jar body
    d.rounded_rectangle((s(cx - 66), s(bottom_y - 190), s(cx + 66), s(bottom_y)),
                        radius=s(20), fill=(242, 248, 255), outline=INK, width=s(4.5))
    # Subtle glass shine
    d.rounded_rectangle((s(cx - 52), s(bottom_y - 165), s(cx - 38), s(bottom_y - 25)),
                        radius=s(7), fill=WHITE)
    # Red lid
    d.rounded_rectangle((s(cx - 74), s(bottom_y - 222), s(cx + 74), s(bottom_y - 186)),
                        radius=s(10), fill=RED, outline=INK, width=s(4.5))
    # Yellow label
    d.rounded_rectangle((s(cx - 52), s(bottom_y - 122), s(cx + 52), s(bottom_y - 54)),
                        radius=s(10), fill=YELLOW, outline=INK, width=s(3.5))
    d.text((s(cx), s(bottom_y - 100)), "PC FUND", font=font(20), fill=INK, anchor="mm")
    d.text((s(cx), s(bottom_y - 72)), f"Rs {fund:,}", font=font(23), fill=RED, anchor="mm")


def draw_sunburst_rays(d: ImageDraw.ImageDraw, cx, cy, color_a, color_b, n_rays, angle_deg):
    d.rectangle((0, 0, SW, SH), fill=color_a)
    r = math.hypot(SW, SH) * 1.1
    ox, oy = s(cx), s(cy)
    step = 2 * math.pi / n_rays
    base = math.radians(angle_deg)
    for i in range(0, n_rays, 2):
        a0 = base + i * step
        a1 = base + (i + 1) * step
        d.polygon([(ox, oy), (ox + r * math.cos(a0), oy + r * math.sin(a0)),
                   (ox + r * math.cos(a1), oy + r * math.sin(a1))], fill=color_b)


def render_reel(script_path: str, timings_path: str, out_mp4: str):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    day = script["day"]
    total_days = script["total_days"]
    fund = script["fund_raised"]
    goal = script["fund_goal"]
    n_frames = timings["n_frames"]
    duration = timings["duration"]
    amps = timings["amplitude"]
    scenes_meta = timings["scenes"]
    scenes_data = script["scenes"]

    # Load assets
    pc_img = Image.open(os.path.join(ROOT, "assets/pc_setup.png")).convert("RGBA")
    pc_w = s(295)
    pc_h = int(pc_img.height * (pc_w / pc_img.width))
    pc_img = pc_img.resize((pc_w, pc_h), Image.LANCZOS)

    qr_img = Image.open(os.path.join(ROOT, "assets/upi_qr.png")).convert("RGB")
    qr_sz = s(346)
    qr_img = qr_img.resize((qr_sz, qr_sz), Image.LANCZOS)

    # Pre-seed particles
    rng = random.Random(42 + day)
    rain = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(18, 34), rng.uniform(620, 920)) for _ in range(72)]
    confetti_colors = [RED, BLUE, YELLOW, GREEN, PINK, WHITE, CYAN]
    confetti = [(rng.uniform(20, W - 20), rng.uniform(-H, H), rng.uniform(9, 17),
                 rng.uniform(140, 290), rng.choice(confetti_colors), rng.uniform(0, 360)) for _ in range(52)]
    # Coins & hearts strictly in outer margins AND above subtitle zone (y < 1015)
    coins = []
    for _ in range(12):
        side = rng.choice([-1, 1])
        cx = rng.uniform(32, 78) if side == -1 else rng.uniform(642, 688)
        coins.append((cx, rng.uniform(100, 980), rng.uniform(18, 24), rng.uniform(0, 2 * math.pi)))
    hearts = []
    for _ in range(12):
        side = rng.choice([-1, 1])
        hx = rng.uniform(30, 82) if side == -1 else rng.uniform(638, 690)
        hearts.append((hx, rng.uniform(120, 980), rng.uniform(9, 13), rng.uniform(0, 2 * math.pi)))

    # Stream raw RGB24 frames straight to ffmpeg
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
            pop = min(1.0, st / 0.22)
            pop = 1 - (1 - pop) ** 3

            mouth = amps[fi] if fi < len(amps) else 0.0
            blink = ((t % 3.1) < 0.11) and (st > 0.25)

            img = Image.new("RGB", (SW, SH), CREAM)
            d = ImageDraw.Draw(img, "RGBA")

            sid = sd["id"]
            if sid == "hook":
                d.rectangle((0, s(805), SW, SH), fill=FLOOR_WARM)
                draw_header(d, day, total_days, fund, goal, show_tagline=True)

                pill_bob = math.sin(t * 3.0) * 6
                draw_pill(img, 540, 432 + pill_bob, sd["pill"]["text"], RED, WHITE, angle_deg=-5, icon="heart")

                ccx, ccy, cr = 515, 760, 168
                d.ellipse((s(ccx - cr), s(ccy - cr), s(ccx + cr), s(ccy + cr)), fill=CYAN)
                pc_bob = math.sin(t * 2.8) * 8
                img.paste(pc_img, (s(ccx) - pc_w // 2, s(ccy + pc_bob) - pc_h // 2), pc_img)
                draw_sparkle(d, ccx + 115, ccy + 118, 13 + 3 * math.sin(t * 5), WHITE)
                draw_sparkle(d, ccx - 118, ccy - 115, 11 + 2 * math.cos(t * 4.2), YELLOW)

                bounce = abs(math.sin(t * 3.2)) * 8
                draw_hero(d, 200, 965, scale=1.08, pose="point_right", mouth_open=mouth, blink=blink, bounce=bounce)

                draw_subtitle(d, sd["subtitle"], cy_top=1075, pop=pop)

            elif sid == "struggle":
                d.rectangle((0, 0, SW, SH), fill=RAIN_SKY)
                d.rectangle((0, s(805), SW, SH), fill=FLOOR_DARK)

                for rx, ry, rlen, rsp in rain:
                    yy = (ry + t * rsp) % (H + 60) - 30
                    xx = (rx - t * rsp * 0.22) % W
                    d.line([(s(xx), s(yy)), (s(xx - rlen * 0.22), s(yy + rlen))],
                           fill=(220, 232, 245, 175), width=s(2.4))

                draw_header(d, day, total_days, fund, goal, show_tagline=False)
                draw_cloud(d, 215 + math.sin(t * 1.6) * 8, 425 + math.cos(t * 2.1) * 4, sc=1.05)
                draw_pill(img, 540, 495 + math.sin(t * 2.6) * 6, sd["pill"]["text"], RED, WHITE,
                          angle_deg=-5, icon="broken")
                draw_pc_jar(d, 558, 952, fund)
                draw_hero(d, 215, 965, scale=1.05, pose="sad", mouth_open=mouth, blink=blink,
                          tear_phase=t * 1.15, bounce=math.sin(t * 2.0) * 3)
                draw_subtitle(d, sd["subtitle"], cy_top=1075, pop=pop)

            elif sid == "hope":
                draw_sunburst_rays(d, 360, 610, SUN_A, SUN_B, 24, t * 14.0)
                d.rectangle((0, s(815), SW, SH), fill=FLOOR_WARM)

                draw_outlined_text(d, (360, 128), "PAR PHIR...", font(66), WHITE, stroke_w=7)
                draw_outlined_text(d, (360, 218), "AAP SAATH HO!", font(68), GREEN, stroke_w=7)

                draw_pill(img, 148, 395 + math.sin(t * 3.1) * 7, "DIL SE", RED, WHITE, angle_deg=-7, icon="heart")
                draw_pill(img, 572, 392 + math.cos(t * 3.0) * 7, f"DAY {day}", BLUE, WHITE, angle_deg=6, icon="star")

                hop = abs(math.sin(t * 4.5)) * 18
                draw_hero(d, 360, 958, scale=1.12, pose="cheer", mouth_open=mouth, blink=blink, bounce=hop)

                for cx0, cy0, sz, sp, col, ang0 in confetti:
                    yy = (cy0 + t * sp) % (H + 60) - 30
                    xx = cx0 + math.sin(t * 2.5 + ang0) * 18
                    w_c = sz * 0.52
                    d.rectangle((s(xx - w_c), s(yy - sz), s(xx + w_c), s(yy + sz)), fill=col)

                draw_subtitle(d, sd["subtitle"], cy_top=1075, pop=pop)

            elif sid == "cta":
                draw_sunburst_rays(d, 360, 560, NAVY_A, NAVY_B, 28, t * 11.0)

                for cx0, cy0, cr, ph in coins:
                    yy = 80 + ((cy0 - t * 26) % 930)
                    d.ellipse((s(cx0 - cr), s(yy - cr), s(cx0 + cr), s(yy + cr)),
                              fill=YELLOW, outline=INK, width=s(3))
                    d.text((s(cx0), s(yy)), "Rs", font=font(int(cr * 0.85)), fill=INK, anchor="mm")
                for hx0, hy0, hsz, ph in hearts:
                    yy = 80 + ((hy0 - t * 32) % 930)
                    draw_heart(d, hx0 + math.sin(t * 2 + ph) * 5, yy, hsz, PINK)

                draw_outlined_text(d, (360, 86), "SAATH DO,", font(64), WHITE, stroke_w=7)
                draw_outlined_text(d, (360, 162), "SAPNA PURA KARO!", font(50), YELLOW, stroke_w=6)

                card_x0, card_y0, card_x1, card_y1 = 115, 218, 605, 738
                d.rounded_rectangle((s(card_x0 + 4), s(card_y0 + 8), s(card_x1 + 4), s(card_y1 + 8)),
                                    radius=s(30), fill=(0, 0, 0, 110))
                d.rounded_rectangle((s(card_x0), s(card_y0), s(card_x1), s(card_y1)),
                                    radius=s(30), fill=WHITE, outline=YELLOW, width=s(8))
                img.paste(qr_img, (s(360) - qr_sz // 2, s(248)))
                d.text((s(360), s(624)), "Kisi bhi UPI app se scan karo", font=font(23), fill=(40, 44, 52), anchor="mm")
                d.rounded_rectangle((s(158), s(652), s(562), s(708)), radius=s(28),
                                    fill=YELLOW, outline=INK, width=s(3.5))
                d.text((s(360), s(680)), "SCAN KARO - KUCH BHI DEDO", font=font(22), fill=INK, anchor="mm")

                draw_pill(img, 108, 250 + math.sin(t * 2.8) * 5, sd.get("pill_left", "Rs 1"),
                          YELLOW, INK, angle_deg=-10, font_sz=24)
                draw_pill(img, 612, 250 + math.cos(t * 2.8) * 5, sd.get("pill_right", "Rs 10"),
                          YELLOW, INK, angle_deg=10, font_sz=24)

                draw_hero(d, 360, 1020, scale=0.69, pose="wave_up", mouth_open=mouth, blink=blink,
                          bounce=abs(math.sin(t * 3.5)) * 7)

                draw_subtitle(d, sd["subtitle"], cy_top=1088, pop=pop)

            # Top playback progress bar
            draw_top_progress(d, t / max(0.01, duration))

            # Subtle pop fade-in on very first frames of each scene
            out_frame = img.resize((W, H), Image.LANCZOS)
            proc.stdin.write(out_frame.tobytes())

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
