import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw

# Reuse core blueprint helpers, fonts, Mascot v2, stickers, progress bar & karaoke captions
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_reel as rr

ROOT = rr.ROOT
W, H, FPS = rr.W, rr.H, rr.FPS


def draw_shades(d: ImageDraw.ImageDraw, cx, feet_y, scale=1.0, bounce=0.0, head_nod=0.0):
    """Draw sleek stylized black deal-with-it sunglasses on Mascot v2 for savage/pride beats."""
    sc = scale
    ox = cx
    oy = feet_y - bounce
    ny = head_nod * 10 * sc
    ey = oy + (-494 + ny / sc) * sc
    lw = max(3, int(round(5 * sc)))
    # Left & right lenses
    for side in (-1, 1):
        lx = ox + side * 42 * sc
        d.rounded_rectangle((lx - 32 * sc, ey - 20 * sc, lx + 32 * sc, ey + 20 * sc),
                            radius=int(9 * sc), fill=(12, 16, 24), outline=rr.INK, width=lw)
        # Diagonal white glossy reflection streak
        d.line([(lx - 18 * sc, ey + 10 * sc), (lx - 4 * sc, ey - 10 * sc)],
               fill=(186, 230, 253), width=max(2, int(5 * sc)))
        d.line([(lx - 4 * sc, ey + 10 * sc), (lx + 6 * sc, ey - 6 * sc)],
               fill=(255, 255, 255), width=max(1, int(3 * sc)))
    # Bridge & side arms
    d.line([(ox - 12 * sc, ey - 4 * sc), (ox + 12 * sc, ey - 4 * sc)], fill=rr.INK, width=max(3, int(7 * sc)))
    d.line([(ox - 74 * sc, ey - 6 * sc), (ox - 102 * sc, ey - 12 * sc)], fill=rr.INK, width=max(3, int(6 * sc)))
    d.line([(ox + 74 * sc, ey - 6 * sc), (ox + 102 * sc, ey - 12 * sc)], fill=rr.INK, width=max(3, int(6 * sc)))


def draw_ig_comment_card(d: ImageDraw.ImageDraw, cx, cy, scale=1.0, show_stamp=False):
    """Anonymized Instagram-style comment card (brand-safe: @hidden + censored ****)."""
    if scale <= 0.05:
        return
    cw = int(910 * min(1.05, scale))
    ch = int(255 * min(1.05, scale))
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2
    # Shadow
    d.rounded_rectangle((x0 + 8, y0 + 14, x1 + 8, y1 + 14), radius=34, fill=(0, 0, 0, 115))
    # Card body
    d.rounded_rectangle((x0, y0, x1, y1), radius=32, fill=(24, 26, 34), outline=rr.RED, width=8)
    if scale > 0.7:
        # Blurred avatar placeholder
        ax, ay, ar = x0 + 78, cy, 44
        d.ellipse((ax - ar, ay - ar, ax + ar, ay + ar), fill=(71, 85, 105), outline=rr.WHITE, width=4)
        rr.draw_smart_text(d, ax, ay, "?", 46, rr.WHITE, primary="archivo", anchor="mm")
        # Handle + timestamp
        rr.draw_smart_text(d, x0 + 146, y0 + 68, "@hidden • just now", 28, (148, 163, 184),
                           primary="jakarta", anchor="lm")
        # Censored comment text (clean gap from right heart icon)
        rr.draw_smart_text(d, x0 + 146, y0 + 146, "\"Online bhikhari ****\"", 40, rr.WHITE,
                           primary="archivo", anchor="lm")
        # Tiny heart icon cleanly on right margin
        rr.draw_heart(d, x1 - 54, cy, 16, (100, 116, 139))
        if show_stamp:
            # Red tilted CENSORED pill over corner
            d.rounded_rectangle((x1 - 245, y0 - 24, x1 - 12, y0 + 38), radius=14,
                                fill=rr.RED, outline=rr.WHITE, width=4)
            rr.draw_smart_text(d, x1 - 128, y0 + 7, "CENSORED", 28, rr.WHITE, primary="archivo", anchor="mm")


