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


async def synth_scene_with_words(text: str, voice: str, pitch: str, rate: str, out_mp3: str):
    """Synthesize Hindi female narration via edge-tts and return exact WordBoundary timestamps."""
    last_err = None
    for attempt in range(5):
        try:
            words = []
            comm = edge_tts.Communicate(text, voice=voice, pitch=pitch, rate=rate)
            with open(out_mp3, "wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        st = chunk["offset"] / 10_000_000.0
                        du = chunk["duration"] / 10_000_000.0
                        words.append({"text": chunk["text"], "start": st, "end": st + du})
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                return words
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 5 attempts: {last_err}")


def decode_to_mono_f32(path: str) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SR), "-"
    ])
    return np.frombuffer(raw, dtype=np.float32)


def trim_silence(x: np.ndarray, thr: float = 0.008, pad_s: float = 0.04):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x, 0.0
    pad = int(SR * pad_s)
    a = max(0, int(idx[0]) - pad)
    b = min(len(x), int(idx[-1]) + pad)
    return x[a:b], a / SR


def map_display_words(display_words: list, wb_words: list, scene_start: float, scene_dur: float, trim_off: float):
    """Map exact edge-tts WordBoundary timestamps cleanly onto display_words (dropping standalone em-dash)."""
    spoken_disp = [w for w in display_words if w not in ("—", "-")]
    if not spoken_disp:
        return []
    shifted = []
    for w in wb_words:
        s = max(0.0, w["start"] - trim_off)
        e = max(s + 0.06, w["end"] - trim_off)
        shifted.append((s, e))

    out = []
    if len(shifted) == len(spoken_disp):
        for dw, (s, e) in zip(spoken_disp, shifted):
            out.append({"word": dw, "start": round(scene_start + s, 3), "end": round(scene_start + e, 3)})
    elif len(shifted) > 0:
        # Smooth index mapping preserving exact first/last spoken anchors
        n_d = len(spoken_disp)
        n_w = len(shifted)
        for i, dw in enumerate(spoken_disp):
            j0 = min(n_w - 1, int(round(i * (n_w - 1) / max(1, n_d - 1))))
            j1 = min(n_w - 1, int(round((i + 1) * (n_w - 1) / max(1, n_d))))
            s = shifted[j0][0]
            e = max(s + 0.12, shifted[max(j0, j1)][1])
            if out and s < out[-1]["start"] + 0.06:
                s = out[-1]["start"] + 0.06
                e = max(e, s + 0.10)
            out.append({"word": dw, "start": round(scene_start + s, 3), "end": round(scene_start + e, 3)})
        # Guarantee monotonic non-overlapping ends
        for i in range(len(out) - 1):
            if out[i]["end"] > out[i + 1]["start"]:
                out[i]["end"] = out[i + 1]["start"]
    else:
        step = scene_dur / len(spoken_disp)
        for i, dw in enumerate(spoken_disp):
            out.append({"word": dw, "start": round(scene_start + i * step, 3),
                        "end": round(scene_start + (i + 1) * step, 3)})
    return out


def make_sfx_boom(dur=0.65, f0=95.0, f1=34.0):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    freq = f0 * (f1 / f0) ** (t / dur)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-t * 4.8) * (1.0 - np.exp(-t * 90))
    return (np.sin(phase) * env * 0.42).astype(np.float32)


def make_sfx_whoosh(dur=0.38):
    n = int(SR * dur)
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n).astype(np.float32)
    # Simple moving average bandpass feel
    k = 18
    sm = np.convolve(noise, np.ones(k) / k, mode="same")
    t = np.linspace(0, 1, n)
    env = np.sin(np.pi * t) ** 1.8
    return (sm * env * 0.28).astype(np.float32)


def make_sfx_chime(freq=880.0, dur=0.32):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    sig = 0.6 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 1.5 * t)
    env = np.exp(-t * 10.0) * (1.0 - np.exp(-t * 200))
    return (sig * env * 0.24).astype(np.float32)


