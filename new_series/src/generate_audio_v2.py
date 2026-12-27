import asyncio
import json
import math
import os
import subprocess
import sys
import wave
import numpy as np
import edge_tts

SR = 44100
FPS = 30


async def synth_tts(text: str, voice: str, pitch: str, rate: str, out_mp3: str):
    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, voice=voice, pitch=pitch, rate=rate)
            await comm.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 800:
                return
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed: {last_err}")


def decode_mono(path: str) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SR), "-"
    ])
    return np.frombuffer(raw, dtype=np.float32)


def trim_silence(x: np.ndarray, thr=0.008, pad_s=0.035):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    pad = int(SR * pad_s)
    return x[max(0, int(idx[0]) - pad):min(len(x), int(idx[-1]) + pad)]


def add_stereo(buf: np.ndarray, seg: np.ndarray, start_s: float, gain=1.0, pan=0.0):
    i0 = int(start_s * SR)
    i1 = min(len(buf), i0 + len(seg))
    if i0 < 0 or i0 >= len(buf) or i1 <= i0:
        return
    gL = gain * (1.0 - max(0.0, pan) * 0.5)
    gR = gain * (1.0 - max(0.0, -pan) * 0.5)
    s = seg[:i1 - i0]
    if s.ndim == 1:
        buf[i0:i1, 0] += s * gL
        buf[i0:i1, 1] += s * gR
    else:
        buf[i0:i1, 0] += s[:, 0] * gL
        buf[i0:i1, 1] += s[:, 1] * gR


# ---------------- PROCEDURAL CINEMATIC SFX ----------------
def sfx_bass_drop(dur=1.1, f0=110.0, f1=28.0):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    freq = f0 * (f1 / f0) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(freq) / SR
    sub = np.sin(ph) * 0.8 + 0.25 * np.tanh(np.sin(ph * 2.0) * 1.8)
    env = np.exp(-t * 3.1) * (1.0 - np.exp(-t * 140))
    return (sub * env * 0.58).astype(np.float32)


def sfx_thud(dur=0.42, f0=92.0, f1=34.0):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    freq = f0 * (f1 / f0) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(freq) / SR
    noise = np.random.default_rng(11).standard_normal(len(t)).astype(np.float32)
    env_n = np.exp(-t * 28.0)
    return ((np.sin(ph) * np.exp(-t * 8.5) * 0.65) + noise * env_n * 0.18).astype(np.float32)


def sfx_rifle_cock(dur=0.46):
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(3)
    for st, fc, dlen, amp in [(0.02, 2400, 0.07, 0.42), (0.14, 1800, 0.05, 0.35), (0.24, 3100, 0.09, 0.48)]:
        i0 = int(st * SR)
        m = int(dlen * SR)
        t = np.linspace(0, dlen, m, endpoint=False)
        nz = rng.standard_normal(m).astype(np.float32)
        tone = np.sin(2 * np.pi * fc * t) * 0.55 + np.sin(2 * np.pi * fc * 1.7 * t) * 0.3
        env = np.exp(-t * 48.0) * (1.0 - np.exp(-t * 600))
        out[i0:i0 + m] += (tone + nz * 0.45) * env * amp
    return out


def sfx_bullet_clink(dur=0.35):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    s = (0.5 * np.sin(2 * np.pi * 3850 * t) + 0.35 * np.sin(2 * np.pi * 5420 * t)
         + 0.2 * np.sin(2 * np.pi * 7120 * t)) * np.exp(-t * 18.0)
    return (s * 0.32).astype(np.float32)


def sfx_dust_drop(dur=0.35):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    nz = np.random.default_rng(5).standard_normal(len(t)).astype(np.float32)
    nz = np.convolve(nz, np.ones(14) / 14, mode="same")
    th = np.sin(2 * np.pi * (85 * np.exp(-t * 12) + 32) * t) * np.exp(-t * 14)
    return (th * 0.45 + nz * np.exp(-t * 12) * 0.30).astype(np.float32)


