import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_reel as rr

ROOT = rr.ROOT
W, H, FPS = rr.W, rr.H, rr.FPS


def draw_supporter_card(d: ImageDraw.ImageDraw, cx, cy, handle: str, quote: str, accent, scale=1.0):
    if scale <= 0.05:
        return
    cw = int(780 * min(1.04, scale))
    ch = int(112 * min(1.04, scale))
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2
    d.rounded_rectangle((x0 + 5, y0 + 8, x1 + 5, y1 + 8), radius=24, fill=(0, 0, 0, 95))
    d.rounded_rectangle((x0, y0, x1, y1), radius=24, fill=(20, 26, 38, 240), outline=accent, width=6)
    if scale > 0.72:
        rr.draw_smart_text(d, x0 + 34, y0 + 36, handle, 26, accent, primary="jakarta", anchor="lm")
        rr.draw_smart_text(d, x0 + 34, y0 + 76, quote, 30, rr.WHITE, primary="archivo", anchor="lm")


def draw_hate_card(d: ImageDraw.ImageDraw, cx, cy, scale=1.0):
    if scale <= 0.05:
        return
    cw = int(840 * min(1.04, scale))
    ch = int(186 * min(1.04, scale))
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2
    d.rounded_rectangle((x0 + 6, y0 + 10, x1 + 6, y1 + 10), radius=28, fill=(0, 0, 0, 110))
    d.rounded_rectangle((x0, y0, x1, y1), radius=28, fill=(24, 26, 34, 242), outline=rr.RED, width=7)
    if scale > 0.72:
        rr.draw_smart_text(d, x0 + 46, y0 + 54, "@hater • comments", 26, (148, 163, 184), primary="jakarta", anchor="lm")
        rr.draw_smart_text(d, x0 + 46, y0 + 118, "\"Online bhikhari ****\"", 38, rr.WHITE, primary="archivo", anchor="lm")
        d.rounded_rectangle((x1 - 210, y0 - 22, x1 - 16, y0 + 34), radius=14, fill=rr.RED, outline=rr.WHITE, width=4)
        rr.draw_smart_text(d, x1 - 113, y0 + 6, "HATE", 26, rr.WHITE, primary="archivo", anchor="mm")


