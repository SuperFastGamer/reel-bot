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
LEAD_IN_S = 0.12  # Exact offset where raw voice starts inside final mix


async def synth_single_call(text: str, voice: str, pitch: str, rate: str, out_mp3: str):
    """Synthesize ENTIRE Day 3 voiceover in ONE single call so voice/tone NEVER shifts!"""
    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, voice=voice, pitch=pitch, rate=rate)
            await comm.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 2000:
                return
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 5 attempts: {last_err}")


def decode_mono(path: str) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SR), "-"
    ])
    return np.frombuffer(raw, dtype=np.float32)


def trim_silence(x: np.ndarray, thr=0.008, pad_s=0.03):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    pad = int(SR * pad_s)
    return x[max(0, int(idx[0]) - pad):min(len(x), int(idx[-1]) + pad)]


def make_bgm(total_s: float, turn_t: float, speech_env: np.ndarray) -> np.ndarray:
    """Soft melancholic piano bed -> uplifting hopeful chord swell right at golden sunburst turn."""
    n = len(speech_env)
    t = np.arange(n, dtype=np.float32) / SR
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    # Emotional minor progression before turn (Am - F - C - G)
    sad_f = np.where((t % 8.0) < 2.0, 220.0, np.where((t % 8.0) < 4.0, 174.61,
            np.where((t % 8.0) < 6.0, 130.81, 196.0)))
    # Uplifting bright major progression after turn (C - G - Am - F)
    hop_f = np.where(((t - turn_t) % 6.4) < 1.6, 261.63, np.where(((t - turn_t) % 6.4) < 3.2, 196.0,
            np.where(((t - turn_t) % 6.4) < 4.8, 220.0, 174.61)))

    ph_s = 2 * np.pi * np.cumsum(sad_f) / SR
    ph_h = 2 * np.pi * np.cumsum(hop_f) / SR
    sad_mask = np.clip((turn_t + 0.35 - t) / 0.8, 0.0, 1.0)
    hop_mask = np.clip((t - (turn_t - 0.25)) / 0.7, 0.0, 1.0)

    sad_pad = (0.55 * np.sin(ph_s) + 0.28 * np.sin(ph_s * 1.5) + 0.14 * np.sin(ph_s * 2.0)) * 0.10
    hop_pad = (0.48 * np.sin(ph_h) + 0.32 * np.sin(ph_h * 1.25) + 0.22 * np.sin(ph_h * 1.5)) * 0.12

    # Gentle piano pluck pulse
    pluck = np.zeros(n, dtype=np.float32)
    bt = 0.0
    while bt < total_s - 0.5:
        i0 = int(bt * SR)
        m = int(0.45 * SR)
        if i0 + m < n:
            tt = np.arange(m, dtype=np.float32) / SR
            f_note = float(sad_f[i0]) * (2.0 if bt < turn_t else 2.0)
            note = (0.65 * np.sin(2 * np.pi * f_note * tt) + 0.22 * np.sin(4 * np.pi * f_note * tt)) * np.exp(-tt * 6.5) * 0.075
            pluck[i0:i0 + m] += note
        bt += 0.50 if bt < turn_t else 0.40

    L = (sad_pad * sad_mask + hop_pad * hop_mask + pluck) * 1.02
    R = (sad_pad * sad_mask + hop_pad * hop_mask + pluck) * 0.98

    # Soft filtered rain ambience during struggle before turn
    rng = np.random.default_rng(17)
    rain = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(18) / 18, mode="same")
    rain_mask = np.clip((turn_t - t) / 0.6, 0.0, 1.0) * np.clip((t - 2.0) / 0.5, 0.0, 1.0)
    L += rain * rain_mask * 0.045
    R += np.roll(rain, 300) * rain_mask * 0.045

    # Duck gently under clear voiceover
    duck = 1.0 - 0.36 * np.clip(speech_env * 6.5, 0.0, 1.0)
    L *= duck
    R *= duck

    fi, fo = min(n, int(SR * 0.35)), min(n, int(SR * 1.8))
    L[:fi] *= np.linspace(0, 1, fi)
    R[:fi] *= np.linspace(0, 1, fi)
    L[-fo:] *= np.linspace(1, 0, fo)
    R[-fo:] *= np.linspace(1, 0, fo)
    return np.stack([L, R], axis=1)


def sfx_chime(freq=920.0, dur=0.32):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    return ((0.6 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(3 * np.pi * freq * t)) * np.exp(-t * 10) * 0.22).astype(np.float32)


def sfx_whoosh(dur=0.38):
    n = int(SR * dur)
    nz = np.convolve(np.random.default_rng(3).standard_normal(n).astype(np.float32), np.ones(16) / 16, mode="same")
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.6
    return (nz * env * 0.24).astype(np.float32)


def add_sfx(buf: np.ndarray, sfx: np.ndarray, st_s: float, gain=1.0):
    i0 = int(st_s * SR)
    i1 = min(len(buf), i0 + len(sfx))
    if 0 <= i0 < len(buf) and i1 > i0:
        seg = sfx[:i1 - i0] * gain
        buf[i0:i1, 0] += seg
        buf[i0:i1, 1] += seg


