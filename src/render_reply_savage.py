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
    coins = [(rng.choice([rng.uniform(55, 130), rng.uniform(950, 1025)]),
              rng.uniform(120, 1480), rng.uniform(26, 36), rng.uniform(0, 6.28)) for _ in range(12)]
    hearts = [(rng.choice([rng.uniform(50, 135), rng.uniform(945, 1030)]),
               rng.uniform(150, 1480), rng.uniform(14, 21), rng.uniform(0, 6.28)) for _ in range(14)]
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

                rr.draw_smart_text(d, 540, 145, "REACH BADH", 88, rr.WHITE, primary="archivo", stroke_w=11, shadow=True)
                rr.draw_smart_text(d, 540, 250, "GAYI BHAI!", 94, rr.GREEN, primary="archivo", stroke_w=11, shadow=True)

                rr.draw_sticker(img, 260, 495 + math.sin(t * 3.6) * 8, "2 → 10 LIKES", rr.RED, rr.WHITE,
                                angle=-5, icon="heart", font_sz=34, scale=rr.ease_out_back(st - 0.1, 0.34))
                rr.draw_sticker(img, 815, 495 + math.cos(t * 3.5) * 8, "5 COMMENTS", rr.HOODIE, rr.WHITE,
                                angle=6, icon="star", font_sz=32, scale=rr.ease_out_back(st - 0.25, 0.34))

                pc_bob = math.sin(t * 3.2) * 14
                img.paste(pc_img, (680, int(810 + pc_bob)), pc_img)

                bounce = abs(math.sin(t * 5.2)) * 24
                rr.draw_mascot_v2(d, 395, 1465, scale=1.08, pose="cheer", mouth_open=mouth,
                                  blink=False, blush=True, bounce=bounce, t=t, head_nod=nod)
                draw_shades(d, 395, 1465, scale=1.08, bounce=bounce, head_nod=nod)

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

                rr.draw_sticker(img, 215, 795 + math.sin(t * 3.2) * 6, "₹1 CHALEGA", rr.GREEN, rr.WHITE,
                                angle=-6, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.18, 0.34))
                rr.draw_sticker(img, 865, 795 + math.cos(t * 3.2) * 6, "100% REAL", rr.RED, rr.WHITE,
                                angle=6, icon="heart", font_sz=30, scale=rr.ease_out_back(st - 0.28, 0.34))

                rr.draw_mascot_v2(d, 540, 1485, scale=0.98, pose="namaste", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 3.8)) * 10, t=t, head_nod=nod)

            elif sid == "cta":
                rr.draw_sunburst(d, 540, 780, rr.NAVY_A, rr.NAVY_B, 28, t * 13.0)
                for sx0, sy0, sr0, sph in stars:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), rr.WHITE)
                for cx0, cy0, cr, ph in coins:
                    yy = 120 + ((cy0 - t * 48) % 1360)
                    d.ellipse((cx0 - cr, yy - cr, cx0 + cr, yy + cr), fill=rr.YELLOW, outline=rr.INK, width=4)
                    rr.draw_smart_text(d, cx0, yy, "₹", int(cr * 1.15), rr.INK, primary="noto_black", anchor="mm")
                for hx0, hy0, hr, ph in hearts:
                    yy = 120 + ((hy0 - t * 58) % 1360)
                    rr.draw_heart(d, hx0 + math.sin(t * 2 + ph) * 8, yy, hr, rr.PINK)

                rr.draw_smart_text(d, 540, 140, "COMMENT KARO:", 72, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 240, "\"HUSTLE\"", 96, rr.YELLOW, primary="archivo", stroke_w=11, shadow=True)

                c_sc = rr.ease_out_back(st, 0.34)
                cw, ch = int(500 * min(1.06, max(0.3, c_sc))), int(580 * min(1.06, max(0.3, c_sc)))
                x0, y0, x1, y1 = 540 - cw // 2, 625 - ch // 2, 540 + cw // 2, 625 + ch // 2
                gp = 16 + math.sin(t * 5.0) * 8
                d.rounded_rectangle((x0 - gp, y0 - gp, x1 + gp, y1 + gp), radius=48, fill=(250, 204, 21, 68))
                d.rounded_rectangle((x0, y0, x1, y1), radius=36, fill=rr.WHITE, outline=rr.YELLOW, width=10)
                if c_sc > 0.72:
                    q_fit = qr_img.resize((int(qr_sz * min(1.0, c_sc)), int(qr_sz * min(1.0, c_sc))), Image.LANCZOS)
                    img.paste(q_fit, (540 - q_fit.width // 2, y0 + 52))
                    rr.draw_smart_text(d, 540, y1 - 110, "Scan via any UPI app", 28, (40, 44, 54), primary="jakarta", anchor="mm")
                    d.rounded_rectangle((x0 + 48, y1 - 80, x1 - 48, y1 - 24), radius=28, fill=rr.YELLOW, outline=rr.INK, width=4)
                    rr.draw_smart_text(d, 540, y1 - 52, "₹1 YA ₹10", 28, rr.INK, primary="archivo", anchor="mm")

                rr.draw_sticker(img, 200, 415 + math.sin(t * 3.0) * 7, "₹1", rr.YELLOW, rr.INK,
                                angle=-10, font_sz=38, scale=rr.ease_out_back(st - 0.1, 0.32))
                rr.draw_sticker(img, 880, 415 + math.cos(t * 3.0) * 7, "₹10", rr.YELLOW, rr.INK,
                                angle=10, font_sz=38, scale=rr.ease_out_back(st - 0.16, 0.32))
                rr.draw_sticker(img, 225, 1265, "6 PM LIVE", (249, 115, 22), rr.WHITE,
                                angle=-5, icon="clock", font_sz=28, scale=rr.ease_out_back(st - 0.22, 0.32))
                rr.draw_sticker(img, 855, 1265, "DAY 3!", rr.HOODIE, rr.WHITE,
                                angle=5, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.28, 0.32))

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