def render_savage_reply(script_path: str, timings_path: str, out_mp4: str):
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
    turn_t = next((sm["start"] for sm in scenes_meta if sm["id"] == "pride"), duration * 0.4)

    pc_raw = Image.open(os.path.join(ROOT, "assets/pc_setup.png")).convert("RGBA")
    pc_w = 380
    pc_h = int(pc_raw.height * (pc_w / pc_raw.width))
    pc_img = pc_raw.resize((pc_w, pc_h), Image.LANCZOS)
    pt_w = 98
    pt_h = int(pc_raw.height * (pt_w / pc_raw.width))
    pc_thumb = pc_raw.resize((pt_w, pt_h), Image.LANCZOS)

    qr_raw = Image.open(os.path.join(ROOT, "assets/upi_qr.png")).convert("RGB")
    qr_sz = 360
    qr_img = qr_raw.resize((qr_sz, qr_sz), Image.LANCZOS)

    rng = random.Random(2026)
    confetti_cols = [rr.RED, rr.HOODIE, rr.YELLOW, rr.GREEN, rr.PINK, rr.WHITE, rr.CYAN]
    confetti = [(rng.uniform(30, W - 30), rng.uniform(-H, H), rng.uniform(14, 26),
                 rng.uniform(220, 440), rng.choice(confetti_cols), rng.uniform(0, 360)) for _ in range(62)]
    coins = [(rng.choice([rng.uniform(42, 86), rng.uniform(994, 1038)]),
              rng.uniform(220, 1450), rng.uniform(24, 32), rng.uniform(0, 6.28)) for _ in range(10)]
    hearts = [(rng.choice([rng.uniform(38, 88), rng.uniform(992, 1042)]),
               rng.uniform(260, 1450), rng.uniform(13, 19), rng.uniform(0, 6.28)) for _ in range(10)]
    stars = [(rng.uniform(30, W - 30), rng.uniform(60, 1540), rng.uniform(8, 16), rng.uniform(0, 6.28)) for _ in range(28)]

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

            img = Image.new("RGB", (W, H), (22, 18, 30))
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "hook":
                # Dark crimson-navy tension sunburst + punch shake
                rr.draw_sunburst(d, 540, 760, (28, 14, 24), (58, 18, 30), 22, t * 8.0)
                rr.draw_top_ui(img, d, day, total_days, fund, goal, show_progress_pill=True, pc_thumb=pc_thumb)

                shx = math.sin(st * 55) * 8 * max(0.0, 1.0 - st / 0.35)
                draw_ig_comment_card(d, 540 + shx, 560, scale=rr.ease_out_back(st, 0.34), show_stamp=(st > 1.2))
                rr.draw_sticker(img, 540, 745 + math.sin(t * 3.5) * 6, "REAL COMMENT", rr.RED, rr.WHITE,
                                angle=-3, icon="broken", font_sz=28, scale=rr.ease_out_back(st - 0.35, 0.32))

                bounce = abs(math.sin(t * 3.0)) * 7
                rr.draw_mascot_v2(d, 540, 1520, scale=1.04, pose="point", mouth_open=mouth,
                                  blink=blink, blush=False, bounce=bounce, t=t, head_nod=nod)

            elif sid == "roast":
                # Bold slate-navy roast stage with crisp punchline stickers
                rr.draw_sunburst(d, 540, 760, (12, 26, 48), (24, 48, 82), 24, -t * 10.0)
                rr.draw_smart_text(d, 540, 145, "SHORT FORM", 86, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 245, "MEIN GAALI?", 86, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)

                draw_ig_comment_card(d, 540, 500 + math.sin(t * 2.4) * 6, scale=0.88, show_stamp=True)

                rr.draw_sticker(img, 245, 760 + math.sin(t * 3.4) * 8, "DUM NAHI?", rr.RED, rr.WHITE,
                                angle=-7, font_sz=34, scale=rr.ease_out_back(st - 0.12, 0.32))
                rr.draw_sticker(img, 815, 760 + math.cos(t * 3.2) * 8, "MUMMY ALERT!", rr.YELLOW, rr.INK,
                                angle=6, font_sz=30, scale=rr.ease_out_back(st - 1.4, 0.34))

                bounce = abs(math.sin(t * 3.8)) * 10
                rr.draw_mascot_v2(d, 540, 1500, scale=1.10, pose="point", mouth_open=mouth,
                                  blink=False, blush=True, bounce=bounce, t=t, head_nod=nod)
                draw_shades(d, 540, 1500, scale=1.10, bounce=bounce, head_nod=nod)

            elif sid == "pride":
                # Golden sunburst comeback + Day 2 stats jump!
                rr.draw_sunburst(d, 540, 880, rr.SUN_A, rr.SUN_B, 24, t * 18.0)
                d.ellipse((540 - 390, 960 - 390, 540 + 390, 960 + 390), fill=(255, 250, 210, 120))
                d.rectangle((0, 1225, W, H), fill=rr.BROWN_GROUND)
                d.rectangle((0, 1225, W, 1239), fill=(140, 90, 46))

                # Fix #2: Draw confetti in BACKGROUND LAYER behind headings, badges & character!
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

                # Headings cleanly on top of confetti
                rr.draw_smart_text(d, 540, 145, "REACH BADH", 88, rr.WHITE, primary="archivo", stroke_w=11, shadow=True)
                rr.draw_smart_text(d, 540, 250, "GAYI BHAI!", 94, rr.GREEN, primary="archivo", stroke_w=11, shadow=True)

                rr.draw_sticker(img, 260, 495 + math.sin(t * 3.6) * 8, "2 → 41 LIKES", rr.RED, rr.WHITE,
                                angle=-5, icon="heart", font_sz=33, scale=rr.ease_out_back(st - 0.1, 0.34))
                rr.draw_sticker(img, 800, 495 + math.cos(t * 3.5) * 8, "6 COMMENTS", rr.HOODIE, rr.WHITE,
                                angle=5, icon="star", font_sz=31, scale=rr.ease_out_back(st - 0.25, 0.34))

                # Fix #4: Grounded flat wooden desk + soft drop shadow under Gaming PC setup!
                dx0, dy0, dx1, dy1 = 625, 1140, 1045, 1178
                # Desk legs down to floor
                d.rectangle((dx0 + 26, dy1, dx0 + 54, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.rectangle((dx1 - 54, dy1, dx1 - 26, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                # Leg ground shadows
                d.ellipse((dx0 + 10, 1448, dx0 + 70, 1472), fill=(0, 0, 0, 62))
                d.ellipse((dx1 - 70, 1448, dx1 - 10, 1472), fill=(0, 0, 0, 62))
                # Desk surface top & front edge
                d.rounded_rectangle((dx0, dy0, dx1, dy1), radius=10, fill=(139, 94, 60), outline=rr.INK, width=6)
                d.line([(dx0 + 12, dy0 + 10), (dx1 - 12, dy0 + 10)], fill=(176, 128, 86), width=4)
                # Soft drop shadow resting on desk directly beneath PC tower & monitor
                d.ellipse((662, dy0 - 10, 1012, dy0 + 18), fill=(0, 0, 0, 82))
                img.paste(pc_img, (648, dy0 - pc_h + 14), pc_img)

                bounce = abs(math.sin(t * 5.2)) * 24
                rr.draw_mascot_v2(d, 355, 1465, scale=1.06, pose="cheer", mouth_open=mouth,
                                  blink=False, blush=True, bounce=bounce, t=t, head_nod=nod)
                draw_shades(d, 355, 1465, scale=1.06, bounce=bounce, head_nod=nod)

                # 0.2s white flash on beat drop
                if st < 0.22:
                    alpha = int(255 * (1.0 - st / 0.22))
                    flash = Image.new("RGBA", (W, H), (255, 255, 255, alpha))
                    img.paste(flash, (0, 0), flash)

            elif sid == "top1":
                rr.draw_sunburst(d, 540, 820, rr.NAVY_A, rr.NAVY_B, 28, t * 14.0)
                for sx0, sy0, sr0, sph in stars:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), rr.WHITE)
                for hx0, hy0, hr, ph in hearts:
                    yy = 120 + ((hy0 - t * 65) % 1400)
                    rr.draw_heart(d, hx0 + math.sin(t * 2.2 + ph) * 8, yy, hr, rr.PINK)

                for side in (-1, 1):
                    for fi_i in range(5):
                        fx = 540 + side * (160 + fi_i * 74)
                        fy = 24 + fi_i * 38 + int(math.sin(t * 3.0 + fi_i) * 4)
                        gr = 18 + int(4 * math.sin(t * 4.5 + fi_i * 1.3))
                        d.ellipse((fx - gr, fy - gr, fx + gr, fy + gr), fill=(255, 226, 130, 68))
                        d.ellipse((fx - 6, fy - 6, fx + 6, fy + 6), fill=(255, 246, 196))

                rr.draw_smart_text(d, 540, 145, "KOI ZABARDASTI", 70, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 245, "NAHI HAI!", 78, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)

                c_sc = rr.ease_out_back(st - 0.04, 0.36)
                bw = int(780 * min(1.05, max(0.3, c_sc)))
                bh = int(326 * min(1.05, max(0.3, c_sc)))
                bx0, by0, bx1, by1 = 540 - bw // 2, 540 - bh // 2, 540 + bw // 2, 540 + bh // 2
                gp = 22 + math.sin(t * 5.0) * 12
                d.rounded_rectangle((bx0 - gp, by0 - gp, bx1 + gp, by1 + gp), radius=50, fill=(250, 204, 21, 88))
                d.rounded_rectangle((bx0, by0, bx1, by1), radius=38, fill=(136, 19, 55), outline=rr.YELLOW, width=12)
                d.rounded_rectangle((bx0 + 16, by0 + 16, bx1 - 16, by1 - 16), radius=26, outline=(255, 232, 130), width=3)
                if c_sc > 0.7:
                    cwy = by0 + 82
                    cr_pts = [(466, cwy + 36), (450, cwy - 22), (500, cwy + 10), (540, cwy - 36),
                              (580, cwy + 10), (630, cwy - 22), (614, cwy + 36)]
                    d.polygon(cr_pts, fill=rr.YELLOW, outline=rr.INK)
                    d.line(cr_pts + [cr_pts[0]], fill=rr.INK, width=6)
                    d.ellipse((531, cwy + 8, 549, cwy + 26), fill=rr.RED, outline=rr.INK, width=3)
                    d.ellipse((488, cwy + 12, 502, cwy + 26), fill=rr.CYAN, outline=rr.INK, width=2)
                    d.ellipse((578, cwy + 12, 592, cwy + 26), fill=rr.CYAN, outline=rr.INK, width=2)
                    rr.draw_smart_text(d, 540, by0 + 178, "TOP 1 SUPPORTER", 62, rr.YELLOW, primary="archivo", stroke_w=7, shadow=True)
                    rr.draw_smart_text(d, 540, by0 + 252, "IN MY BIO!", 46, rr.WHITE, primary="jakarta", anchor="mm")

                rr.draw_sticker(img, 225, 795 + math.sin(t * 3.2) * 6, "₹1 CHALEGA", rr.GREEN, rr.WHITE,
                                angle=-5, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.18, 0.34))
                rr.draw_sticker(img, 855, 795 + math.cos(t * 3.2) * 6, "100% REAL", rr.RED, rr.WHITE,
                                angle=5, icon="heart", font_sz=30, scale=rr.ease_out_back(st - 0.28, 0.34))

                rr.draw_mascot_v2(d, 540, 1485, scale=0.96, pose="namaste", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 3.8)) * 10, t=t, head_nod=nod)

            elif sid == "cta":
                # Spacious, ultra-clean Outro with zero clutter around QR border or bottom pills
                rr.draw_sunburst(d, 540, 780, rr.NAVY_A, rr.NAVY_B, 28, t * 13.0)
                for sx0, sy0, sr0, sph in stars:
                    # Skip stars inside title, QR card, and bottom pill zones
                    if 160 < sx0 < 920 and 80 < sy0 < 960:
                        continue
                    if (sx0 < 380 or sx0 > 700) and 1160 < sy0 < 1375:
                        continue
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), rr.WHITE)
                # Keep coins & hearts strictly above bottom "6 PM LIVE" / "DAY 2/100" pills (y in [290, 1010])
                for cx0, cy0, cr, ph in coins:
                    yy = 290 + ((cy0 - t * 44) % 720)
                    d.ellipse((cx0 - cr, yy - cr, cx0 + cr, yy + cr), fill=rr.YELLOW, outline=rr.INK, width=4)
                    rr.draw_smart_text(d, cx0, yy, "₹", int(cr * 1.15), rr.INK, primary="noto_black", anchor="mm")
                for hx0, hy0, hr, ph in hearts:
                    yy = 290 + ((hy0 - t * 52) % 720)
                    rr.draw_heart(d, hx0 + math.sin(t * 2 + ph) * 6, yy, hr, rr.PINK)

                # Smooth scale + fade synced to EXACT spoken "comment kar HUSTLE!" audio cues
                comment_t = next((w["start"] for w in sm.get("words", []) if "comment" in w["word"].lower()), sm["start"] + 0.05)
                hustle_t = next((w["start"] for w in sm.get("words", []) if "hustle" in w["word"].lower()), sm["start"] + 0.25)

                top_p = min(1.0, max(0.0, (t - (comment_t - 0.14)) / 0.28))
                top_alpha = int(255 * (1.0 - (1.0 - top_p) ** 2))
                if top_alpha > 4:
                    txt_layer = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
                    td = ImageDraw.Draw(txt_layer, "RGBA")
                    rr.draw_smart_text(td, 540, 132, "COMMENT KARO:", 70, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                    if top_alpha < 255:
                        r, g, b, a = txt_layer.split()
                        a = a.point(lambda px: int(px * (top_alpha / 255.0)))
                        txt_layer = Image.merge("RGBA", (r, g, b, a))
                    img.paste(txt_layer, (0, 0), txt_layer)

                hu_t = max(0.0, t - (hustle_t - 0.12))
                hu_fade = min(1.0, hu_t / 0.26)
                hu_ease = 1.0 - (1.0 - hu_fade) ** 3
                hu_scale = 0.72 + 0.28 * hu_ease + 0.07 * math.sin(hu_fade * math.pi)
                hu_alpha = int(255 * hu_ease)
                if hu_alpha > 4:
                    hu_layer = Image.new("RGBA", (780, 160), (0, 0, 0, 0))
                    hd = ImageDraw.Draw(hu_layer, "RGBA")
                    rr.draw_smart_text(hd, 390, 80, "\"HUSTLE\"", 94, rr.YELLOW, primary="archivo", stroke_w=11, shadow=True)
                    nhw, nhh = max(1, int(780 * hu_scale)), max(1, int(160 * hu_scale))
                    hu_scaled = hu_layer.resize((nhw, nhh), Image.LANCZOS)
                    if hu_alpha < 255:
                        r, g, b, a = hu_scaled.split()
                        a = a.point(lambda px: int(px * (hu_alpha / 255.0)))
                        hu_scaled = Image.merge("RGBA", (r, g, b, a))
                    img.paste(hu_scaled, (540 - nhw // 2, 230 - nhh // 2), hu_scaled)

                # Compact centered QR card with generous outer breathing room
                c_sc = rr.ease_out_back(st, 0.34)
                cw, ch = int(456 * min(1.04, max(0.3, c_sc))), int(536 * min(1.04, max(0.3, c_sc)))
                x0, y0, x1, y1 = 540 - cw // 2, 640 - ch // 2, 540 + cw // 2, 640 + ch // 2
                gp = 14 + math.sin(t * 4.8) * 6
                d.rounded_rectangle((x0 - gp, y0 - gp, x1 + gp, y1 + gp), radius=46, fill=(250, 204, 21, 58))
                d.rounded_rectangle((x0, y0, x1, y1), radius=34, fill=rr.WHITE, outline=rr.YELLOW, width=9)
                if c_sc > 0.72:
                    q_sz_fit = int(332 * min(1.0, c_sc))
                    q_fit = qr_img.resize((q_sz_fit, q_sz_fit), Image.LANCZOS)
                    img.paste(q_fit, (540 - q_fit.width // 2, y0 + 44))
                    rr.draw_smart_text(d, 540, y1 - 106, "Scan via any UPI app", 26, (40, 44, 54), primary="jakarta", anchor="mm")
                    d.rounded_rectangle((x0 + 44, y1 - 76, x1 - 44, y1 - 22), radius=27, fill=rr.YELLOW, outline=rr.INK, width=4)
                    rr.draw_smart_text(d, 540, y1 - 49, "₹1 YA ₹10", 26, rr.INK, primary="archivo", anchor="mm")

                # Pills shifted cleanly OUTSIDE the QR box border!
                rr.draw_sticker(img, 185, 640 + math.sin(t * 2.8) * 7, "₹1", rr.YELLOW, rr.INK,
                                angle=-8, font_sz=34, scale=rr.ease_out_back(st - 0.1, 0.32))
                rr.draw_sticker(img, 895, 640 + math.cos(t * 2.8) * 7, "₹10", rr.YELLOW, rr.INK,
                                angle=8, font_sz=34, scale=rr.ease_out_back(st - 0.16, 0.32))
                # Fix #3: Consistent DAY 2/100 counter across entire video!
                rr.draw_sticker(img, 205, 1265, "6 PM LIVE", (249, 115, 22), rr.WHITE,
                                angle=-4, icon="clock", font_sz=26, scale=rr.ease_out_back(st - 0.22, 0.32))
                rr.draw_sticker(img, 875, 1265, f"DAY {day}/{total_days}", rr.HOODIE, rr.WHITE,
                                angle=4, icon="star", font_sz=26, scale=rr.ease_out_back(st - 0.28, 0.32))

                bounce = abs(math.sin(t * 4.0)) * 10
                rr.draw_mascot_v2(d, 540, 1520, scale=0.72, pose="wave_up", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=bounce, t=t, head_nod=nod)

            rr.draw_karaoke_caption(d, sm.get("words", []), t)
            rr.draw_top_bar(d, t / max(0.01, duration), after_turn=(t >= turn_t))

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
    sp = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "src/script_reply_savage.json")
    tp = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "output/timings_reply_savage.json")
    op = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "output/reel_savage_reply.mp4")
    render_savage_reply(sp, tp, op)
