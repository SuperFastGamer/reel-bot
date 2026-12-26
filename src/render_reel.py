import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/antigravity/reel-bot"
W, H = 1080, 1920  # Full HD 9:16 per gaming-pc-100day-reel-style blueprint
FPS = 30

ARCHIVO_PATH = os.path.join(ROOT, "assets/fonts/ArchivoBlack-Regular.ttf")
NOTO_BLACK_PATH = os.path.join(ROOT, "assets/fonts/NotoSans-Black.ttf")
JAKARTA_PATH = os.path.join(ROOT, "assets/fonts/PlusJakartaSans.ttf")

_FCACHE = {}


def get_font(kind: str, size: int):
    key = (kind, int(size))
    if key in _FCACHE:
        return _FCACHE[key]
    if kind == "archivo":
        f = ImageFont.truetype(ARCHIVO_PATH, int(size))
    elif kind == "noto_black":
        f = ImageFont.truetype(NOTO_BLACK_PATH, int(size))
        try:
            f.set_variation_by_name("Black")
        except Exception:
            pass
    else:
        f = ImageFont.truetype(JAKARTA_PATH, int(size))
        try:
            f.set_variation_by_name("Bold")
        except Exception:
            pass
    _FCACHE[key] = f
    return f


def split_rupee_runs(text: str):
    """Split text into runs so ₹ always renders cleanly with Noto Sans Black (no missing glyph boxes!)."""
    if "₹" not in text:
        return [("archivo", text)]
    runs, buf, is_r = [], "", (text[0] == "₹")
    for ch in text:
        cr = (ch == "₹")
        if cr != is_r:
            runs.append(("noto_black" if is_r else "archivo", buf))
            buf, is_r = ch, cr
        else:
            buf += ch
    if buf:
        runs.append(("noto_black" if is_r else "archivo", buf))
    return runs


def smart_measure(d: ImageDraw.ImageDraw, text: str, size: int, primary="archivo") -> float:
    w = 0.0
    for kind, seg in split_rupee_runs(text):
        use = "noto_black" if kind == "noto_black" else primary
        w += d.textlength(seg, font=get_font(use, size))
    return w


def draw_smart_text(d: ImageDraw.ImageDraw, cx, cy, text: str, size: int, fill,
                    primary="archivo", stroke_w=0, stroke_fill=(0, 0, 0), shadow=False, anchor="mm"):
    """Draw centered/left text with seamless ₹ glyph fallback, bold stroke, and optional shadow."""
    total_w = smart_measure(d, text, size, primary)
    x = cx - total_w / 2 if anchor.startswith("m") else cx
    for kind, seg in split_rupee_runs(text):
        use = "noto_black" if kind == "noto_black" else primary
        f = get_font(use, size)
        sw = d.textlength(seg, font=f)
        if shadow:
            d.text((x + 3, cy + 6), seg, font=f, fill=(0, 0, 0, 175), anchor="lm",
                   stroke_width=stroke_w, stroke_fill=(0, 0, 0, 175))
        d.text((x, cy), seg, font=f, fill=fill, anchor="lm",
               stroke_width=stroke_w, stroke_fill=stroke_fill if stroke_w > 0 else None)
        x += sw


# Exact Blueprint Color Palettes
CREAM_SKY = (245, 221, 183)       # #F5DDB7
CREAM_GLOW = (255, 238, 208)
BROWN_GROUND = (171, 116, 67)     # #AB7443
RAIN_SKY = (134, 145, 172)        # #8691AC
RAIN_GROUND = (99, 68, 46)        # #63442E
TEAR_BLUE = (72, 187, 255)        # #48BBFF
SUN_A = (255, 232, 163)           # #FFE8A3
SUN_B = (255, 204, 77)            # #FFCC4D
NAVY_A = (6, 33, 55)              # #062137
NAVY_B = (18, 60, 96)             # #123C60

# Mascot v2 Colors
SKIN = (224, 169, 126)            # #E0A97E
CHEEK = (238, 130, 124)           # #EE827C
EYE_BROWN = (58, 34, 20)          # #3A2214
HAIR = (32, 24, 22)               # #201816
HAIR_HI = (68, 52, 46)            # #44342E
HP_DARK = (24, 32, 48)            # #182030
CYAN = (34, 211, 238)             # #22D3EE
HOODIE = (37, 99, 235)            # #2563EB
HOODIE_TRIM = (29, 78, 216)       # #1D4ED8
JOGGERS = (51, 65, 85)            # #334155

YELLOW = (250, 204, 21)           # #FACC15
GREEN = (34, 197, 94)
RED = (239, 68, 68)
PINK = (251, 113, 133)
WHITE = (255, 255, 255)
INK = (15, 18, 24)
BLACK = (0, 0, 0)


def ease_out_back(t: float, dur: float = 0.36) -> float:
    if t <= 0:
        return 0.0
    if t >= dur:
        return 1.0
    x = t / dur
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * math.pow(x - 1.0, 3) + c1 * math.pow(x - 1.0, 2)


def draw_sunburst(d: ImageDraw.ImageDraw, cx, cy, col_a, col_b, n_rays, angle_deg):
    d.rectangle((0, 0, W, H), fill=col_a)
    r = math.hypot(W, H) * 1.15
    step = 2 * math.pi / n_rays
    base = math.radians(angle_deg)
    for i in range(0, n_rays, 2):
        a0 = base + i * step
        a1 = base + (i + 1) * step
        d.polygon([(cx, cy), (cx + r * math.cos(a0), cy + r * math.sin(a0)),
                   (cx + r * math.cos(a1), cy + r * math.sin(a1))], fill=col_b)


def draw_heart(d, cx, cy, r, fill):
    d.ellipse((cx - r, cy - r, cx, cy), fill=fill)
    d.ellipse((cx, cy - r, cx + r, cy), fill=fill)
    d.polygon([(cx - r * 1.02, cy - r * 0.25), (cx + r * 1.02, cy - r * 0.25), (cx, cy + r * 1.15)], fill=fill)


def draw_star(d, cx, cy, r_out, fill):
    pts = [(cx + (r_out if i % 2 == 0 else r_out * 0.44) * math.cos(-math.pi / 2 + i * math.pi / 5),
            cy + (r_out if i % 2 == 0 else r_out * 0.44) * math.sin(-math.pi / 2 + i * math.pi / 5))
           for i in range(10)]
    d.polygon(pts, fill=fill)


