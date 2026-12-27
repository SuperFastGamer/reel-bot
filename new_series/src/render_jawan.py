import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
ROOT = "/home/antigravity/reel-bot"
FONTS_DIR = os.path.join(ROOT, "assets/fonts")

# Color Palette
INK = (12, 16, 22)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (250, 204, 21)
AMBER = (245, 158, 11)
ORANGE_RED = (255, 86, 48)
RED = (220, 38, 38)
GREEN_MIL = (92, 108, 62)
GREEN_DARK = (62, 74, 42)
GREEN_LIGHT = (126, 144, 88)
SKIN = (214, 162, 122)
SKIN_DARK = (176, 124, 86)
STEEL = (56, 64, 78)
STEEL_LIGHT = (108, 120, 138)
CYAN_GHOST = (103, 232, 249)
SAFFRON = (255, 153, 51)
INDIA_GREEN = (19, 136, 8)
SIGN_GREEN = (22, 101, 52)

_FONT_CACHE = {}


def get_font(kind: str, size: int):
    key = (kind, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    if kind == "archivo":
        p = os.path.join(FONTS_DIR, "ArchivoBlack-Regular.ttf")
        f = ImageFont.truetype(p, size)
    elif kind == "jakarta":
        p = os.path.join(FONTS_DIR, "PlusJakartaSans.ttf")
        f = ImageFont.truetype(p, size)
        try:
            f.set_variation_by_name("Bold")
        except Exception:
            pass
    else:
        p = os.path.join(FONTS_DIR, "NotoSans-Black.ttf")
        f = ImageFont.truetype(p, size)
        try:
            f.set_variation_by_name("Black")
        except Exception:
            pass
    _FONT_CACHE[key] = f
    return f


def ease_out_back(t: float, dur: float = 0.32) -> float:
    if t <= 0:
        return 0.0
    if t >= dur:
        return 1.0
    x = t / dur
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * ((x - 1) ** 3) + c1 * ((x - 1) ** 2)


def draw_text(d: ImageDraw.ImageDraw, x, y, txt: str, size: int, fill=WHITE,
              kind="archivo", anchor="mm", stroke_w=0, stroke_fill=BLACK, shadow=False):
    f = get_font(kind, size)
    if shadow:
        off = max(3, int(size * 0.07))
        d.text((x + off, y + off), txt, font=f, fill=(0, 0, 0, 175), anchor=anchor,
               stroke_width=stroke_w, stroke_fill=(0, 0, 0, 175))
    d.text((x, y), txt, font=f, fill=fill, anchor=anchor,
           stroke_width=stroke_w, stroke_fill=stroke_fill)


# ---------------- Custom Crisp Vector Icons ----------------
def draw_soldier_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT, outline=INK):
    s = sc
    # Helmet dome
    d.ellipse((cx - 10 * s, cy - 22 * s, cx + 10 * s, cy - 6 * s), fill=fill, outline=outline, width=max(1, int(2 * s)))
    # Torso
    d.rounded_rectangle((cx - 9 * s, cy - 6 * s, cx + 9 * s, cy + 12 * s), radius=int(3 * s),
                        fill=fill, outline=outline, width=max(1, int(2 * s)))
    # Legs
    d.line([(cx - 4 * s, cy + 12 * s), (cx - 4 * s, cy + 22 * s)], fill=fill, width=max(2, int(4 * s)))
    d.line([(cx + 4 * s, cy + 12 * s), (cx + 4 * s, cy + 22 * s)], fill=fill, width=max(2, int(4 * s)))


def draw_tank_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT, outline=INK):
    s = sc
    # Barrel
    d.line([(cx + 6 * s, cy - 6 * s), (cx + 28 * s, cy - 9 * s)], fill=outline, width=max(2, int(6 * s)))
    d.line([(cx + 6 * s, cy - 6 * s), (cx + 28 * s, cy - 9 * s)], fill=fill, width=max(1, int(3.5 * s)))
    # Turret
    d.rounded_rectangle((cx - 13 * s, cy - 13 * s, cx + 11 * s, cy - 1 * s), radius=int(4 * s),
                        fill=fill, outline=outline, width=max(1, int(2 * s)))
    # Hull + treads
    d.rounded_rectangle((cx - 24 * s, cy - 2 * s, cx + 22 * s, cy + 10 * s), radius=int(5 * s),
                        fill=fill, outline=outline, width=max(1, int(2 * s)))
    for wx in (-15, -5, 5, 15):
        d.ellipse((cx + (wx - 3.5) * s, cy + 7 * s, cx + (wx + 3.5) * s, cy + 14 * s),
                  fill=outline)


def draw_heli_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT, outline=INK, rotor_phase=0.0):
    s = sc
    rw = 28 * s * (0.45 + 0.55 * abs(math.cos(rotor_phase)))
    # Rotor mast & blade
    d.line([(cx, cy - 14 * s), (cx, cy - 7 * s)], fill=outline, width=max(1, int(3 * s)))
    d.line([(cx - rw, cy - 14 * s), (cx + rw, cy - 14 * s)], fill=outline, width=max(2, int(4 * s)))
    # Tail boom
    d.line([(cx - 10 * s, cy), (cx - 28 * s, cy - 4 * s)], fill=fill, width=max(2, int(5 * s)))
    d.line([(cx - 28 * s, cy - 10 * s), (cx - 28 * s, cy + 2 * s)], fill=outline, width=max(1, int(3 * s)))
    # Body pod
    d.ellipse((cx - 14 * s, cy - 9 * s, cx + 18 * s, cy + 9 * s), fill=fill, outline=outline, width=max(1, int(2 * s)))
    # Skids
    d.line([(cx - 10 * s, cy + 13 * s), (cx + 14 * s, cy + 13 * s)], fill=outline, width=max(1, int(3 * s)))


