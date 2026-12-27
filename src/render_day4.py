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


def draw_payment_card(d: ImageDraw.ImageDraw, cx, cy, amount="+ ₹5,000", title="Payment received", scale=1.0, fade=1.0):
    if scale <= 0.05 or fade <= 0.05:
        return
    cw = int(760 * min(1.05, scale))
    ch = int(206 * min(1.05, scale))
    x0, y0, x1, y1 = cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2
    a = int(245 * fade)
    d.rounded_rectangle((x0 + 6, y0 + 10, x1 + 6, y1 + 10), radius=34, fill=(0, 0, 0, int(105 * fade)))
    d.rounded_rectangle((x0, y0, x1, y1), radius=34, fill=(240, 253, 244, a), outline=(22, 163, 74, a), width=8)
    if scale > 0.72:
        # Green check circle on left
        ccx, ccy, cr = x0 + 86, cy, 42
        d.ellipse((ccx - cr, ccy - cr, ccx + cr, ccy + cr), fill=(22, 163, 74, a), outline=(255, 255, 255, a), width=5)
        d.line([(ccx - 18, ccy + 2), (ccx - 4, ccy + 16), (ccx + 20, ccy - 14)], fill=(255, 255, 255, a), width=8, joint="curve")
        rr.draw_smart_text(d, x0 + 158, cy - 32, title, 34, (22, 101, 52), primary="jakarta", anchor="lm")
        rr.draw_smart_text(d, x0 + 158, cy + 32, amount, 66, (21, 128, 61), primary="archivo", anchor="lm")


def draw_dusk_city_bg(img: Image.Image, d: ImageDraw.ImageDraw, t: float):
    """Purple-to-warm-sunset dusk gradient with city skyline silhouettes (inspired by reference vibe)."""
    top = (82, 84, 152)
    mid = (158, 122, 168)
    bot = (244, 178, 118)
    for y in range(0, 1480, 6):
        u = y / 1480.0
        if u < 0.55:
            k = u / 0.55
            col = tuple(int(top[i] + (mid[i] - top[i]) * k) for i in range(3))
        else:
            k = (u - 0.55) / 0.45
            col = tuple(int(mid[i] + (bot[i] - mid[i]) * k) for i in range(3))
        d.rectangle((0, y, W, y + 6), fill=col)
    # Soft drifting clouds
    for cx0, cy0, cw0 in [(190, 290, 110), (880, 420, 125), (420, 560, 88)]:
        cx = (cx0 + t * 14) % (W + 260) - 130
        d.ellipse((cx - cw0, cy0 - 26, cx + cw0, cy0 + 26), fill=(255, 232, 215, 72))
        d.ellipse((cx - cw0 * 0.6, cy0 - 48, cx + cw0 * 0.6, cy0 + 16), fill=(255, 232, 215, 72))
    # City skyline silhouette
    blds = [(0, 130, 195), (125, 110, 275), (230, 140, 215), (365, 95, 310),
            (455, 150, 230), (600, 110, 290), (705, 135, 200), (835, 120, 265), (950, 135, 225)]
    for bx, bw, bh in blds:
        by = 1480 - bh
        d.rectangle((bx, by, bx + bw, 1480), fill=(36, 30, 62))
        # Soft glowing windows
        for wx in range(bx + 18, bx + bw - 22, 30):
            for wy in range(by + 24, 1455, 38):
                if (wx * 7 + wy * 3) % 5 == 0:
                    d.rectangle((wx, wy, wx + 12, wy + 18), fill=(250, 212, 120, 165))
    d.rectangle((0, 1480, W, H), fill=(24, 52, 66))
    d.rectangle((0, 1480, W, 1492), fill=(52, 92, 110))