def render_day3(script_path: str, timings_path: str, out_mp4: str):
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
    beat_starts = timings.get("beat_starts", {})
    turn_t = next((sm["start"] for sm in scenes_meta if sm["id"] == "turn"), duration * 0.3)

    pc_raw = Image.open(os.path.join(ROOT, "assets/pc_setup.png")).convert("RGBA")
    pc_w = 340
    pc_img = pc_raw.resize((pc_w, int(pc_raw.height * (pc_w / pc_raw.width))), Image.LANCZOS)
    pc_h = pc_img.height
    pt_w = 98
    pc_thumb = pc_raw.resize((pt_w, int(pc_raw.height * (pt_w / pc_raw.width))), Image.LANCZOS)

    qr_img = Image.open(os.path.join(ROOT, "assets/upi_qr.png")).convert("RGB").resize((332, 332), Image.LANCZOS)

    rng = random.Random(303)
    rain = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(620, 920), rng.uniform(44, 78)) for _ in range(52)]
    confetti_cols = [rr.RED, rr.HOODIE, rr.YELLOW, rr.GREEN, rr.PINK, rr.WHITE, rr.CYAN]
    confetti = [(rng.uniform(30, W - 30), rng.uniform(-H, H), rng.uniform(14, 24),
                 rng.uniform(220, 420), rng.choice(confetti_cols), rng.uniform(0, 360)) for _ in range(54)]
    coins = [(rng.choice([rng.uniform(42, 86), rng.uniform(994, 1038)]),
              rng.uniform(220, 900), rng.uniform(24, 32), rng.uniform(0, 6.28)) for _ in range(9)]
    hearts = [(rng.choice([rng.uniform(38, 88), rng.uniform(992, 1042)]),
               rng.uniform(260, 900), rng.uniform(13, 19), rng.uniform(0, 6.28)) for _ in range(10)]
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
            sd = max(0.1, sm["end"] - sm["start"])
            mouth = amps[fi] if fi < len(amps) else 0.0
            blink = ((t % 3.1) < 0.11) and st > 0.25
            nod = math.sin(t * 6.0) * mouth

            img = Image.new("RGB", (W, H), (22, 18, 30))
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "hook":
                rr.draw_sunburst(d, 540, 760, (28, 16, 26), (54, 24, 38), 22, t * 8.0)
                rr.draw_top_ui(img, d, day, total_days, fund, goal, show_progress_pill=True, pc_thumb=pc_thumb)

                hb_t = beat_starts.get("hook_b", 2.3)
                shake_x = int(math.sin(t * 58) * 6) if 0 <= (t - hb_t) < 0.45 else 0
                rr.draw_sticker(img, 285, 530 + math.sin(t * 3.4) * 6, "121 LIKES", rr.RED, rr.WHITE,
                                angle=-5, icon="heart", font_sz=38, scale=rr.ease_out_back(st, 0.30))
                rr.draw_sticker(img, 795, 530 + math.cos(t * 3.4) * 6, "21 COMMENTS", rr.HOODIE, rr.WHITE,
                                angle=5, icon="star", font_sz=34, scale=rr.ease_out_back(st - 0.18, 0.30))
                rr.draw_sticker(img, 540 + shake_x, 695 + math.sin(t * 4.0) * 6, "PAR AAJ BHI: ₹0", rr.YELLOW, rr.INK,
                                angle=-2, font_sz=40, scale=rr.ease_out_back(t - hb_t + 0.12, 0.30))

                bounce = abs(math.sin(t * 3.0)) * 7
                mascot_pose = "sad" if t >= hb_t + 0.2 else "point"
                rr.draw_mascot_v2(d, 540, 1520, scale=1.04, pose=mascot_pose, mouth_open=mouth,
                                  blink=blink, blush=False, bounce=bounce, t=t, head_nod=nod)

            elif sid == "struggle":
                img = Image.new("RGB", (W, H), rr.RAIN_SKY)
                d = ImageDraw.Draw(img, "RGBA")
                d.rectangle((0, 1225, W, H), fill=rr.RAIN_GROUND)
                d.rectangle((0, 1225, W, 1239), fill=(72, 48, 32))
                for rx0, ry0, rspd, rlen in rain:
                    yy = (ry0 + t * rspd) % (H + 100) - 50
                    xx = (rx0 - t * 140) % W
                    d.line([(xx, yy), (xx - 16, yy + rlen)], fill=(196, 224, 255, 175), width=3)
                # Subtle emotional rain mood darkening
                d.rectangle((0, 0, W, H), fill=(12, 18, 34, 48))
                rr.draw_cloud(d, 540 + math.sin(t * 1.4) * 28, 175, sc=1.35)
                draw_hate_card(d, 540, 495 + math.sin(t * 2.5) * 6, scale=rr.ease_out_back(st - 0.08, 0.34))
                # Shaking ₹0 jar cleanly right of mascot
                rr.draw_pc_jar(d, 855, 1460, fund=0, shake_x=math.sin(t * 30) * 6)
                rr.draw_mascot_v2(d, 380, 1495, scale=1.02, pose="sad", mouth_open=mouth,
                                  blink=blink, blush=False, tear_phase=(t * 1.4) % 1.0, bounce=abs(math.sin(t * 2.2)) * 4,
                                  t=t, head_nod=nod)

            elif sid == "turn":
                rr.draw_sunburst(d, 540, 880, rr.SUN_A, rr.SUN_B, 24, t * 16.0)
                d.ellipse((540 - 380, 960 - 380, 540 + 380, 960 + 380), fill=(255, 250, 210, 118))
                d.rectangle((0, 1225, W, H), fill=rr.BROWN_GROUND)
                d.rectangle((0, 1225, W, 1239), fill=(140, 90, 46))
                # Confetti strictly in background layer!
                for cx0, cy0, sz, sp, col, ang0 in confetti:
                    yy = (cy0 + t * sp) % (H + 80) - 40
                    xx = cx0 + math.sin(t * 2.8 + ang0) * 24
                    ang = math.radians(ang0 + t * 200)
                    ca, sa = math.cos(ang), math.sin(ang)
                    hw, hh = sz * 0.52, sz
                    d.polygon([
                        (xx + (-hw * ca + hh * sa), yy + (-hw * sa - hh * ca)),
                        (xx + (hw * ca + hh * sa), yy + (hw * sa - hh * ca)),
                        (xx + (hw * ca - hh * sa), yy + (hw * sa + hh * ca)),
                        (xx + (-hw * ca - hh * sa), yy + (-hw * sa + hh * ca)),
                    ], fill=col)

                rr.draw_smart_text(d, 540, 130, "2-3 ASLI LOG", 82, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 224, "SAATH KHADE HAIN!", 72, rr.GREEN, primary="archivo", stroke_w=10, shadow=True)

                # 3 Real Supporter Shoutout Cards synced to EXACT voice beat timestamps!
                sup1_t = beat_starts.get("sup1", sm["start"] + 0.5)
                sup2_t = beat_starts.get("sup2", sm["start"] + sd * 0.36)
                sup3_t = beat_starts.get("sup3", sm["start"] + sd * 0.64)
                draw_supporter_card(d, 540, 380, "@varshneydrishya52", "\"Support tere saath hai!\"", rr.GREEN,
                                    scale=rr.ease_out_back(t - sup1_t + 0.06, 0.32))
                draw_supporter_card(d, 540, 520, "@harjot10795", "\"Google balance se ₹20!\"", rr.YELLOW,
                                    scale=rr.ease_out_back(t - sup2_t + 0.06, 0.32))
                draw_supporter_card(d, 540, 660, "@khurshidisam", "\"Comments mein lad pada!\"", rr.CYAN,
                                    scale=rr.ease_out_back(t - sup3_t + 0.06, 0.32))

                # Grounded flat wooden desk + PC setup on right
                dx0, dy0, dx1, dy1 = 640, 1145, 1045, 1180
                d.rectangle((dx0 + 24, dy1, dx0 + 50, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.rectangle((dx1 - 50, dy1, dx1 - 24, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.ellipse((dx0 + 8, 1448, dx0 + 66, 1472), fill=(0, 0, 0, 62))
                d.ellipse((dx1 - 66, 1448, dx1 - 8, 1472), fill=(0, 0, 0, 62))
                d.rounded_rectangle((dx0, dy0, dx1, dy1), radius=10, fill=(139, 94, 60), outline=rr.INK, width=6)
                d.ellipse((672, dy0 - 10, 1012, dy0 + 18), fill=(0, 0, 0, 82))
                img.paste(pc_img, (672, dy0 - pc_h + 12), pc_img)

                bounce = abs(math.sin(t * 5.0)) * 20
                rr.draw_mascot_v2(d, 350, 1470, scale=1.02, pose="cheer", mouth_open=mouth,
                                  blink=False, blush=True, bounce=bounce, t=t, head_nod=nod)

                if st < 0.22:
                    al = int(255 * (1.0 - st / 0.22))
                    fl = Image.new("RGBA", (W, H), (255, 255, 255, al))
                    img.paste(fl, (0, 0), fl)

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
                        d.ellipse((fx - 18, fy - 18, fx + 18, fy + 18), fill=(255, 226, 130, 68))
                        d.ellipse((fx - 6, fy - 6, fx + 6, fy + 6), fill=(255, 246, 196))

                rr.draw_smart_text(d, 540, 145, "AAJ BHI ₹0 HAI...", 70, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 245, "SEAT KHALI HAI!", 78, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)

                c_sc = rr.ease_out_back(st - 0.04, 0.36)
                bw, bh = int(780 * min(1.04, max(0.3, c_sc))), int(326 * min(1.04, max(0.3, c_sc)))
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
                    rr.draw_smart_text(d, 540, by0 + 178, "TOP 1 SUPPORTER", 62, rr.YELLOW, primary="archivo", stroke_w=7, shadow=True)
                    rr.draw_smart_text(d, 540, by0 + 252, "OPEN SPOT • BIO MEIN!", 40, rr.WHITE, primary="jakarta", anchor="mm")

                rr.draw_sticker(img, 225, 795 + math.sin(t * 3.2) * 6, "₹1 CHALEGA", rr.GREEN, rr.WHITE,
                                angle=-5, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.18, 0.34))
                rr.draw_sticker(img, 855, 795 + math.cos(t * 3.2) * 6, "100% REAL", rr.RED, rr.WHITE,
                                angle=5, icon="heart", font_sz=30, scale=rr.ease_out_back(st - 0.28, 0.34))
                rr.draw_mascot_v2(d, 540, 1485, scale=0.96, pose="namaste", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 3.8)) * 10, t=t, head_nod=nod)

            elif sid == "cta":
                rr.draw_sunburst(d, 540, 780, rr.NAVY_A, rr.NAVY_B, 28, t * 13.0)
                for sx0, sy0, sr0, sph in stars:
                    if 160 < sx0 < 920 and 80 < sy0 < 960:
                        continue
                    if (sx0 < 380 or sx0 > 700) and 1160 < sy0 < 1375:
                        continue
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), rr.WHITE)
                # Keep coins & hearts strictly above bottom pills (y in [290, 1010])!
                for cx0, cy0, cr, ph in coins:
                    yy = 290 + ((cy0 - t * 44) % 720)
                    d.ellipse((cx0 - cr, yy - cr, cx0 + cr, yy + cr), fill=rr.YELLOW, outline=rr.INK, width=4)
                    rr.draw_smart_text(d, cx0, yy, "₹", int(cr * 1.15), rr.INK, primary="noto_black", anchor="mm")
                for hx0, hy0, hr, ph in hearts:
                    yy = 290 + ((hy0 - t * 52) % 720)
                    rr.draw_heart(d, hx0 + math.sin(t * 2 + ph) * 6, yy, hr, rr.PINK)

                # Smooth fade/scale entrance for outro title
                tp = min(1.0, max(0.0, st / 0.38))
                te = 1.0 - (1.0 - tp) ** 3
                if te > 0.04:
                    tl = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
                    td = ImageDraw.Draw(tl, "RGBA")
                    rr.draw_smart_text(td, 540, 132, "ROZ 6 PM REAL UPDATE", 60, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                    rr.draw_smart_text(td, 540, 228, "MILTE HAIN DAY 4!", 72, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)
                    if te < 1.0:
                        r, g, b, a = tl.split()
                        tl = Image.merge("RGBA", (r, g, b, a.point(lambda px: int(px * te))))
                    img.paste(tl, (0, 0), tl)

                c_sc = rr.ease_out_back(st, 0.34)
                cw, ch = int(456 * min(1.04, max(0.3, c_sc))), int(536 * min(1.04, max(0.3, c_sc)))
                x0, y0, x1, y1 = 540 - cw // 2, 640 - ch // 2, 540 + cw // 2, 640 + ch // 2
                gp = 14 + math.sin(t * 4.8) * 6
                d.rounded_rectangle((x0 - gp, y0 - gp, x1 + gp, y1 + gp), radius=46, fill=(250, 204, 21, 58))
                d.rounded_rectangle((x0, y0, x1, y1), radius=34, fill=rr.WHITE, outline=rr.YELLOW, width=9)
                if c_sc > 0.72:
                    img.paste(qr_img, (540 - qr_img.width // 2, y0 + 44))
                    rr.draw_smart_text(d, 540, y1 - 106, "Scan via any UPI app", 26, (40, 44, 54), primary="jakarta", anchor="mm")
                    d.rounded_rectangle((x0 + 44, y1 - 76, x1 - 44, y1 - 22), radius=27, fill=rr.YELLOW, outline=rr.INK, width=4)
                    rr.draw_smart_text(d, 540, y1 - 49, "₹1 YA ₹10", 26, rr.INK, primary="archivo", anchor="mm")

                rr.draw_sticker(img, 185, 640 + math.sin(t * 2.8) * 7, "₹1", rr.YELLOW, rr.INK,
                                angle=-8, font_sz=34, scale=rr.ease_out_back(st - 0.1, 0.32))
                rr.draw_sticker(img, 895, 640 + math.cos(t * 2.8) * 7, "₹10", rr.YELLOW, rr.INK,
                                angle=8, font_sz=34, scale=rr.ease_out_back(st - 0.16, 0.32))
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
                print(f"Rendered Day 3: {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"DONE Day 3! Saved {out_mp4}")


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "src/script_day3.json")
    tp = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "output/timings_day3.json")
    op = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "output/reel_day3.mp4")
    render_day3(sp, tp, op)