def make_cinematic_bgm(total_s: float, scenes_meta: list) -> np.ndarray:
    """Tension war-trailer bed: deep sub drone + ticking percussion + heroic swell on rules/cta."""
    n = int(SR * total_s)
    t = np.arange(n, dtype=np.float32) / SR
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    # 1) Dark minor cinematic drone (D2=73.4, A2=110, F2=87.3 shift on rules)
    rules_t = next((s["start"] for s in scenes_meta if s["id"] == "rules"), total_s * 0.5)
    lfo = 0.65 + 0.35 * np.sin(2 * np.pi * 0.14 * t)
    drone = (0.50 * np.sin(2 * np.pi * 55.0 * t)
             + 0.30 * np.sin(2 * np.pi * 82.41 * t)
             + 0.18 * np.sin(2 * np.pi * 110.0 * t)) * lfo * 0.085
    # Warm heroic lift chord after rules_t ("TUM!")
    lift = np.clip((t - rules_t) / 1.4, 0.0, 1.0)
    heroic = (0.42 * np.sin(2 * np.pi * 146.83 * t)
              + 0.32 * np.sin(2 * np.pi * 220.0 * t)
              + 0.24 * np.sin(2 * np.pi * 293.66 * t)) * (0.55 + 0.45 * np.sin(2 * np.pi * 0.22 * t)) * 0.058 * lift

    L += drone * 1.02 + heroic * 0.94
    R += drone * 0.98 + heroic * 1.06

    # 2) Subtle tense ticking war percussion (110 BPM eighth-feel pulse)
    beat_dt = 0.545
    bt = 0.3
    rng = np.random.default_rng(42)
    while bt < total_s - 1.0:
        idx = int(bt * SR)
        tk_n = int(SR * 0.05)
        if idx + tk_n < n:
            tt = np.arange(tk_n, dtype=np.float32) / SR
            tick = rng.standard_normal(tk_n).astype(np.float32) * np.exp(-tt * 75) * 0.022
            if int(round(bt / beat_dt)) % 4 == 0:
                # Deep subtle war drum thud on beat 1
                th = np.sin(2 * np.pi * (68 * np.exp(-tt * 14) + 38) * tt) * np.exp(-tt * 28) * 0.075
                tick = tick + th
            L[idx:idx + tk_n] += tick * (1.05 if int(round(bt / beat_dt)) % 2 == 0 else 0.85)
            R[idx:idx + tk_n] += tick * (0.85 if int(round(bt / beat_dt)) % 2 == 0 else 1.05)
        bt += beat_dt

    # Gentle fade in (0.4s) & fade out (1.8s)
    fi = min(n, int(SR * 0.4))
    fo = min(n, int(SR * 1.8))
    L[:fi] *= np.linspace(0, 1, fi)
    R[:fi] *= np.linspace(0, 1, fi)
    L[-fo:] *= np.linspace(1, 0, fo)
    R[-fo:] *= np.linspace(1, 0, fo)
    return np.stack([L, R], axis=1)


def add_stereo_sfx(buf: np.ndarray, sfx: np.ndarray, start_s: float, gain: float = 1.0):
    i0 = int(start_s * SR)
    i1 = min(len(buf), i0 + len(sfx))
    if i0 < 0 or i0 >= len(buf) or i1 <= i0:
        return
    seg = sfx[:i1 - i0] * gain
    buf[i0:i1, 0] += seg
    buf[i0:i1, 1] += seg