def sfx_tank_slam_and_rumble(dur=2.4):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    slam = np.sin(2 * np.pi * (110 * np.exp(-t * 9) + 30) * t) * np.exp(-t * 5.2) * 0.80
    nz = np.random.default_rng(9).standard_normal(len(t)).astype(np.float32)
    nz_lp = np.convolve(nz, np.ones(28) / 28, mode="same")
    # Diesel rumble pulsing gently
    chug = (0.65 + 0.35 * np.sin(2 * np.pi * 16.0 * t)) * (0.55 * np.sin(2 * np.pi * 52 * t) + nz_lp * 0.5)
    rumble_env = np.clip(t / 0.15, 0, 1) * np.exp(-t * 0.55)
    return (slam + chug * rumble_env * 0.24).astype(np.float32)


def sfx_heli_rotors(dur=3.2):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    nz = np.random.default_rng(19).standard_normal(len(t)).astype(np.float32)
    nz_bp = np.convolve(nz, np.ones(10) / 10, mode="same") - np.convolve(nz, np.ones(80) / 80, mode="same")
    # Rhythmic blade chop thump (11.5 Hz)
    chop = (0.5 + 0.5 * np.sin(2 * np.pi * 11.5 * t - 0.5)) ** 2.6
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.75
    return (nz_bp * chop * env * 0.55 + np.sin(2 * np.pi * 62 * t) * chop * env * 0.12).astype(np.float32)


def sfx_gunfire_and_explosions(dur=3.2):
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(77)
    # Rapid tracer bursts
    for st in [0.1, 0.24, 0.38, 0.65, 0.79, 0.93, 1.35, 1.49, 1.63, 2.05, 2.19]:
        i0 = int(st * SR)
        m = int(0.08 * SR)
        if i0 + m < n:
            t = np.linspace(0, 0.08, m, endpoint=False)
            nz = rng.standard_normal(m).astype(np.float32)
            pop = np.sin(2 * np.pi * (420 * np.exp(-t * 40) + 90) * t) * 0.5 + nz * 0.6
            out[i0:i0 + m] += pop * np.exp(-t * 36) * 0.34
    # Two distant explosions
    for st in [0.55, 1.85]:
        ex = sfx_bass_drop(0.75, 120.0, 26.0)
        nz = np.convolve(rng.standard_normal(len(ex)).astype(np.float32), np.ones(22) / 22, mode="same")
        ex = ex + nz * np.exp(-np.linspace(0, 3.8, len(ex))) * 0.32
        i0 = int(st * SR)
        i1 = min(n, i0 + len(ex))
        out[i0:i1] += ex[:i1 - i0] * 0.55
    return out


def sfx_heroic_hit(dur=1.4):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    # Bright brassy power-chord swell (D3 + A3 + D4 + F#4)
    chord = (0.40 * np.sin(2 * np.pi * 146.83 * t)
             + 0.30 * np.sin(2 * np.pi * 220.0 * t)
             + 0.22 * np.sin(2 * np.pi * 293.66 * t)
             + 0.14 * np.sin(2 * np.pi * 369.99 * t))
    chord = np.tanh(chord * 1.9) * 0.42
    env = (1.0 - np.exp(-t * 28.0)) * np.exp(-t * 1.8)
    return (chord * env + sfx_bass_drop(0.8, 95, 36)[:len(t)] * 0.35 if len(t) <= int(0.8 * SR)
            else chord * env).astype(np.float32)


