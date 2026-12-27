import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H, FPS = 1080, 1920, 30
ROOT = "/home/antigravity/reel-bot"
ART = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/9c54d6ef-03ec-49b8-ba97-9af12e1bda3a"
FONTS_DIR = os.path.join(ROOT, "assets/fonts")

IMG_PATHS = {
    "hook": os.path.join(ART, "jref_01_hook_1798357724250.jpg"),
    "hero": os.path.join(ART, "jref_02_hero_1798357723804.jpg"),
    "ammo": os.path.join(ART, "jref_03_ammo_1798357723549.jpg"),
    "boss": os.path.join(ART, "jref_04_boss_1798357727806.jpg"),
    "stakes": os.path.join(ART, "jref_05_stakes_1798357735617.jpg"),
    "laugh": os.path.join(ART, "jref_06_laugh_1798357795211.jpg"),
    "twist": os.path.join(ART, "jref_07_twist_1798357795782.jpg"),
    "army": os.path.join(ART, "jref_08_army_1798357797090.jpg"),
    "montage": os.path.join(ART, "jref_09_montage_1798357801600.jpg"),
    "cta": os.path.join(ART, "jref_10_cta_1798357797692.jpg"),
}

INK = (10, 14, 20)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (250, 204, 21)
ORANGE_RED = (255, 86, 48)
RED = (220, 38, 38)
GREEN_LIGHT = (132, 152, 92)
CYAN_HOLO = (56, 224, 255)
SAFFRON = (255, 153, 51)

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


def ease_out_back(t: float, dur: float = 0.28) -> float:
    if t <= 0:
        return 0.0
    if t >= dur:
        return 1.0
    x = t / dur
    return 1 + 2.70158 * ((x - 1) ** 3) + 1.70158 * ((x - 1) ** 2)


def ease_out_cubic(t: float, dur: float = 0.45) -> float:
    x = max(0.0, min(1.0, t / max(0.01, dur)))
    return 1.0 - (1.0 - x) ** 3


def draw_text(d, x, y, txt: str, size: int, fill=WHITE, kind="archivo", anchor="mm",
              stroke_w=0, stroke_fill=BLACK, shadow=False):
    f = get_font(kind, size)
    if shadow:
        off = max(3, int(size * 0.07))
        d.text((x + off, y + off), txt, font=f, fill=(0, 0, 0, 185), anchor=anchor,
               stroke_width=stroke_w, stroke_fill=(0, 0, 0, 185))
    d.text((x, y), txt, font=f, fill=fill, anchor=anchor, stroke_width=stroke_w, stroke_fill=stroke_fill)


# ---------------- Crisp HUD Vector Icons ----------------
def draw_soldier_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT):
    s = sc
    d.ellipse((cx - 10 * s, cy - 22 * s, cx + 10 * s, cy - 6 * s), fill=fill, outline=INK, width=2)
    d.rounded_rectangle((cx - 9 * s, cy - 6 * s, cx + 9 * s, cy + 12 * s), radius=int(3 * s), fill=fill, outline=INK, width=2)
    d.line([(cx - 4 * s, cy + 12 * s), (cx - 4 * s, cy + 22 * s)], fill=fill, width=max(2, int(4 * s)))
    d.line([(cx + 4 * s, cy + 12 * s), (cx + 4 * s, cy + 22 * s)], fill=fill, width=max(2, int(4 * s)))


def draw_tank_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT):
    s = sc
    d.line([(cx + 6 * s, cy - 6 * s), (cx + 28 * s, cy - 9 * s)], fill=INK, width=max(2, int(6 * s)))
    d.line([(cx + 6 * s, cy - 6 * s), (cx + 28 * s, cy - 9 * s)], fill=fill, width=max(1, int(3.5 * s)))
    d.rounded_rectangle((cx - 13 * s, cy - 13 * s, cx + 11 * s, cy - 1 * s), radius=int(4 * s), fill=fill, outline=INK, width=2)
    d.rounded_rectangle((cx - 24 * s, cy - 2 * s, cx + 22 * s, cy + 10 * s), radius=int(5 * s), fill=fill, outline=INK, width=2)
    for wx in (-15, -5, 5, 15):
        d.ellipse((cx + (wx - 3.5) * s, cy + 7 * s, cx + (wx + 3.5) * s, cy + 14 * s), fill=INK)


