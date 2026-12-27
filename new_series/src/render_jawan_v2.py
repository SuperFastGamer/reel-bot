import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
ROOT = "/home/antigravity/reel-bot"
FONTS_DIR = os.path.join(ROOT, "assets/fonts")

INK = (10, 14, 20)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (250, 204, 21)
AMBER = (245, 158, 11)
ORANGE = (251, 146, 60)
ORANGE_RED = (255, 86, 48)
RED = (220, 38, 38)
GREEN_MIL = (92, 108, 60)
GREEN_DARK = (58, 70, 38)
GREEN_LIGHT = (132, 152, 92)
BRASS = (232, 186, 78)
BRASS_HI = (255, 232, 150)
SKIN = (214, 162, 122)
SKIN_DARK = (176, 124, 86)
STEEL = (56, 64, 78)
STEEL_LIGHT = (116, 128, 146)
CYAN_HOLO = (56, 224, 255)
SAFFRON = (255, 153, 51)
INDIA_GREEN = (19, 136, 8)
SIGN_GREEN = (20, 104, 54)

_FC = {}


def get_font(kind: str, size: int):
    k = (kind, max(8, int(size)))
    if k not in _FC:
        if kind == "archivo":
            f = ImageFont.truetype(os.path.join(FONTS_DIR, "ArchivoBlack-Regular.ttf"), k[1])
        else:
            f = ImageFont.truetype(os.path.join(FONTS_DIR, "PlusJakartaSans.ttf"), k[1])
            try:
                f.set_variation_by_name("Bold")
            except Exception:
                pass
        _FC[k] = f
    return _FC[k]


def ease_out_back(t: float, dur: float = 0.30) -> float:
    if t <= 0:
        return 0.0
    if t >= dur:
        return 1.0
    x = t / dur
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * ((x - 1) ** 3) + c1 * ((x - 1) ** 2)


def ease_out_cubic(t: float, dur: float = 0.45) -> float:
    x = max(0.0, min(1.0, t / max(0.01, dur)))
    return 1.0 - (1.0 - x) ** 3


def draw_text(d, x, y, txt: str, size: int, fill=WHITE, kind="archivo", anchor="mm",
              stroke_w=0, stroke_fill=BLACK, shadow=False):
    f = get_font(kind, size)
    if shadow:
        off = max(3, int(size * 0.07))
        d.text((x + off, y + off), txt, font=f, fill=(0, 0, 0, 180), anchor=anchor,
               stroke_width=stroke_w, stroke_fill=(0, 0, 0, 180))
    d.text((x, y), txt, font=f, fill=fill, anchor=anchor, stroke_width=stroke_w, stroke_fill=stroke_fill)


# ---------------- 3D-Shaded Vector Icons ----------------
def draw_soldier_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT, outline=INK, lw=2):
    s = sc
    d.ellipse((cx - 10 * s, cy - 22 * s, cx + 10 * s, cy - 6 * s), fill=fill, outline=outline, width=lw)
    d.rounded_rectangle((cx - 9 * s, cy - 6 * s, cx + 9 * s, cy + 12 * s), radius=int(3 * s),
                        fill=fill, outline=outline, width=lw)
    d.line([(cx - 4 * s, cy + 12 * s), (cx - 4 * s, cy + 22 * s)], fill=fill, width=max(2, int(4 * s)))
    d.line([(cx + 4 * s, cy + 12 * s), (cx + 4 * s, cy + 22 * s)], fill=fill, width=max(2, int(4 * s)))


def draw_tank_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT, outline=INK):
    s = sc
    d.line([(cx + 6 * s, cy - 6 * s), (cx + 28 * s, cy - 9 * s)], fill=outline, width=max(2, int(6 * s)))
    d.line([(cx + 6 * s, cy - 6 * s), (cx + 28 * s, cy - 9 * s)], fill=fill, width=max(1, int(3.5 * s)))
    d.rounded_rectangle((cx - 13 * s, cy - 13 * s, cx + 11 * s, cy - 1 * s), radius=int(4 * s),
                        fill=fill, outline=outline, width=max(1, int(2 * s)))
    d.rounded_rectangle((cx - 24 * s, cy - 2 * s, cx + 22 * s, cy + 10 * s), radius=int(5 * s),
                        fill=fill, outline=outline, width=max(1, int(2 * s)))
    for wx in (-15, -5, 5, 15):
        d.ellipse((cx + (wx - 3.5) * s, cy + 7 * s, cx + (wx + 3.5) * s, cy + 14 * s), fill=outline)


def draw_heli_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT, outline=INK, rotor_phase=0.0):
    s = sc
    rw = 28 * s * (0.45 + 0.55 * abs(math.cos(rotor_phase)))
    d.line([(cx, cy - 14 * s), (cx, cy - 7 * s)], fill=outline, width=max(1, int(3 * s)))
    d.line([(cx - rw, cy - 14 * s), (cx + rw, cy - 14 * s)], fill=outline, width=max(2, int(4 * s)))
    d.line([(cx - 10 * s, cy), (cx - 28 * s, cy - 4 * s)], fill=fill, width=max(2, int(5 * s)))
    d.line([(cx - 28 * s, cy - 10 * s), (cx - 28 * s, cy + 2 * s)], fill=outline, width=max(1, int(3 * s)))
    d.ellipse((cx - 14 * s, cy - 9 * s, cx + 18 * s, cy + 9 * s), fill=fill, outline=outline, width=max(1, int(2 * s)))
    d.line([(cx - 10 * s, cy + 13 * s), (cx + 14 * s, cy + 13 * s)], fill=outline, width=max(1, int(3 * s)))


# ---------------- Atmospheric Skies & Bridge Parallax ----------------
def make_gradient_sky(top_col, mid_col, hor_col, sun_glow=True, hor_y=920):
    img = Image.new("RGB", (W, H), hor_col)
    dr = ImageDraw.Draw(img, "RGBA")
    for y in range(hor_y):
        p = y / max(1, hor_y - 1)
        if p < 0.58:
            q = p / 0.58
            c = tuple(int(top_col[i] + (mid_col[i] - top_col[i]) * q) for i in range(3))
        else:
            q = (p - 0.58) / 0.42
            c = tuple(int(mid_col[i] + (hor_col[i] - mid_col[i]) * q) for i in range(3))
        dr.line([(0, y), (W, y)], fill=c)
    if sun_glow:
        for r in range(420, 40, -35):
            a = int(18 * (1.0 - r / 440.0))
            dr.ellipse((540 - r, hor_y - 40 - r * 0.72, 540 + r, hor_y - 40 + r * 0.72),
                       fill=(255, 198, 118, a))
    return img


