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


def draw_comment_bubble(d: ImageDraw.ImageDraw, cx, cy, text: str, accent, scale=1.0):
    if scale <= 0.05:
        return
    cw, ch = int(760 * min(1.04, scale)), int(102 * min(1.04, scale))
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2
    d.rounded_rectangle((x0 + 5, y0 + 8, x1 + 5, y1 + 8), radius=26, fill=(0, 0, 0, 95))
    d.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=(20, 26, 40, 242), outline=accent, width=6)
    if scale > 0.72:
        rr.draw_smart_text(d, cx, cy, text, 34, rr.WHITE, primary="archivo", anchor="mm")


def render_day5(script_path: str, timings_path: str, out_mp4: str):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    day, total_days, goal = script["day"], script["total_days"], script["fund_goal"]
    n_frames, duration = timings["n_frames"], timings["duration"]
    amps, scenes_meta = timings["amplitude"], timings["scenes"]

    pc_raw = Image.open(os.path.join(ROOT, "assets/pc_setup.png")).convert("RGBA")
    pc_w = 340
    pc_img = pc_raw.resize((pc_w, int(pc_raw.height * (pc_w / pc_raw.width))), Image.LANCZOS)
    pc_h = pc_img.height
    pt_w = 98
    pc_thumb = pc_raw.resize((pt_w, int(pc_raw.height * (pt_w / pc_raw.width))), Image.LANCZOS)
    qr_img = Image.open(os.path.join(ROOT, "assets/upi_qr.png")).convert("RGB").resize((240, 240), Image.LANCZOS)

    rng = random.Random(505)
    rain = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(620, 920), rng.uniform(44, 78)) for _ in range(52)]
    confetti_cols = [rr.RED, rr.HOODIE, rr.YELLOW, rr.GREEN, rr.PINK, rr.WHITE, rr.CYAN]
    confetti = [(rng.uniform(30, W - 30), rng.uniform(-H, H), rng.uniform(14, 24),
                 rng.uniform(220, 420), rng.choice(confetti_cols), rng.uniform(0, 360)) for _ in range(54)]
    stars = [(rng.uniform(30, W - 30), rng.uniform(60, 1540), rng.uniform(8, 16), rng.uniform(0, 6.28)) for _ in range(28)]

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", timings["audio_path"],
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "256k", "-shortest",
        "-movflags", "+faststart", out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for fi in range(n_frames):
            t = fi / FPS
            sc_idx = len(scenes_meta) - 1
            for i, sm in enumerate(scenes_meta):
                if sm["start"] <= t < sm["end"]:
                    sc_idx = i; break
            sm = scenes_meta[sc_idx]
            sid = sm["id"]
            st = max(0.0, t - sm["start"])
            sd = max(0.1, sm["end"] - sm["start"])
            mouth = amps[fi] if fi < len(amps) else 0.0
            blink = ((t % 3.1) < 0.11) and st > 0.25
            nod = math.sin(t * 6.0) * mouth

            img = Image.new("RGB", (W, H), (14, 18, 36))
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "midnight":
                rr.draw_sunburst(d, 540, 720, (12, 16, 36), (26, 32, 66), 22, t * 5.0)
                for sx0, sy0, sr0, sph in stars[:16]:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.4 + 0.6 * math.sin(t * 3.5 + sph)), (226, 232, 240))
                rr.draw_top_ui(img, d, day, total_days, 0, goal, show_progress_pill=False, pc_thumb=pc_thumb)
                # Glowing 02:00 AM digital clock card
                d.rounded_rectangle((240, 340, 840, 490), radius=34, fill=(10, 14, 28, 245), outline=rr.RED, width=8)
                rr.draw_smart_text(d, 540, 415, "02:00 AM", 84, rr.RED, primary="archivo", anchor="mm")
                # DELETE SERIES? dialog card
                sc_d = rr.ease_out_back(st - 0.35, 0.32)
                if sc_d > 0.05:
                    cw, ch = int(760 * min(1.04, sc_d)), int(210 * min(1.04, sc_d))
                    x0, y0, x1, y1 = 540 - cw // 2, 650 - ch // 2, 540 + cw // 2, 650 + ch // 2
                    d.rounded_rectangle((x0, y0, x1, y1), radius=32, fill=(24, 28, 42, 245), outline=rr.WHITE, width=7)
                    if sc_d > 0.72:
                        rr.draw_smart_text(d, 540, 610, "DELETE THIS SERIES?", 44, rr.WHITE, primary="archivo", anchor="mm")
                        d.rounded_rectangle((x0 + 110, 668, x0 + 340, 728), radius=20, fill=rr.RED, outline=rr.WHITE, width=4)
                        rr.draw_smart_text(d, x0 + 225, 698, "DELETE", 30, rr.WHITE, primary="archivo", anchor="mm")
                        d.rounded_rectangle((x1 - 340, 668, x1 - 110, 728), radius=20, fill=(51, 65, 85), outline=rr.WHITE, width=4)
                        rr.draw_smart_text(d, x1 - 225, 698, "CANCEL", 30, rr.WHITE, primary="archivo", anchor="mm")
                rr.draw_mascot_v2(d, 540, 1515, scale=1.04, pose="sad", mouth_open=mouth,
                                  blink=blink, blush=False, tear_phase=(t * 1.1) % 1.0, bounce=abs(math.sin(t * 2.2)) * 4,
                                  t=t, head_nod=nod)

            elif sid == "zero":
                img = Image.new("RGB", (W, H), rr.RAIN_SKY)
                d = ImageDraw.Draw(img, "RGBA")
                d.rectangle((0, 1225, W, H), fill=rr.RAIN_GROUND)
                d.rectangle((0, 1225, W, 1239), fill=(72, 48, 32))
                for rx0, ry0, rspd, rlen in rain:
                    yy = (ry0 + t * rspd) % (H + 100) - 50
                    xx = (rx0 - t * 140) % W
                    d.line([(xx, yy), (xx - 16, yy + rlen)], fill=(196, 224, 255, 175), width=3)
                d.rectangle((0, 0, W, H), fill=(12, 18, 34, 48))
                rr.draw_cloud(d, 540 + math.sin(t * 1.4) * 28, 175, sc=1.35)
                rr.draw_top_ui(img, d, day, total_days, 0, goal, show_progress_pill=True, pc_thumb=pc_thumb)
                rr.draw_sticker(img, 540, 560 + math.sin(t * 3.8) * 6, "5 DIN • ₹0", rr.RED, rr.WHITE,
                                angle=-3, font_sz=52, scale=rr.ease_out_back(st, 0.30))
                rr.draw_pc_jar(d, 855, 1460, fund=0, shake_x=math.sin(t * 30) * 6)
                rr.draw_mascot_v2(d, 380, 1495, scale=1.02, pose="sad", mouth_open=mouth,
                                  blink=blink, blush=False, tear_phase=(t * 1.4) % 1.0, bounce=abs(math.sin(t * 2.2)) * 4,
                                  t=t, head_nod=nod)

            elif sid == "comments":
                rr.draw_sunburst(d, 540, 820, (254, 215, 170), (253, 186, 116), 24, t * 11.0)
                d.rectangle((0, 1225, W, H), fill=rr.BROWN_GROUND)
                d.rectangle((0, 1225, W, 1239), fill=(140, 90, 46))
                rr.draw_smart_text(d, 540, 140, "3 BHAI SAATH", 80, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 238, "KHADE THE!", 78, rr.GREEN, primary="archivo", stroke_w=10, shadow=True)
                draw_comment_bubble(d, 540, 400, "\"Support tere saath hai bhai!\"", rr.GREEN, scale=rr.ease_out_back(st - 0.15, 0.30))
                draw_comment_bubble(d, 540, 535, "\"Respect the hustle! Keep going!\"", rr.YELLOW, scale=rr.ease_out_back(st - sd * 0.32, 0.30))
                draw_comment_bubble(d, 540, 670, "\"Day 100 tak saath hain!\"", rr.CYAN, scale=rr.ease_out_back(st - sd * 0.58, 0.30))
                rr.draw_mascot_v2(d, 540, 1495, scale=1.02, pose="point", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 4.2)) * 12, t=t, head_nod=nod)

            elif sid == "turn":
                rr.draw_sunburst(d, 540, 880, rr.SUN_A, rr.SUN_B, 24, t * 16.0)
                d.ellipse((540 - 380, 960 - 380, 540 + 380, 960 + 380), fill=(255, 250, 210, 118))
                d.rectangle((0, 1225, W, H), fill=rr.BROWN_GROUND)
                d.rectangle((0, 1225, W, 1239), fill=(140, 90, 46))
                for cx0, cy0, sz, sp, col, ang0 in confetti:
                    yy = (cy0 + t * sp) % (H + 80) - 40
                    xx = cx0 + math.sin(t * 2.8 + ang0) * 24
                    ang = math.radians(ang0 + t * 200)
                    ca, sa = math.cos(ang), math.sin(ang)
                    hw, hh = sz * 0.52, sz
                    d.polygon([(xx + (-hw*ca + hh*sa), yy + (-hw*sa - hh*ca)),
                               (xx + (hw*ca + hh*sa), yy + (hw*sa - hh*ca)),
                               (xx + (hw*ca - hh*sa), yy + (hw*sa + hh*ca)),
                               (xx + (-hw*ca - hh*sa), yy + (-hw*sa + hh*ca))], fill=col)
                rr.draw_smart_text(d, 540, 150, "SAPNA SASTA NAHI...", 66, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 255, "RUKNA MEHENGA HAI!", 72, rr.GREEN, primary="archivo", stroke_w=10, shadow=True)
                dx0, dy0, dx1, dy1 = 640, 1145, 1045, 1180
                d.rectangle((dx0 + 24, dy1, dx0 + 50, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.rectangle((dx1 - 50, dy1, dx1 - 24, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.rounded_rectangle((dx0, dy0, dx1, dy1), radius=10, fill=(139, 94, 60), outline=rr.INK, width=6)
                d.ellipse((672, dy0 - 10, 1012, dy0 + 18), fill=(0, 0, 0, 82))
                img.paste(pc_img, (672, dy0 - pc_h + 12), pc_img)
                rr.draw_mascot_v2(d, 350, 1470, scale=1.02, pose="cheer", mouth_open=mouth,
                                  blink=False, blush=True, bounce=abs(math.sin(t * 5.0)) * 20, t=t, head_nod=nod)
                if st < 0.22:
                    al = int(255 * (1.0 - st / 0.22))
                    fl = Image.new("RGBA", (W, H), (255, 255, 255, al))
                    img.paste(fl, (0, 0), fl)

            elif sid == "top1":
                rr.draw_sunburst(d, 540, 820, rr.NAVY_A, rr.NAVY_B, 28, t * 14.0)
                for sx0, sy0, sr0, sph in stars:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), rr.WHITE)
                d.rounded_rectangle((150, 120, 930, 390), radius=38, fill=(136, 19, 55), outline=rr.YELLOW, width=10)
                rr.draw_smart_text(d, 540, 212, "TOP 1 SUPPORTER", 62, rr.YELLOW, primary="archivo", stroke_w=7, shadow=True)
                rr.draw_smart_text(d, 540, 310, "OPEN SPOT • BIO MEIN!", 40, rr.WHITE, primary="jakarta", anchor="mm")
                # Compact matrix-only QR right below crown card
                d.rounded_rectangle((380, 440, 700, 770), radius=30, fill=rr.WHITE, outline=rr.YELLOW, width=8)
                img.paste(qr_img, (420, 466))
                rr.draw_smart_text(d, 540, 738, "₹1 BHI CHALEGA", 26, rr.INK, primary="archivo", anchor="mm")
                rr.draw_mascot_v2(d, 540, 1485, scale=0.98, pose="namaste", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 3.8)) * 10, t=t, head_nod=nod)

            elif sid == "cta":
                rr.draw_sunburst(d, 540, 780, rr.NAVY_A, rr.NAVY_B, 28, t * 13.0)
                for sx0, sy0, sr0, sph in stars:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), rr.WHITE)
                rr.draw_smart_text(d, 540, 190, "SAATH HO TOH", 72, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_sticker(img, 540, 380 + math.sin(t * 3.6) * 6, "COMMENT: \"DAY 5\"", rr.YELLOW, rr.INK,
                                angle=-2, font_sz=54, scale=rr.ease_out_back(st, 0.30))
                rr.draw_smart_text(d, 540, 560, "MILTE HAIN KAL 6 PM!", 60, rr.GREEN, primary="archivo", stroke_w=9, shadow=True)
                rr.draw_sticker(img, 200, 1270 + math.sin(t * 2.5) * 4, "6 PM LIVE", (249, 115, 22), rr.WHITE,
                                angle=-4, icon="clock", font_sz=28, scale=rr.ease_out_back(st - 0.15, 0.32))
                rr.draw_sticker(img, 880, 1270 + math.cos(t * 2.5) * 4, f"DAY {day}/{total_days}", rr.HOODIE, rr.WHITE,
                                angle=4, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.22, 0.32))
                rr.draw_mascot_v2(d, 540, 1485, scale=0.98, pose="wave_up", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 4.0)) * 12, t=t, head_nod=nod)

            prog = min(1.0, t / max(0.01, duration))
            bar_col = rr.GREEN if sid in ("comments", "turn", "top1", "cta") else rr.YELLOW
            d.rectangle((0, 0, W, 16), fill=(18, 22, 32))
            d.rectangle((0, 0, int(W * prog), 16), fill=bar_col)
            d.rectangle((max(0, int(W * prog) - 8), 0, int(W * prog) + 8, 16), fill=rr.WHITE)
            rr.draw_karaoke_caption(d, sm.get("words", []), t)
            proc.stdin.write(img.tobytes())
            if fi % 120 == 0:
                print(f"Rendered Day 5: {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close(); proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg exited {proc.returncode}")
    print(f"DONE Day 5! Saved {out_mp4}")


if __name__ == "__main__":
    render_day5(
        sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day5.json",
        sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output/timings_day5.json",
        sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/output/reel_day5.mp4",
    )