def draw_heli_icon(d, cx, cy, sc=1.0, fill=GREEN_LIGHT, rotor_phase=0.0):
    s = sc
    rw = 28 * s * (0.45 + 0.55 * abs(math.cos(rotor_phase)))
    d.line([(cx, cy - 14 * s), (cx, cy - 7 * s)], fill=INK, width=max(1, int(3 * s)))
    d.line([(cx - rw, cy - 14 * s), (cx + rw, cy - 14 * s)], fill=INK, width=max(2, int(4 * s)))
    d.line([(cx - 10 * s, cy), (cx - 28 * s, cy - 4 * s)], fill=fill, width=max(2, int(5 * s)))
    d.line([(cx - 28 * s, cy - 10 * s), (cx - 28 * s, cy + 2 * s)], fill=INK, width=max(1, int(3 * s)))
    d.ellipse((cx - 14 * s, cy - 9 * s, cx + 18 * s, cy + 9 * s), fill=fill, outline=INK, width=2)
    d.line([(cx - 10 * s, cy + 13 * s), (cx + 14 * s, cy + 13 * s)], fill=INK, width=max(1, int(3 * s)))


def load_cover(path: str) -> Image.Image:
    im = Image.open(path).convert("RGB")
    tw, th = int(W * 1.28), int(H * 1.28)
    scale = max(tw / im.width, th / im.height)
    nw, nh = int(round(im.width * scale)), int(round(im.height * scale))
    im = im.resize((nw, nh), Image.LANCZOS)
    x0, y0 = (nw - tw) // 2, (nh - th) // 2
    return im.crop((x0, y0, x0 + tw, y0 + th))


def ken_burns(src: Image.Image, zoom: float = 1.0, pan_x: float = 0.0, pan_y: float = 0.0) -> Image.Image:
    sw, sh = src.size
    cw = min(sw, max(W * 0.62, sw / max(1.0, zoom)))
    ch = cw * (H / W)
    if ch > sh:
        ch = sh
        cw = ch * (W / H)
    cx = sw * 0.5 + pan_x * (sw - cw) * 0.5
    cy = sh * 0.5 + pan_y * (sh - ch) * 0.5
    x0 = max(0, min(sw - cw, cx - cw * 0.5))
    y0 = max(0, min(sh - ch, cy - ch * 0.5))
    return src.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BILINEAR)


# ---------------- Heavy Animated VFX Helpers ----------------
def draw_flare(d, cx, cy, r, col=(255, 110, 35)):
    for rm, am in [(2.2, 42), (1.4, 82), (0.8, 145), (0.35, 225)]:
        rr = r * rm
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(*col, am))
    # Cross anamorphic lens streak
    d.line([(cx - r * 3.1, cy), (cx + r * 3.1, cy)], fill=(255, 230, 175, 110), width=max(2, int(r * 0.14)))
    d.line([(cx, cy - r * 1.4), (cx, cy + r * 1.4)], fill=(255, 230, 175, 85), width=max(2, int(r * 0.10)))


def draw_sparkle(d, cx, cy, r, col=WHITE):
    if r <= 2:
        return
    d.line([(cx - r, cy), (cx + r, cy)], fill=col, width=max(2, int(r * 0.22)))
    d.line([(cx, cy - r), (cx, cy + r)], fill=col, width=max(2, int(r * 0.22)))
    d.ellipse((cx - r * 0.35, cy - r * 0.35, cx + r * 0.35, cy + r * 0.35), fill=col)


def draw_shockwave(d, cx, cy, p: float, max_rx=260, col=(255, 210, 140), width=10):
    if p <= 0 or p >= 1.0:
        return
    al = int(205 * (1.0 - p))
    rx = max_rx * ease_out_cubic(p, 1.0)
    ry = rx * 0.32
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=(*col, al), width=max(2, int(width * (1.0 - p * 0.65))))