def draw_sea_link(d, t: float, hor_y=920, zoom=1.0, pan_x=0.0, fog_a=28, show_mumbai_gantry=False):
    # Sea below horizon with golden sunset reflections
    d.rectangle((0, hor_y, W, H), fill=(24, 34, 52))
    for wy in range(hor_y, 1280, 16):
        sh = math.sin(t * 2.1 + wy * 0.08) * 32 + pan_x * 0.15
        al = max(14, 78 - (wy - hor_y) // 5)
        d.line([(0, wy), (W, wy)], fill=(255, 188, 108, al), width=3)
        d.ellipse((540 - 220 + sh, wy - 3, 540 + 220 + sh, wy + 5), fill=(255, 170, 92, al // 2))

    # Distant Mumbai Skyline parallax silhouettes
    spx = pan_x * 0.22
    bldgs = [(0, 795, 58), (58, 760, 44), (102, 815, 52), (154, 745, 58), (212, 800, 42),
             (795, 815, 48), (843, 758, 56), (899, 796, 46), (945, 740, 64), (1009, 785, 75)]
    for bx, by, bw in bldgs:
        xx = bx + spx
        d.rectangle((xx, by, xx + bw, hor_y + 10), fill=(26, 26, 42))
        for wy in range(by + 16, hor_y - 12, 22):
            for wx in range(int(xx) + 8, int(xx + bw) - 8, 14):
                if (wx * 7 + wy * 3) % 5 == 0:
                    d.rectangle((wx, wy, wx + 5, wy + 8), fill=(255, 220, 140, 150))

    # Twin Pylons & golden cables
    cx_p = 540 + pan_x * 0.35
    l_base, r_base = cx_p - int(255 * zoom), cx_p + int(255 * zoom)
    l_top, r_top = cx_p - int(66 * zoom), cx_p + int(66 * zoom)
    top_y = int(hor_y - 690 * zoom)
    deck_y = int(hor_y + 115)
    for i in range(13):
        cy_a = top_y + 70 + i * int(34 * zoom)
        d.line([(l_top + 6, cy_a), (cx_p - 110 - i * 46 * zoom, deck_y + 20)], fill=(242, 198, 142, 160), width=2)
        d.line([(r_top - 6, cy_a), (cx_p + 110 + i * 46 * zoom, deck_y + 20)], fill=(242, 198, 142, 160), width=2)
    for pts, side_hi in [([(l_base - 38, deck_y), (l_base + 14, deck_y), (l_top + 18, top_y), (l_top - 18, top_y)], (l_base + 12, l_top + 16)),
                         ([(r_base - 14, deck_y), (r_base + 38, deck_y), (r_top + 18, top_y), (r_top - 18, top_y)], (r_base - 12, r_top - 16))]:
        d.polygon(pts, fill=(60, 64, 78), outline=INK)
        d.line([(side_hi[0], deck_y), (side_hi[1], top_y)], fill=(128, 114, 122), width=5)
    for fy in (0.28, 0.48):
        yy = int(top_y + (deck_y - top_y) * fy)
        hw = int(66 + (255 - 66) * fy)
        d.rectangle((cx_p - hw + 4, yy, cx_p + hw - 4, yy + 22), fill=(60, 64, 78), outline=INK, width=2)

    # Perspective road deck
    cx_r = 540 + pan_x * 0.55
    d.polygon([(cx_r - 235, deck_y), (cx_r + 235, deck_y), (W + 240, H), (-240, H)], fill=(42, 46, 54))
    # Subtle warm sunset road reflection sheen
    d.polygon([(cx_r - 80, deck_y), (cx_r + 80, deck_y), (cx_r + 260, H), (cx_r - 260, H)], fill=(255, 178, 102, 22))
    # Barriers
    d.polygon([(cx_r - 252, deck_y), (cx_r - 234, deck_y), (-200, H), (-250, H)], fill=(96, 102, 112))
    d.polygon([(cx_r + 234, deck_y), (cx_r + 252, deck_y), (W + 250, H), (W + 200, H)], fill=(96, 102, 112))
    # Double yellow center line
    d.polygon([(cx_r - 7, deck_y), (cx_r - 2, deck_y), (cx_r - 30, H), (cx_r - 48, H)], fill=YELLOW)
    d.polygon([(cx_r + 2, deck_y), (cx_r + 7, deck_y), (cx_r + 48, H), (cx_r + 30, H)], fill=YELLOW)
    # Dashed white lane lines
    for side in (-1, 1):
        for seg in range(5):
            p0, p1 = seg * 0.21, seg * 0.21 + 0.11
            y0 = int(deck_y + (H - deck_y) * (p0 ** 1.55))
            y1 = int(deck_y + (H - deck_y) * (p1 ** 1.55))
            x0 = int(cx_r + side * (110 + 365 * (p0 ** 1.4)))
            x1 = int(cx_r + side * (110 + 365 * (p1 ** 1.4)))
            d.line([(x0, y0), (x1, y1)], fill=(235, 236, 242, 195), width=max(2, int(4 + 9 * p1)))

    # Warm glowing streetlamps
    for side in (-1, 1):
        for k in range(4):
            p = 0.08 + k * 0.24
            ly_base = int(deck_y + (H - deck_y) * (p ** 1.4))
            lx = int(cx_r + side * (232 + 315 * (p ** 1.3)))
            lh = int(42 + 125 * p)
            d.line([(lx, ly_base), (lx, ly_base - lh)], fill=(36, 40, 50), width=max(2, int(3 + 4 * p)))
            gr = int(16 + 26 * p)
            d.ellipse((lx - gr, ly_base - lh - gr, lx + gr, ly_base - lh + gr), fill=(255, 214, 130, 92))
            d.ellipse((lx - 5, ly_base - lh - 5, lx + 5, ly_base - lh + 5), fill=(255, 250, 214))

    if show_mumbai_gantry:
        # Giant Overhead Green Highway Sign: "MUMBAI — NEXT EXIT"
        gy = 610
        d.line([(105, gy + 56), (105, 1180)], fill=STEEL_LIGHT, width=14)
        d.line([(975, gy + 56), (975, 1180)], fill=STEEL_LIGHT, width=14)
        d.rounded_rectangle((112, gy - 72, 968, gy + 66), radius=18, fill=SIGN_GREEN, outline=WHITE, width=7)
        draw_text(d, 540, gy - 22, "MUMBAI", 66, WHITE, kind="archivo", shadow=True)
        draw_text(d, 540, gy + 34, "NEXT EXIT  ▲  2 KM", 30, YELLOW, kind="jakarta")

    # Warm sunset atmospheric haze band at horizon
    if fog_a > 0:
        for fy, h_a in [(deck_y - 20, fog_a), (deck_y + 45, int(fog_a * 0.85)), (deck_y + 120, int(fog_a * 0.55))]:
            dr = math.sin(t * 0.75 + fy * 0.02) * 55
            d.ellipse((-150 + dr, fy - 75, W + 150 + dr, fy + 85), fill=(235, 168, 112, h_a))


def draw_indian_flag(d, pole_x, top_y, bottom_y, t=0.0, sc=1.0):
    d.line([(pole_x, top_y - 10), (pole_x, bottom_y)], fill=STEEL_LIGHT, width=max(4, int(9 * sc)))
    d.ellipse((pole_x - 8 * sc, top_y - 22 * sc, pole_x + 8 * sc, top_y - 6 * sc), fill=YELLOW, outline=INK, width=2)
    fw, fh = 152 * sc, 96 * sc
    for strip_i, col in enumerate((SAFFRON, WHITE, INDIA_GREEN)):
        pts_top, pts_bot = [], []
        for k in range(10):
            p = k / 9.0
            wave_y = math.sin(t * 5.2 - p * 4.5) * 9 * sc * p
            xx = pole_x + 4 * sc + p * fw
            pts_top.append((xx, top_y + strip_i * fh / 3 + wave_y))
            pts_bot.append((xx, top_y + (strip_i + 1) * fh / 3 + wave_y))
        d.polygon(pts_top + list(reversed(pts_bot)), fill=col, outline=INK)
    # Ashoka Chakra dot in center white band
    wc_x = pole_x + 4 * sc + fw * 0.5
    wc_y = top_y + fh * 0.5 + math.sin(t * 5.2 - 2.25) * 4.5 * sc
    d.ellipse((wc_x - 10 * sc, wc_y - 10 * sc, wc_x + 10 * sc, wc_y + 10 * sc), outline=(0, 0, 128), width=max(2, int(3 * sc)))


def draw_abandoned_car(d, cx, cy, sc=1.0, body_col=(186, 56, 52), flip=False, hazard_on=True):
    """3D toy-style abandoned car with soft drop shadow, windshield & glowing hazard lights."""
    s = sc
    # Soft drop shadow
    d.ellipse((cx - 105 * s, cy + 16 * s, cx + 105 * s, cy + 48 * s), fill=(0, 0, 0, 115))
    # Lower body
    d.rounded_rectangle((cx - 96 * s, cy - 36 * s, cx + 96 * s, cy + 28 * s), radius=int(18 * s),
                        fill=body_col, outline=INK, width=max(2, int(4 * s)))
    # Darker underside trim
    d.rounded_rectangle((cx - 92 * s, cy + 6 * s, cx + 92 * s, cy + 26 * s), radius=int(10 * s),
                        fill=(max(0, body_col[0] - 42), max(0, body_col[1] - 42), max(0, body_col[2] - 42)))
    # Cabin roof & glass windshield
    d.polygon([(cx - 66 * s, cy - 34 * s), (cx - 46 * s, cy - 78 * s),
               (cx + 46 * s, cy - 78 * s), (cx + 66 * s, cy - 34 * s)], fill=body_col, outline=INK)
    d.polygon([(cx - 54 * s, cy - 36 * s), (cx - 38 * s, cy - 70 * s),
               (cx + 38 * s, cy - 70 * s), (cx + 54 * s, cy - 36 * s)], fill=(44, 58, 76), outline=INK)
    # Specular glass sheen
    d.line([(cx - 28 * s, cy - 64 * s), (cx - 8 * s, cy - 42 * s)], fill=(148, 198, 232, 160), width=max(2, int(5 * s)))
    # Tires
    for wx in (-58, 58):
        d.ellipse((cx + (wx - 20) * s, cy + 12 * s, cx + (wx + 20) * s, cy + 40 * s), fill=(22, 24, 28), outline=INK, width=2)
    # Hazard blinkers
    if hazard_on:
        for hx in (-78, 78):
            d.ellipse((cx + (hx - 18) * s, cy - 16 * s, cx + (hx + 18) * s, cy + 12 * s), fill=(255, 196, 60, 120))
            d.ellipse((cx + (hx - 8) * s, cy - 8 * s, cx + (hx + 8) * s, cy + 4 * s), fill=YELLOW)


def draw_barricade(d, cx, cy, sc=1.0):
    s = sc
    d.ellipse((cx - 72 * s, cy + 14 * s, cx + 72 * s, cy + 34 * s), fill=(0, 0, 0, 95))
    d.polygon([(cx - 64 * s, cy + 20 * s), (cx - 48 * s, cy - 34 * s),
               (cx + 48 * s, cy - 34 * s), (cx + 64 * s, cy + 20 * s)], fill=(146, 152, 160), outline=INK)
    # Hazard stripes
    d.rectangle((cx - 44 * s, cy - 26 * s, cx + 44 * s, cy - 10 * s), fill=AMBER, outline=INK, width=2)
    for sx in (-26, 2, 28):
        d.line([(cx + sx * s, cy - 26 * s), (cx + (sx - 10) * s, cy - 10 * s)], fill=INK, width=max(2, int(6 * s)))


def draw_ammo_crate_closeup(d, t=0.0):
    """Dramatic close-up of open olive military ammo crate with 30 gleaming brass bullets!"""
    # Blurred warm sunset background deck
    d.rectangle((0, 0, W, H), fill=(48, 38, 34))
    for r in range(600, 80, -60):
        d.ellipse((540 - r, 460 - r * 0.6, 540 + r, 460 + r * 0.6), fill=(255, 174, 86, 14))
    # Table / bridge concrete surface
    d.rectangle((0, 1280, W, H), fill=(62, 58, 56))
    # Crate soft shadow
    d.ellipse((110, 1320, 970, 1460), fill=(0, 0, 0, 135))
    # Open lid behind crate
    d.polygon([(140, 860), (220, 520), (860, 520), (940, 860)], fill=(64, 78, 44), outline=INK)
    d.rounded_rectangle((175, 550, 905, 830), radius=14, fill=(78, 94, 54), outline=INK, width=4)
    draw_text(d, 540, 685, "5.56 MM • 30 RDS", 48, (238, 224, 170), kind="archivo")
    # Crate base box
    d.rounded_rectangle((120, 845, 960, 1390), radius=24, fill=GREEN_MIL, outline=INK, width=8)
    d.rounded_rectangle((155, 880, 925, 1210), radius=14, fill=(28, 34, 24), outline=INK, width=5)
    # 30 gleaming brass bullets (3 neat rows x 10)!
    glint_i = int(t * 7.0) % 30
    idx = 0
    for row in range(3):
        by = 965 + row * 92
        for col in range(10):
            bx = 198 + col * 76
            # Brass shell casing
            d.rounded_rectangle((bx - 16, by - 48, bx + 16, by + 26), radius=6, fill=BRASS, outline=INK, width=3)
            # Copper pointed tip
            d.polygon([(bx - 13, by - 44), (bx, by - 78), (bx + 13, by - 44)], fill=(198, 122, 68), outline=INK)
            # Specular highlight strip
            d.line([(bx - 6, by - 36), (bx - 6, by + 16)], fill=BRASS_HI, width=4)
            # Animated golden sunlight glint!
            if idx == glint_i or idx == (glint_i + 11) % 30:
                gr = 24
                d.ellipse((bx - gr, by - 56 - gr, bx + gr, by - 56 + gr), fill=(255, 250, 200, 145))
                d.line([(bx - 28, by - 56), (bx + 28, by - 56)], fill=WHITE, width=4)
                d.line([(bx, by - 84), (bx, by - 28)], fill=WHITE, width=4)
            idx += 1
    # Front crate metal clasps
    for cx_c in (270, 810):
        d.rounded_rectangle((cx_c - 34, 1245, cx_c + 34, 1345), radius=8, fill=STEEL, outline=INK, width=4)


# ---------------- Zombie Horde, General Kaal & Jawan Veer ----------------
def draw_zombie_horde(d, base_y=1060, t=0.0, scale=1.0, density=56):
    rng = random.Random(2026)
    for i in range(density):
        row = i // 14
        zsc = (0.44 + row * 0.18) * scale
        zx = rng.uniform(20, W - 20)
        zy = base_y + row * int(46 * scale) + math.sin(t * 4.2 + i * 0.9) * 5
        col = (66 + row * 12, 82 + row * 10, 62 + row * 8)
        d.rounded_rectangle((zx - 13 * zsc, zy - 68 * zsc, zx + 13 * zsc, zy - 20 * zsc),
                            radius=int(6 * zsc), fill=col, outline=INK, width=1)
        d.ellipse((zx - 14 * zsc, zy - 96 * zsc, zx + 14 * zsc, zy - 68 * zsc),
                  fill=(110, 128, 98), outline=INK, width=1)
        for ex in (-5, 5):
            d.ellipse((zx + (ex - 2.5) * zsc, zy - 86 * zsc, zx + (ex + 2.5) * zsc, zy - 80 * zsc),
                      fill=(235, 255, 200))
        d.line([(zx - 10 * zsc, zy - 58 * zsc), (zx - 22 * zsc, zy - 40 * zsc)], fill=col, width=max(2, int(5 * zsc)))
        d.line([(zx + 10 * zsc, zy - 58 * zsc), (zx + 22 * zsc, zy - 40 * zsc)], fill=col, width=max(2, int(5 * zsc)))


def draw_general_kaal(d, cx, feet_y, scale=1.0, t=0.0, laughing=False, cross_count=3, eye_flare=1.0):
    s = scale
    bob = math.sin(t * (12.0 if laughing else 2.2)) * (10 if laughing else 5) * s
    oy = feet_y + bob
    lw = max(2, int(5 * s))

    # Cape/coat with soft drop shadow
    d.ellipse((cx - 170 * s, feet_y - 16 * s, cx + 170 * s, feet_y + 24 * s), fill=(0, 0, 0, 110))
    d.polygon([(cx - 122 * s, oy - 344 * s), (cx + 122 * s, oy - 344 * s),
               (cx + 172 * s, oy - 8 * s), (cx - 172 * s, oy - 8 * s)], fill=(20, 22, 28), outline=INK)
    for side in (-1, 1):
        d.rounded_rectangle((cx + side * 120 * s - 30 * s, oy - 356 * s,
                             cx + side * 120 * s + 30 * s, oy - 322 * s),
                            radius=int(8 * s), fill=AMBER, outline=INK, width=lw)
    # STOP sign staff
    st_x = cx - 154 * s
    d.line([(st_x, oy - 4 * s), (st_x - 16 * s, oy - 500 * s)], fill=STEEL_LIGHT, width=max(4, int(11 * s)))
    sx_c, sy_c, sr = st_x - 18 * s, oy - 510 * s, 46 * s
    oct_pts = [(sx_c + sr * math.cos(math.radians(22.5 + 45 * k)),
                sy_c + sr * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    d.polygon(oct_pts, fill=RED, outline=WHITE)
    d.line(oct_pts + [oct_pts[0]], fill=WHITE, width=max(2, int(4 * s)))
    draw_text(d, sx_c, sy_c, "STOP", max(11, int(23 * s)), WHITE, kind="archivo")

    # Crossed-out city signs
    cities = [("DELHI", oy - 270 * s), ("JAIPUR", oy - 210 * s), ("PUNE", oy - 150 * s)]
    for ci, (name, by) in enumerate(cities):
        bw, bh = int(178 * s), int(44 * s)
        d.rounded_rectangle((cx - bw // 2, by - bh // 2, cx + bw // 2, by + bh // 2),
                            radius=int(7 * s), fill=SIGN_GREEN, outline=WHITE, width=max(2, int(3 * s)))
        draw_text(d, cx, by, name, max(11, int(26 * s)), WHITE, kind="archivo")
        if ci < cross_count:
            d.line([(cx - bw // 2 + 8 * s, by + bh // 2 - 6 * s),
                    (cx + bw // 2 - 8 * s, by - bh // 2 + 6 * s)], fill=RED, width=max(3, int(7 * s)))

    # Skull head & chattering jaw
    hy = oy - 420 * s
    jaw_drop = (abs(math.sin(t * 17.0)) * 28 * s) if laughing else 0
    d.rounded_rectangle((cx - 48 * s, hy + 28 * s + jaw_drop, cx + 48 * s, hy + 74 * s + jaw_drop),
                        radius=int(12 * s), fill=(230, 224, 212), outline=INK, width=lw)
    if laughing:
        d.rounded_rectangle((cx - 40 * s, hy + 20 * s, cx + 40 * s, hy + 48 * s + jaw_drop),
                            radius=int(6 * s), fill=(22, 6, 8))
    d.ellipse((cx - 74 * s, hy - 74 * s, cx + 74 * s, hy + 44 * s), fill=(238, 232, 220), outline=INK, width=lw)
    for tx in range(-32, 36, 16):
        d.rectangle((cx + (tx - 6) * s, hy + 26 * s, cx + (tx + 6) * s, hy + 42 * s), fill=WHITE, outline=INK, width=2)
    d.polygon([(cx, hy + 2 * s), (cx - 10 * s, hy + 18 * s), (cx + 10 * s, hy + 18 * s)], fill=INK)
    # Flaring red-orange glowing eyes!
    pulse = (1.0 + 0.25 * math.sin(t * 8.5)) * eye_flare
    for side in (-1, 1):
        ex, ey = cx + side * 28 * s, hy - 14 * s
        d.ellipse((ex - 21 * s, ey - 17 * s, ex + 21 * s, ey + 17 * s), fill=(24, 6, 6))
        gr = 28 * s * pulse
        d.ellipse((ex - gr, ey - gr * 0.85, ex + gr, ey + gr * 0.85), fill=(255, 70, 20, 125))
        d.ellipse((ex - 12 * s, ey - 10 * s, ex + 12 * s, ey + 10 * s), fill=(255, 196, 86))
        d.ellipse((ex - 5 * s, ey - 4 * s, ex + 5 * s, ey + 4 * s), fill=WHITE)
    # Officer Cap
    d.polygon([(cx - 90 * s, hy - 58 * s), (cx + 90 * s, hy - 58 * s),
               (cx + 110 * s, hy - 100 * s), (cx - 110 * s, hy - 100 * s)], fill=(24, 26, 32), outline=INK)
    d.line([(cx - 90 * s, hy - 58 * s), (cx + 90 * s, hy - 58 * s)], fill=AMBER, width=max(3, int(6 * s)))
    d.ellipse((cx - 84 * s, hy - 66 * s, cx + 84 * s, hy - 44 * s), fill=(12, 14, 18), outline=INK, width=2)
    d.ellipse((cx - 12 * s, hy - 88 * s, cx + 12 * s, hy - 68 * s), fill=WHITE, outline=INK, width=2)


def draw_jawan_back(d, cx, feet_y, scale=1.0, t=0.0):
    s = scale
    bob = math.sin(t * 2.4) * 4 * s
    oy = feet_y + bob
    lw = max(2, int(5 * s))
    d.ellipse((cx - 72 * s, feet_y - 12 * s, cx + 72 * s, feet_y + 18 * s), fill=(0, 0, 0, 115))
    for sx in (-24, 24):
        d.rounded_rectangle((cx + (sx - 16) * s, oy - 155 * s, cx + (sx + 16) * s, oy - 24 * s),
                            radius=int(10 * s), fill=GREEN_DARK, outline=INK, width=lw)
        d.rounded_rectangle((cx + (sx - 18) * s, oy - 30 * s, cx + (sx + 18) * s, oy + 4 * s),
                            radius=int(8 * s), fill=(30, 32, 36), outline=INK, width=lw)
    d.rounded_rectangle((cx - 56 * s, oy - 305 * s, cx + 56 * s, oy - 148 * s),
                        radius=int(24 * s), fill=GREEN_MIL, outline=INK, width=lw)
    d.line([(cx + 18 * s, oy - 220 * s), (cx + 78 * s, oy - 398 * s)], fill=INK, width=max(5, int(13 * s)))
    d.line([(cx + 18 * s, oy - 220 * s), (cx + 78 * s, oy - 398 * s)], fill=STEEL, width=max(3, int(7 * s)))
    d.rounded_rectangle((cx - 42 * s, oy - 294 * s, cx + 42 * s, oy - 178 * s),
                        radius=int(16 * s), fill=GREEN_DARK, outline=INK, width=lw)
    d.rounded_rectangle((cx - 32 * s, oy - 246 * s, cx + 32 * s, oy - 196 * s),
                        radius=int(10 * s), fill=GREEN_MIL, outline=INK, width=max(2, lw - 1))
    # Tricolor patch
    d.rectangle((cx - 18 * s, oy - 278 * s, cx + 18 * s, oy - 270 * s), fill=SAFFRON)
    d.rectangle((cx - 18 * s, oy - 270 * s, cx + 18 * s, oy - 262 * s), fill=WHITE)
    d.rectangle((cx - 18 * s, oy - 262 * s, cx + 18 * s, oy - 254 * s), fill=INDIA_GREEN)
    d.ellipse((cx - 42 * s, oy - 386 * s, cx + 42 * s, oy - 300 * s), fill=SKIN_DARK, outline=INK, width=lw)
    d.chord((cx - 52 * s, oy - 404 * s, cx + 52 * s, oy - 304 * s), start=180, end=360, fill=GREEN_MIL, outline=INK, width=lw)
    d.arc((cx - 42 * s, oy - 394 * s, cx + 42 * s, oy - 320 * s), start=200, end=300, fill=GREEN_LIGHT, width=max(2, int(6 * s)))


def draw_jawan_front(d, cx, feet_y, scale=1.0, t=0.0, blink=False, smile=False):
    s = scale
    bob = math.sin(t * 2.8) * 4 * s
    oy = feet_y + bob
    lw = max(2, int(5 * s))
    d.ellipse((cx - 95 * s, feet_y - 14 * s, cx + 95 * s, feet_y + 20 * s), fill=(0, 0, 0, 110))
    for sx in (-34, 34):
        d.rounded_rectangle((cx + (sx - 24) * s, oy - 190 * s, cx + (sx + 24) * s, oy - 28 * s),
                            radius=int(12 * s), fill=GREEN_DARK, outline=INK, width=lw)
        d.rounded_rectangle((cx + (sx - 26) * s, oy - 36 * s, cx + (sx + 26) * s, oy + 4 * s),
                            radius=int(10 * s), fill=(26, 28, 34), outline=INK, width=lw)
    d.rounded_rectangle((cx - 92 * s, oy - 388 * s, cx + 92 * s, oy - 180 * s),
                        radius=int(32 * s), fill=GREEN_MIL, outline=INK, width=lw)
    d.rounded_rectangle((cx - 68 * s, oy - 366 * s, cx + 68 * s, oy - 208 * s),
                        radius=int(16 * s), fill=GREEN_DARK, outline=INK, width=lw)
    for px in (-48, -14, 20):
        d.rounded_rectangle((cx + px * s, oy - 270 * s, cx + (px + 28) * s, oy - 222 * s),
                            radius=int(5 * s), fill=STEEL, outline=INK, width=max(1, lw - 2))
    d.rectangle((cx - 52 * s, oy - 344 * s, cx - 10 * s, oy - 335 * s), fill=SAFFRON)
    d.rectangle((cx - 52 * s, oy - 335 * s, cx - 10 * s, oy - 326 * s), fill=WHITE)
    d.rectangle((cx - 52 * s, oy - 326 * s, cx - 10 * s, oy - 317 * s), fill=INDIA_GREEN)
    d.rectangle((cx - 52 * s, oy - 344 * s, cx - 10 * s, oy - 317 * s), outline=INK, width=2)
    d.rectangle((cx - 24 * s, oy - 426 * s, cx + 24 * s, oy - 376 * s), fill=SKIN, outline=INK, width=lw)
    for ex in (-88, 88):
        d.ellipse((cx + (ex - 18) * s, oy - 504 * s, cx + (ex + 18) * s, oy - 462 * s), fill=SKIN, outline=INK, width=lw)
    d.ellipse((cx - 86 * s, oy - 578 * s, cx + 86 * s, oy - 404 * s), fill=SKIN, outline=INK, width=lw)
    for ex in (-32, 32):
        if blink:
            d.line([(cx + (ex - 16) * s, oy - 486 * s), (cx + (ex + 16) * s, oy - 486 * s)], fill=INK, width=max(3, int(6 * s)))
        else:
            d.ellipse((cx + (ex - 18) * s, oy - 502 * s, cx + (ex + 18) * s, oy - 468 * s), fill=WHITE, outline=INK, width=max(2, lw - 1))
            d.ellipse((cx + (ex - 9) * s, oy - 494 * s, cx + (ex + 9) * s, oy - 476 * s), fill=(44, 30, 20))
            d.ellipse((cx + (ex - 4) * s, oy - 489 * s, cx + (ex + 4) * s, oy - 481 * s), fill=INK)
            d.ellipse((cx + (ex - 5) * s, oy - 492 * s, cx + (ex + 1) * s, oy - 486 * s), fill=WHITE)
    if smile:
        # Confident raised brows & warm heroic smile!
        d.arc((cx - 52 * s, oy - 532 * s, cx - 12 * s, oy - 506 * s), start=190, end=350, fill=(32, 24, 20), width=max(3, int(7 * s)))
        d.arc((cx + 12 * s, oy - 532 * s, cx + 52 * s, oy - 506 * s), start=190, end=350, fill=(32, 24, 20), width=max(3, int(7 * s)))
        d.arc((cx - 28 * s, oy - 458 * s, cx + 28 * s, oy - 420 * s), start=18, end=162, fill=INK, width=max(3, int(6 * s)))
    else:
        d.line([(cx - 54 * s, oy - 524 * s), (cx - 12 * s, oy - 510 * s)], fill=(32, 24, 20), width=max(3, int(8 * s)))
        d.line([(cx + 54 * s, oy - 524 * s), (cx + 12 * s, oy - 510 * s)], fill=(32, 24, 20), width=max(3, int(8 * s)))
        d.line([(cx - 20 * s, oy - 434 * s), (cx + 20 * s, oy - 434 * s)], fill=INK, width=max(2, int(5 * s)))
    d.arc((cx - 8 * s, oy - 472 * s, cx + 8 * s, oy - 454 * s), start=20, end=160, fill=SKIN_DARK, width=max(2, int(4 * s)))
    d.chord((cx - 104 * s, oy - 614 * s, cx + 104 * s, oy - 448 * s), start=180, end=360, fill=GREEN_MIL, outline=INK, width=lw)
    d.rounded_rectangle((cx - 106 * s, oy - 538 * s, cx + 106 * s, oy - 518 * s), radius=int(8 * s), fill=GREEN_DARK, outline=INK, width=2)
    d.arc((cx - 72 * s, oy - 596 * s, cx + 32 * s, oy - 538 * s), start=200, end=320, fill=GREEN_LIGHT, width=max(3, int(9 * s)))
    d.line([(cx - 108 * s, oy - 224 * s), (cx + 126 * s, oy - 344 * s)], fill=INK, width=max(8, int(22 * s)))
    d.line([(cx - 108 * s, oy - 224 * s), (cx + 126 * s, oy - 344 * s)], fill=STEEL, width=max(5, int(13 * s)))
    d.line([(cx + 6 * s, oy - 280 * s), (cx + 22 * s, oy - 234 * s)], fill=INK, width=max(4, int(13 * s)))
    d.line([(cx + 12 * s, oy - 306 * s), (cx + 52 * s, oy - 326 * s)], fill=STEEL_LIGHT, width=max(3, int(9 * s)))
    for hx, hy in ((cx - 32 * s, oy - 262 * s), (cx + 58 * s, oy - 308 * s)):
        d.ellipse((hx - 20 * s, hy - 20 * s, hx + 20 * s, hy + 20 * s), fill=SKIN, outline=INK, width=lw)


def draw_dust_puff(d, cx, cy, p: float, max_r=115):
    if p <= 0 or p >= 1.0:
        return
    al = int(170 * (1.0 - p))
    for ox, oy, rm in [(-45, 0, 0.72), (45, 0, 0.72), (0, -18, 0.88), (-20, 14, 0.65), (20, 14, 0.65)]:
        r = max_r * rm * (0.3 + 0.7 * p)
        d.ellipse((cx + ox * p - r, cy + oy * p - r * 0.55, cx + ox * p + r, cy + oy * p + r * 0.55),
                  fill=(228, 206, 178, al))


def draw_scoreboard_hud(d, day, total_days, zombies, soldiers, tanks, helis, t=0.0):
    bx0, by0, bx1, by1 = 62, 128, 1018, 274
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=28, fill=(16, 22, 32, 232), outline=(148, 163, 184, 160), width=3)
    d.line([(432, by0 + 26), (432, by1 - 24)], fill=(148, 163, 184, 120), width=3)
    d.rounded_rectangle((416, by0 - 30, 664, by0 + 22), radius=26, fill=RED, outline=WHITE, width=4)
    draw_text(d, 540, by0 - 4, f"DAY {day} / {total_days}", 29, WHITE, kind="archivo")
    draw_text(d, 246, by0 + 48, "ZOMBIES", 24, (203, 213, 225), kind="jakarta")
    z_str = "1,00,000" if zombies == 100000 else f"{zombies:,}"
    draw_text(d, 246, by0 + 98, z_str, 52, YELLOW, kind="archivo", stroke_w=4)
    draw_text(d, 725, by0 + 48, "AAPKI SENA", 24, (203, 213, 225), kind="jakarta")
    draw_soldier_icon(d, 514, by0 + 98, sc=1.18, fill=GREEN_LIGHT)
    draw_text(d, 560, by0 + 98, str(soldiers), 44, ORANGE_RED if soldiers == 0 else YELLOW, kind="archivo", anchor="lm")
    draw_tank_icon(d, 668, by0 + 98, sc=1.08, fill=GREEN_LIGHT)
    draw_text(d, 728, by0 + 98, str(tanks), 44, ORANGE_RED if tanks == 0 else YELLOW, kind="archivo", anchor="lm")
    draw_heli_icon(d, 850, by0 + 98, sc=1.06, fill=GREEN_LIGHT, rotor_phase=t * 15.0)
    draw_text(d, 912, by0 + 98, str(helis), 44, ORANGE_RED if helis == 0 else YELLOW, kind="archivo", anchor="lm")


def draw_pop_captions(d, words_timed: list, t: float):
    if not words_timed:
        return
    active_i = len(words_timed) - 1
    for i, w in enumerate(words_timed):
        if w["start"] <= t <= w["end"]:
            active_i = i
            break
        elif t < w["start"]:
            active_i = max(0, i - 1)
            break
    page_size = 3
    p0 = (active_i // page_size) * page_size
    page = words_timed[p0:p0 + page_size]

    base_sz = 68
    f0 = get_font("archivo", base_sz)
    space_w = d.textlength(" ", font=f0) * 1.85
    tot_w = sum(d.textlength(it["word"], font=f0) for it in page) + space_w * max(0, len(page) - 1)
    if tot_w > 930:
        base_sz = max(44, int(base_sz * (930 / tot_w)))
        f0 = get_font("archivo", base_sz)
        space_w = d.textlength(" ", font=f0) * 1.85
    widths = [d.textlength(it["word"], font=f0) for it in page]
    x = 540 - (sum(widths) + space_w * max(0, len(page) - 1)) / 2
    base_y = 1665

    for off_i, (it, ww) in enumerate(zip(page, widths)):
        gi = p0 + off_i
        if gi == active_i:
            wt = max(0.0, t - it["start"])
            bp = ease_out_back(wt, 0.13)
            pop_sc = 1.0 + 0.14 * bp if wt < 0.13 else 1.05
            lift = -10 * bp if wt < 0.13 else -4
            draw_text(d, x + ww / 2, base_y + lift, it["word"], int(round(base_sz * pop_sc)),
                      YELLOW, kind="archivo", stroke_w=12, stroke_fill=BLACK, shadow=True)
        else:
            draw_text(d, x + ww / 2, base_y, it["word"], base_sz,
                      WHITE, kind="archivo", stroke_w=11, stroke_fill=BLACK, shadow=True)
        x += ww + space_w


def render_v2(script_path: str, timings_path: str, out_mp4: str):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    n_frames = timings["n_frames"]
    duration = timings["duration"]
    scenes_meta = timings["scenes"]
    day = script["day"]
    total_days = script["total_days"]

    sky_sunset = make_gradient_sky((34, 34, 68), (154, 78, 72), (244, 168, 92))
    sky_dark = make_gradient_sky((18, 12, 26), (92, 22, 34), (196, 76, 48), sun_glow=False)
    sky_hero = make_gradient_sky((14, 34, 64), (36, 92, 134), (168, 206, 224))
    sky_burn = make_gradient_sky((36, 4, 8), (146, 18, 18), (242, 92, 32), sun_glow=True)

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-i", timings["audio_path"],
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "256k", "-shortest",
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
            sid = sm["id"]
            st = max(0.0, t - sm["start"])
            sd = max(0.1, sm["end"] - sm["start"])
            blink = ((t % 3.2) < 0.11) and st > 0.2

            # Select dynamic sky
            if sid in ("boss_reveal", "laugh_lead", "laugh"):
                img = sky_dark.copy()
            elif sid in ("twist", "spawn_like", "spawn_follow", "spawn_share", "spawn_comment"):
                img = sky_hero.copy()
            else:
                img = sky_sunset.copy()
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "hook":
                # Slow dramatic push-in toward back-view Jawan Veer on golden Sea Link
                zm = 1.0 + 0.08 * (st / sd)
                draw_sea_link(d, t, zoom=zm, fog_a=34)
                draw_indian_flag(d, 118, 560, 1280, t=t, sc=1.08)
                draw_zombie_horde(d, base_y=1050, t=t, scale=0.80, density=52)
                draw_general_kaal(d, 540, 1142, scale=0.52, t=t)
                draw_jawan_back(d, 415, 1540, scale=1.10 + 0.06 * (st / sd), t=t)
                d.rounded_rectangle((74, 158, 286, 224), radius=33, fill=RED, outline=WHITE, width=5)
                draw_text(d, 180, 191, f"DAY {day}", 38, WHITE, kind="archivo")
                draw_text(d, 540, 315, "1 JAWAN", 118, WHITE, kind="archivo", stroke_w=13, shadow=True)
                draw_text(d, 540, 425, "vs 1,00,000 ZOMBIES", 64, YELLOW, kind="archivo", stroke_w=9, shadow=True)

            elif sid == "bridge":
                # Mid-shot with abandoned cars, concrete barricades, DOF-blurred far horde
                draw_sea_link(d, t, zoom=1.04, pan_x=math.sin(st * 0.8) * 18, fog_a=30)
                draw_zombie_horde(d, base_y=1048, t=t, scale=0.56, density=42)
                # Subtle depth-of-field haze band behind foreground cars
                img = img.filter(ImageFilter.GaussianBlur(radius=1.4))
                d = ImageDraw.Draw(img, "RGBA")
                # Crisp foreground abandoned cars & barricades!
                draw_abandoned_car(d, 195, 1345, sc=1.15, body_col=(186, 56, 52))
                draw_abandoned_car(d, 875, 1310, sc=1.08, body_col=(62, 112, 174))
                draw_barricade(d, 350, 1480, sc=1.15)
                draw_barricade(d, 745, 1465, sc=1.08)
                draw_jawan_back(d, 540, 1555, scale=0.92, t=t)
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            elif sid == "hero":
                # Cut 1 (first 46%): Close-up on Jawan Veer face -> Cut 2: Open ammo crate ("30 bullets")!
                if st < sd * 0.48:
                    draw_sea_link(d, t, zoom=1.18, fog_a=26)
                    img = img.filter(ImageFilter.GaussianBlur(radius=3.5))
                    d = ImageDraw.Draw(img, "RGBA")
                    sc_h = 1.48 + 0.10 * (st / max(0.1, sd * 0.48))
                    draw_jawan_front(d, 540, 1680, scale=sc_h, t=t, blink=blink, smile=False)
                else:
                    draw_ammo_crate_closeup(d, t=t)
                    bsc = ease_out_back(st - sd * 0.48, 0.30)
                    bw, bh = int(580 * min(1.05, bsc)), int(84 * min(1.05, bsc))
                    d.rounded_rectangle((540 - bw // 2, 415 - bh // 2, 540 + bw // 2, 415 + bh // 2),
                                        radius=42, fill=(16, 22, 32, 240), outline=YELLOW, width=6)
                    if bsc > 0.7:
                        draw_text(d, 540, 415, "1 RIFLE • 30 GOLIYAAN", 36, YELLOW, kind="archivo")
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            elif sid == "boss_reveal":
                # Low-angle shot looking UP at General Kaal, smooth zoom onto DELHI / JAIPUR / PUNE!
                zm_k = 1.0 + 0.36 * ease_out_cubic(st - 1.2, sd - 1.2)
                draw_sea_link(d, t, zoom=1.08 + 0.08 * (st / sd), fog_a=36)
                draw_zombie_horde(d, base_y=1110, t=t, scale=0.88, density=52)
                cross_n = 0
                if st >= 1.95: cross_n = 1
                if st >= 2.65: cross_n = 2
                if st >= 3.35: cross_n = 3
                shx = math.sin(t * 48) * 12 if (1.95 <= st <= 2.15 or 2.65 <= st <= 2.85 or 3.35 <= st <= 3.55) else 0
                draw_general_kaal(d, 540 + shx, 1465 + int(95 * (zm_k - 1.0)), scale=1.22 * zm_k,
                                  t=t, laughing=False, cross_count=cross_n)
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            elif sid == "stakes":
                # Reverse-angle behind General Kaal looking across bridge at MUMBAI — NEXT EXIT gantry!
                draw_sea_link(d, t, zoom=1.02, fog_a=26, show_mumbai_gantry=True)
                draw_abandoned_car(d, 190, 1410, sc=1.18, body_col=(92, 106, 122))
                draw_abandoned_car(d, 890, 1380, sc=1.10, body_col=(182, 128, 44))
                # Massive dark cape silhouette of General Kaal foreground left
                d.polygon([(0, 920), (340, 1140), (300, 1920), (0, 1920)], fill=(16, 18, 24, 238))
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            elif sid == "laugh_lead":
                draw_sea_link(d, t, zoom=1.14, fog_a=30)
                draw_zombie_horde(d, base_y=1115, t=t, scale=0.88, density=42)
                draw_general_kaal(d, 540, 1475, scale=1.34, t=t, laughing=False, eye_flare=1.25)
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            elif sid == "laugh":
                # EXTREME CLOSE-UP on General Kaal's jaw opening wide, flaring red eyes, shake + comic HA! HA!
                draw_sea_link(d, t, zoom=1.22, fog_a=42)
                img = img.filter(ImageFilter.GaussianBlur(radius=3.8))
                d = ImageDraw.Draw(img, "RGBA")
                shx = math.sin(t * 58) * 16
                shy = math.cos(t * 46) * 10
                draw_general_kaal(d, 540 + shx, 1980 + shy, scale=2.12, t=t, laughing=True, eye_flare=1.55)
                # Timed comic HA! bursts synced across the 3.1s evil villain laugh!
                for hx, hy, delay, sz in [(215, 480, 0.05, 112), (860, 560, 0.42, 118), (195, 910, 0.85, 124),
                                          (855, 980, 1.32, 114), (245, 1290, 1.85, 120), (835, 1340, 2.25, 108)]:
                    psc = ease_out_back(st - delay, 0.22)
                    if psc > 0.05:
                        draw_text(d, hx + shx * 0.4, hy, "HA!", int(sz * min(1.08, psc)),
                                  ORANGE_RED, kind="archivo", stroke_w=11, shadow=True)
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            elif sid == "twist":
                # Quick zoom-in to Jawan Veer shifting from tense frown -> confident smile!
                draw_sea_link(d, t, zoom=1.08, fog_a=20)
                img = img.filter(ImageFilter.GaussianBlur(radius=2.8))
                d = ImageDraw.Draw(img, "RGBA")
                is_smile = st > sd * 0.42
                draw_jawan_front(d, 540, 1690, scale=1.42 + 0.14 * ease_out_cubic(st, sd), t=t,
                                 blink=blink, smile=is_smile)
                if st > sd * 0.35:
                    tsc = ease_out_back(st - sd * 0.35, 0.30)
                    draw_text(d, 540, 410, "SECRET HATHIYAAR:", int(54 * min(1.05, tsc)), WHITE, kind="archivo", stroke_w=9, shadow=True)
                    draw_text(d, 540, 505, "TUM!", int(112 * min(1.05, tsc)), YELLOW, kind="archivo", stroke_w=12, shadow=True)
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            elif sid in ("spawn_like", "spawn_follow", "spawn_share", "spawn_comment"):
                # LIVE animated spawns physically landing on the bridge + LIVE HUD increments!
                draw_sea_link(d, t, zoom=1.02, fog_a=18)
                draw_zombie_horde(d, base_y=1040, t=t, scale=0.58, density=36)

                n_sol, n_tnk, n_hel = 0, 0, 0
                shx = 0.0
                rule_txt, rule_col = "", YELLOW

                if sid == "spawn_like":
                    p = ease_out_cubic(st - 0.32, 0.45)
                    n_sol = 2 if st > 0.38 else 0
                    rule_txt, rule_col = "❤️ 1 LIKE = +2 JAWAN", RED
                    drop_y = int(-260 * (1.0 - p))
                    for sx in (350, 730):
                        draw_dust_puff(d, sx, 1465, (st - 0.55) / 0.55)
                        draw_jawan_front(d, sx, 1465 + drop_y, scale=0.72, t=t, smile=True)

                elif sid == "spawn_follow":
                    n_sol = 12 if st > 0.45 else 2
                    rule_txt, rule_col = "FOLLOW = +10 JAWAN", SAFFRON
                    for sx in (350, 730):
                        draw_jawan_front(d, sx, 1465, scale=0.72, t=t, smile=True)
                    p = ease_out_cubic(st - 0.25, 0.5)
                    drop_y = int(-240 * (1.0 - p))
                    for gx in (130, 225, 315, 765, 855, 945):
                        draw_dust_puff(d, gx, 1340, (st - 0.48) / 0.55, max_r=65)
                        draw_soldier_icon(d, gx, 1315 + drop_y, sc=2.3, fill=GREEN_LIGHT)
                    for gx in (190, 290, 790, 890):
                        draw_soldier_icon(d, gx, 1225 + drop_y, sc=1.8, fill=GREEN_MIL)

                elif sid == "spawn_share":
                    n_sol = 12
                    n_tnk = 1 if st > 0.42 else 0
                    rule_txt, rule_col = "SHARE = +1 TANK", YELLOW
                    shx = math.sin(t * 50) * 14 * max(0.0, 1.0 - max(0.0, st - 0.42) / 0.35)
                    for sx in (350, 730):
                        draw_jawan_front(d, sx, 1465, scale=0.72, t=t, smile=True)
                    for gx in (130, 225, 315, 765, 855, 945):
                        draw_soldier_icon(d, gx, 1315, sc=2.3, fill=GREEN_LIGHT)
                    p = ease_out_cubic(st - 0.15, 0.35)
                    ty = int(1240 - 380 * (1.0 - p))
                    draw_dust_puff(d, 800 + shx, 1295, (st - 0.42) / 0.65, max_r=170)
                    draw_tank_icon(d, 800 + shx, ty, sc=4.0, fill=GREEN_LIGHT)

                elif sid == "spawn_comment":
                    n_sol, n_tnk = 12, 1
                    n_hel = 1 if st > 0.35 else 0
                    rule_txt, rule_col = "COMMENT = +1 HELICOPTER", CYAN_HOLO
                    for sx in (350, 730):
                        draw_jawan_front(d, sx, 1465, scale=0.72, t=t, smile=True)
                    for gx in (130, 225, 315, 765, 855, 945):
                        draw_soldier_icon(d, gx, 1315, sc=2.3, fill=GREEN_LIGHT)
                    draw_tank_icon(d, 800, 1240, sc=4.0, fill=GREEN_LIGHT)
                    p = ease_out_cubic(st - 0.08, 0.60)
                    hx = int(-180 + 480 * p)
                    hy = int(520 + 185 * p + math.sin(t * 4.0) * 14)
                    # Searchlight cone from helicopter
                    d.polygon([(hx + 20, hy + 20), (hx - 90, 1240), (hx + 230, 1240)], fill=(255, 248, 190, 32))
                    draw_heli_icon(d, hx, hy, sc=3.8, fill=GREEN_LIGHT, rotor_phase=t * 28.0)

                draw_jawan_front(d, 540 + shx, 1525, scale=0.88, t=t, blink=blink, smile=True)
                draw_scoreboard_hud(d, day, total_days, 100000, n_sol, n_tnk, n_hel, t=t)
                # Crisp floating rule pill
                d.rounded_rectangle((170, 355, 910, 445), radius=45, fill=(14, 22, 34, 238), outline=rule_col, width=6)
                draw_text(d, 540, 400, rule_txt, 42, rule_col, kind="archivo")

            elif sid == "montage":
                # 7-Day Battle Preview: flashing [1..7] bar, tracers, explosions, red burning sky flash!
                flash_red = (sd * 0.48 <= st <= sd * 0.66)
                img = sky_burn.copy() if flash_red else sky_sunset.copy()
                d = ImageDraw.Draw(img, "RGBA")
                draw_sea_link(d, t, zoom=1.06, fog_a=44)
                z_drop = max(42000, int(100000 - 58000 * min(1.0, st / max(0.1, sd * 0.7))))
                draw_zombie_horde(d, base_y=1060, t=t, scale=0.78, density=42)
                if not flash_red:
                    # Tracer bullet streaks + muzzle flashes!
                    for k in range(5):
                        px = 200 + k * 170 + math.sin(t * 20 + k) * 40
                        d.line([(px, 1480), (px + math.sin(k) * 40, 1020)], fill=YELLOW, width=5)
                        d.ellipse((px - 18, 1010, px + 18, 1046), fill=(255, 160, 40, 190))
                draw_tank_icon(d, 800, 1265, sc=3.6, fill=GREEN_LIGHT)
                draw_heli_icon(d, 285, 675 + math.sin(t * 5) * 14, sc=3.3, fill=GREEN_LIGHT, rotor_phase=t * 28.0)
                draw_jawan_back(d, 540, 1525, scale=0.98, t=t)
                # Animated 7-day progress bar [1][2][3][4][5][6][7]
                active_d = 1 + int((st / sd) * 7) % 7
                for di in range(1, 8):
                    bx = 162 + (di - 1) * 116
                    col = RED if di == active_d else (32, 42, 58, 225)
                    d.rounded_rectangle((bx, 340, bx + 92, 420), radius=16, fill=col, outline=YELLOW if di == active_d else WHITE, width=4)
                    draw_text(d, bx + 46, 380, str(di), 40, WHITE, kind="archivo")
                draw_scoreboard_hud(d, day, total_days, z_drop, 12, 1, 1, t=t)

            elif sid == "cta":
                # Final CTA: Veer back-to-camera + glowing blue holographic "?" soldier beside him!
                draw_sea_link(d, t, zoom=1.02, fog_a=30)
                draw_indian_flag(d, 118, 560, 1280, t=t, sc=1.05)
                draw_zombie_horde(d, base_y=1055, t=t, scale=0.76, density=44)
                draw_general_kaal(d, 540, 1140, scale=0.46, t=t)
                draw_jawan_back(d, 415, 1535, scale=1.06, t=t)

                # Glowing blue holographic outline of a soldier right beside Veer + yellow "?"
                gp = 0.65 + 0.35 * math.sin(t * 5.0)
                ga = int(175 * gp)
                hx, hy = 695, 1390
                d.ellipse((hx - 95, hy - 140, hx + 95, hy + 150), fill=(56, 224, 255, int(42 * gp)))
                draw_soldier_icon(d, hx, hy, sc=4.4, fill=(56, 224, 255, int(92 * gp)), outline=(186, 246, 255, ga), lw=5)
                draw_text(d, hx, hy - 195 + math.sin(t * 4.5) * 10, "?", 112, YELLOW, kind="archivo", stroke_w=10, shadow=True)

                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)
                draw_text(d, 540, 392, "COMMENT: \"JAI HIND\"", 54, YELLOW, kind="archivo", stroke_w=9, shadow=True)

            # Top retention progress bar
            d.rectangle((0, 0, W, 14), fill=(0, 0, 0, 145))
            prog = min(1.0, max(0.0, t / max(0.01, duration)))
            d.rectangle((0, 0, int(W * prog), 14), fill=ORANGE_RED if sid in ("boss_reveal", "laugh") else YELLOW)

            draw_pop_captions(d, sm.get("words", []), t)
            proc.stdin.write(img.tobytes())
            if fi % 180 == 0:
                print(f"Rendered {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"DONE v2! Saved {out_mp4}")


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/new_series/src/script_day1_v2.json"
    tp = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/new_series/output/timings_jawan_day1_v2.json"
    op = sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/new_series/output/reel_jawan_day1.mp4"
    render_v2(sp, tp, op)