def draw_sparkle(d, cx, cy, r, fill=WHITE):
    if r <= 1:
        return
    pts = [(cx + (r if i % 2 == 0 else r * 0.24) * math.cos(i * math.pi / 4),
            cy + (r if i % 2 == 0 else r * 0.24) * math.sin(i * math.pi / 4))
           for i in range(8)]
    d.polygon(pts, fill=fill)


def draw_sticker(base: Image.Image, cx, cy, text, bg, fg=WHITE, angle=0, icon=None, font_sz=34, scale=1.0):
    if scale <= 0.04:
        return
    tmp = ImageDraw.Draw(base)
    tw = smart_measure(tmp, text, font_sz, "archivo")
    icon_slot = 54 if icon else 0
    pad_l = 36
    pad_r = 36
    gap = 12 if icon else 0
    pw = int(pad_l + icon_slot + gap + tw + pad_r)
    ph = int(font_sz + 40)
    pad = 22
    st = Image.new("RGBA", (pw + pad * 2, ph + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    # Soft drop shadow
    d.rounded_rectangle((pad - 3, pad + 6, pad + pw + 7, pad + ph + 12), radius=(ph + 8) // 2, fill=(0, 0, 0, 90))
    # Thick white die-cut border
    d.rounded_rectangle((pad - 7, pad - 7, pad + pw + 7, pad + ph + 7), radius=(ph + 14) // 2, fill=WHITE)
    d.rounded_rectangle((pad, pad, pad + pw, pad + ph), radius=ph // 2, fill=bg, outline=INK, width=5)
    ty = pad + ph / 2
    icx = pad + pad_l + 18
    if icon == "heart":
        draw_heart(d, icx, ty + 2, 13, WHITE)
    elif icon == "broken":
        draw_heart(d, icx, ty + 2, 13, YELLOW)
        d.line([(icx, ty - 11), (icx - 5, ty), (icx + 3, ty + 5), (icx - 2, ty + 16)], fill=INK, width=4)
    elif icon == "star":
        draw_star(d, icx, ty, 15, YELLOW)
    elif icon == "clock":
        d.ellipse((icx - 14, ty - 14, icx + 14, ty + 14), fill=WHITE, outline=INK, width=3)
        d.line([(icx, ty), (icx, ty - 8)], fill=INK, width=3)
        d.line([(icx, ty), (icx + 6, ty + 3)], fill=RED, width=3)
    text_cx = pad + pad_l + icon_slot + gap + tw / 2
    draw_smart_text(d, text_cx, ty, text, font_sz, fg, primary="archivo", anchor="mm")
    rot = st.rotate(angle, resample=Image.BICUBIC, expand=True)
    if abs(scale - 1.0) > 0.02:
        rot = rot.resize((max(2, int(rot.width * scale)), max(2, int(rot.height * scale))), Image.BILINEAR)
    base.paste(rot, (int(cx) - rot.width // 2, int(cy) - rot.height // 2), rot)


def draw_arm_2seg(d, sh, el, ha, col_sleeve, w=40, outline=5):
    """Articulated 2-segment arm (shoulder -> elbow -> hand) with bold cartoon outline."""
    pts = [sh, el, ha]
    d.line(pts, fill=INK, width=w + outline * 2, joint="curve")
    d.line(pts, fill=col_sleeve, width=w, joint="curve")
    # Small joint cap + hand
    d.ellipse((sh[0] - w * 0.45, sh[1] - w * 0.45, sh[0] + w * 0.45, sh[1] + w * 0.45), fill=col_sleeve)
    hr = w * 0.56
    d.ellipse((ha[0] - hr, ha[1] - hr, ha[0] + hr, ha[1] + hr), fill=SKIN, outline=INK, width=outline)


def draw_mascot_v2(d: ImageDraw.ImageDraw, cx, feet_y, scale=1.0, pose="point",
                   mouth_open=0.0, blink=False, blush=True, tear_phase=0.0,
                   bounce=0.0, t=0.0, head_nod=0.0):
    """Mascot v2 matching gaming-pc-100day-reel-style blueprint with articulated 2-segment arms."""
    sc = scale
    ox = cx
    oy = feet_y - bounce
    lw = max(3, int(round(5 * sc)))

    def p(x, y):
        return (ox + x * sc, oy + y * sc)

    def r(x0, y0, x1, y1):
        return (ox + x0 * sc, oy + y0 * sc, ox + x1 * sc, oy + y1 * sc)

    # Ground shadow
    sh_sc = max(0.7, 1.0 - bounce * 0.008)
    d.ellipse((ox - 125 * sc * sh_sc, feet_y - 16 * sc, ox + 125 * sc * sh_sc, feet_y + 20 * sc),
              fill=(0, 0, 0, 65))

    # --- Charcoal Joggers & White High-Top Sneakers w/ Blue Sole Trim ---
    for lx in (-44, 44):
        d.rounded_rectangle(r(lx - 29, -182, lx + 29, -38), radius=int(14 * sc),
                            fill=JOGGERS, outline=INK, width=lw)
        # Sneaker cuff + body
        d.rounded_rectangle(r(lx - 38, -46, lx + 38, 4), radius=int(18 * sc),
                            fill=WHITE, outline=INK, width=lw)
        # Blue sole trim
        d.rectangle(r(lx - 37, -14, lx + 37, 2), fill=HOODIE, outline=INK, width=max(2, lw - 1))
        # Shoe lace bar
        d.line([p(lx - 18, -32), p(lx + 18, -32)], fill=INK, width=max(2, lw - 1))

    # --- Articulated 2-Segment Arms (natural dual-arm motion + pose variation!) ---
    aw = int(round(44 * sc))
    speak_swing = (math.sin(t * 6.4) * (10 + 18 * mouth_open)) * sc
    if pose == "point":
        # Left arm alternates naturally between open-palm emphasis & hip sway (never frozen!)
        l_phase = (t * 0.65) % 2.0
        l_lift = max(0.0, math.sin(l_phase * math.pi)) * 74
        l_sw = math.sin(t * 3.8) * 18
        draw_arm_2seg(d, p(-90, -325),
                      p(-148 - l_sw * 0.3, -252 - l_lift * 0.45),
                      p(-136 - l_sw * 0.7 - l_lift * 0.25, -184 - l_lift + math.sin(t * 5.2) * 12),
                      HOODIE, aw, lw)
        # Right arm gestures expressively in rhythm with speech
        gest_y = math.sin(t * 4.8) * 24 + speak_swing * 0.6
        gest_x = math.cos(t * 3.4) * 16
        draw_arm_2seg(d, p(90, -325),
                      p(172 + gest_x * 0.4, -308 + gest_y * 0.45),
                      p(236 + gest_x, -348 + gest_y), HOODIE, aw, lw)
    elif pose == "sad":
        sh = math.sin(t * 2.2) * 10
        draw_arm_2seg(d, p(-90, -325), p(-136, -246 + sh * 0.4), p(-128, -172 + sh), HOODIE, aw, lw)
        draw_arm_2seg(d, p(90, -325), p(136, -246 + sh * 0.4), p(128, -172 + sh), HOODIE, aw, lw)
    elif pose == "cheer":
        # Fix #5: Cycle through natural pose variations instead of holding both arms straight up!
        sub_p = t % 6.0
        if sub_p < 1.9:
            # Phase A: Alternating energetic fist pumps
            lp = math.sin(t * 8.5) * 38
            rp = math.sin(t * 8.5 + math.pi) * 38
            draw_arm_2seg(d, p(-90, -325), p(-164, -365 + lp * 0.35), p(-178, -468 + lp), HOODIE, aw, lw)
            draw_arm_2seg(d, p(90, -325), p(164, -365 + rp * 0.35), p(178, -468 + rp), HOODIE, aw, lw)
        elif sub_p < 3.9:
            # Phase B: Confident left hand on hip + right arm gesturing toward PC desk!
            hl = math.sin(t * 4.5) * 10
            draw_arm_2seg(d, p(-90, -325), p(-156, -264 + hl * 0.3), p(-112, -198 + hl), HOODIE, aw, lw)
            rp = math.sin(t * 5.8) * 20
            draw_arm_2seg(d, p(90, -325), p(176, -310 + rp * 0.4), p(246, -356 + rp), HOODIE, aw, lw)
        else:
            # Phase C: Lower happy open-arms bounce
            wb = math.sin(t * 7.2) * 26
            draw_arm_2seg(d, p(-90, -325), p(-166, -328 + wb * 0.4), p(-196, -396 + wb), HOODIE, aw, lw)
            draw_arm_2seg(d, p(90, -325), p(166, -328 - wb * 0.4), p(196, -396 - wb), HOODIE, aw, lw)
    elif pose == "namaste":
        pass  # Drawn in front of torso below so clasped hands sit cleanly over chest
    elif pose == "wave_up":
        idle_l = math.sin(t * 3.4) * 20
        draw_arm_2seg(d, p(-90, -325), p(-144, -252 + idle_l * 0.35), p(-138 - idle_l * 0.6, -186 + idle_l * 0.5), HOODIE, aw, lw)
        wg = math.sin(t * 7.2) * 22
        draw_arm_2seg(d, p(90, -325), p(158, -365), p(182 + wg, -456), HOODIE, aw, lw)

    # --- Torso: Royal-Blue Open Zip Hoodie (#2563EB) + Darker Trim (#1D4ED8) ---
    d.rounded_rectangle(r(-102, -362, 102, -168), radius=int(36 * sc),
                        fill=HOODIE, outline=INK, width=lw)
    d.rectangle(r(-48, -356, -34, -172), fill=HOODIE_TRIM)
    d.rectangle(r(34, -356, 48, -172), fill=HOODIE_TRIM)
    d.rectangle(r(-36, -358, 36, -172), fill=WHITE, outline=INK, width=max(2, lw - 1))
    d.polygon([p(56, -310), p(74, -296), p(56, -282), p(38, -296)], fill=CYAN, outline=INK, width=max(1, lw - 2))
    for px in (-78, 48):
        d.rounded_rectangle(r(px, -252, px + 30, -192), radius=int(8 * sc),
                            fill=HOODIE_TRIM, outline=INK, width=max(2, lw - 1))
    sw = math.sin(t * 4.0) * 8
    for dx in (-32, 32):
        d.line([p(dx, -354), p(dx + sw, -286)], fill=WHITE, width=max(2, int(5 * sc)))
        d.ellipse(r(dx + sw - 6, -288, dx + sw + 6, -276), fill=WHITE, outline=INK, width=max(1, lw - 2))

    if pose == "namaste":
        draw_arm_2seg(d, p(-88, -318), p(-128, -238), p(-22, -268), HOODIE, aw, lw)
        draw_arm_2seg(d, p(88, -318), p(128, -238), p(22, -268), HOODIE, aw, lw)
        d.polygon([p(-26, -262), p(0, -330), p(26, -262), p(0, -246)], fill=SKIN, outline=INK, width=lw)
        d.line([p(0, -326), p(0, -252)], fill=INK, width=max(2, lw - 2))

    # --- Head (with gentle RMS nod!) ---
    ny = head_nod * 10 * sc

    # --- Headphone Back Band (drawn BEHIND neck so it wraps naturally around back of neck) ---
    d.arc(r(-64, -380, 64, -310), start=188, end=352, fill=INK, width=max(7, int(22 * sc)))
    d.arc(r(-64, -380, 64, -310), start=188, end=352, fill=HP_DARK, width=max(5, int(14 * sc)))
    d.arc(r(-58, -375, 58, -316), start=205, end=335, fill=(72, 86, 112), width=max(2, int(4 * sc)))
    # Side curving neck-wrap bands connecting back band down into the front yokes seamlessly
    for side in (-1, 1):
        d.line([p(side * 61, -348), p(side * 64, -330), p(side * 54, -318)],
               fill=INK, width=max(7, int(20 * sc)), joint="curve")
        d.line([p(side * 61, -348), p(side * 64, -330), p(side * 54, -318)],
               fill=HP_DARK, width=max(5, int(12 * sc)), joint="curve")
        d.line([p(side * 61, -348), p(side * 64, -330), p(side * 54, -318)],
               fill=(72, 86, 112), width=max(2, int(4 * sc)), joint="curve")

    d.rectangle(r(-24, -396, 24, -346), fill=SKIN, outline=INK, width=lw)
    for ex in (-108, 108):
        d.ellipse(r(ex - 22, -504 + ny / sc, ex + 22, -456 + ny / sc), fill=SKIN, outline=INK, width=lw)
    d.ellipse(r(-108, -592 + ny / sc, 108, -382 + ny / sc), fill=SKIN, outline=INK, width=lw)

    # --- Swept Dark-Brown Hair + Subtle Highlight Crest ---
    hair_pts = [
        p(-112, -496 + ny / sc), p(-118, -558 + ny / sc), p(-86, -612 + ny / sc),
        p(-20, -634 + ny / sc), p(48, -628 + ny / sc), p(96, -598 + ny / sc),
        p(118, -546 + ny / sc), p(110, -496 + ny / sc),
        p(82, -536 + ny / sc), p(38, -542 + ny / sc), p(-12, -562 + ny / sc),
        p(-56, -540 + ny / sc), p(-90, -534 + ny / sc),
    ]
    d.polygon(hair_pts, fill=HAIR, outline=INK)
    d.line(hair_pts + [hair_pts[0]], fill=INK, width=lw)
    d.arc(r(-64, -614 + ny / sc, 46, -560 + ny / sc), start=200, end=330, fill=HAIR_HI, width=max(3, int(10 * sc)))

    # --- Connected Front Collar Headphones (One Single Piece wrapping from behind neck onto chest) ---
    # 1) Lower continuous curved front yoke joining left & right sides right under the chin/neck edge
    d.arc(r(-64, -372, 64, -310), start=14, end=166, fill=INK, width=max(6, int(15 * sc)))
    d.arc(r(-64, -372, 64, -310), start=14, end=166, fill=HP_DARK, width=max(4, int(9 * sc)))
    d.arc(r(-54, -365, 54, -316), start=24, end=156, fill=(72, 86, 112), width=max(2, int(3 * sc)))
    # 2) Symmetric left & right earcups connected via thick yoke arms, resting naturally on collar/chest
    for side in (-1, 1):
        # Connected curved silver/dark slider arm from behind-neck band into earcup top
        d.line([p(side * 60, -352), p(side * 58, -334), p(side * 50, -316)],
               fill=INK, width=max(5, int(13 * sc)), joint="curve")
        d.line([p(side * 60, -352), p(side * 58, -334), p(side * 50, -316)],
               fill=(148, 163, 184), width=max(2, int(6 * sc)), joint="curve")
        # Inner soft dark cushion facing center of chest/collar
        cx_cup = side * 46
        px_in = side * 34
        d.rounded_rectangle(r(px_in - 9, -346, px_in + 9, -290), radius=int(9 * sc),
                            fill=(36, 42, 54), outline=INK, width=max(2, lw - 1))
        # Outer matte-dark oval earcup shell with glowing cyan RGB strip
        d.rounded_rectangle(r(cx_cup - 15, -350, cx_cup + 15, -286), radius=int(14 * sc),
                            fill=HP_DARK, outline=INK, width=max(2, lw - 1))
        d.rounded_rectangle(r(cx_cup - 7, -335, cx_cup + 7, -301), radius=int(7 * sc),
                            fill=HP_DARK, outline=CYAN, width=max(2, int(4 * sc)))
        d.line([p(cx_cup, -327), p(cx_cup, -309)], fill=CYAN, width=max(2, int(3.5 * sc)))
    # Subtle tucked boom mic arm connected cleanly to left earcup
    d.line([p(-46, -292), p(-28, -278), p(-12, -282)], fill=INK, width=max(3, int(6 * sc)), joint="curve")
    d.line([p(-46, -292), p(-28, -278), p(-12, -282)], fill=(100, 116, 139), width=max(1, int(2.5 * sc)), joint="curve")
    d.ellipse(r(-17, -287, -5, -275), fill=INK)
    d.ellipse(r(-14, -284, -8, -278), fill=CYAN)

    # Rosy cheek blush
    if blush:
        d.ellipse(r(-82, -464 + ny / sc, -48, -442 + ny / sc), fill=CHEEK)
        d.ellipse(r(48, -464 + ny / sc, 82, -442 + ny / sc), fill=CHEEK)

    # Warm dark-brown eyes (#3A2214) + auto-blink
    for ex in (-42, 42):
        ey = -492 + ny / sc
        if blink:
            d.line([p(ex - 20, ey), p(ex + 20, ey)], fill=INK, width=max(3, int(6 * sc)))
        else:
            d.ellipse(r(ex - 24, ey - 24, ex + 24, ey + 24), fill=WHITE, outline=INK, width=max(2, lw - 1))
            d.ellipse(r(ex - 12, ey - 12, ex + 12, ey + 12), fill=EYE_BROWN)
            d.ellipse(r(ex - 6, ey - 6, ex + 6, ey + 6), fill=INK)
            d.ellipse(r(ex - 7, ey - 10, ex + 1, ey - 2), fill=WHITE)

    # Expressive brows
    by = -526 + ny / sc
    if pose == "sad":
        d.line([p(-64, by + 6), p(-22, by - 10)], fill=HAIR, width=max(3, int(7 * sc)))
        d.line([p(64, by + 6), p(22, by - 10)], fill=HAIR, width=max(3, int(7 * sc)))
    elif pose in ("cheer", "wave_up"):
        d.arc(r(-64, by - 18, -18, by + 14), start=190, end=350, fill=HAIR, width=max(3, int(7 * sc)))
        d.arc(r(18, by - 18, 64, by + 14), start=190, end=350, fill=HAIR, width=max(3, int(7 * sc)))
    else:
        d.line([p(-64, by - 2), p(-22, by - 8)], fill=HAIR, width=max(3, int(7 * sc)))
        d.line([p(22, by - 8), p(64, by - 2)], fill=HAIR, width=max(3, int(7 * sc)))

    # Subtle nose curve
    d.arc(r(-10, -474 + ny / sc, 10, -456 + ny / sc), start=10, end=170, fill=INK, width=max(2, int(4 * sc)))

    # Audio-synced lip-flap mouth
    my = -434 + ny / sc
    mh = 8 + 24 * mouth_open
    if pose == "sad":
        if mouth_open > 0.25:
            d.ellipse(r(-22, my - 2, 22, my + mh * 0.9), fill=(150, 38, 36), outline=INK, width=max(2, lw - 1))
        else:
            d.arc(r(-28, my, 28, my + 32), start=200, end=340, fill=INK, width=max(3, int(6 * sc)))
    else:
        if mouth_open > 0.2:
            d.ellipse(r(-24, my - 4, 24, my + mh), fill=(155, 36, 36), outline=INK, width=max(2, lw - 1))
            if mouth_open > 0.55:
                d.ellipse(r(-13, my + mh * 0.55, 13, my + mh), fill=(242, 108, 108))
        else:
            d.arc(r(-30, my - 16, 30, my + 22), start=15, end=165, fill=INK, width=max(3, int(6 * sc)))

    # Falling blue tears (#48BBFF) in sad scene
    if pose == "sad":
        for side, off in ((-1, 0.0), (1, 0.48)):
            tp = (tear_phase + off) % 1.0
            tx = side * 46
            ty = -462 + ny / sc + tp * 64
            d.ellipse(r(tx - 10, ty - 13, tx + 10, ty + 13), fill=TEAR_BLUE, outline=INK, width=max(1, lw - 2))
            d.ellipse(r(tx - 5, ty - 7, tx + 1, ty - 1), fill=WHITE)


def draw_top_ui(img, d, day, total_days, fund, goal, show_progress_pill=True, pc_thumb=None):
    draw_smart_text(d, 540, 82, "#GamingPCIn100Days", 38, WHITE, primary="archivo", stroke_w=7, shadow=True)
    draw_smart_text(d, 540, 174, f"DAY {day}/{total_days}", 112, YELLOW, primary="archivo", stroke_w=11, shadow=True)
    if show_progress_pill:
        bx0, by0, bx1, by1 = 86, 260, 902, 314
        # Outer white progress track
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=27, fill=WHITE, outline=INK, width=6)
        frac = max(0.0, min(1.0, fund / goal if goal > 0 else 0.0))
        if frac > 0.01:
            fx = bx0 + max(42, (bx1 - bx0) * frac)
            d.rounded_rectangle((bx0 + 5, by0 + 5, fx - 5, by1 - 5), radius=22, fill=GREEN)
        else:
            # Tiny subtle starting dot so the bar feels alive even at ₹0
            d.ellipse((bx0 + 10, by0 + 10, bx0 + 44, by1 - 10), fill=YELLOW, outline=INK, width=3)
        # Mini Gaming PC picture staying at the goal end of the progress bar!
        if pc_thumb is not None:
            pcx, pcy, pr = 936, 287, 58
            d.ellipse((pcx - pr - 6, pcy - pr - 6, pcx + pr + 6, pcy + pr + 6), fill=(34, 211, 238, 88))
            d.ellipse((pcx - pr, pcy - pr, pcx + pr, pcy + pr), fill=CYAN, outline=INK, width=6)
            img.paste(pc_thumb, (pcx - pc_thumb.width // 2, pcy - pc_thumb.height // 2), pc_thumb)
        draw_smart_text(d, 494, 362, f"₹{fund:,} / ₹{goal:,}", 40, WHITE, primary="jakarta", stroke_w=7, shadow=True)


def draw_top_bar(d, frac, after_turn):
    d.rectangle((0, 0, W, 18), fill=(20, 22, 28))
    fw = int(W * max(0.0, min(1.0, frac)))
    if fw > 0:
        col = GREEN if after_turn else YELLOW
        # Soft glowing edge bar
        d.rectangle((0, 0, fw, 18), fill=col)
        d.rectangle((max(0, fw - 26), 0, fw, 18), fill=WHITE)


def draw_karaoke_caption(d: ImageDraw.ImageDraw, words_timed: list, t: float):
    """Hormozi-Style Pop Captions: 1-3 words at a time, bold white w/ thick black outline + shadow,
    active spoken word pops up in yellow (#FACC15) or bright green (#22C55E) with bounce!"""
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

    # Show 1 to 3 words at a time (page_size = 3)
    page_size = 3
    p0 = (active_i // page_size) * page_size
    page = words_timed[p0:p0 + page_size]

    base_sz = 70
    space_w = smart_measure(d, " ", base_sz, "archivo") * 1.75
    # Ensure 3 words fit cleanly inside safe zone width (930px)
    tot_w = sum(smart_measure(d, it["word"], base_sz, "archivo") for it in page) + space_w * max(0, len(page) - 1)
    if tot_w > 930:
        base_sz = max(44, int(base_sz * (930 / tot_w)))
        space_w = smart_measure(d, " ", base_sz, "archivo") * 1.75

    # Compute exact horizontal slots so pop-up bounce feels crisp and centered
    widths = [smart_measure(d, it["word"], base_sz, "archivo") for it in page]
    row_w = sum(widths) + space_w * max(0, len(page) - 1)
    x = 540 - row_w / 2
    base_y = 1650  # Lower-center safe zone

    green_words = {"reach", "likes", "likes!", "likes,", "comments", "10", "top", "1", "supporter",
                   "hustle!", "hustle", "₹1", "dreamers", "team", "real", "cool"}

    for offset_i, (it, ww) in enumerate(zip(page, widths)):
        global_i = p0 + offset_i
        is_active = (global_i == active_i)
        if is_active:
            wt = max(0.0, t - it["start"])
            # Subtle pop-up scale bounce: 1.0 -> 1.18 -> 1.04
            if wt < 0.14:
                bp = ease_out_back(wt, 0.14)
                pop_scale = 1.0 + 0.16 * bp
                lift_y = -12 * bp
            else:
                pop_scale = 1.06
                lift_y = -5
            fsz = int(round(base_sz * pop_scale))
            clean_w = it["word"].strip(".,!?—…\"'").lower()
            hl_col = (34, 217, 108) if (clean_w in green_words or (global_i % 4 == 2)) else YELLOW
            draw_smart_text(d, x + ww / 2, base_y + lift_y, it["word"], fsz, hl_col,
                            primary="archivo", stroke_w=12, stroke_fill=BLACK, shadow=True, anchor="mm")
        else:
            draw_smart_text(d, x + ww / 2, base_y, it["word"], base_sz, WHITE,
                            primary="archivo", stroke_w=11, stroke_fill=BLACK, shadow=True, anchor="mm")
        x += ww + space_w


def draw_cloud(d, cx, cy, sc=1.0):
    blobs = [(-96, 18, 62), (-36, -24, 76), (44, -12, 68), (104, 24, 56), (0, 32, 70)]
    for bx, by, br in blobs:
        d.ellipse((cx + (bx - br) * sc - 5, cy + (by - br) * sc - 5,
                   cx + (bx + br) * sc + 5, cy + (by + br) * sc + 5), fill=INK)
    for bx, by, br in blobs:
        d.ellipse((cx + (bx - br) * sc, cy + (by - br) * sc,
                   cx + (bx + br) * sc, cy + (by + br) * sc), fill=(72, 84, 102))


def draw_pc_jar(d, cx, bottom_y, fund: int, shake_x=0.0):
    cx = cx + shake_x
    d.ellipse((cx - 108, bottom_y - 16, cx + 108, bottom_y + 20), fill=(0, 0, 0, 68))
    d.rounded_rectangle((cx - 98, bottom_y - 280, cx + 98, bottom_y), radius=30,
                        fill=(242, 248, 255), outline=INK, width=6)
    d.rounded_rectangle((cx - 78, bottom_y - 242, cx - 56, bottom_y - 38), radius=11, fill=WHITE)
    d.rounded_rectangle((cx - 110, bottom_y - 328, cx + 110, bottom_y - 274), radius=14,
                        fill=RED, outline=INK, width=6)
    d.rounded_rectangle((cx - 76, bottom_y - 178, cx + 76, bottom_y - 78), radius=14,
                        fill=YELLOW, outline=INK, width=5)
    draw_smart_text(d, cx, bottom_y - 146, "PC FUND", 28, INK, primary="jakarta", anchor="mm")
    draw_smart_text(d, cx, bottom_y - 104, f"₹{fund:,}", 36, RED, primary="archivo", anchor="mm")


def draw_lag_phone(d, cx, cy, t):
    sx = math.sin(t * 28.0) * 4
    x0, y0, x1, y1 = cx - 42 + sx, cy - 68, cx + 42 + sx, cy + 68
    d.rounded_rectangle((x0, y0, x1, y1), radius=14, fill=HP_DARK, outline=INK, width=5)
    d.rounded_rectangle((x0 + 8, y0 + 14, x1 - 8, y1 - 16), radius=6,
                        fill=RED if int(t * 5) % 2 == 0 else (58, 72, 92))
    d.line([(x0 + 18, y0 + 30), (cx + sx, cy), (x1 - 14, y1 - 30)], fill=WHITE, width=3)
    draw_smart_text(d, cx + sx, cy, "LAG!", 22, WHITE, primary="archivo", anchor="mm")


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
    turn_t = next((sm["start"] for sm in scenes_meta if sm["id"] == "turn"), duration * 0.4)

    # Assets
    pc_raw = Image.open(os.path.join(ROOT, "assets/pc_setup.png")).convert("RGBA")
    pc_w = 450
    pc_h = int(pc_raw.height * (pc_w / pc_raw.width))
    pc_img = pc_raw.resize((pc_w, pc_h), Image.LANCZOS)
    pt_w = 98
    pt_h = int(pc_raw.height * (pt_w / pc_raw.width))
    pc_thumb = pc_raw.resize((pt_w, pt_h), Image.LANCZOS)

    # STRICT QR PRIVACY: tightly cropped QR matrix ONLY (zero real name!)
    qr_raw = Image.open(os.path.join(ROOT, "assets/upi_qr.png")).convert("RGB")
    qr_sz = 360
    qr_img = qr_raw.resize((qr_sz, qr_sz), Image.LANCZOS)

    rng = random.Random(100 + day)
    rain = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(32, 60), rng.uniform(1000, 1450)) for _ in range(86)]
    confetti_cols = [RED, HOODIE, YELLOW, GREEN, PINK, WHITE, CYAN]
    confetti = [(rng.uniform(30, W - 30), rng.uniform(-H, H), rng.uniform(14, 26),
                 rng.uniform(220, 440), rng.choice(confetti_cols), rng.uniform(0, 360)) for _ in range(60)]
    coins = [(rng.choice([rng.uniform(55, 130), rng.uniform(950, 1025)]),
              rng.uniform(120, 1480), rng.uniform(26, 36), rng.uniform(0, 6.28)) for _ in range(12)]
    hearts = [(rng.choice([rng.uniform(50, 135), rng.uniform(945, 1030)]),
               rng.uniform(150, 1480), rng.uniform(14, 21), rng.uniform(0, 6.28)) for _ in range(14)]
    stars = [(rng.uniform(30, W - 30), rng.uniform(60, 1540), rng.uniform(8, 16), rng.uniform(0, 6.28)) for _ in range(28)]

    # Blueprint encoding: 1080x1920, 30fps, H.264 yuv420p CRF 17, AAC stereo 44.1kHz 256k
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
            mouth = amps[fi] if fi < len(amps) else 0.0
            blink = ((t % 3.1) < 0.11) and (st > 0.25)
            nod = math.sin(t * 6.0) * mouth

            img = Image.new("RGB", (W, H), CREAM_SKY)
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "hook":
                d.rectangle((0, 0, W, H), fill=CREAM_SKY)
                d.ellipse((-180, 380, 620, 1180), fill=CREAM_GLOW)
                d.rectangle((0, 1210, W, H), fill=BROWN_GROUND)
                d.rectangle((0, 1210, W, 1224), fill=(142, 92, 48))

                draw_top_ui(img, d, day, total_days, fund, goal, show_progress_pill=True, pc_thumb=pc_thumb)

                draw_sticker(img, 240, 560 + math.sin(t * 3.2) * 8, "₹1 NAHI", RED, WHITE,
                             angle=-6, icon="broken", font_sz=38, scale=ease_out_back(st - 0.05, 0.34))
                draw_sticker(img, 815, 555 + math.cos(t * 3.0) * 8, "₹80,000", YELLOW, INK,
                             angle=6, font_sz=38, scale=ease_out_back(st - 0.22, 0.34))

                ccx, ccy, cr = 770, 1120, 245
                halo = 24 + math.sin(t * 4.5) * 14
                d.ellipse((ccx - cr - halo, ccy - cr - halo, ccx + cr + halo, ccy + cr + halo), fill=(34, 211, 238, 72))
                d.ellipse((ccx - cr, ccy - cr, ccx + cr, ccy + cr), fill=CYAN, outline=WHITE, width=7)
                pc_bob = math.sin(t * 3.0) * 12
                img.paste(pc_img, (ccx - pc_w // 2, int(ccy + pc_bob) - pc_h // 2), pc_img)
                draw_sparkle(d, ccx + 170, ccy + 175, 22 + 6 * math.sin(t * 5.2), WHITE)
                draw_sparkle(d, ccx - 175, ccy - 170, 18 + 5 * math.cos(t * 4.6), YELLOW)

                draw_mascot_v2(d, 300, 1465, scale=1.08, pose="sad", mouth_open=mouth,
                               blink=blink, blush=False, tear_phase=t * 1.1,
                               bounce=math.sin(t * 2.4) * 5, t=t, head_nod=nod)

            elif sid == "struggle":
                d.rectangle((0, 0, W, H), fill=RAIN_SKY)
                d.rectangle((0, 1210, W, H), fill=RAIN_GROUND)
                for rx, ry, rlen, rsp in rain:
                    yy = (ry + t * rsp) % (H + 80) - 40
                    xx = (rx - t * rsp * 0.22) % W
                    d.line([(xx, yy), (xx - rlen * 0.22, yy + rlen)], fill=(228, 238, 252, 170), width=4)

                draw_top_ui(img, d, day, total_days, fund, goal, show_progress_pill=True, pc_thumb=pc_thumb)
                draw_cloud(d, 315 + math.sin(t * 1.8) * 12, 565, sc=1.05)

                # Thought bubble for Papa ki baat (NO fake phone/lag prop!)
                tb_y = 655 + math.sin(t * 2.5) * 8
                d.ellipse((460, tb_y + 135, 488, tb_y + 163), fill=WHITE, outline=INK, width=5)
                d.ellipse((502, tb_y + 88, 546, tb_y + 132), fill=WHITE, outline=INK, width=5)
                d.ellipse((535, tb_y - 68, 995, tb_y + 78), fill=WHITE, outline=INK, width=6)
                draw_smart_text(d, 765, tb_y - 16, "Papa ki baat...", 36, INK, primary="jakarta", anchor="mm")
                draw_smart_text(d, 765, tb_y + 28, "yaad aa gayi!", 34, HOODIE, primary="archivo", anchor="mm")

                draw_sticker(img, 240, 760 + math.cos(t * 3.0) * 6, "2 LIKES", RED, WHITE,
                             angle=-6, icon="heart", font_sz=34, scale=ease_out_back(st - 0.08, 0.34))

                jar_shake = math.sin(t * 28.0) * 5.0
                draw_pc_jar(d, 825, 1455, fund, shake_x=jar_shake)

                draw_mascot_v2(d, 305, 1465, scale=1.06, pose="point", mouth_open=mouth,
                               blink=blink, blush=True, bounce=abs(math.sin(t * 2.8)) * 7, t=t, head_nod=nod)

            elif sid == "turn":
                draw_sunburst(d, 540, 880, SUN_A, SUN_B, 24, t * 18.0)
                d.ellipse((540 - 380, 960 - 380, 540 + 380, 960 + 380), fill=(255, 250, 210, 120))
                d.rectangle((0, 1225, W, H), fill=BROWN_GROUND)

                draw_smart_text(d, 540, 155, "KABHI HAAR", 92, WHITE, primary="archivo", stroke_w=11, shadow=True)
                draw_smart_text(d, 540, 265, "NAHI HOTI!", 96, GREEN, primary="archivo", stroke_w=11, shadow=True)

                draw_sticker(img, 235, 505 + math.sin(t * 3.4) * 8, "PHIR SHURU!", RED, WHITE,
                             angle=-6, icon="heart", font_sz=34, scale=ease_out_back(st - 0.1, 0.34))
                draw_sticker(img, 835, 500 + math.cos(t * 3.2) * 8, "6 PM LIVE", (249, 115, 22), WHITE,
                             angle=6, icon="clock", font_sz=34, scale=ease_out_back(st - 0.25, 0.34))

                pc_mini = pc_img.resize((310, int(pc_h * 310 / pc_w)), Image.LANCZOS)
                img.paste(pc_mini, (720, int(860 + math.sin(t * 3.2) * 14)), pc_mini)

                draw_mascot_v2(d, 430, 1465, scale=1.10, pose="cheer", mouth_open=mouth,
                               blink=blink, blush=True, bounce=abs(math.sin(t * 5.2)) * 26, t=t, head_nod=nod)

                for cx0, cy0, sz, sp, col, ang0 in confetti:
                    yy = (cy0 + t * sp) % (H + 80) - 40
                    xx = cx0 + math.sin(t * 2.8 + ang0) * 26
                    ang = math.radians(ang0 + t * 200)
                    ca, sa = math.cos(ang), math.sin(ang)
                    hw, hh = sz * 0.55, sz
                    d.polygon([
                        (xx + (-hw * ca - (-hh) * sa), yy + (-hw * sa + (-hh) * ca)),
                        (xx + (hw * ca - (-hh) * sa), yy + (hw * sa + (-hh) * ca)),
                        (xx + (hw * ca - hh * sa), yy + (hw * sa + hh * ca)),
                        (xx + (-hw * ca - hh * sa), yy + (-hw * sa + hh * ca)),
                    ], fill=col)

                if st < 0.22:
                    alpha = int(255 * (1.0 - st / 0.22))
                    flash = Image.new("RGBA", (W, H), (255, 255, 255, alpha))
                    img.paste(flash, (0, 0), flash)

            elif sid == "follow":
                draw_sunburst(d, 540, 820, NAVY_A, NAVY_B, 28, t * 14.0)
                for sx0, sy0, sr0, sph in stars:
                    draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), WHITE)
                for hx0, hy0, hr, ph in hearts:
                    yy = 120 + ((hy0 - t * 65) % 1400)
                    draw_heart(d, hx0 + math.sin(t * 2.2 + ph) * 8, yy, hr, PINK)

                draw_smart_text(d, 540, 145, "AGLA AMOUNT", 72, WHITE, primary="archivo", stroke_w=10, shadow=True)
                draw_smart_text(d, 540, 245, "PAY KARO...", 76, YELLOW, primary="archivo", stroke_w=10, shadow=True)

                # Subtle warm fairy-light garlands in top corners (inspired by ref2 throne scene)
                for side in (-1, 1):
                    for fi_i in range(5):
                        fx = 540 + side * (160 + fi_i * 74)
                        fy = 24 + fi_i * 38 + int(math.sin(t * 3.0 + fi_i) * 4)
                        gr = 18 + int(4 * math.sin(t * 4.5 + fi_i * 1.3))
                        d.ellipse((fx - gr, fy - gr, fx + gr, fy + gr), fill=(255, 226, 130, 68))
                        d.ellipse((fx - 6, fy - 6, fx + 6, fy + 6), fill=(255, 246, 196))

                # Gleaming Royal Crimson-Gold TOP 1 SUPPORTER Bio Throne Card!
                c_sc = ease_out_back(st - 0.04, 0.36)
                bw = int(780 * min(1.05, max(0.3, c_sc)))
                bh = int(326 * min(1.05, max(0.3, c_sc)))
                bx0, by0, bx1, by1 = 540 - bw // 2, 540 - bh // 2, 540 + bw // 2, 540 + bh // 2
                gp = 22 + math.sin(t * 5.0) * 12
                d.rounded_rectangle((bx0 - gp, by0 - gp, bx1 + gp, by1 + gp), radius=50, fill=(250, 204, 21, 88))
                d.rounded_rectangle((bx0, by0, bx1, by1), radius=38, fill=(136, 19, 55), outline=YELLOW, width=12)
                d.rounded_rectangle((bx0 + 16, by0 + 16, bx1 - 16, by1 - 16), radius=26, outline=(255, 232, 130), width=3)
                if c_sc > 0.7:
                    # Gem-studded golden crown above text
                    cwy = by0 + 82
                    cr_pts = [(466, cwy + 36), (450, cwy - 22), (500, cwy + 10), (540, cwy - 36),
                              (580, cwy + 10), (630, cwy - 22), (614, cwy + 36)]
                    d.polygon(cr_pts, fill=YELLOW, outline=INK)
                    d.line(cr_pts + [cr_pts[0]], fill=INK, width=6)
                    # Crown gems (ruby center + cyan sides)
                    d.ellipse((531, cwy + 8, 549, cwy + 26), fill=RED, outline=INK, width=3)
                    d.ellipse((488, cwy + 12, 502, cwy + 26), fill=CYAN, outline=INK, width=2)
                    d.ellipse((578, cwy + 12, 592, cwy + 26), fill=CYAN, outline=INK, width=2)
                    draw_smart_text(d, 540, by0 + 178, "TOP 1 SUPPORTER", 62, YELLOW, primary="archivo", stroke_w=7, shadow=True)
                    draw_smart_text(d, 540, by0 + 252, "IN MY BIO!", 46, WHITE, primary="jakarta", anchor="mm")

                draw_sticker(img, 215, 795 + math.sin(t * 3.2) * 6, "BIO SPOT", GREEN, WHITE,
                             angle=-6, icon="star", font_sz=30, scale=ease_out_back(st - 0.20, 0.34))
                draw_sticker(img, 865, 795 + math.cos(t * 3.2) * 6, "100% REAL", RED, WHITE,
                             angle=6, icon="heart", font_sz=30, scale=ease_out_back(st - 0.28, 0.34))

                draw_mascot_v2(d, 540, 1485, scale=0.98, pose="namaste", mouth_open=mouth,
                               blink=blink, blush=True, bounce=abs(math.sin(t * 3.8)) * 10, t=t, head_nod=nod)

            elif sid == "qr":
                draw_sunburst(d, 540, 780, NAVY_A, NAVY_B, 28, t * 13.0)
                for sx0, sy0, sr0, sph in stars:
                    draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), WHITE)
                for cx0, cy0, cr, ph in coins:
                    yy = 120 + ((cy0 - t * 48) % 1360)
                    d.ellipse((cx0 - cr, yy - cr, cx0 + cr, yy + cr), fill=YELLOW, outline=INK, width=4)
                    draw_smart_text(d, cx0, yy, "₹", int(cr * 1.15), INK, primary="noto_black", anchor="mm")
                for hx0, hy0, hr, ph in hearts:
                    yy = 120 + ((hy0 - t * 58) % 1360)
                    draw_heart(d, hx0 + math.sin(t * 2 + ph) * 8, yy, hr, PINK)

                draw_smart_text(d, 540, 145, "TOP 1 BIO SPOT", 74, WHITE, primary="archivo", stroke_w=10, shadow=True)
                draw_smart_text(d, 540, 240, "₹1 BHI CHALEGA!", 72, YELLOW, primary="archivo", stroke_w=9, shadow=True)

                c_sc = ease_out_back(st, 0.34)
                cw, ch = int(500 * min(1.06, max(0.3, c_sc))), int(580 * min(1.06, max(0.3, c_sc)))
                x0, y0, x1, y1 = 540 - cw // 2, 625 - ch // 2, 540 + cw // 2, 625 + ch // 2
                gp = 16 + math.sin(t * 5.0) * 8
                d.rounded_rectangle((x0 - gp, y0 - gp, x1 + gp, y1 + gp), radius=48, fill=(250, 204, 21, 68))
                d.rounded_rectangle((x0, y0, x1, y1), radius=36, fill=WHITE, outline=YELLOW, width=10)
                if c_sc > 0.72:
                    q_fit = qr_img.resize((int(qr_sz * min(1.0, c_sc)), int(qr_sz * min(1.0, c_sc))), Image.LANCZOS)
                    img.paste(q_fit, (540 - q_fit.width // 2, y0 + 52))
                    draw_smart_text(d, 540, y1 - 110, "Scan via any UPI app", 28, (40, 44, 54), primary="jakarta", anchor="mm")
                    d.rounded_rectangle((x0 + 48, y1 - 80, x1 - 48, y1 - 24), radius=28, fill=YELLOW, outline=INK, width=4)
                    draw_smart_text(d, 540, y1 - 52, "₹1 YA ₹10", 28, INK, primary="archivo", anchor="mm")

                draw_sticker(img, 200, 415 + math.sin(t * 3.0) * 7, "₹1", YELLOW, INK,
                             angle=-10, font_sz=38, scale=ease_out_back(st - 0.1, 0.32))
                draw_sticker(img, 880, 415 + math.cos(t * 3.0) * 7, "₹10", YELLOW, INK,
                             angle=10, font_sz=38, scale=ease_out_back(st - 0.16, 0.32))
                draw_sticker(img, 225, 1265, "6 PM LIVE", (249, 115, 22), WHITE,
                             angle=-5, icon="clock", font_sz=28, scale=ease_out_back(st - 0.22, 0.32))
                draw_sticker(img, 855, 1265, f"DAY {day + 1}!", HOODIE, WHITE,
                             angle=5, icon="star", font_sz=28, scale=ease_out_back(st - 0.28, 0.32))

                draw_mascot_v2(d, 540, 1520, scale=0.72, pose="wave_up", mouth_open=mouth,
                               blink=blink, blush=True, bounce=abs(math.sin(t * 4.0)) * 10, t=t, head_nod=nod)

            # Active yellow-pill karaoke caption in lower safe zone (y ≈ 1665-1745)
            draw_karaoke_caption(d, sm.get("words", []), t)

            # Top retention progress bar (yellow -> green after turn!)
            draw_top_bar(d, t / max(0.01, duration), after_turn=(t >= turn_t))

            proc.stdin.write(img.tobytes())
            if fi % 120 == 0:
                print(f"Rendered {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"DONE! Saved {out_mp4}")


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "src/script_day2.json")
    tp = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "output/timings_day2_v4.json")
    op = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "output/reel_day2.mp4")
    render_reel(sp, tp, op)