def make_evil_laugh_track(raw_laugh_mono: np.ndarray, target_dur: float = 3.2) -> np.ndarray:
    """Transform deep male TTS laugh into a chilling, raspy, echoing General Kaal villain laugh!"""
    # Slow down slightly + pitch drop by resampling (~0.80x) for deep demonic resonance
    idx = np.arange(0, len(raw_laugh_mono), 0.82)
    idx = idx[idx < len(raw_laugh_mono) - 1]
    base = np.interp(idx, np.arange(len(raw_laugh_mono)), raw_laugh_mono).astype(np.float32)

    # Layer subtle sub-octave raspy growl harmonic
    idx_sub = np.arange(0, len(base), 0.65)
    idx_sub = np.clip(idx_sub, 0, len(base) - 1)
    sub = np.interp(idx_sub[:len(base)], np.arange(len(base)), base).astype(np.float32) * 0.32
    y = np.tanh((base * 1.45 + sub) * 1.25) * 0.88

    # Pad to allow cavernous echoes
    out_len = max(len(y) + int(SR * 0.9), int(SR * target_dur))
    L = np.zeros(out_len, dtype=np.float32)
    R = np.zeros(out_len, dtype=np.float32)
    L[:len(y)] += y
    R[:len(y)] += y
    # Multi-tap stereo cavern echo!
    for delay_s, g, side in [(0.19, 0.42, -0.5), (0.39, 0.28, 0.5), (0.61, 0.16, -0.3)]:
        d = int(delay_s * SR)
        end = min(out_len, d + len(y))
        L[d:end] += y[:end - d] * g * (1.0 if side <= 0 else 0.7)
        R[d:end] += y[:end - d] * g * (1.0 if side >= 0 else 0.7)
    # Normalize laugh cleanly to punchy peak
    pk = max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-5)
    L *= 0.90 / pk
    R *= 0.90 / pk
    return np.stack([L, R], axis=1)


def make_zombie_horde_ambience(total_s: float, env_curve: np.ndarray) -> np.ndarray:
    """Continuous muffled distant zombie groans, raspy breathing & shuffling footsteps."""
    n = len(env_curve)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(123)
    # Base raspy distant crowd noise (heavily low-pass muffled)
    nz = rng.standard_normal(n).astype(np.float32)
    muffled = np.convolve(nz, np.ones(65) / 65, mode="same")
    # Overlapping slow low-pitch formant groans
    groan = np.zeros(n, dtype=np.float32)
    for f0, lfo_f, ph0, amp in [(72, 0.18, 0.0, 0.28), (94, 0.14, 1.3, 0.22),
                                 (61, 0.23, 2.7, 0.24), (112, 0.16, 4.1, 0.15)]:
        fm = f0 + 9.0 * np.sin(2 * np.pi * lfo_f * t + ph0)
        ph = 2 * np.pi * np.cumsum(fm) / SR
        wob = 0.5 + 0.5 * np.sin(2 * np.pi * (lfo_f * 0.7) * t + ph0)
        groan += (np.sin(ph) * 0.7 + np.sin(ph * 1.9) * 0.3) * wob * amp
    # Slow muffled footstep shuffles
    shuf = np.zeros(n, dtype=np.float32)
    st = 0.0
    while st < total_s - 0.3:
        i0 = int(st * SR)
        m = int(0.18 * SR)
        if i0 + m < n:
            tt = np.linspace(0, 0.18, m, endpoint=False)
            shuf[i0:i0 + m] += np.convolve(rng.standard_normal(m), np.ones(18) / 18, mode="same") * np.sin(np.pi * tt / 0.18) * 0.22
        st += float(rng.uniform(0.32, 0.62))

    raw = (muffled * 1.65 + groan * 0.42 + shuf * 0.38)
    raw = raw / (float(np.max(np.abs(raw))) + 1e-6)
    L = raw * env_curve
    R = np.roll(raw, 420) * env_curve
    return np.stack([L, R], axis=1).astype(np.float32)


