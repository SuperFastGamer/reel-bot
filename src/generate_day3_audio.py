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
LEAD_IN_S = 0.14
VOICE = "hi-IN-MadhurNeural"

# Emotional beat plan using the EXACT SAME voice identity (hi-IN-MadhurNeural)
# with natural human pitch, pace, volume, and breath pauses per emotion!
EMOTIONAL_BEATS = [
    # (scene_id, tag, tts_text, display_words, rate, pitch, volume_gain, pause_after_s)
    ("hook", "hook_a", "एक सौ इक्कीस लाइक्स, इक्कीस कमेंट्स,", ["121", "likes...", "21", "comments..."], "+6%", "+1Hz", 1.00, 0.07),
    ("hook", "hook_b", "पर आज भी ज़ीरो रुपये।", ["par", "aaj", "bhi", "₹0!"], "+0%", "-4Hz", 0.96, 0.11),

    ("struggle", "sad", "सच बताऊँ तो ज़्यादातर लोग सिर्फ़ ऑनलाइन भिखारी और गालियाँ लिख रहे हैं।",
     ["Sach", "bataun", "toh", "zyada", "log", "sirf", "\"online", "bhikhari\"", "aur", "gaaliyan", "likh", "rahe", "hain."],
     "-2%", "-5Hz", 0.92, 0.12),

    ("turn", "turn_intro", "पर भाई, सिर्फ़ दो से तीन असली लोग मेरे साथ खड़े हैं!",
     ["Par", "bhai...", "sirf", "2-3", "asli", "log", "mere", "saath", "khade", "hain!"],
     "+8%", "+2Hz", 1.04, 0.08),
    ("turn", "sup1", "एक ने कहा, पैसे नहीं पर सपोर्ट तेरे साथ है।",
     ["Ek", "ne", "kaha", "paise", "nahi,", "par", "support", "saath", "hai."],
     "+4%", "+1Hz", 1.00, 0.08),
    ("turn", "sup2", "एक बोला, बीस रुपये दे सकता हूँ!",
     ["Ek", "bola", "₹20", "de", "sakta", "hoon!"],
     "+10%", "+5Hz", 1.06, 0.08),
    ("turn", "sup3", "और एक भाई मेरे लिए कमेंट्स में लड़ पड़ा!",
     ["Aur", "ek", "bhai", "comments", "mein", "lad", "pada!"],
     "+12%", "+6Hz", 1.08, 0.11),

    ("top1", "top1", "इसीलिए आज भी टॉप वन सपोर्टर की सीट खाली है, जो दिल से एक रुपया भी देगा, सीधा मेरे बायो में!",
     ["Isiliye", "aaj", "bhi", "TOP", "1", "SUPPORTER", "ki", "seat", "KHALI", "hai", "jo", "dil", "se", "₹1", "bhi", "dega,", "seedha", "mere", "bio", "mein!"],
     "+8%", "+2Hz", 1.02, 0.10),

    ("cta", "cta", "ऐसे ही रोज़ शाम छह बजे रियल अपडेट्स मैं लाता रहता हूँ, मिलते हैं कल डे फ़ोर पे!",
     ["Aise", "hi", "roz", "shaam", "6", "baje", "real", "updates", "laata", "rehta", "hoon...", "milte", "hain", "kal", "DAY", "4", "pe!"],
     "+10%", "+4Hz", 1.04, 0.0),
]


async def synth_beat(text: str, rate: str, pitch: str, out_mp3: str):
    if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1500:
        return
    last_err = None
    for attempt in range(7):
        try:
            r = rate if attempt < 4 else "+0%"
            p = pitch if attempt < 4 else "+0Hz"
            comm = edge_tts.Communicate(text, voice=VOICE, pitch=p, rate=r)
            await comm.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1500:
                return
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed for '{text[:20]}...': {last_err}")


def decode_mono(path: str) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SR), "-"
    ])
    return np.frombuffer(raw, dtype=np.float32)


def trim_silence(x: np.ndarray, thr=0.009, pad_s=0.025):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    pad = int(SR * pad_s)
    return x[max(0, int(idx[0]) - pad):min(len(x), int(idx[-1]) + pad)]