def draw_heart_icon(d, cx, cy, r, fill=RED):
    pts = []
    for k in range(28):
        a = k * (2 * math.pi / 28)
        x = cx + r * (16 * (math.sin(a) ** 3)) / 14.0
        y = cy - r * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 14.0
        pts.append((x, y))
    d.polygon(pts, fill=fill, outline=WHITE)


# ---------------- Bandra-Worli Sea Link Twilight Backdrop ----------------
def make_sky_gradient(top_col, mid_col, hor_col):
    img = Image.new("RGB", (W, H), hor_col)
    dr = ImageDraw.Draw(img)
    hor_y = 920
    for y in range(hor_y):
        p = y / max(1, hor_y - 1)
        if p < 0.55:
            q = p / 0.55
            c = tuple(int(top_col[i] + (mid_col[i] - top_col[i]) * q) for i in range(3))
        else:
            q = (p - 0.55) / 0.45
            c = tuple(int(mid_col[i] + (hor_col[i] - mid_col[i]) * q) for i in range(3))
        dr.line([(0, y), (W, y)], fill=c)
    return img


def draw_sea_link_bridge(d: ImageDraw.ImageDraw, t: float, cam_zoom=1.0, fog_alpha=0):
    hor_y = 920
    # Twilight Arabian Sea below horizon
    d.rectangle((0, hor_y, W, H), fill=(26, 38, 58))
    for wy in range(hor_y, 1280, 18):
        sh = math.sin(t * 2.2 + wy * 0.1) * 28
        alpha = max(15, 72 - (wy - hor_y) // 6)
        d.line([(0, wy), (W, wy)], fill=(255, 198, 125, alpha), width=3)
        d.ellipse((540 - 190 + sh, wy - 3, 540 + 190 + sh, wy + 5), fill=(255, 180, 100, alpha // 2))

    # Distant Mumbai skyline silhouettes on left & right horizon
    bldg_l = [(0, 810, 48), (48, 780, 38), (86, 825, 44), (130, 765, 50), (180, 808, 36), (216, 838, 42)]
    bldg_r = [(825, 830, 44), (869, 775, 48), (917, 810, 40), (957, 760, 56), (1013, 795, 67)]
    for bx, by, bw in bldg_l + bldg_r:
        d.rectangle((bx, by, bx + bw, hor_y), fill=(28, 28, 42))
        # Tiny warm window dots
        for wy in range(by + 14, hor_y - 10, 22):
            for wx in range(bx + 8, bx + bw - 8, 14):
                if (wx * 7 + wy * 3) % 5 == 0:
                    d.rectangle((wx, wy, wx + 5, wy + 7), fill=(255, 220, 140, 140))

    # Twin Iconic Cable-Stayed Pylons of Bandra-Worli Sea Link!
    pylon_col = (64, 68, 82)
    pylon_hi = (108, 104, 118)
    for px_off, s_py in ((0, cam_zoom),):
        # Curved A-frame legs sweeping gently inward
        l_base, r_base = 540 - int(250 * s_py), 540 + int(250 * s_py)
        l_top, r_top = 540 - int(66 * s_py), 540 + int(66 * s_py)
        top_y = int(hor_y - 680 * s_py)
        # Cable fans from left & right apexes down to bridge deck
        deck_y = int(hor_y + 115)
        for i in range(13):
            cy_a = top_y + 65 + i * int(34 * s_py)
            x_left = int(540 - 110 - i * 44 * s_py)
            x_right = int(540 + 110 + i * 44 * s_py)
            d.line([(l_top + 6, cy_a), (x_left, deck_y + 20)], fill=(235, 192, 140, 155), width=2)
            d.line([(r_top - 6, cy_a), (x_right, deck_y + 20)], fill=(235, 192, 140, 155), width=2)
        # Concrete pylon towers
        d.polygon([(l_base - 36, deck_y), (l_base + 12, deck_y), (l_top + 18, top_y), (l_top - 18, top_y)],
                  fill=pylon_col, outline=INK)
        d.polygon([(r_base - 12, deck_y), (r_base + 36, deck_y), (r_top + 18, top_y), (r_top - 18, top_y)],
                  fill=pylon_col, outline=INK)
        # Warm rim lighting on inner faces
        d.line([(l_base + 10, deck_y), (l_top + 16, top_y)], fill=pylon_hi, width=5)
        d.line([(r_base - 10, deck_y), (r_top - 16, top_y)], fill=pylon_hi, width=5)
        # Upper cross-beams
        for fy in (0.28, 0.48):
            yy = int(top_y + (deck_y - top_y) * fy)
            hw = int(66 + (250 - 66) * fy)
            d.rectangle((540 - hw + 4, yy, 540 + hw - 4, yy + 22), fill=pylon_col, outline=INK, width=2)

    # Perspective Asphalt Road Deck
    deck_top = hor_y + 115
    d.polygon([(310, deck_top), (770, deck_top), (W + 180, H), (-180, H)], fill=(44, 48, 56))
    # Concrete bridge side barriers
    d.polygon([(295, deck_top), (312, deck_top), (-160, H), (-210, H)], fill=(92, 98, 108))
    d.polygon([(768, deck_top), (785, deck_top), (W + 210, H), (W + 160, H)], fill=(92, 98, 108))
    # Double yellow center line
    d.polygon([(534, deck_top), (539, deck_top), (514, H), (496, H)], fill=YELLOW)
    d.polygon([(541, deck_top), (546, deck_top), (584, H), (566, H)], fill=YELLOW)
    # Dashed white lane lines
    for side in (-1, 1):
        for seg in range(5):
            p0 = seg * 0.21
            p1 = p0 + 0.11
            y0 = int(deck_top + (H - deck_top) * (p0 ** 1.55))
            y1 = int(deck_top + (H - deck_top) * (p1 ** 1.55))
            x0 = int(540 + side * (110 + 360 * (p0 ** 1.4)))
            x1 = int(540 + side * (110 + 360 * (p1 ** 1.4)))
            d.line([(x0, y0), (x1, y1)], fill=(230, 232, 238, 195), width=max(2, int(4 + 9 * p1)))

    # Warm glowing streetlamps along deck edges
    for side in (-1, 1):
        for k in range(4):
            p = 0.08 + k * 0.24
            ly_base = int(deck_top + (H - deck_top) * (p ** 1.4))
            lx = int(540 + side * (232 + 310 * (p ** 1.3)))
            lh = int(42 + 120 * p)
            d.line([(lx, ly_base), (lx, ly_base - lh)], fill=(38, 42, 52), width=max(2, int(3 + 4 * p)))
            gr = int(12 + 22 * p)
            d.ellipse((lx - gr, ly_base - lh - gr, lx + gr, ly_base - lh + gr), fill=(255, 224, 150, 95))
            d.ellipse((lx - 4, ly_base - lh - 4, lx + 4, ly_base - lh + 4), fill=(255, 248, 210))

    # Optional rolling battle fog layer
    if fog_alpha > 0:
        for fy in (deck_top + 10, deck_top + 60, deck_top + 130):
            drift = math.sin(t * 0.8 + fy * 0.03) * 60
            d.ellipse((-120 + drift, fy - 70, W + 120 + drift, fy + 85),
                      fill=(178, 190, 206, fog_alpha))


# ---------------- Zombie Horde Layer ----------------
def draw_zombie_horde(d: ImageDraw.ImageDraw, base_y=1080, t=0.0, scale=1.0, density=42):
    rng = random.Random(100)
    for i in range(density):
        row = i // 14  # 0 back, 2 front
        zsc = (0.48 + row * 0.22) * scale
        zx = rng.uniform(40, W - 40)
        zy = base_y + row * int(58 * scale) + math.sin(t * 3.8 + i) * 4
        # Body silhouette
        col = (72 + row * 12, 86 + row * 10, 68 + row * 8)
        d.rounded_rectangle((zx - 13 * zsc, zy - 68 * zsc, zx + 13 * zsc, zy - 22 * zsc),
                            radius=int(6 * zsc), fill=col, outline=INK, width=1)
        # Head
        d.ellipse((zx - 14 * zsc, zy - 96 * zsc, zx + 14 * zsc, zy - 68 * zsc),
                  fill=(112, 130, 102), outline=INK, width=1)
        # Glowing pale eerie zombie eyes
        for ex in (-5, 5):
            d.ellipse((zx + (ex - 2.5) * zsc, zy - 86 * zsc, zx + (ex + 2.5) * zsc, zy - 80 * zsc),
                      fill=(230, 255, 200))
        # Outstretched shambling arms
        d.line([(zx - 10 * zsc, zy - 60 * zsc), (zx - 22 * zsc, zy - 44 * zsc)], fill=col, width=max(2, int(5 * zsc)))
        d.line([(zx + 10 * zsc, zy - 60 * zsc), (zx + 22 * zsc, zy - 44 * zsc)], fill=col, width=max(2, int(5 * zsc)))


# ---------------- NEW VILLAIN: General Kaal ----------------
def draw_general_kaal(d: ImageDraw.ImageDraw, cx, feet_y, scale=1.0, t=0.0, laughing=False):
    s = scale
    bob = math.sin(t * (10.0 if laughing else 2.2)) * (9 if laughing else 5) * s
    oy = feet_y + bob
    lw = max(2, int(5 * s))

    # Dark cape / trenchcoat sweeping down
    d.polygon([
        (cx - 120 * s, oy - 340 * s), (cx + 120 * s, oy - 340 * s),
        (cx + 165 * s, oy - 10 * s), (cx - 165 * s, oy - 10 * s)
    ], fill=(22, 24, 30), outline=INK)
    # Boots
    for sx in (-46, 46):
        d.rounded_rectangle((cx + (sx - 24) * s, oy - 48 * s, cx + (sx + 24) * s, oy + 4 * s),
                            radius=int(10 * s), fill=(16, 16, 20), outline=INK, width=lw)
    # Gold brass shoulder epaulettes
    for side in (-1, 1):
        d.rounded_rectangle((cx + side * 118 * s - 28 * s, oy - 352 * s,
                             cx + side * 118 * s + 28 * s, oy - 322 * s),
                            radius=int(8 * s), fill=AMBER, outline=INK, width=lw)
    # Giant STOP sign staff held on left side
    st_x = cx - 150 * s
    d.line([(st_x, oy - 4 * s), (st_x - 16 * s, oy - 495 * s)], fill=STEEL_LIGHT, width=max(4, int(11 * s)))
    # Octagonal STOP sign
    sx_c, sy_c, sr = st_x - 18 * s, oy - 505 * s, 46 * s
    oct_pts = [(sx_c + sr * math.cos(math.radians(22.5 + 45 * k)),
                sy_c + sr * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    d.polygon(oct_pts, fill=RED, outline=WHITE)
    d.line(oct_pts + [oct_pts[0]], fill=WHITE, width=max(2, int(4 * s)))
    draw_text(d, sx_c, sy_c, "STOP", max(12, int(23 * s)), WHITE, kind="archivo")

    # Crossed-out Indian city highway boards around his chest: DELHI, JAIPUR, PUNE!
    cities = [("DELHI", oy - 270 * s, -5), ("JAIPUR", oy - 210 * s, 3), ("PUNE", oy - 150 * s, -2)]
    for name, by, ang in cities:
        bw, bh = int(172 * s), int(42 * s)
        d.rounded_rectangle((cx - bw // 2, by - bh // 2, cx + bw // 2, by + bh // 2),
                            radius=int(7 * s), fill=SIGN_GREEN, outline=WHITE, width=max(2, int(3 * s)))
        draw_text(d, cx, by, name, max(12, int(26 * s)), WHITE, kind="archivo")
        # Bold red strikethrough slash
        d.line([(cx - bw // 2 + 8 * s, by + bh // 2 - 6 * s),
                (cx + bw // 2 - 8 * s, by - bh // 2 + 6 * s)], fill=RED, width=max(3, int(6 * s)))

    # Skull Head
    hy = oy - 420 * s
    jaw_drop = (abs(math.sin(t * 16.0)) * 22 * s) if laughing else 0
    # Lower jaw
    d.rounded_rectangle((cx - 46 * s, hy + 28 * s + jaw_drop, cx + 46 * s, hy + 72 * s + jaw_drop),
                        radius=int(12 * s), fill=(230, 224, 212), outline=INK, width=lw)
    # Dark mouth cavity inside jaw when laughing
    if laughing:
        d.rounded_rectangle((cx - 38 * s, hy + 22 * s, cx + 38 * s, hy + 46 * s + jaw_drop),
                            radius=int(6 * s), fill=(24, 10, 12))
    # Main cranium
    d.ellipse((cx - 72 * s, hy - 74 * s, cx + 72 * s, hy + 44 * s), fill=(238, 232, 220), outline=INK, width=lw)
    # Upper teeth row
    for tx in range(-32, 36, 16):
        d.rectangle((cx + (tx - 6) * s, hy + 26 * s, cx + (tx + 6) * s, hy + 42 * s),
                    fill=WHITE, outline=INK, width=max(1, int(2 * s)))
    # Nose socket
    d.polygon([(cx, hy + 2 * s), (cx - 10 * s, hy + 18 * s), (cx + 10 * s, hy + 18 * s)], fill=INK)
    # Glowing red-orange eye sockets
    pulse = 1.0 + 0.22 * math.sin(t * 6.5)
    for side in (-1, 1):
        ex = cx + side * 28 * s
        ey = hy - 14 * s
        d.ellipse((ex - 20 * s, ey - 16 * s, ex + 20 * s, ey + 16 * s), fill=(26, 8, 8))
        gr = 24 * s * pulse
        d.ellipse((ex - gr, ey - gr * 0.8, ex + gr, ey + gr * 0.8), fill=(255, 90, 30, 110))
        d.ellipse((ex - 11 * s, ey - 9 * s, ex + 11 * s, ey + 9 * s), fill=(255, 190, 80))
        d.ellipse((ex - 5 * s, ey - 4 * s, ex + 5 * s, ey + 4 * s), fill=WHITE)

    # Dark Officer Cap with gold trim & mini skull badge
    d.polygon([(cx - 88 * s, hy - 58 * s), (cx + 88 * s, hy - 58 * s),
               (cx + 108 * s, hy - 98 * s), (cx - 108 * s, hy - 98 * s)],
              fill=(24, 26, 32), outline=INK)
    d.line([(cx - 88 * s, hy - 58 * s), (cx + 88 * s, hy - 58 * s)], fill=AMBER, width=max(3, int(6 * s)))
    d.ellipse((cx - 82 * s, hy - 66 * s, cx + 82 * s, hy - 44 * s), fill=(12, 14, 18), outline=INK, width=2)
    d.ellipse((cx - 12 * s, hy - 88 * s, cx + 12 * s, hy - 68 * s), fill=WHITE, outline=INK, width=2)


# ---------------- NEW HERO: Jawan Veer ----------------
def draw_jawan_back(d: ImageDraw.ImageDraw, cx, feet_y, scale=1.0, t=0.0):
    """Rear heroic silhouette of Jawan Veer facing the horde on Bandra-Worli Sea Link."""
    s = scale
    bob = math.sin(t * 2.4) * 4 * s
    oy = feet_y + bob
    lw = max(2, int(5 * s))
    # Shadow
    d.ellipse((cx - 72 * s, feet_y - 12 * s, cx + 72 * s, feet_y + 18 * s), fill=(0, 0, 0, 110))
    # Legs & boots
    for sx in (-24, 24):
        d.rounded_rectangle((cx + (sx - 16) * s, oy - 155 * s, cx + (sx + 16) * s, oy - 24 * s),
                            radius=int(10 * s), fill=GREEN_DARK, outline=INK, width=lw)
        d.rounded_rectangle((cx + (sx - 18) * s, oy - 30 * s, cx + (sx + 18) * s, oy + 4 * s),
                            radius=int(8 * s), fill=(32, 34, 38), outline=INK, width=lw)
    # Torso & shoulders
    d.rounded_rectangle((cx - 56 * s, oy - 305 * s, cx + 56 * s, oy - 148 * s),
                        radius=int(24 * s), fill=GREEN_MIL, outline=INK, width=lw)
    # Slung rifle barrel peeking above right shoulder
    d.line([(cx + 18 * s, oy - 220 * s), (cx + 76 * s, oy - 395 * s)], fill=INK, width=max(5, int(13 * s)))
    d.line([(cx + 18 * s, oy - 220 * s), (cx + 76 * s, oy - 395 * s)], fill=STEEL, width=max(3, int(7 * s)))
    # Tactical olive backpack
    d.rounded_rectangle((cx - 42 * s, oy - 294 * s, cx + 42 * s, oy - 178 * s),
                        radius=int(16 * s), fill=GREEN_DARK, outline=INK, width=lw)
    d.rounded_rectangle((cx - 32 * s, oy - 246 * s, cx + 32 * s, oy - 196 * s),
                        radius=int(10 * s), fill=GREEN_MIL, outline=INK, width=max(2, lw - 1))
    # Tiny Indian tricolor patch on upper backpack!
    d.rectangle((cx - 18 * s, oy - 278 * s, cx + 18 * s, oy - 270 * s), fill=SAFFRON)
    d.rectangle((cx - 18 * s, oy - 270 * s, cx + 18 * s, oy - 262 * s), fill=WHITE)
    d.rectangle((cx - 18 * s, oy - 262 * s, cx + 18 * s, oy - 254 * s), fill=INDIA_GREEN)
    # Head + Olive Steel Combat Helmet
    d.ellipse((cx - 42 * s, oy - 386 * s, cx + 42 * s, oy - 300 * s), fill=SKIN_DARK, outline=INK, width=lw)
    d.chord((cx - 52 * s, oy - 404 * s, cx + 52 * s, oy - 304 * s), start=180, end=360,
            fill=GREEN_MIL, outline=INK, width=lw)
    d.arc((cx - 42 * s, oy - 394 * s, cx + 42 * s, oy - 320 * s), start=200, end=300,
          fill=GREEN_LIGHT, width=max(2, int(6 * s)))


def draw_jawan_front(d: ImageDraw.ImageDraw, cx, feet_y, scale=1.0, t=0.0, blink=False):
    """Heroic front view of Jawan Veer — olive tactical uniform, helmet, tricolor patch & rifle."""
    s = scale
    bob = math.sin(t * 2.8) * 5 * s
    oy = feet_y + bob
    lw = max(2, int(5 * s))
    # Ground shadow
    d.ellipse((cx - 95 * s, feet_y - 14 * s, cx + 95 * s, feet_y + 20 * s), fill=(0, 0, 0, 105))
    # Legs & boots
    for sx in (-34, 34):
        d.rounded_rectangle((cx + (sx - 24) * s, oy - 190 * s, cx + (sx + 24) * s, oy - 28 * s),
                            radius=int(12 * s), fill=GREEN_DARK, outline=INK, width=lw)
        d.rounded_rectangle((cx + (sx - 26) * s, oy - 36 * s, cx + (sx + 26) * s, oy + 4 * s),
                            radius=int(10 * s), fill=(26, 28, 34), outline=INK, width=lw)
    # Torso (Olive Combat Uniform)
    d.rounded_rectangle((cx - 92 * s, oy - 388 * s, cx + 92 * s, oy - 180 * s),
                        radius=int(32 * s), fill=GREEN_MIL, outline=INK, width=lw)
    # Tactical Plate Carrier Vest
    d.rounded_rectangle((cx - 68 * s, oy - 366 * s, cx + 68 * s, oy - 208 * s),
                        radius=int(16 * s), fill=GREEN_DARK, outline=INK, width=lw)
    for px in (-48, -14, 20):
        d.rounded_rectangle((cx + px * s, oy - 270 * s, cx + (px + 28) * s, oy - 222 * s),
                            radius=int(5 * s), fill=STEEL, outline=INK, width=max(1, lw - 2))
    # Tricolor Patch on left chest!
    d.rectangle((cx - 52 * s, oy - 344 * s, cx - 10 * s, oy - 335 * s), fill=SAFFRON)
    d.rectangle((cx - 52 * s, oy - 335 * s, cx - 10 * s, oy - 326 * s), fill=WHITE)
    d.rectangle((cx - 52 * s, oy - 326 * s, cx - 10 * s, oy - 317 * s), fill=INDIA_GREEN)
    d.rectangle((cx - 52 * s, oy - 344 * s, cx - 10 * s, oy - 317 * s), outline=INK, width=2)

    # Neck & Head
    d.rectangle((cx - 24 * s, oy - 426 * s, cx + 24 * s, oy - 376 * s), fill=SKIN, outline=INK, width=lw)
    for ex in (-88, 88):
        d.ellipse((cx + (ex - 18) * s, oy - 504 * s, cx + (ex + 18) * s, oy - 462 * s), fill=SKIN, outline=INK, width=lw)
    d.ellipse((cx - 86 * s, oy - 578 * s, cx + 86 * s, oy - 404 * s), fill=SKIN, outline=INK, width=lw)
    # Determined eyes + brows
    for ex in (-32, 32):
        if blink:
            d.line([(cx + (ex - 16) * s, oy - 486 * s), (cx + (ex + 16) * s, oy - 486 * s)], fill=INK, width=max(3, int(6 * s)))
        else:
            d.ellipse((cx + (ex - 18) * s, oy - 502 * s, cx + (ex + 18) * s, oy - 468 * s), fill=WHITE, outline=INK, width=max(2, lw - 1))
            d.ellipse((cx + (ex - 9) * s, oy - 494 * s, cx + (ex + 9) * s, oy - 476 * s), fill=(44, 30, 20))
            d.ellipse((cx + (ex - 4) * s, oy - 489 * s, cx + (ex + 4) * s, oy - 481 * s), fill=INK)
            d.ellipse((cx + (ex - 5) * s, oy - 492 * s, cx + (ex + 1) * s, oy - 486 * s), fill=WHITE)
    # Serious determined angled brows
    d.line([(cx - 54 * s, oy - 524 * s), (cx - 12 * s, oy - 510 * s)], fill=(32, 24, 20), width=max(3, int(8 * s)))
    d.line([(cx + 54 * s, oy - 524 * s), (cx + 12 * s, oy - 510 * s)], fill=(32, 24, 20), width=max(3, int(8 * s)))
    # Subtle nose & firm mouth
    d.arc((cx - 8 * s, oy - 472 * s, cx + 8 * s, oy - 454 * s), start=20, end=160, fill=SKIN_DARK, width=max(2, int(4 * s)))
    d.line([(cx - 20 * s, oy - 434 * s), (cx + 20 * s, oy - 434 * s)], fill=INK, width=max(2, int(5 * s)))
    # Combat Steel Helmet + Chinstrap
    d.chord((cx - 104 * s, oy - 614 * s, cx + 104 * s, oy - 448 * s), start=180, end=360,
            fill=GREEN_MIL, outline=INK, width=lw)
    d.rounded_rectangle((cx - 106 * s, oy - 538 * s, cx + 106 * s, oy - 518 * s),
                        radius=int(8 * s), fill=GREEN_DARK, outline=INK, width=max(2, lw - 1))
    d.arc((cx - 72 * s, oy - 596 * s, cx + 32 * s, oy - 538 * s), start=200, end=320,
          fill=GREEN_LIGHT, width=max(3, int(9 * s)))
    # Diagonal Tactical Rifle held firmly across front!
    d.line([(cx - 108 * s, oy - 224 * s), (cx + 126 * s, oy - 344 * s)], fill=INK, width=max(8, int(22 * s)))
    d.line([(cx - 108 * s, oy - 224 * s), (cx + 126 * s, oy - 344 * s)], fill=STEEL, width=max(5, int(13 * s)))
    # Magazine + scope
    d.line([(cx + 6 * s, oy - 280 * s), (cx + 22 * s, oy - 234 * s)], fill=INK, width=max(4, int(13 * s)))
    d.line([(cx + 12 * s, oy - 306 * s), (cx + 52 * s, oy - 326 * s)], fill=STEEL_LIGHT, width=max(3, int(9 * s)))
    # Hands gripping rifle
    for hx, hy in ((cx - 32 * s, oy - 262 * s), (cx + 58 * s, oy - 308 * s)):
        d.ellipse((hx - 20 * s, hy - 20 * s, hx + 20 * s, hy + 20 * s), fill=SKIN, outline=INK, width=lw)


# ---------------- Scoreboard HUD ----------------
def draw_scoreboard_hud(d: ImageDraw.ImageDraw, day, total_days, zombies, soldiers, tanks, helis, t=0.0):
    bx0, by0, bx1, by1 = 68, 128, 1012, 272
    # Glass dark rounded card
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=28, fill=(20, 26, 36, 224), outline=(148, 163, 184, 150), width=3)
    # Divider
    d.line([(432, by0 + 26), (432, by1 - 24)], fill=(148, 163, 184, 120), width=3)
    # Red DAY X / 7 Pill on top border
    d.rounded_rectangle((416, by0 - 30, 664, by0 + 22), radius=26, fill=RED, outline=WHITE, width=4)
    draw_text(d, 540, by0 - 4, f"DAY {day} / {total_days}", 29, WHITE, kind="archivo")
    # Left: ZOMBIES
    draw_text(d, 250, by0 + 48, "ZOMBIES", 24, (203, 213, 225), kind="jakarta")
    z_str = f"{zombies:,}".replace(",", ",")
    draw_text(d, 250, by0 + 98, "1,00,000" if zombies == 100000 else z_str, 54, YELLOW, kind="archivo", stroke_w=4)
    # Right: AAPKI SENA
    draw_text(d, 720, by0 + 48, "AAPKI SENA", 24, (203, 213, 225), kind="jakarta")
    draw_soldier_icon(d, 514, by0 + 98, sc=1.18, fill=GREEN_LIGHT)
    draw_text(d, 562, by0 + 98, str(soldiers), 44, ORANGE_RED if soldiers == 0 else WHITE, kind="archivo", anchor="lm")
    draw_tank_icon(d, 664, by0 + 98, sc=1.08, fill=GREEN_LIGHT)
    draw_text(d, 722, by0 + 98, str(tanks), 44, ORANGE_RED if tanks == 0 else WHITE, kind="archivo", anchor="lm")
    draw_heli_icon(d, 846, by0 + 98, sc=1.06, fill=GREEN_LIGHT, rotor_phase=t * 14.0)
    draw_text(d, 908, by0 + 98, str(helis), 44, ORANGE_RED if helis == 0 else WHITE, kind="archivo", anchor="lm")


# ---------------- Hormozi Pop Captions (Zero-Lag) ----------------
def draw_pop_captions(d: ImageDraw.ImageDraw, words_timed: list, t: float):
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

    f0 = get_font("archivo", 68)
    base_sz = 68
    space_w = d.textlength(" ", font=f0) * 1.85
    tot_w = sum(d.textlength(it["word"], font=f0) for it in page) + space_w * max(0, len(page) - 1)
    if tot_w > 930:
        base_sz = max(44, int(base_sz * (930 / tot_w)))
        f0 = get_font("archivo", base_sz)
        space_w = d.textlength(" ", font=f0) * 1.85

    widths = [d.textlength(it["word"], font=f0) for it in page]
    row_w = sum(widths) + space_w * max(0, len(page) - 1)
    x = 540 - row_w / 2
    base_y = 1660

    hot_words = {"zombies.", "kaal.", "mumbai", "hans", "pada!", "tank!", "helicopter!", "tabaah", "kaun"}
    for off_i, (it, ww) in enumerate(zip(page, widths)):
        gi = p0 + off_i
        if gi == active_i:
            wt = max(0.0, t - it["start"])
            bp = ease_out_back(wt, 0.13)
            pop_sc = 1.0 + 0.14 * bp if wt < 0.13 else 1.05
            lift = -10 * bp if wt < 0.13 else -4
            cw = it["word"].strip(".,!?").lower()
            hl = ORANGE_RED if cw in hot_words else YELLOW
            draw_text(d, x + ww / 2, base_y + lift, it["word"], int(round(base_sz * pop_sc)),
                      hl, kind="archivo", stroke_w=12, stroke_fill=BLACK, shadow=True)
        else:
            draw_text(d, x + ww / 2, base_y, it["word"], base_sz,
                      WHITE, kind="archivo", stroke_w=11, stroke_fill=BLACK, shadow=True)
        x += ww + space_w


def render_jawan_reel(script_path: str, timings_path: str, out_mp4: str):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    n_frames = timings["n_frames"]
    duration = timings["duration"]
    scenes_meta = timings["scenes"]
    day = script["day"]
    total_days = script["total_days"]
    zombies = script["zombies"]

    sky_dusk = make_sky_gradient((38, 42, 74), (132, 76, 86), (235, 168, 108))
    sky_boss = make_sky_gradient((24, 18, 32), (88, 28, 38), (186, 84, 58))
    sky_hero = make_sky_gradient((12, 34, 58), (34, 82, 114), (112, 168, 198))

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
            blink = ((t % 3.3) < 0.11) and st > 0.25

            if sid == "boss":
                img = sky_boss.copy()
            elif sid == "rules":
                img = sky_hero.copy()
            else:
                img = sky_dusk.copy()
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "hook":
                # Epic wide establishing shot: Bandra-Worli Sea Link + General Kaal + Horde + lone Jawan Veer
                zoom = 1.0 + 0.04 * (st / max(0.1, sm["end"] - sm["start"]))
                draw_sea_link_bridge(d, t, cam_zoom=zoom, fog_alpha=24)
                draw_zombie_horde(d, base_y=1055, t=t, scale=0.82, density=38)
                draw_general_kaal(d, 540, 1140, scale=0.52, t=t, laughing=False)
                draw_jawan_back(d, 410, 1525, scale=1.08, t=t)

                # Giant Title Block at top (matching reference aesthetic!)
                d.rounded_rectangle((74, 158, 286, 224), radius=33, fill=RED, outline=WHITE, width=5)
                draw_text(d, 180, 191, f"DAY {day}", 38, WHITE, kind="archivo")
                draw_text(d, 540, 315, "1 JAWAN", 118, WHITE, kind="archivo", stroke_w=13, shadow=True)
                draw_text(d, 540, 425, "vs 1,00,000 ZOMBIES", 64, YELLOW, kind="archivo", stroke_w=9, shadow=True)

            elif sid == "hero":
                draw_sea_link_bridge(d, t, cam_zoom=1.06, fog_alpha=18)
                draw_zombie_horde(d, base_y=1040, t=t, scale=0.55, density=28)
                draw_scoreboard_hud(d, day, total_days, zombies, 0, 0, 0, t=t)
                # Hero close-up push-in on Jawan Veer
                hsc = 1.24 + 0.06 * min(1.0, st / 3.0)
                draw_jawan_front(d, 540, 1550, scale=hsc, t=t, blink=blink)
                # Tactical badge
                bsc = ease_out_back(st - 0.5, 0.32)
                if bsc > 0.05:
                    bw, bh = int(520 * bsc), int(76 * bsc)
                    d.rounded_rectangle((540 - bw // 2, 410 - bh // 2, 540 + bw // 2, 410 + bh // 2),
                                        radius=38, fill=(20, 26, 36, 235), outline=YELLOW, width=5)
                    if bsc > 0.7:
                        draw_text(d, 540, 410, "1 RIFLE • 30 GOLIYAAN", 34, YELLOW, kind="archivo")

            elif sid == "boss":
                laugh_t = next((w["start"] for w in sm["words"] if "hans" in w["word"].lower()), sm["end"] - 1.5)
                is_laugh = (t >= laugh_t - 0.15)
                draw_sea_link_bridge(d, t, cam_zoom=1.12, fog_alpha=32)
                draw_zombie_horde(d, base_y=1110, t=t, scale=0.92, density=40)
                draw_scoreboard_hud(d, day, total_days, zombies, 0, 0, 0, t=t)
                shx = math.sin(t * 42) * 10 if is_laugh else 0
                draw_general_kaal(d, 540 + shx, 1465, scale=1.32, t=t, laughing=is_laugh)

                # Comic red HA! HA! HA! burst synced to laugh moment!
                if is_laugh:
                    pops = [(230, 560, -14, 0.0), (845, 595, 12, 0.16), (195, 920, -10, 0.32),
                            (870, 935, 15, 0.48), (260, 1220, -12, 0.64)]
                    for hx, hy, ang, delay in pops:
                        psc = ease_out_back(t - (laugh_t - 0.1) - delay, 0.24)
                        if psc > 0.05:
                            draw_text(d, hx, hy, "HA!", int(106 * min(1.08, psc)),
                                      ORANGE_RED, kind="archivo", stroke_w=10, shadow=True)

            elif sid == "rules":
                draw_sea_link_bridge(d, t, cam_zoom=1.0, fog_alpha=14)
                draw_scoreboard_hud(d, day, total_days, zombies, 0, 0, 0, t=t)
                draw_text(d, 540, 395, "SECRET HATHIYAAR:", 52, WHITE, kind="archivo", stroke_w=8, shadow=True)
                draw_text(d, 540, 485, "TUM!", 106, YELLOW, kind="archivo", stroke_w=12, shadow=True)

                # 2x2 Tactical Rule Cards popping on EXACT spoken word cues!
                cue_like = next((w["start"] for w in sm["words"] if "like" in w["word"].lower()), sm["start"] + 1.5)
                cue_fol = next((w["start"] for w in sm["words"] if "follow" in w["word"].lower()), sm["start"] + 3.0)
                cue_shr = next((w["start"] for w in sm["words"] if "share" in w["word"].lower()), sm["start"] + 4.5)
                cue_cmt = next((w["start"] for w in sm["words"] if "comment" in w["word"].lower()), sm["start"] + 6.0)

                cards = [
                    (300, 740, cue_like, "1 LIKE", "+2 JAWAN", "soldier", RED),
                    (780, 740, cue_fol, "1 FOLLOW", "+10 JAWAN", "soldier", SAFFRON),
                    (300, 1080, cue_shr, "1 SHARE", "+1 TANK", "tank", YELLOW),
                    (780, 1080, cue_cmt, "1 COMMENT", "+1 HELI", "heli", CYAN_GHOST),
                ]
                for cx0, cy0, cue_t, top_lbl, bot_lbl, ico, accent in cards:
                    sc_c = ease_out_back(t - (cue_t - 0.12), 0.30)
                    if sc_c <= 0.05:
                        continue
                    cw, ch = int(420 * min(1.04, sc_c)), int(285 * min(1.04, sc_c))
                    d.rounded_rectangle((cx0 - cw // 2, cy0 - ch // 2, cx0 + cw // 2, cy0 + ch // 2),
                                        radius=32, fill=(14, 24, 38, 232), outline=accent, width=6)
                    if sc_c > 0.65:
                        draw_text(d, cx0, cy0 - 82, top_lbl, 36, accent, kind="archivo")
                        if ico == "soldier":
                            draw_soldier_icon(d, cx0 - 34, cy0 + 2, sc=1.45, fill=GREEN_LIGHT)
                            draw_soldier_icon(d, cx0 + 34, cy0 + 2, sc=1.45, fill=GREEN_LIGHT)
                        elif ico == "tank":
                            draw_tank_icon(d, cx0, cy0 + 2, sc=2.2, fill=GREEN_LIGHT)
                        else:
                            draw_heli_icon(d, cx0, cy0 + 2, sc=2.05, fill=GREEN_LIGHT, rotor_phase=t * 16.0)
                        draw_text(d, cx0, cy0 + 92, bot_lbl, 42, WHITE, kind="archivo", stroke_w=5)

                # Small determined Jawan Veer standing ready at bottom-center above captions
                draw_jawan_front(d, 540, 1555, scale=0.62, t=t, blink=blink)

            elif sid == "cta":
                draw_sea_link_bridge(d, t, cam_zoom=1.02, fog_alpha=38)
                draw_zombie_horde(d, base_y=1060, t=t, scale=0.76, density=36)
                draw_general_kaal(d, 540, 1140, scale=0.46, t=t, laughing=False)
                draw_scoreboard_hud(d, day, total_days, zombies, 0, 0, 0, t=t)

                # Translucent holographic ghostly reinforcements rising behind Veer!
                ghost_a = int(125 * min(1.0, max(0.0, (st - 0.4) / 1.0)))
                if ghost_a > 10:
                    gcol = (103, 232, 249, ghost_a)
                    for gx in (210, 315, 765, 870):
                        draw_soldier_icon(d, gx, 1385, sc=2.6, fill=gcol, outline=(255, 255, 255, ghost_a))
                    draw_tank_icon(d, 800, 1280, sc=3.2, fill=gcol, outline=(255, 255, 255, ghost_a))
                    draw_heli_icon(d, 265, 690 + math.sin(t * 2.5) * 14, sc=3.1, fill=gcol,
                                   outline=(255, 255, 255, ghost_a), rotor_phase=t * 18.0)

                draw_jawan_back(d, 540, 1530, scale=1.02, t=t)
                draw_text(d, 540, 390, "DAY 7: JEET YA TABAHI?", 58, YELLOW, kind="archivo", stroke_w=9, shadow=True)
                draw_text(d, 540, 475, "COMMENT: \"JAI HIND\"", 50, WHITE, kind="archivo", stroke_w=8, shadow=True)

            # Top retention progress bar
            d.rectangle((0, 0, W, 14), fill=(0, 0, 0, 140))
            prog = min(1.0, max(0.0, t / max(0.01, duration)))
            d.rectangle((0, 0, int(W * prog), 14), fill=ORANGE_RED if sid == "boss" else YELLOW)

            draw_pop_captions(d, sm.get("words", []), t)
            proc.stdin.write(img.tobytes())
            if fi % 150 == 0:
                print(f"Rendered {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"DONE! Saved {out_mp4}")


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/new_series/src/script_day1.json"
    tp = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/new_series/output/timings_jawan_day1.json"
    op = sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/new_series/output/reel_jawan_day1.mp4"
    render_jawan_reel(sp, tp, op)