def make_dual_bgm(total_s: float, laugh_s: float, laugh_e: float, twist_s: float, speech_env: np.ndarray) -> np.ndarray:
    """0:00-twist: dark tense cinematic pulse -> brief pause for Kaal's laugh -> heroic driving orchestral beat!"""
    n = len(speech_env)
    t = np.arange(n, dtype=np.float32) / SR
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    # Dark tense pulse (before twist)
    dark_mask = np.clip((twist_s - t) / 0.6, 0.0, 1.0)
    # Pause/dip BGM dramatically during General Kaal's laugh
    laugh_dip = np.ones(n, dtype=np.float32)
    in_l = (t >= laugh_s - 0.12) & (t <= laugh_e + 0.15)
    laugh_dip[in_l] = 0.18
    laugh_dip = np.convolve(laugh_dip, np.ones(1800) / 1800, mode="same")

    dark_drone = (0.50 * np.sin(2 * np.pi * 55.0 * t)
                  + 0.30 * np.sin(2 * np.pi * 82.41 * t)
                  + 0.20 * np.sin(2 * np.pi * 110.0 * t)) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.25 * t))
    L += dark_drone * dark_mask * laugh_dip * 0.22
    R += dark_drone * dark_mask * laugh_dip * 0.21

    # Heroic driving orchestral/trailer beat (after twist)
    hero_mask = np.clip((t - (twist_s - 0.25)) / 0.5, 0.0, 1.0)
    # D-major / epic fifths progression (4 bars cycling)
    prog = np.where((t % 6.4) < 3.2, 146.83, np.where((t % 6.4) < 4.8, 164.81, 130.81))
    ph1 = 2 * np.pi * np.cumsum(prog) / SR
    ph2 = 2 * np.pi * np.cumsum(prog * 1.5) / SR
    hero_pad = (0.45 * np.sin(ph1) + 0.30 * np.sin(ph2) + 0.18 * np.sin(ph1 * 2.0)) * (0.72 + 0.28 * np.sin(2 * np.pi * 3.2 * t))
    L += hero_pad * hero_mask * 0.22
    R += hero_pad * hero_mask * 0.24

    # Driving percussion: slow tense ticks before twist, energetic trailer kicks after twist!
    rng = np.random.default_rng(55)
    bt = 0.25
    while bt < total_s - 0.6:
        i0 = int(bt * SR)
        m = int(0.08 * SR)
        if i0 + m < n:
            tt = np.arange(m, dtype=np.float32) / SR
            if bt < laugh_s - 0.1:
                th = np.sin(2 * np.pi * (68 * np.exp(-tt * 16) + 36) * tt) * np.exp(-tt * 24) * 0.26
                L[i0:i0 + m] += th
                R[i0:i0 + m] += th
                bt += 0.62
            elif bt < twist_s:
                bt += 0.25
            else:
                # Heroic driving kick + crisp hat
                k = np.sin(2 * np.pi * (105 * np.exp(-tt * 22) + 42) * tt) * np.exp(-tt * 20) * 0.30
                hat = rng.standard_normal(m).astype(np.float32) * np.exp(-tt * 65) * 0.08
                L[i0:i0 + m] += k + hat * 1.1
                R[i0:i0 + m] += k + hat * 0.9
                bt += 0.40
        else:
            break

    # Swell BGM to ~40% in pauses, duck cleanly to ~21% during narration!
    gain_curve = 0.40 - 0.19 * np.clip(speech_env * 6.0, 0.0, 1.0)
    L *= gain_curve
    R *= gain_curve

    # Smooth fade in & fade out
    fi, fo = min(n, int(SR * 0.45)), min(n, int(SR * 1.6))
    L[:fi] *= np.linspace(0, 1, fi)
    R[:fi] *= np.linspace(0, 1, fi)
    L[-fo:] *= np.linspace(1, 0, fo)
    R[-fo:] *= np.linspace(1, 0, fo)
    return np.stack([L, R], axis=1)