async def main():
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day3.json"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output"
    os.makedirs(out_dir, exist_ok=True)
    with open(sp, "r", encoding="utf-8") as f:
        script = json.load(f)

    tmp_mp3 = os.path.join(out_dir, "_tmp_day3_voice.mp3")
    await synth_single_call(script["full_tts"], "hi-IN-MadhurNeural", "+6Hz", "+10%", tmp_mp3)
    raw = trim_silence(decode_mono(tmp_mp3))
    try:
        os.remove(tmp_mp3)
    except OSError:
        pass

    # Save clean raw voice wav for zero-lag faster-whisper alignment
    raw_wav = os.path.join(out_dir, "day3_voice_raw.wav")
    raw_i16 = (np.clip(raw / (float(np.max(np.abs(raw))) + 1e-6) * 0.88, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(raw_wav, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(raw_i16.tobytes())

    voice_dur = len(raw) / SR
    total_s = LEAD_IN_S + voice_dur + 0.55
    n_samples = int(SR * total_s)

    voice_bus = np.zeros(n_samples, dtype=np.float32)
    i0 = int(LEAD_IN_S * SR)
    voice_bus[i0:i0 + len(raw)] = raw / (float(np.max(np.abs(raw))) + 1e-6) * 0.88

    # Smooth per-frame RMS amplitude envelope for lip-sync
    n_frames = int(math.ceil(total_s * FPS))
    spf = SR / FPS
    amps = []
    for fi in range(n_frames):
        a, b = int(fi * spf), min(n_samples, int((fi + 1) * spf))
        r = float(np.sqrt(np.mean(voice_bus[a:b] ** 2))) if b > a else 0.0
        amps.append(round(min(1.0, r * 4.2), 3))

    # Approximate initial word timings via faster-whisper directly on raw voice (+ exact LEAD_IN_S offset!)
    from faster_whisper import WhisperModel
    pcm16k = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", raw_wav,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", "16000", "-"
    ])
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = model.transcribe(np.frombuffer(pcm16k, dtype=np.float32), language="hi", word_timestamps=True, vad_filter=False)
    ww = [(LEAD_IN_S + w.start, LEAD_IN_S + w.end, w.word.strip()) for seg in segs for w in (seg.words or [])]
    print(f"Whisper found {len(ww)} words across {voice_dur:.2f}s single-call voiceover", flush=True)

    # Flatten display words across the 5 scenes & map cleanly 1-to-1 via proportional whisper index
    all_disp = []
    sc_ranges = []
    cur = 0
    for sc in script["scenes"]:
        dw = [w for w in sc["display_words"] if w not in ("—", "-")]
        sc_ranges.append((sc["id"], cur, cur + len(dw)))
        all_disp.extend(dw)
        cur += len(dw)

    n_d, n_w = len(all_disp), len(ww)
    mapped_all = []
    for i, dw in enumerate(all_disp):
        j0 = min(n_w - 1, int(round(i * (n_w - 1) / max(1, n_d - 1))))
        j1 = min(n_w - 1, int(round((i + 1) * (n_w - 1) / max(1, n_d))))
        st = ww[j0][0]
        en = max(st + 0.08, ww[max(j0, j1)][1])
        if mapped_all and st < mapped_all[-1]["start"] + 0.05:
            st = mapped_all[-1]["start"] + 0.05
            en = max(en, st + 0.07)
        mapped_all.append({"word": dw, "start": round(st, 3), "end": round(en, 3)})
    for i in range(len(mapped_all) - 1):
        if mapped_all[i]["end"] > mapped_all[i + 1]["start"]:
            mapped_all[i]["end"] = mapped_all[i + 1]["start"]

    scenes_meta = []
    for idx, (sid, a, b) in enumerate(sc_ranges):
        ws = mapped_all[a:b]
        sc_st = 0.0 if idx == 0 else ws[0]["start"] - 0.06
        sc_en = total_s if idx == len(sc_ranges) - 1 else mapped_all[b]["start"] - 0.06
        scenes_meta.append({"id": sid, "start": round(sc_st, 3), "end": round(sc_en, 3), "words": ws})
        print(f"Scene {sid:9s}: {sc_st:5.2f} -> {sc_en:5.2f} ({len(ws)} words)", flush=True)

    turn_t = next((s["start"] for s in scenes_meta if s["id"] == "turn"), total_s * 0.3)
    speech_env = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")
    mix = make_bgm(total_s, turn_t, speech_env)
    mix[:, 0] += voice_bus
    mix[:, 1] += voice_bus
    # Crisp SFX accents on turn & CTA
    add_sfx(mix, sfx_whoosh(), turn_t - 0.08, gain=0.62)
    add_sfx(mix, sfx_chime(980.0), turn_t + 0.02, gain=0.65)
    add_sfx(mix, sfx_chime(1180.0), next(s["start"] for s in scenes_meta if s["id"] == "top1") + 0.05, gain=0.58)
    add_sfx(mix, sfx_chime(1320.0), next(s["start"] for s in scenes_meta if s["id"] == "cta") + 0.05, gain=0.55)

    mix = np.tanh(mix * 1.02) * 0.94
    wav_path = os.path.join(out_dir, "voice_day3.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(mix, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    tpath = os.path.join(out_dir, "timings_day3.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump({"audio_path": wav_path, "duration": round(total_s, 3), "n_frames": n_frames,
                   "fps": FPS, "amplitude": amps, "scenes": scenes_meta}, f, ensure_ascii=False, indent=2)
    print(f"DONE Day 3 audio: {wav_path} ({total_s:.2f}s, {n_frames} frames)")


if __name__ == "__main__":
    asyncio.run(main())