async def main():
    script_path = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/new_series/src/script_day1.json"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/new_series/output"
    os.makedirs(out_dir, exist_ok=True)

    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)

    voice = script.get("voice", "hi-IN-SwaraNeural")
    pitch = script.get("pitch", "-4Hz")
    rate = script.get("rate", "+3%")

    chunks = []
    scenes_meta = []
    cur_t = 0.16  # slight clean lead-in
    pauses = {"hook": 0.28, "hero": 0.30, "boss": 0.34, "rules": 0.30, "cta": 0.70}

    for sc in script["scenes"]:
        sid = sc["id"]
        tmp_mp3 = os.path.join(out_dir, f"_tmp_{sid}.mp3")
        wb = await synth_scene_with_words(sc["tts"], voice, pitch, rate, tmp_mp3)
        raw = decode_to_mono_f32(tmp_mp3)
        trimmed, trim_off = trim_silence(raw, thr=0.008, pad_s=0.04)
        dur = len(trimmed) / SR
        words_timed = map_display_words(sc["display_words"], wb, cur_t, dur, trim_off)
        gap = pauses.get(sid, 0.30)
        sc_start = 0.0 if sid == "hook" else cur_t - 0.06
        sc_end = cur_t + dur + (gap * 0.55 if sid != "cta" else gap)
        scenes_meta.append({
            "id": sid,
            "start": round(sc_start, 3),
            "end": round(sc_end, 3),
            "speech_start": round(cur_t, 3),
            "speech_end": round(cur_t + dur, 3),
            "words": words_timed,
        })
        chunks.append((cur_t, trimmed))
        print(f"Scene {sid:6s}: speech {cur_t:5.2f} -> {cur_t+dur:5.2f} ({len(words_timed)} words, {len(wb)} wb)", flush=True)
        cur_t += dur + gap
        try:
            os.remove(tmp_mp3)
        except OSError:
            pass

    total_s = cur_t + 0.15
    # Ensure last scene spans exact total_s
    scenes_meta[-1]["end"] = round(total_s, 3)
    n_samples = int(SR * total_s)

    voice_bus = np.zeros(n_samples, dtype=np.float32)
    for st, arr in chunks:
        i0 = int(st * SR)
        i1 = min(n_samples, i0 + len(arr))
        voice_bus[i0:i1] += arr[:i1 - i0]

    # Normalize voice cleanly to -1.5 dBFS peak feel
    peak = float(np.max(np.abs(voice_bus))) + 1e-6
    voice_bus = voice_bus * (0.86 / peak)

    # Compute smooth per-frame RMS amplitude envelope for visual reactivity
    n_frames = int(math.ceil(total_s * FPS))
    spf = SR / FPS
    amps = []
    for fi in range(n_frames):
        a = int(fi * spf)
        b = min(n_samples, int((fi + 1) * spf))
        r = float(np.sqrt(np.mean(voice_bus[a:b] ** 2))) if b > a else 0.0
        amps.append(round(min(1.0, r * 4.5), 3))

    # Build stereo mix: voice + tension BGM + ducking + SFX
    bgm = make_cinematic_bgm(total_s, scenes_meta)
    # Softly duck BGM under active speech
    env_win = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")
    duck = 1.0 - 0.36 * np.clip(env_win * 6.0, 0.0, 1.0)
    mix = bgm * duck[:, None]
    mix[:, 0] += voice_bus
    mix[:, 1] += voice_bus

    # Cinematic SFX accents synced to exact scene/word cues
    boom = make_sfx_boom(0.75, 100.0, 32.0)
    whoosh = make_sfx_whoosh(0.40)
    add_stereo_sfx(mix, boom, 0.05, gain=0.65)
    for sm in scenes_meta:
        if sm["id"] == "hero":
            add_stereo_sfx(mix, whoosh, sm["start"], gain=0.55)
        elif sm["id"] == "boss":
            add_stereo_sfx(mix, boom, sm["start"] + 0.05, gain=0.72)
            # Laugh impact hit on "hans"
            for w in sm["words"]:
                if "hans" in w["word"].lower():
                    add_stereo_sfx(mix, boom, w["start"] - 0.05, gain=0.62)
                    break
        elif sm["id"] == "rules":
            add_stereo_sfx(mix, whoosh, sm["start"], gain=0.60)
            for idx_k, kw in enumerate(("like", "follow", "share", "comment")):
                for w in sm["words"]:
                    if kw in w["word"].lower():
                        add_stereo_sfx(mix, make_sfx_chime(660.0 + idx_k * 110.0, 0.30), w["start"], gain=0.55)
                        break
        elif sm["id"] == "cta":
            add_stereo_sfx(mix, boom, sm["start"] + 0.05, gain=0.58)

    # Soft clip safety limiter
    mix = np.tanh(mix * 1.05) * 0.94
    mix_i16 = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)

    wav_path = os.path.join(out_dir, "voice_jawan_day1.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(mix_i16.tobytes())

    timings_path = os.path.join(out_dir, "timings_jawan_day1.json")
    with open(timings_path, "w", encoding="utf-8") as f:
        json.dump({
            "audio_path": wav_path,
            "duration": round(total_s, 3),
            "n_frames": n_frames,
            "fps": FPS,
            "amplitude": amps,
            "scenes": scenes_meta,
        }, f, ensure_ascii=False, indent=2)

    print(f"DONE! Audio={wav_path} ({total_s:.2f}s, {n_frames} frames), Timings={timings_path}")


if __name__ == "__main__":
    asyncio.run(main())