async def main():
    script_path = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/new_series/src/script_day1_v2.json"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/new_series/output"
    os.makedirs(out_dir, exist_ok=True)

    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)

    voice = script["voice"]
    pitch = script["pitch"]
    rate = script["rate"]

    # 1) Synthesize SEPARATE deep male villain laugh for General Kaal!
    laugh_mp3 = os.path.join(out_dir, "_tmp_kaal_laugh.mp3")
    await synth_tts("मुआ हा हा हा हा हा! हा हा हा हा!", "hi-IN-MadhurNeural", "-28Hz", "-12%", laugh_mp3)
    laugh_raw = trim_silence(decode_mono(laugh_mp3), thr=0.008, pad_s=0.03)
    laugh_track = make_evil_laugh_track(laugh_raw, target_dur=3.1)
    laugh_dur = len(laugh_track) / SR
    try:
        os.remove(laugh_mp3)
    except OSError:
        pass
    print(f"Villain laugh synthesized: {laugh_dur:.2f}s stereo echoing track", flush=True)

    # 2) Synthesize narrator scenes sequentially
    chunks = []
    scenes_meta = []
    cur_t = 0.22
    laugh_start_s = 0.0
    laugh_end_s = 0.0

    for sc in script["scenes"]:
        sid = sc["id"]
        tmp_mp3 = os.path.join(out_dir, f"_tmp_v2_{sid}.mp3")
        await synth_tts(sc["tts"], voice, pitch, rate, tmp_mp3)
        arr = trim_silence(decode_mono(tmp_mp3), thr=0.008, pad_s=0.035)
        dur = len(arr) / SR
        sc_start = 0.0 if sid == "hook" else cur_t - 0.08
        pause = sc.get("pause_after", 0.35)
        scenes_meta.append({
            "id": sid,
            "start": round(sc_start, 3),
            "end": round(cur_t + dur + pause * 0.6, 3),
            "speech_start": round(cur_t, 3),
            "speech_end": round(cur_t + dur, 3),
            "words": [{"word": w, "start": round(cur_t, 3), "end": round(cur_t + dur, 3)}
                      for w in sc["display_words"] if w not in ("—", "-")],
        })
        chunks.append((cur_t, arr))
        print(f"Scene {sid:14s}: {cur_t:5.2f} -> {cur_t+dur:5.2f} ({dur:.2f}s)", flush=True)
        cur_t += dur + pause
        if sid == "laugh_lead":
            # Insert SEPARATE General Kaal EVIL LAUGH scene immediately after "hans pada!"
            laugh_start_s = cur_t
            laugh_end_s = cur_t + laugh_dur
            scenes_meta.append({
                "id": "laugh",
                "start": round(laugh_start_s, 3),
                "end": round(laugh_end_s + 0.12, 3),
                "speech_start": round(laugh_start_s, 3),
                "speech_end": round(laugh_end_s, 3),
                "words": [],
            })
            print(f"Scene {'laugh':14s}: {laugh_start_s:5.2f} -> {laugh_end_s:5.2f} (VILLAIN LAUGH!)", flush=True)
            cur_t = laugh_end_s + 0.15
        try:
            os.remove(tmp_mp3)
        except OSError:
            pass

    total_s = cur_t + 0.25
    # Snap contiguous scene bounds cleanly
    for i in range(len(scenes_meta) - 1):
        scenes_meta[i]["end"] = scenes_meta[i + 1]["start"]
    scenes_meta[-1]["end"] = round(total_s, 3)

    n_samples = int(SR * total_s)
    voice_bus = np.zeros(n_samples, dtype=np.float32)
    for st, arr in chunks:
        i0 = int(st * SR)
        i1 = min(n_samples, i0 + len(arr))
        voice_bus[i0:i1] += arr[:i1 - i0]
    voice_bus *= 0.88 / (float(np.max(np.abs(voice_bus))) + 1e-6)

    speech_env = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")

    # Build EXACT zombie horde ambience envelope curve per user's specification!
    def sc_time(sid_name, key="start"):
        return next((s[key] for s in scenes_meta if s["id"] == sid_name), 0.0)

    t_boss = sc_time("boss_reveal")
    t_laugh = laugh_start_s
    t_twist = sc_time("twist")
    t_montage = sc_time("montage")
    t_cta = sc_time("cta")

    z_env = np.full(n_samples, 0.10, dtype=np.float32)
    t_ax = np.arange(n_samples, dtype=np.float32) / SR
    z_env[(t_ax >= t_boss) & (t_ax < t_laugh)] = 0.18   # 15-20% ominous growls
    z_env[(t_ax >= t_laugh) & (t_ax < t_twist)] = 0.08  # 8% dip during evil laugh!
    z_env[(t_ax >= t_twist) & (t_ax < t_montage)] = 0.10 # 10% low during spawns
    z_env[(t_ax >= t_montage) & (t_ax < t_cta)] = 0.18   # 18% swell in battle preview
    z_env[t_ax >= t_cta] = 0.10                          # 10% fade for final CTA
    z_env = np.convolve(z_env, np.ones(4410) / 4410.0, mode="same")

    # Mix all 3 core tracks + SFX!
    bgm = make_dual_bgm(total_s, laugh_start_s, laugh_end_s, t_twist, speech_env)
    zombies_bed = make_zombie_horde_ambience(total_s, z_env)

    mix = bgm + zombies_bed
    # Track 1: Clear Narrator Voice (100%)
    mix[:, 0] += voice_bus
    mix[:, 1] += voice_bus
    # Separate echoing General Kaal Evil Laugh (85-95%)!
    add_stereo(mix, laugh_track, laugh_start_s, gain=0.92)

    # Tactical SFX synced cleanly to each scene!
    add_stereo(mix, sfx_bass_drop(1.0), 0.02, gain=0.72)
    add_stereo(mix, sfx_rifle_cock(), sc_time("hero") + 0.15, gain=0.65)
    add_stereo(mix, sfx_bullet_clink(), sc_time("hero") + 2.25, gain=0.58)
    # Heavy thuds on DELHI / JAIPUR / PUNE (spaced across boss_reveal)
    br_s = sc_time("boss_reveal", "speech_start")
    for off_s in (1.95, 2.55, 3.15):
        add_stereo(mix, sfx_thud(), br_s + off_s, gain=0.62)
    # Uplifting brass hit on TWIST ("TUM!")
    add_stereo(mix, sfx_heroic_hit(), t_twist + 0.08, gain=0.65)
    # Live Spawn SFX!
    add_stereo(mix, sfx_dust_drop(), sc_time("spawn_like", "speech_start") + 0.55, gain=0.75)
    add_stereo(mix, sfx_dust_drop(), sc_time("spawn_follow", "speech_start") + 0.45, gain=0.80)
    add_stereo(mix, sfx_dust_drop(), sc_time("spawn_follow", "speech_start") + 0.65, gain=0.65)
    add_stereo(mix, sfx_tank_slam_and_rumble(), sc_time("spawn_share", "speech_start") + 0.42, gain=0.78)
    add_stereo(mix, sfx_heli_rotors(), sc_time("spawn_comment", "speech_start") + 0.35, gain=0.76)
    # Battle Preview gunfire & explosions
    add_stereo(mix, sfx_gunfire_and_explosions(), t_montage + 0.05, gain=0.68)
    # Final CTA bass hit
    add_stereo(mix, sfx_bass_drop(1.1), total_s - 1.25, gain=0.68)

    # Smooth safety limiter
    mix = np.tanh(mix * 1.02) * 0.94
    mix_i16 = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)

    wav_path = os.path.join(out_dir, "voice_jawan_day1_v2.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(mix_i16.tobytes())

    n_frames = int(math.ceil(total_s * FPS))
    tpath = os.path.join(out_dir, "timings_jawan_day1_v2.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump({
            "audio_path": wav_path,
            "duration": round(total_s, 3),
            "n_frames": n_frames,
            "fps": FPS,
            "laugh_start": round(laugh_start_s, 3),
            "laugh_end": round(laugh_end_s, 3),
            "scenes": scenes_meta,
        }, f, ensure_ascii=False, indent=2)

    print(f"DONE v2 Audio: {wav_path} ({total_s:.2f}s, {n_frames} frames)")


if __name__ == "__main__":
    asyncio.run(main())