def tighten_pauses(x: np.ndarray, thr=0.014, max_gap_s=0.14, keep_gap_s=0.095) -> np.ndarray:
    """Clamp ANY internal silence longer than max_gap_s down to keep_gap_s with smooth 8ms crossfade."""
    win = int(SR * 0.015)
    if len(x) < win * 4:
        return x
    # Compute 15ms window RMS to detect true quiet gaps
    n_win = len(x) // win
    rms = np.sqrt(np.mean(x[:n_win * win].reshape(n_win, win) ** 2, axis=1))
    is_sil = rms < thr
    max_w = max(1, int(round(max_gap_s / 0.015)))
    keep_w = max(1, int(round(keep_gap_s / 0.015)))

    out_parts = []
    i = 0
    while i < n_win:
        if not is_sil[i]:
            j = i
            while j < n_win and not is_sil[j]:
                j += 1
            out_parts.append(x[i * win:j * win])
            i = j
        else:
            j = i
            while j < n_win and is_sil[j]:
                j += 1
            if (j - i) > max_w:
                h = keep_w // 2
                s1 = x[i * win:(i + h) * win]
                s2 = x[(j - (keep_w - h)) * win:j * win]
                out_parts.append(s1)
                out_parts.append(s2)
            else:
                out_parts.append(x[i * win:j * win])
            i = j
    if len(x) > n_win * win:
        out_parts.append(x[n_win * win:])
    return np.concatenate(out_parts) if out_parts else x


def apply_human_voice_master(in_wav: str, out_wav: str):
    """Warm human creator mic chain: removes sterile AI boxiness, adds chest warmth, gentle compression & subtle room air."""
    af = (
        "highpass=f=85,"
        "equalizer=f=185:width_type=o:width=1.2:g=2.4,"
        "equalizer=f=3200:width_type=o:width=1.4:g=-1.6,"
        "equalizer=f=9000:width_type=o:width=1.5:g=1.8,"
        "acompressor=threshold=-18dB:ratio=3:attack=8:release=110:makeup=2.2,"
        "aecho=0.82:0.88:18:0.055,"
        "alimiter=limit=0.92"
    )
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", in_wav,
        "-af", af, "-ar", str(SR), "-ac", "1", out_wav
    ])


def make_bgm(total_s: float, turn_t: float, sad_t: float, speech_env: np.ndarray) -> np.ndarray:
    """Deep emotional minor piano bed + subtle rain -> warm uplifting major chord swell on golden sunburst turn."""
    n = len(speech_env)
    t = np.arange(n, dtype=np.float32) / SR

    sad_f = np.where((t % 8.0) < 2.0, 220.0, np.where((t % 8.0) < 4.0, 174.61,
            np.where((t % 8.0) < 6.0, 146.83, 164.81)))
    hop_f = np.where(((t - turn_t) % 6.4) < 1.6, 261.63, np.where(((t - turn_t) % 6.4) < 3.2, 196.0,
            np.where(((t - turn_t) % 6.4) < 4.8, 220.0, 174.61)))

    ph_s = 2 * np.pi * np.cumsum(sad_f) / SR
    ph_h = 2 * np.pi * np.cumsum(hop_f) / SR
    sad_mask = np.clip((turn_t + 0.30 - t) / 0.85, 0.0, 1.0)
    hop_mask = np.clip((t - (turn_t - 0.25)) / 0.65, 0.0, 1.0)

    sad_pad = (0.50 * np.sin(ph_s) + 0.26 * np.sin(ph_s * 1.5) + 0.14 * np.sin(ph_s * 0.5)) * 0.125
    hop_pad = (0.46 * np.sin(ph_h) + 0.30 * np.sin(ph_h * 1.25) + 0.20 * np.sin(ph_h * 1.5) + 0.14 * np.sin(ph_h * 0.5)) * 0.135

    pluck = np.zeros(n, dtype=np.float32)
    bt = 0.0
    step_i = 0
    while bt < total_s - 0.5:
        i0 = int(bt * SR)
        m = int(0.65 * SR)
        if i0 + m < n:
            tt = np.arange(m, dtype=np.float32) / SR
            mult = 2.0 if (step_i % 2 == 0) else 3.0
            f_note = float(sad_f[i0] if bt < turn_t else hop_f[i0]) * (1.0 if bt < sad_t else mult)
            decay = 4.2 if bt < turn_t else 5.8
            note = (0.68 * np.sin(2 * np.pi * f_note * tt) + 0.20 * np.sin(4 * np.pi * f_note * tt)) * np.exp(-tt * decay)
            note *= (1.0 - np.exp(-tt * 55.0)) * (0.09 if bt < turn_t else 0.085)
            pluck[i0:i0 + m] += note
        bt += 0.62 if bt < turn_t else 0.42
        step_i += 1

    L = (sad_pad * sad_mask + hop_pad * hop_mask + pluck) * 1.03
    R = (sad_pad * sad_mask + hop_pad * hop_mask + pluck) * 0.97

    rng = np.random.default_rng(17)
    rain = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(18) / 18, mode="same")
    rain_mask = np.clip((turn_t - t) / 0.55, 0.0, 1.0) * np.clip((t - max(0.5, sad_t - 0.5)) / 0.5, 0.0, 1.0)
    L += rain * rain_mask * 0.062
    R += np.roll(rain, 340) * rain_mask * 0.062

    room = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(24) / 24, mode="same") * 0.0045
    L += room
    R += np.roll(room, 180)

    duck = 1.0 - 0.40 * np.clip(speech_env * 6.8, 0.0, 1.0)
    L *= duck
    R *= duck

    fi, fo = min(n, int(SR * 0.30)), min(n, int(SR * 1.7))
    L[:fi] *= np.linspace(0, 1, fi)
    R[:fi] *= np.linspace(0, 1, fi)
    L[-fo:] *= np.linspace(1, 0, fo)
    R[-fo:] *= np.linspace(1, 0, fo)
    return np.stack([L, R], axis=1)


