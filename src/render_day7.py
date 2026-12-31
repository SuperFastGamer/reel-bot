import json
import math
import os
import random
import subprocess
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_reel as rr

ROOT, W, H, FPS = rr.ROOT, rr.W, rr.H, rr.FPS


def render_day7(script_path: str, timings_path: str, out_mp4: str):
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

    rng = random.Random(707)
    confetti_cols = [rr.RED, rr.HOODIE, rr.YELLOW, rr.GREEN, rr.PINK, rr.WHITE, rr.CYAN]
    confetti = [(rng.uniform(30, W - 30), rng.uniform(-H, H), rng.uniform(14, 24),
                 rng.uniform(220, 420), rng.choice(confetti_cols), rng.uniform(0, 360)) for _ in range(56)]
    stars = [(rng.uniform(30, W - 30), rng.uniform(60, 1540), rng.uniform(8, 16), rng.uniform(0, 6.28)) for _ in range(32)]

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
            mouth = amps[fi] if fi < len(amps) else 0.0
            blink = ((t % 3.1) < 0.11) and st > 0.25
            nod = math.sin(t * 6.0) * mouth

            img = Image.new("RGB", (W, H), rr.NAVY_A)
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "nye":
                rr.draw_sunburst(d, 540, 740, (14, 18, 42), (34, 24, 66), 24, t * 7.0)
                for sx0, sy0, sr0, sph in stars[:20]:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.4 + 0.6 * math.sin(t * 4.5 + sph)), rr.YELLOW)
                rr.draw_top_ui(img, d, day, total_days, 0, goal, show_progress_pill=True, pc_thumb=pc_thumb)
                rr.draw_sticker(img, 540, 520 + math.sin(t * 3.4) * 6, "BYE 2026...", rr.RED, rr.WHITE,
                                angle=-3, font_sz=52, scale=rr.ease_out_back(st, 0.30))
                rr.draw_sticker(img, 540, 680 + math.cos(t * 3.6) * 6, "PC FUND: ₹0", rr.YELLOW, rr.INK,
                                angle=2, font_sz=46, scale=rr.ease_out_back(st - 0.35, 0.30))
                rr.draw_mascot_v2(d, 540, 1510, scale=1.02, pose="sad", mouth_open=mouth,
                                  blink=blink, blush=False, tear_phase=(t * 1.2) % 1.0, bounce=abs(math.sin(t * 2.5)) * 5,
                                  t=t, head_nod=nod)

            elif sid == "winner":
                rr.draw_sunburst(d, 540, 820, (12, 22, 38), (22, 42, 72), 24, t * 14.0)
                for cx0, cy0, sz, sp, col, ang0 in confetti[:36]:
                    yy = (cy0 + t * sp) % (H + 80) - 40
                    xx = cx0 + math.sin(t * 2.8 + ang0) * 24
                    ang = math.radians(ang0 + t * 200)
                    ca, sa = math.cos(ang), math.sin(ang)
                    hw, hh = sz * 0.52, sz
                    d.polygon([(xx + (-hw*ca + hh*sa), yy + (-hw*sa - hh*ca)),
                               (xx + (hw*ca + hh*sa), yy + (hw*sa - hh*ca)),
                               (xx + (hw*ca - hh*sa), yy + (hw*sa + hh*ca)),
                               (xx + (-hw*ca - hh*sa), yy + (-hw*sa + hh*ca))], fill=col)
                rr.draw_smart_text(d, 540, 145, "POLL WINNER!", 82, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)
                d.rounded_rectangle((110, 265, 970, 495), radius=36, fill=(10, 16, 28, 248), outline=rr.CYAN, width=10)
                rr.draw_smart_text(d, 540, 355, "TEAM BLACK", 84, rr.WHITE, primary="archivo", stroke_w=7)
                rr.draw_smart_text(d, 540, 438, "RGB BEAST SETUP • 2-0 WIN!", 34, rr.CYAN, primary="jakarta", anchor="mm")
                rr.draw_sticker(img, 540, 610 + math.sin(t * 3.5) * 5, "@patel_om_369 • @sadyx_saad", rr.GREEN, rr.WHITE,
                                angle=-2, font_sz=28, scale=rr.ease_out_back(st - 0.2, 0.30))
                dx0, dy0, dx1, dy1 = 640, 1145, 1045, 1180
                d.rectangle((dx0 + 24, dy1, dx0 + 50, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.rectangle((dx1 - 50, dy1, dx1 - 24, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.rounded_rectangle((dx0, dy0, dx1, dy1), radius=10, fill=(139, 94, 60), outline=rr.INK, width=6)
                d.ellipse((672, dy0 - 10, 1012, dy0 + 18), fill=(0, 0, 0, 82))
                img.paste(pc_img, (672, dy0 - pc_h + 12), pc_img)
                rr.draw_mascot_v2(d, 350, 1470, scale=1.02, pose="cheer", mouth_open=mouth,
                                  blink=False, blush=True, bounce=abs(math.sin(t * 5.0)) * 18, t=t, head_nod=nod)

            elif sid == "qrfix":
                # Transparently address @im_rafi777's QR bug -> prominent copyable direct UPI pill (NO broken QR!)
                rr.draw_sunburst(d, 540, 780, (14, 34, 62), (26, 56, 98), 24, t * 10.0)
                rr.draw_smart_text(d, 540, 155, "QR FIX UPDATE!", 76, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                d.rounded_rectangle((110, 260, 970, 400), radius=30, fill=(20, 28, 42, 245), outline=rr.GREEN, width=7)
                rr.draw_smart_text(d, 540, 310, "Thanks @im_rafi777!", 34, rr.GREEN, primary="jakarta", anchor="mm")
                rr.draw_smart_text(d, 540, 358, "Naya QR jald aayega — abhi direct UPI:", 28, rr.WHITE, primary="jakarta", anchor="mm")
                d.rounded_rectangle((100, 470, 980, 620), radius=42, fill=rr.YELLOW, outline=rr.INK, width=8)
                rr.draw_smart_text(d, 540, 545, "hasanskali09@axl", 52, rr.INK, primary="archivo", anchor="mm")
                rr.draw_sticker(img, 540, 725, "PhonePe • GPay • Paytm", rr.CYAN, rr.INK,
                                angle=-2, font_sz=34, scale=rr.ease_out_back(st - 0.15, 0.30))
                rr.draw_mascot_v2(d, 540, 1495, scale=1.0, pose="namaste", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 3.8)) * 10, t=t, head_nod=nod)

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
                rr.draw_smart_text(d, 540, 155, "2027 MEIN", 92, rr.WHITE, primary="archivo", stroke_w=11, shadow=True)
                rr.draw_smart_text(d, 540, 265, "₹80K PC PAKKA!", 82, rr.GREEN, primary="archivo", stroke_w=11, shadow=True)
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

            elif sid == "cta":
                rr.draw_sunburst(d, 540, 780, rr.NAVY_A, rr.NAVY_B, 28, t * 14.0)
                for sx0, sy0, sr0, sph in stars:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 5.0 + sph)), rr.YELLOW if sph > 3 else rr.WHITE)
                rr.draw_smart_text(d, 540, 150, "HAPPY NEW YEAR!", 76, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 248, "TOP 1 SUPPORTER: OPEN", 48, rr.WHITE, primary="archivo", stroke_w=8, shadow=True)
                rr.draw_sticker(img, 540, 420 + math.sin(t * 3.6) * 6, "COMMENT: \"2027\"", rr.GREEN, rr.WHITE,
                                angle=-2, font_sz=54, scale=rr.ease_out_back(st, 0.30))
                rr.draw_smart_text(d, 540, 585, "UPI: hasanskali09@axl", 40, rr.CYAN, primary="archivo", stroke_w=7)
                rr.draw_sticker(img, 200, 1270 + math.sin(t * 2.5) * 4, "6 PM LIVE", (249, 115, 22), rr.WHITE,
                                angle=-4, icon="clock", font_sz=28, scale=rr.ease_out_back(st - 0.16, 0.32))
                rr.draw_sticker(img, 880, 1270 + math.cos(t * 2.5) * 4, f"DAY {day}/{total_days}", rr.HOODIE, rr.WHITE,
                                angle=4, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.24, 0.32))
                rr.draw_mascot_v2(d, 540, 1485, scale=0.98, pose="wave_up", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 4.2)) * 12, t=t, head_nod=nod)

            prog = min(1.0, t / max(0.01, duration))
            bar_col = rr.GREEN if sid in ("winner", "qrfix", "turn", "cta") else rr.YELLOW
            d.rectangle((0, 0, W, 16), fill=(18, 22, 32))
            d.rectangle((0, 0, int(W * prog), 16), fill=bar_col)
            d.rectangle((max(0, int(W * prog) - 8), 0, int(W * prog) + 8, 16), fill=rr.WHITE)
            rr.draw_karaoke_caption(d, sm.get("words", []), t)
            proc.stdin.write(img.tobytes())
            if fi % 120 == 0:
                print(f"Rendered Day 7: {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close(); proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg exited {proc.returncode}")
    print(f"DONE Day 7! Saved {out_mp4}")


if __name__ == "__main__":
    render_day7(
        sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day7.json",
        sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output/timings_day7.json",
        sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/output/reel_day7.mp4",
    )