def draw_dust_clouds(d, cx, cy, p: float, max_r=140):
    if p <= 0 or p >= 1.0:
        return
    al = int(170 * (1.0 - p))
    for ox, oy, rm in [(-95, 10, 0.72), (95, 10, 0.72), (-40, -24, 0.85), (40, -24, 0.85), (0, 18, 0.92)]:
        rr = max_r * rm * (0.28 + 0.72 * p)
        d.ellipse((cx + ox * p - rr, cy + oy * p - rr * 0.52, cx + ox * p + rr, cy + oy * p + rr * 0.52),
                  fill=(228, 206, 178, al))


def draw_fog_ribbons(d, t: float, base_y=1020, al=36, col=(245, 198, 148)):
    for i in range(4):
        fy = base_y + i * 95
        dx = math.sin(t * (0.65 + i * 0.14) + i * 1.9) * 140
        d.ellipse((-240 + dx, fy - 65, W + 240 + dx, fy + 65), fill=(*col, al))


def draw_scoreboard_hud(d, day, total_days, zombies, soldiers, tanks, helis, t=0.0, pulse_s=0.0):
    bx0, by0, bx1, by1 = 62, 128, 1018, 274
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=28, fill=(14, 20, 30, 226), outline=(226, 232, 240, 145), width=3)
    d.line([(432, by0 + 26), (432, by1 - 24)], fill=(203, 213, 225, 115), width=3)
    d.rounded_rectangle((416, by0 - 30, 664, by0 + 22), radius=26, fill=RED, outline=WHITE, width=4)
    draw_text(d, 540, by0 - 4, f"DAY {day} / {total_days}", 29, WHITE)
    draw_text(d, 246, by0 + 48, "ZOMBIES", 24, (226, 232, 240), kind="jakarta")
    draw_text(d, 246, by0 + 98, "1,00,000" if zombies == 100000 else f"{zombies:,}", 52, YELLOW, stroke_w=4)
    draw_text(d, 725, by0 + 48, "YOUR ARMY", 24, (226, 232, 240), kind="jakarta")
    fsz_n = int(44 + 14 * pulse_s)
    draw_soldier_icon(d, 514, by0 + 98, sc=1.18, fill=GREEN_LIGHT)
    draw_text(d, 560, by0 + 98, str(soldiers), fsz_n, ORANGE_RED if soldiers == 0 else (YELLOW if pulse_s > 0.1 else WHITE), anchor="lm", stroke_w=3)
    draw_tank_icon(d, 668, by0 + 98, sc=1.08, fill=GREEN_LIGHT)
    draw_text(d, 728, by0 + 98, str(tanks), fsz_n, ORANGE_RED if tanks == 0 else (YELLOW if pulse_s > 0.1 else WHITE), anchor="lm", stroke_w=3)
    draw_heli_icon(d, 850, by0 + 98, sc=1.06, fill=GREEN_LIGHT, rotor_phase=t * 20.0)
    draw_text(d, 912, by0 + 98, str(helis), fsz_n, ORANGE_RED if helis == 0 else (YELLOW if pulse_s > 0.1 else WHITE), anchor="lm", stroke_w=3)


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
    page = words_timed[(active_i // 3) * 3:(active_i // 3) * 3 + 3]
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
    for off_i, (it, ww) in enumerate(zip(page, widths)):
        gi = (active_i // 3) * 3 + off_i
        if gi == active_i:
            wt = max(0.0, t - it["start"])
            bp = ease_out_back(wt, 0.13)
            fsz = int(round(base_sz * (1.0 + 0.14 * bp if wt < 0.13 else 1.05)))
            lift = -10 * bp if wt < 0.13 else -4
            draw_text(d, x + ww / 2, 1665 + lift, it["word"], fsz, YELLOW, stroke_w=12, shadow=True)
        else:
            draw_text(d, x + ww / 2, 1665, it["word"], base_sz, WHITE, stroke_w=11, shadow=True)
        x += ww + space_w


def render_cgi_vfx(script_path: str, timings_path: str, out_mp4: str):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    imgs = {k: load_cover(p) for k, p in IMG_PATHS.items()}
    n_frames = timings["n_frames"]
    duration = timings["duration"]
    scenes_meta = timings["scenes"]
    day, total_days = script["day"], script["total_days"]

    rng = random.Random(2026)
    embers = [(rng.uniform(20, W - 20), rng.uniform(0, H), rng.uniform(3, 9), rng.uniform(45, 130), rng.uniform(0, 6.28)) for _ in range(44)]
    tracers = [(rng.uniform(120, 960), rng.uniform(1280, 1680), rng.uniform(420, 880), rng.uniform(0.0, 1.0)) for _ in range(10)]

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-i", timings["audio_path"],
        "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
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
            p = st / sd

            # Dynamic Ken Burns Camera Motion + Shakes
            if sid == "hook":
                frame = ken_burns(imgs["hook"], zoom=1.02 + 0.14 * p, pan_y=-0.06 * p)
            elif sid == "bridge":
                frame = ken_burns(imgs["stakes"], zoom=1.06 + 0.10 * p, pan_x=math.sin(p * 1.6) * 0.28)
            elif sid == "hero":
                if st < sd * 0.48:
                    q = st / max(0.1, sd * 0.48)
                    frame = ken_burns(imgs["hero"], zoom=1.04 + 0.16 * q, pan_y=-0.10 * q)
                else:
                    q = (st - sd * 0.48) / max(0.1, sd * 0.52)
                    frame = ken_burns(imgs["ammo"], zoom=1.05 + 0.16 * q, pan_x=-0.16 + 0.32 * q)
            elif sid == "boss_reveal":
                q = ease_out_cubic(st, sd)
                sh = math.sin(t * 58) * 0.12 if (1.95 <= st <= 2.22 or 2.65 <= st <= 2.92 or 3.35 <= st <= 3.62) else 0
                frame = ken_burns(imgs["boss"], zoom=1.02 + 0.26 * q, pan_x=sh, pan_y=0.06 * q)
            elif sid == "stakes":
                frame = ken_burns(imgs["stakes"], zoom=1.02 + 0.14 * p, pan_y=-0.18 * p)
            elif sid == "laugh_lead":
                frame = ken_burns(imgs["boss"], zoom=1.18 + 0.10 * p, pan_y=-0.38)
            elif sid == "laugh":
                shx = math.sin(t * 68) * 0.15
                shy = math.cos(t * 52) * 0.11
                frame = ken_burns(imgs["laugh"], zoom=1.05 + 0.20 * p, pan_x=shx, pan_y=-0.04 + shy)
            elif sid == "twist":
                frame = ken_burns(imgs["twist"], zoom=1.02 + 0.18 * ease_out_cubic(st, sd), pan_y=-0.06)
            elif sid in ("spawn_like", "spawn_follow", "spawn_share", "spawn_comment"):
                shx = math.sin(t * 58) * 0.14 * max(0.0, 1.0 - max(0.0, st - 0.38) / 0.42) if sid == "spawn_share" else 0.0
                if sid == "spawn_like":
                    frame = ken_burns(imgs["army"], zoom=1.24 + 0.04 * p, pan_x=-0.28, pan_y=0.55)
                elif sid == "spawn_follow":
                    frame = ken_burns(imgs["army"], zoom=1.14 + 0.06 * p, pan_x=-0.20, pan_y=0.35)
                elif sid == "spawn_share":
                    frame = ken_burns(imgs["army"], zoom=1.18 + 0.06 * p, pan_x=0.30 + shx, pan_y=0.28)
                else:
                    frame = ken_burns(imgs["army"], zoom=1.02 + 0.08 * p, pan_x=-0.05, pan_y=-0.10)
            elif sid == "montage":
                shx = math.sin(t * 48) * 0.08
                shy = math.cos(t * 40) * 0.05
                frame = ken_burns(imgs["montage"], zoom=1.05 + 0.14 * p, pan_x=shx, pan_y=-0.04 * p + shy)
            else:
                frame = ken_burns(imgs["cta"], zoom=1.02 + 0.10 * p, pan_y=-0.04 * p)

            # Subtle warm contrast lift on high-energy action scenes
            if sid in ("laugh", "montage"):
                frame = ImageEnhance.Contrast(frame).enhance(1.10)

            d = ImageDraw.Draw(frame, "RGBA")

            # === SCENE-SPECIFIC ANIMATED VFX LAYERS ===
            if sid == "hook":
                draw_fog_ribbons(d, t, base_y=980, al=24)
                # Subtle golden sunset sun-ray sheen sweeping across sky
                rx = 180 + (p * 740)
                d.polygon([(rx, 0), (rx + 180, 0), (rx - 220, 1200), (rx - 400, 1200)], fill=(255, 224, 150, 20))

            elif sid == "bridge":
                draw_fog_ribbons(d, t, base_y=1020, al=34)
                # Animated flickering amber hazard beacon pulses across bridge cars!
                hz = 0.5 + 0.5 * math.sin(t * 10.0)
                for hx, hy in [(520, 1185), (760, 1245), (900, 1380)]:
                    d.ellipse((hx - 28 * hz, hy - 28 * hz, hx + 28 * hz, hy + 28 * hz), fill=(255, 190, 40, int(110 * hz)))

            elif sid == "hero" and st >= sd * 0.48:
                # Real animated golden glint sweep gliding diagonally across the 30 brass bullets!
                q = ((st - sd * 0.48) * 1.4) % 1.0
                gx = 120 + q * 840
                gy = 780 + math.sin(q * math.pi) * 60
                draw_sparkle(d, gx, gy, 38 * math.sin(q * math.pi), (255, 248, 200, 230))
                draw_sparkle(d, gx - 110, gy + 115, 28 * math.sin(q * math.pi), (255, 228, 150, 205))
                draw_sparkle(d, gx + 125, gy + 85, 24 * math.sin(q * math.pi), (255, 248, 210, 195))

            elif sid == "boss_reveal":
                draw_fog_ribbons(d, t, base_y=1200, al=32, col=(255, 120, 70))
                # Animated fiery slash shockwave bursts on DELHI / JAIPUR / PUNE thuds!
                for th_t, sy in [(1.95, 760), (2.65, 910), (3.35, 1060)]:
                    dp = (st - th_t) / 0.45
                    if 0 < dp < 1.0:
                        draw_shockwave(d, 540, sy, dp, max_rx=380, col=(255, 80, 40), width=14)
                        d.line([(160, sy + 50), (920, sy - 50)], fill=(255, 220, 160, int(210 * (1.0 - dp))), width=8)

            elif sid == "laugh":
                # Flaring glowing fiery red-orange eye lens flares pulsing wildly!
                ep = 0.72 + 0.35 * math.sin(t * 16.0)
                draw_flare(d, 445, 795, 58 * ep, col=(255, 82, 24))
                draw_flare(d, 805, 820, 54 * ep, col=(255, 82, 24))

            elif sid == "twist":
                # Radiant golden heroic aura rays blooming behind Jawan Veer's confident smile!
                if st > sd * 0.25:
                    ap = min(1.0, (st - sd * 0.25) / 0.45)
                    for k in range(10):
                        ang = math.radians(k * 36 + t * 22)
                        x1 = 540 + math.cos(ang) * 900
                        y1 = 860 + math.sin(ang) * 900
                        d.line([(540, 860), (x1, y1)], fill=(255, 226, 120, int(36 * ap)), width=22)

            elif sid == "spawn_like":
                draw_dust_clouds(d, 260, 1490, (st - 0.28) / 0.65, max_r=160)
                draw_shockwave(d, 260, 1510, (st - 0.28) / 0.65, max_rx=260, col=(255, 190, 90), width=10)
            elif sid == "spawn_follow":
                draw_dust_clouds(d, 320, 1420, (st - 0.32) / 0.70, max_r=210)
                draw_shockwave(d, 320, 1450, (st - 0.32) / 0.70, max_rx=340, col=SAFFRON, width=10)
            elif sid == "spawn_share":
                draw_dust_clouds(d, 740, 1280, (st - 0.35) / 0.75, max_r=260)
                draw_shockwave(d, 740, 1320, (st - 0.35) / 0.75, max_rx=420, col=YELLOW, width=14)
            elif sid == "spawn_comment":
                # Sweeping animated helicopter searchlight cone + spinning rotor shimmer!
                sweep = math.sin(t * 2.8) * 210
                d.polygon([(310, 480), (220 + sweep, 1420), (540 + sweep, 1420)], fill=(255, 248, 200, 38))
                rw = 210 * (0.55 + 0.45 * abs(math.cos(t * 32.0)))
                d.ellipse((285 - rw, 305 - 24, 285 + rw, 305 + 24), outline=(255, 255, 255, 95), width=4)

            elif sid == "montage":
                # Explosive tracer bullets, muzzle flashes & expanding shockwaves!
                for tx0, ty0, tlen, tph in tracers:
                    tp = ((t * 3.4 + tph) % 1.0)
                    yy = ty0 - tp * tlen
                    xx = tx0 + math.sin(tph * 12) * tp * 140
                    d.line([(xx, yy), (xx + math.sin(tph * 12) * 26, yy - 68)], fill=(255, 232, 120, 225), width=6)
                # Pulsing fiery explosions!
                ep = (t * 2.2) % 1.0
                draw_shockwave(d, 690, 960, ep, max_rx=260, col=(255, 130, 40), width=12)
                draw_flare(d, 490, 1210, 36 + 22 * math.sin(t * 28.0), col=(255, 160, 45))
                if int(t * 10) % 3 == 0:
                    d.rectangle((0, 0, W, H), fill=(255, 80, 20, 26))

            elif sid == "cta":
                # Animated cyan holographic scanline + pulsing concentric base rings!
                sy = 980 + ((t * 180) % 580)
                d.line([(595, sy), (945, sy)], fill=(140, 245, 255, 190), width=6)
                d.line([(595, sy + 10), (945, sy + 10)], fill=(56, 224, 255, 80), width=12)
                draw_shockwave(d, 770, 1555, (t * 0.9) % 1.0, max_rx=200, col=CYAN_HOLO, width=6)
                draw_shockwave(d, 770, 1555, (t * 0.9 + 0.5) % 1.0, max_rx=200, col=CYAN_HOLO, width=5)

            # Universal drifting glowing embers / sparks!
            ec = (255, 118, 48, 175) if sid in ("laugh", "montage", "boss_reveal") else (255, 228, 138, 145)
            for ex0, ey0, er, esp, eph in embers:
                yy = (ey0 - t * esp) % H
                xx = ex0 + math.sin(t * 2.1 + eph) * 34
                d.ellipse((xx - er, yy - er, xx + er, yy + er), fill=ec)

            # Crisp 0.14s transition flash on major cuts
            if sid in ("boss_reveal", "laugh", "twist", "montage") and st < 0.14:
                fa = int(155 * (1.0 - st / 0.14))
                fl = Image.new("RGBA", (W, H), (255, 242, 210, fa))
                frame.paste(fl, (0, 0), fl)
                d = ImageDraw.Draw(frame, "RGBA")

            # === HUD & TITLES ===
            if sid == "hook":
                d.rounded_rectangle((74, 158, 286, 224), radius=33, fill=RED, outline=WHITE, width=5)
                draw_text(d, 180, 191, f"DAY {day}", 38, WHITE)
                draw_text(d, 540, 315, "1 JAWAN", 118, WHITE, stroke_w=13, shadow=True)
                draw_text(d, 540, 425, "vs 1,00,000 ZOMBIES", 64, YELLOW, stroke_w=9, shadow=True)
            elif sid == "hero" and st >= sd * 0.48:
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)
                bsc = ease_out_back(st - sd * 0.48, 0.28)
                bw, bh = int(580 * min(1.05, bsc)), int(84 * min(1.05, bsc))
                d.rounded_rectangle((540 - bw // 2, 405 - bh // 2, 540 + bw // 2, 405 + bh // 2),
                                    radius=42, fill=(14, 20, 30, 232), outline=YELLOW, width=6)
                if bsc > 0.7:
                    draw_text(d, 540, 405, "1 RIFLE • 30 GOLIYAAN", 36, YELLOW)
            elif sid == "laugh":
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)
                for hx, hy, delay, sz in [(215, 480, 0.05, 112), (860, 560, 0.42, 118), (195, 910, 0.85, 124),
                                          (855, 980, 1.32, 114), (245, 1290, 1.85, 120), (835, 1340, 2.25, 108)]:
                    psc = ease_out_back(st - delay, 0.22)
                    if psc > 0.05:
                        wy = math.sin(t * 24 + delay * 10) * 6
                        draw_text(d, hx, hy + wy, "HA!", int(sz * min(1.08, psc)), ORANGE_RED, stroke_w=11, shadow=True)
            elif sid == "twist":
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)
                if st > sd * 0.30:
                    tsc = ease_out_back(st - sd * 0.30, 0.28)
                    draw_text(d, 540, 405, "SECRET HATHIYAAR:", int(54 * min(1.05, tsc)), WHITE, stroke_w=9, shadow=True)
                    draw_text(d, 540, 500, "TUM!", int(112 * min(1.05, tsc)), YELLOW, stroke_w=12, shadow=True)
            elif sid in ("spawn_like", "spawn_follow", "spawn_share", "spawn_comment"):
                n_s = 2 if (sid == "spawn_like" and st > 0.35) else (0 if sid == "spawn_like" else (12 if (sid != "spawn_follow" or st > 0.42) else 2))
                n_t = 1 if (sid == "spawn_comment" or (sid == "spawn_share" and st > 0.40)) else 0
                n_h = 1 if (sid == "spawn_comment" and st > 0.32) else 0
                pulse = max(0.0, 1.0 - abs(st - 0.40) / 0.28)
                lbl, col = {
                    "spawn_like": ("LIKE = +2 JAWAN", RED),
                    "spawn_follow": ("FOLLOW = +10 JAWAN", SAFFRON),
                    "spawn_share": ("SHARE = +1 TANK", YELLOW),
                    "spawn_comment": ("COMMENT = +1 HELICOPTER", CYAN_HOLO),
                }[sid]
                draw_scoreboard_hud(d, day, total_days, 100000, n_s, n_t, n_h, t=t, pulse_s=pulse)
                rsc = ease_out_back(st, 0.24)
                bw, bh = int(760 * min(1.04, rsc)), int(92 * min(1.04, rsc))
                d.rounded_rectangle((540 - bw // 2, 415 - bh // 2, 540 + bw // 2, 415 + bh // 2),
                                    radius=46, fill=(14, 22, 34, 232), outline=col, width=6)
                if rsc > 0.7:
                    draw_text(d, 540, 415, lbl, 42, col)
            elif sid == "montage":
                z_drop = max(42000, int(100000 - 58000 * min(1.0, st / max(0.1, sd * 0.7))))
                draw_scoreboard_hud(d, day, total_days, z_drop, 12, 1, 1, t=t)
                active_d = 1 + int((st / sd) * 7) % 7
                for di in range(1, 8):
                    bx = 162 + (di - 1) * 116
                    d.rounded_rectangle((bx, 340, bx + 92, 420), radius=16,
                                        fill=RED if di == active_d else (26, 34, 48, 225),
                                        outline=YELLOW if di == active_d else WHITE, width=4)
                    draw_text(d, bx + 46, 380, str(di), 40, WHITE)
            elif sid == "cta":
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)
                draw_text(d, 540, 392, "COMMENT: \"JAI HIND\"", 54, YELLOW, stroke_w=9, shadow=True)
                draw_text(d, 785, 865 + math.sin(t * 4.8) * 16, "?", 136, YELLOW, stroke_w=12, shadow=True)
            else:
                draw_scoreboard_hud(d, day, total_days, 100000, 0, 0, 0, t=t)

            # Top retention progress bar
            d.rectangle((0, 0, W, 14), fill=(0, 0, 0, 145))
            d.rectangle((0, 0, int(W * min(1.0, t / max(0.01, duration))), 14),
                        fill=ORANGE_RED if sid in ("boss_reveal", "laugh") else YELLOW)

            draw_pop_captions(d, sm.get("words", []), t)
            proc.stdin.write(frame.tobytes())
            if fi % 180 == 0:
                print(f"VFX CGI Rendered {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"DONE VFX CGI! Saved {out_mp4}")


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/new_series/src/script_day1_v2.json"
    tp = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/new_series/output/timings_jawan_day1_v2.json"
    op = sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/new_series/output/reel_jawan_day1.mp4"
    render_cgi_vfx(sp, tp, op)