def render_day4(script_path: str, timings_path: str, out_mp4: str):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    day = script["day"]
    total_days = script["total_days"]
    goal = script["fund_goal"]
    n_frames = timings["n_frames"]
    duration = timings["duration"]
    amps = timings["amplitude"]
    scenes_meta = timings["scenes"]
    stamp_t = timings.get("stamp_t", 10.0)

    pc_raw = Image.open(os.path.join(ROOT, "assets/pc_setup.png")).convert("RGBA")
    pc_w = 340
    pc_img = pc_raw.resize((pc_w, int(pc_raw.height * (pc_w / pc_raw.width))), Image.LANCZOS)
    pc_h = pc_img.height
    pt_w = 98
    pc_thumb = pc_raw.resize((pt_w, int(pc_raw.height * (pt_w / pc_raw.width))), Image.LANCZOS)
    qr_img = Image.open(os.path.join(ROOT, "assets/upi_qr.png")).convert("RGB").resize((300, 300), Image.LANCZOS)

    rng = random.Random(404)
    rain = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(620, 920), rng.uniform(44, 78)) for _ in range(52)]
    confetti_cols = [rr.RED, rr.HOODIE, rr.YELLOW, rr.GREEN, rr.PINK, rr.WHITE, rr.CYAN]
    confetti = [(rng.uniform(30, W - 30), rng.uniform(-H, H), rng.uniform(14, 24),
                 rng.uniform(220, 420), rng.choice(confetti_cols), rng.uniform(0, 360)) for _ in range(54)]
    coins = [(rng.choice([rng.uniform(44, 110), rng.uniform(970, 1036)]),
              rng.uniform(280, 960), rng.uniform(22, 30), rng.uniform(0, 6.28)) for _ in range(10)]
    hearts = [(rng.choice([rng.uniform(40, 98), rng.uniform(982, 1040)]),
               rng.uniform(280, 960), rng.uniform(13, 19), rng.uniform(0, 6.28)) for _ in range(10)]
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
            blink = ((t % 3.1) < 0.11) and st > 0.25
            nod = math.sin(t * 6.0) * mouth

            img = Image.new("RGB", (W, H), (22, 18, 30))
            d = ImageDraw.Draw(img, "RGBA")

            if sid == "dream":
                # Golden-emerald fake win hook (NO spoiler!)
                rr.draw_sunburst(d, 540, 760, (12, 66, 52), (24, 110, 82), 24, t * 14.0)
                rr.draw_top_ui(img, d, day, total_days, 5000, goal, show_progress_pill=True, pc_thumb=pc_thumb)
                for cx0, cy0, cr, ph in coins:
                    yy = 280 + ((cy0 - t * 65) % 820)
                    d.ellipse((cx0 - cr, yy - cr, cx0 + cr, yy + cr), fill=rr.YELLOW, outline=rr.INK, width=4)
                    rr.draw_smart_text(d, cx0, yy, "₹", int(cr * 1.1), rr.INK, primary="noto_black", anchor="mm")

                draw_payment_card(d, 540, 560 + math.sin(t * 3.8) * 8, amount="+ ₹5,000", title="Payment received",
                                  scale=rr.ease_out_back(st, 0.30))
                rr.draw_sticker(img, 540, 735 + math.cos(t * 3.6) * 5, "PC SCENE SET!", rr.YELLOW, rr.INK,
                                angle=-2, font_sz=38, scale=rr.ease_out_back(st - 1.6, 0.32))
                rr.draw_mascot_v2(d, 540, 1500, scale=1.04, pose="cheer", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 5.2)) * 18, t=t, head_nod=nod)

            elif sid == "wake":
                # Sudden snap to reality check!
                img = Image.new("RGB", (W, H), (56, 52, 86))
                d = ImageDraw.Draw(img, "RGBA")
                d.rectangle((0, 1225, W, H), fill=(52, 38, 30))
                d.rectangle((0, 1225, W, 1239), fill=(36, 26, 20))
                # Fading dream cloud / z Z Z
                fade_z = max(0.0, 1.0 - st / 1.8)
                if fade_z > 0.05:
                    rr.draw_smart_text(d, 220, 320 - st * 35, "z Z z...", 48, (226, 232, 240), primary="archivo", stroke_w=5)
                rr.draw_smart_text(d, 540, 150, "REALITY CHECK", 78, rr.RED, primary="archivo", stroke_w=10, shadow=True)
                # 3 clean stacked reality cards
                cards = [
                    (330, "SAPNA:", "+ ₹5,000", (148, 163, 184)),
                    (470, "REALITY:", "₹0 PAISE!", rr.RED),
                    (610, "TARGET:", "₹80,000 • 100 DIN", rr.YELLOW),
                ]
                for idx_c, (cy_c, lbl, val, acc) in enumerate(cards):
                    sc_c = rr.ease_out_back(st - idx_c * 0.25, 0.30)
                    if sc_c > 0.05:
                        cw, ch = int(880 * min(1.04, sc_c)), int(112 * min(1.04, sc_c))
                        x0, y0, x1, y1 = 540 - cw // 2, cy_c - ch // 2, 540 + cw // 2, cy_c + ch // 2
                        d.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=(20, 24, 38, 242), outline=acc, width=6)
                        if sc_c > 0.72:
                            rr.draw_smart_text(d, x0 + 165, cy_c, lbl, 34, (203, 213, 225), primary="jakarta", anchor="mm")
                            rr.draw_smart_text(d, x0 + 615, cy_c, val, 40, acc, primary="archivo", anchor="mm")

                rr.draw_pc_jar(d, 855, 1460, fund=0, shake_x=math.sin(t * 30) * 6)
                rr.draw_mascot_v2(d, 380, 1495, scale=1.02, pose="sad", mouth_open=mouth,
                                  blink=blink, blush=False, tear_phase=(t * 1.4) % 1.0, bounce=abs(math.sin(t * 2.2)) * 4,
                                  t=t, head_nod=nod)
                if st < 0.20:
                    al = int(255 * (1.0 - st / 0.20))
                    fl = Image.new("RGBA", (W, H), (255, 255, 255, al))
                    img.paste(fl, (0, 0), fl)

            elif sid == "jhooth":
                img = Image.new("RGB", (W, H), rr.RAIN_SKY)
                d = ImageDraw.Draw(img, "RGBA")
                d.rectangle((0, 1225, W, H), fill=rr.RAIN_GROUND)
                d.rectangle((0, 1225, W, 1239), fill=(72, 48, 32))
                for rx0, ry0, rspd, rlen in rain:
                    yy = (ry0 + t * rspd) % (H + 100) - 50
                    xx = (rx0 - t * 140) % W
                    d.line([(xx, yy), (xx - 16, yy + rlen)], fill=(196, 224, 255, 175), width=3)
                d.rectangle((0, 0, W, H), fill=(12, 18, 34, 48))
                rr.draw_cloud(d, 540 + math.sin(t * 1.4) * 28, 165, sc=1.35)

                shx = int(math.sin(t * 62) * 8) if 0 <= (t - stamp_t) < 0.35 else 0
                d.rounded_rectangle((110 + shx, 340, 970 + shx, 600), radius=34, fill=(24, 28, 42, 240), outline=rr.WHITE, width=7)
                rr.draw_smart_text(d, 540 + shx, 426, "\"Log creators ko sab", 46, rr.WHITE, primary="archivo", stroke_w=5)
                rr.draw_smart_text(d, 540 + shx, 514, "support karte hain?\"", 46, rr.YELLOW, primary="archivo", stroke_w=5)

                # Red JHOOTH! stamp slam
                if t >= stamp_t - 0.12:
                    st_sc = rr.ease_out_back(t - (stamp_t - 0.12), 0.24)
                    rr.draw_sticker(img, 540 + shx, 680, "JHOOTH!", rr.RED, rr.WHITE,
                                    angle=-9, font_sz=74, scale=max(0.1, st_sc))

                rr.draw_mascot_v2(d, 540, 1500, scale=1.02, pose="sad", mouth_open=mouth,
                                  blink=blink, blush=False, tear_phase=(t * 1.3) % 1.0, bounce=abs(math.sin(t * 2.4)) * 5,
                                  t=t, head_nod=nod)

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
                    d.polygon([
                        (xx + (-hw * ca + hh * sa), yy + (-hw * sa - hh * ca)),
                        (xx + (hw * ca + hh * sa), yy + (hw * sa - hh * ca)),
                        (xx + (hw * ca - hh * sa), yy + (hw * sa + hh * ca)),
                        (xx + (-hw * ca - hh * sa), yy + (-hw * sa + hh * ca)),
                    ], fill=col)

                rr.draw_smart_text(d, 540, 150, "HAAR NAHI", 90, rr.WHITE, primary="archivo", stroke_w=11, shadow=True)
                rr.draw_smart_text(d, 540, 258, "MAAN RAHA!", 88, rr.GREEN, primary="archivo", stroke_w=11, shadow=True)
                rr.draw_sticker(img, 540, 430 + math.sin(t * 3.8) * 6, "₹80,000 • 100 DIN", rr.YELLOW, rr.INK,
                                angle=-2, font_sz=44, scale=rr.ease_out_back(st - 0.15, 0.30))

                dx0, dy0, dx1, dy1 = 640, 1145, 1045, 1180
                d.rectangle((dx0 + 24, dy1, dx0 + 50, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.rectangle((dx1 - 50, dy1, dx1 - 24, 1460), fill=(107, 68, 35), outline=rr.INK, width=5)
                d.ellipse((dx0 + 8, 1448, dx0 + 66, 1472), fill=(0, 0, 0, 62))
                d.ellipse((dx1 - 66, 1448, dx1 - 8, 1472), fill=(0, 0, 0, 62))
                d.rounded_rectangle((dx0, dy0, dx1, dy1), radius=10, fill=(139, 94, 60), outline=rr.INK, width=6)
                d.ellipse((672, dy0 - 10, 1012, dy0 + 18), fill=(0, 0, 0, 82))
                img.paste(pc_img, (672, dy0 - pc_h + 12), pc_img)

                rr.draw_mascot_v2(d, 350, 1470, scale=1.02, pose="cheer", mouth_open=mouth,
                                  blink=False, blush=True, bounce=abs(math.sin(t * 5.0)) * 20, t=t, head_nod=nod)
                if st < 0.22:
                    al = int(255 * (1.0 - st / 0.22))
                    fl = Image.new("RGBA", (W, H), (255, 255, 255, al))
                    img.paste(fl, (0, 0), fl)

            elif sid == "qr":
                # Signature reference dusk-city aesthetic + matrix-only SCAN KARO QR sign!
                draw_dusk_city_bg(img, d, t)
                # Top white pill: coin icon + "Sirf / ₹1 se support"
                psc = rr.ease_out_back(st, 0.30)
                pw, ph = int(760 * min(1.04, max(0.3, psc))), int(172 * min(1.04, max(0.3, psc)))
                px0, py0, px1, py1 = 540 - pw // 2, 230 - ph // 2, 540 + pw // 2, 230 + ph // 2
                d.rounded_rectangle((px0 + 6, py0 + 8, px1 + 6, py1 + 8), radius=42, fill=(0, 0, 0, 85))
                d.rounded_rectangle((px0, py0, px1, py1), radius=42, fill=(255, 255, 255, 250), outline=rr.INK, width=7)
                if psc > 0.72:
                    cx_coin, cy_coin, cr_coin = px0 + 108, 230, 56
                    d.ellipse((cx_coin - cr_coin, cy_coin - cr_coin, cx_coin + cr_coin, cy_coin + cr_coin),
                              fill=rr.YELLOW, outline=rr.INK, width=6)
                    rr.draw_smart_text(d, cx_coin, cy_coin, "₹1", 44, rr.INK, primary="noto_black", anchor="mm")
                    rr.draw_smart_text(d, px0 + 210, 200, "Sirf", 34, (100, 116, 139), primary="jakarta", anchor="lm")
                    rr.draw_smart_text(d, px0 + 210, 254, "₹1 se support", 54, (234, 88, 12), primary="archivo", anchor="lm")

                # QR sign post on right side (strict matrix-only QR, NO real name!)
                sx0, sy0, sx1, sy1 = 620, 910, 988, 1295
                d.rectangle((790, sy1, 818, 1500), fill=(100, 116, 139), outline=rr.INK, width=5)
                d.rounded_rectangle((sx0, sy0, sx1, sy1), radius=34, fill=rr.WHITE, outline=rr.INK, width=8)
                d.rounded_rectangle((sx0 + 44, sy0 - 46, sx1 - 44, sy0 + 26), radius=24, fill=(14, 165, 233), outline=rr.INK, width=6)
                rr.draw_smart_text(d, (sx0 + sx1) // 2, sy0 - 10, "SCAN KARO", 34, rr.WHITE, primary="archivo", anchor="mm")
                img.paste(qr_img, (sx0 + 34, sy0 + 46))

                # Smiling Mascot v2 pointing toward SCAN KARO QR sign on right
                rr.draw_mascot_v2(d, 310, 1465, scale=1.0, pose="point", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 4.0)) * 10, t=t, head_nod=nod)

            elif sid == "cta":
                rr.draw_sunburst(d, 540, 780, rr.NAVY_A, rr.NAVY_B, 28, t * 13.0)
                for sx0, sy0, sr0, sph in stars:
                    rr.draw_sparkle(d, sx0, sy0, sr0 * (0.45 + 0.55 * math.sin(t * 4.5 + sph)), rr.WHITE)
                for hx0, hy0, hr, ph in hearts:
                    yy = 290 + ((hy0 - t * 52) % 720)
                    rr.draw_heart(d, hx0 + math.sin(t * 2 + ph) * 6, yy, hr, rr.PINK)

                rr.draw_smart_text(d, 540, 155, "PAISE NAHI? KOI NAHI!", 62, rr.WHITE, primary="archivo", stroke_w=10, shadow=True)
                rr.draw_smart_text(d, 540, 255, "MILTE HAIN DAY 5!", 74, rr.YELLOW, primary="archivo", stroke_w=10, shadow=True)

                rr.draw_sticker(img, 540, 440 + math.sin(t * 3.2) * 5, "1 LIKE", rr.RED, rr.WHITE,
                                angle=-3, icon="heart", font_sz=46, scale=rr.ease_out_back(st - 0.06, 0.30))
                rr.draw_sticker(img, 540, 585 + math.cos(t * 3.2) * 5, "1 COMMENT", rr.HOODIE, rr.WHITE,
                                angle=3, icon="star", font_sz=44, scale=rr.ease_out_back(st - 0.24, 0.30))
                rr.draw_sticker(img, 540, 730 + math.sin(t * 3.2) * 5, "1 SHARE", rr.GREEN, rr.WHITE,
                                angle=-2, icon="star", font_sz=46, scale=rr.ease_out_back(st - 0.42, 0.30))

                rr.draw_mascot_v2(d, 540, 1485, scale=0.98, pose="namaste", mouth_open=mouth,
                                  blink=blink, blush=True, bounce=abs(math.sin(t * 3.8)) * 10, t=t, head_nod=nod)

                rr.draw_sticker(img, 200, 1270 + math.sin(t * 2.5) * 4, "6 PM LIVE", (249, 115, 22), rr.WHITE,
                                angle=-4, icon="clock", font_sz=28, scale=rr.ease_out_back(st - 0.30, 0.32))
                rr.draw_sticker(img, 880, 1270 + math.cos(t * 2.5) * 4, f"DAY {day}/{total_days}", rr.HOODIE, rr.WHITE,
                                angle=4, icon="star", font_sz=28, scale=rr.ease_out_back(st - 0.38, 0.32))

            # Top retention progress bar
            prog = min(1.0, t / max(0.01, duration))
            bar_col = rr.GREEN if sid in ("turn", "qr", "cta") else rr.YELLOW
            d.rectangle((0, 0, W, 16), fill=(18, 22, 32))
            d.rectangle((0, 0, int(W * prog), 16), fill=bar_col)
            d.rectangle((max(0, int(W * prog) - 8), 0, int(W * prog) + 8, 16), fill=rr.WHITE)

            # Hormozi pop captions in lower safe zone
            rr.draw_karaoke_caption(d, sm.get("words", []), t)

            proc.stdin.write(img.tobytes())
            if fi % 120 == 0:
                print(f"Rendered Day 4: {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg exited with {proc.returncode}")
    print(f"DONE Day 4! Saved {out_mp4}")


if __name__ == "__main__":
    render_day4(
        sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day4.json",
        sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output/timings_day4.json",
        sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/output/reel_day4.mp4",
    )
