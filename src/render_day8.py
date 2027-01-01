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


def render_day8(script_path: str, timings_path: str, out_mp4: str):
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

    rng = random.Random(808)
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

            if sid == "hook":
                rr.draw_sunburst(d, 540, 760, (16, 18, 44), (36, 20, 62), 24, t * 9.0)
                rr.draw_top_ui(img, d, day, total_days, 0, goal, show_progress_pill=True, pc_thumb=pc_thumb)
                rr.draw_sticker(img, 540, 520 + math.sin(t * 3.6) * 6, "HATERS vs ME", rr.RED, rr.WHITE,
                                angle=-3, font_sz=54, scale=rr.ease_out_back(st, 0.28))
                rr.draw_sticker(img, 540, 680 + math.cos(t * 3.8) * 6, "1 ALAG TRICK!", rr.YELLOW, rr.INK,
                                angle=2, font_sz=48, scale=rr.ease_out_back(st - 0.35, 0.28))
                rr.draw_mascot_v2(d, 540, 1505, scale=1.02, pose="point", mouth_open=mouth,
                                  blink=blink, blush=False, bounce=abs(math.sin(t * 3.5)) * 8,
                                  t=t, head_nod=nod)

            elif sid == "sting":
                rr.draw_sunburst(d, 540, 760, (26, 16, 28), (52, 22, 40), 22, t * 6.0)
                rr.draw_smart_text(d, 540, 155, "EK COMMENT AAYA:", 54, rr.YELLOW, primary="archivo", stroke_w=9, shadow=True)
                d.rounded_rectangle((90, 260, 990, 515), radius=34, fill=(18, 22, 34, 248), outline=rr.RED, width=9)
                rr.draw_smart_text(d, 540, 325, "@shayan92918", 34, rr.CYAN, primary="jakarta", anchor="mm")
                rr.draw_smart_text(d, 540, 402, "\"Jaake kamao, yahan", 38, rr.WHITE, primary="archivo", anchor="mm")
                rr.draw_smart_text(d, 540, 458, "bheek kyun maang rahe ho?\"", 36, rr.WHITE, primary="archivo", anchor="mm")
                rr.draw_sticker(img, 540, 635 + math.sin(t * 3.0) * 5, "SAB BOLTE HAIN: LAD JAO!", rr.INK, rr.YELLOW,
                                angle=-2, font_sz=32, scale=rr.ease_out_back(st - 0.25, 0.30))
                rr.draw_mascot_v2(d, 540, 1505, scale=1.0, pose="sad", mouth_open=mouth,
                                  blink=blink, blush=False, tear_phase=(t * 1.1) % 1.0, bounce=abs(math.sin(t * 2.5)) * 5,
                                  t=t, head_nod=nod)

            elif sid == "turn":
                rr.draw_sunburst(d, 540, 820, (14, 34, 62), (24, 58, 92), 24, t * 12.0)
                for cx0, cy0, sz, sp, col, ang0 in confetti[:34]:
                    yy = (cy0 + t * sp) % (H + 80) - 40
                    xx = cx0 + math.sin(t * 2.8 + ang0) * 24
                    ang = math.radians(ang0 + t * 190)
                    ca, sa = math.cos(ang), math.sin(ang)
                    hw, hh = sz * 0.52, sz
                    d.polygon([(xx + (-hw*ca + hh*sa), yy + (-hw*sa - hh*ca)),
                               (xx + (hw*ca + hh*sa), yy + (hw*sa - hh*ca)),
                               (xx + (hw*ca - hh*sa), yy + (hw*sa + hh*ca)),
                               (xx + (-hw*ca - hh*sa), yy + (-hw*sa + hh*ca))], fill=col)
                rr.draw_smart_text(d, 540, 155, "POLITE REPLY KIYA...", 62, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                d.rounded_rectangle((110, 265, 970, 505), radius=34, fill=(14, 24, 40, 248), outline=rr.GREEN, width=9)
                rr.draw_smart_text(d, 540, 330, "@shayan92918 replied:", 34, rr.GREEN, primary="jakarta", anchor="mm")
                rr.draw_smart_text(d, 540, 422, "3 RED HEARTS!", 68, rr.PINK, primary="archivo", stroke_w=6, anchor="mm")
                rr.draw_sticker(img, 540, 625 + math.sin(t * 4.0) * 6, "HATER → SUPPORTER!", rr.GREEN, rr.WHITE,
                                angle=-2, font_sz=40, scale=rr.ease_out_back(st - 0.15, 0.30))
                rr.draw_mascot_v2(d, 540, 1495, scale=1.02, pose="namaste", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 4.2)) * 12, t=t, head_nod=nod)

            elif sid == "levelup":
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
                rr.draw_smart_text(d, 540, 145, "LEVEL 1 → LEVEL 2!", 74, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_sticker(img, 540, 305 + math.sin(t * 3.8) * 5, "TEAM BLACK LOCKED", rr.INK, rr.CYAN,
                                angle=-2, font_sz=44, scale=rr.ease_out_back(st - 0.1, 0.30))
                rr.draw_sticker(img, 540, 445 + math.cos(t * 3.8) * 5, "2027 • DAY 8/100", rr.YELLOW, rr.INK,
                                angle=2, font_sz=38, scale=rr.ease_out_back(st - 0.25, 0.30))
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
                rr.draw_smart_text(d, 540, 148, "KAL DAY 9:", 76, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 245, "PEHLA PC PART REVEAL!", 52, rr.WHITE, primary="archivo", stroke_w=8, shadow=True)
                rr.draw_sticker(img, 540, 420 + math.sin(t * 3.6) * 6, "COMMENT: \"LEVEL UP\"", rr.GREEN, rr.WHITE,
                                angle=-2, font_sz=50, scale=rr.ease_out_back(st, 0.30))
                rr.draw_smart_text(d, 540, 580, "UPI: hasanskali09@axl", 40, rr.CYAN, primary="archivo", stroke_w=7)
                rr.draw_sticker(img, 200, 1270 + math.sin(t * 2.5) * 4, "6 PM LIVE", (249, 115, 22), rr.WHITE,
                                angle=-4, icon="clock", font_sz=28, scale=rr.ease_out_back(st - 0.16, 0.32))
                rr.draw_sticker(img, 880, 1270 + math.cos(t * 2.5) * 4, f"DAY {day}/{total_days}", rr.HOODIE, rr.WHITE,
                                angle=4, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.24, 0.32))
                rr.draw_mascot_v2(d, 540, 1485, scale=0.98, pose="wave_up", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 4.2)) * 12, t=t, head_nod=nod)

            prog = min(1.0, t / max(0.01, duration))
            bar_col = rr.GREEN if sid in ("turn", "levelup", "cta") else rr.YELLOW
            d.rectangle((0, 0, W, 16), fill=(18, 22, 32))
            d.rectangle((0, 0, int(W * prog), 16), fill=bar_col)
            d.rectangle((max(0, int(W * prog) - 8), 0, int(W * prog) + 8, 16), fill=rr.WHITE)
            rr.draw_karaoke_caption(d, sm.get("words", []), t)
            proc.stdin.write(img.tobytes())
            if fi % 120 == 0:
                print(f"Rendered Day 8: {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close(); proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg exited {proc.returncode}")
    print(f"DONE Day 8! Saved {out_mp4}")


if __name__ == "__main__":
    render_day8(
        sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day8.json",
        sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output/timings_day8.json",
        sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/output/reel_day8.mp4",
    )