def sfx_chime(freq=920.0, dur=0.34):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    return ((0.58 * np.sin(2 * np.pi * freq * t) + 0.32 * np.sin(3 * np.pi * freq * t)) * np.exp(-t * 9.5) * 0.23).astype(np.float32)


def sfx_heartbeat(dur=0.28):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 62.0 * np.exp(-t * 7.5) + 34.0
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 14.0) * 0.36).astype(np.float32)


def sfx_whoosh(dur=0.42):
    n = int(SR * dur)
    nz = np.convolve(np.random.default_rng(3).standard_normal(n).astype(np.float32), np.ones(14) / 14, mode="same")
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5
    return (nz * env * 0.26).astype(np.float32)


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
    cache_dir = os.path.join(out_dir, "_beat_cache")
    os.makedirs(cache_dir, exist_ok=True)
    with open(sp, "r", encoding="utf-8") as f:
        script = json.load(f)

    chunks = [np.zeros(int(LEAD_IN_S * SR), dtype=np.float32)]
    beat_timings = []
    cursor_s = LEAD_IN_S

    for sid, tag, text, dwords, rate, pitch, gain, pause_s in EMOTIONAL_BEATS:
        b_mp3 = os.path.join(cache_dir, f"{tag}.mp3")
        await synth_beat(text, rate, pitch, b_mp3)
        await asyncio.sleep(0.35)
        x = tighten_pauses(trim_silence(decode_mono(b_mp3)))
        peak = float(np.max(np.abs(x))) + 1e-6
        x = (x / peak) * (0.86 * gain)
        dur = len(x) / SR

        beat_timings.append({
            "scene": sid, "tag": tag,
            "start": round(cursor_s, 3), "end": round(cursor_s + dur, 3),
            "dur": dur, "dwords": dwords, "words": [],
        })
        print(f"Beat {tag:10s} [{sid:8s}]: {cursor_s:5.2f} -> {cursor_s+dur:5.2f} (rate={rate}, pitch={pitch})", flush=True)
        chunks.append(x)
        cursor_s += dur
        if pause_s > 0:
            chunks.append(np.zeros(int(pause_s * SR), dtype=np.float32))
            cursor_s += pause_s

    chunks.append(np.zeros(int(0.55 * SR), dtype=np.float32))
    raw_bus = np.concatenate(chunks)

    raw_unmastered = os.path.join(out_dir, "_day3_unmastered.wav")
    raw_mastered = os.path.join(out_dir, "day3_voice_raw.wav")
    with wave.open(raw_unmastered, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(raw_bus, -1.0, 1.0) * 32767).astype(np.int16).tobytes())
    apply_human_voice_master(raw_unmastered, raw_mastered)
    os.remove(raw_unmastered)

    # Single-pass fast Whisper alignment on the ENTIRE mastered voiceover (~15-20s!)
    from faster_whisper import WhisperModel
    pcm16k = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", raw_mastered,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", "16000", "-"
    ])
    wmodel = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = wmodel.transcribe(np.frombuffer(pcm16k, dtype=np.float32), language="hi", word_timestamps=True, vad_filter=False)
    all_ww = [(w.start, w.end, w.word.strip()) for seg in segs for w in (seg.words or [])]
    print(f"Whisper single-pass found {len(all_ww)} words total", flush=True)

    for b in beat_timings:
        b_st, b_en, dwords = b["start"], b["end"], b["dwords"]
        ww = [w for w in all_ww if b_st - 0.15 <= w[0] <= b_en + 0.10]
        n_d, n_w = len(dwords), len(ww)
        mapped = []
        if n_w > 0:
            for i, dw in enumerate(dwords):
                j0 = min(n_w - 1, int(round(i * (n_w - 1) / max(1, n_d - 1))))
                j1 = min(n_w - 1, int(round((i + 1) * (n_w - 1) / max(1, n_d))))
                st = max(b_st, ww[j0][0])
                en = min(b_en, max(st + 0.07, ww[max(j0, j1)][1]))
                if mapped and st < mapped[-1]["start"] + 0.05:
                    st = mapped[-1]["start"] + 0.05
                    en = max(en, st + 0.07)
                mapped.append({"word": dw, "start": round(st, 3), "end": round(en, 3)})
        else:
            step = b["dur"] / max(1, n_d)
            for i, dw in enumerate(dwords):
                mapped.append({"word": dw, "start": round(b_st + i * step, 3), "end": round(b_st + (i + 1) * step, 3)})
        for i in range(len(mapped) - 1):
            if mapped[i]["end"] > mapped[i + 1]["start"]:
                mapped[i]["end"] = mapped[i + 1]["start"]
        b["words"] = mapped

    voice_bus = decode_mono(raw_mastered)
    n_samples = len(voice_bus)
    total_s = n_samples / SR
    voice_bus = voice_bus / (float(np.max(np.abs(voice_bus))) + 1e-6) * 0.90

    # Group beats back into the 5 scenes with exact non-overlapping boundaries
    scene_order = ["hook", "struggle", "turn", "top1", "cta"]
    scenes_meta = []
    beat_starts = {}
    for b in beat_timings:
        beat_starts[b["tag"]] = b["start"]

    for idx, sid in enumerate(scene_order):
        bs = [b for b in beat_timings if b["scene"] == sid]
        ws = [w for b in bs for w in b["words"]]
        sc_st = 0.0 if idx == 0 else bs[0]["start"] - 0.08
        if idx < len(scene_order) - 1:
            next_bs = [b for b in beat_timings if b["scene"] == scene_order[idx + 1]]
            sc_en = next_bs[0]["start"] - 0.08
        else:
            sc_en = total_s
        scenes_meta.append({"id": sid, "start": round(sc_st, 3), "end": round(sc_en, 3), "words": ws})
        print(f"Scene {sid:9s}: {sc_st:5.2f} -> {sc_en:5.2f} ({len(ws)} words)", flush=True)

    # Smooth RMS amplitude envelope for realistic lip-sync
    n_frames = int(math.ceil(total_s * FPS))
    spf = SR / FPS
    amps = []
    for fi in range(n_frames):
        a, b = int(fi * spf), min(n_samples, int((fi + 1) * spf))
        r = float(np.sqrt(np.mean(voice_bus[a:b] ** 2))) if b > a else 0.0
        amps.append(round(min(1.0, r * 4.4), 3))

    turn_t = next(s["start"] for s in scenes_meta if s["id"] == "turn")
    sad_t = next(s["start"] for s in scenes_meta if s["id"] == "struggle")
    top1_t = next(s["start"] for s in scenes_meta if s["id"] == "top1")
    cta_t = next(s["start"] for s in scenes_meta if s["id"] == "cta")

    speech_env = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")
    mix = make_bgm(total_s, turn_t, sad_t, speech_env)
    mix[:, 0] += voice_bus
    mix[:, 1] += voice_bus

    # Emotional SFX synced to exact voice beats!
    add_sfx(mix, sfx_heartbeat(), beat_starts.get("hook_b", 2.2) - 0.04, gain=0.82)
    add_sfx(mix, sfx_heartbeat(), turn_t - 0.36, gain=0.90)
    add_sfx(mix, sfx_heartbeat(), turn_t - 0.14, gain=0.70)
    add_sfx(mix, sfx_whoosh(), turn_t - 0.08, gain=0.68)
    add_sfx(mix, sfx_chime(980.0), turn_t + 0.02, gain=0.72)
    for tag, freq in [("sup1", 1046.5), ("sup2", 1174.66), ("sup3", 1318.51)]:
        if tag in beat_starts:
            add_sfx(mix, sfx_chime(freq, 0.28), beat_starts[tag] - 0.02, gain=0.62)
    add_sfx(mix, sfx_chime(1180.0), top1_t + 0.05, gain=0.60)
    add_sfx(mix, sfx_chime(1320.0), cta_t + 0.05, gain=0.58)

    mix = np.tanh(mix * 1.03) * 0.94
    wav_path = os.path.join(out_dir, "voice_day3.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(mix, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    tpath = os.path.join(out_dir, "timings_day3.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump({
            "audio_path": wav_path,
            "duration": round(total_s, 3),
            "n_frames": n_frames,
            "fps": FPS,
            "amplitude": amps,
            "beat_starts": {k: round(v, 3) for k, v in beat_starts.items()},
            "scenes": scenes_meta
        }, f, ensure_ascii=False, indent=2)
    print(f"DONE Day 3 emotional audio: {wav_path} ({total_s:.2f}s, {n_frames} frames)")


if __name__ == "__main__":
    asyncio.run(main())
