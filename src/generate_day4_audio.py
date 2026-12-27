import asyncio
import base64
import json
import math
import os
import subprocess
import sys
import urllib.error
import urllib.request
import wave
import numpy as np

SR = 44100
FPS = 30
LEAD_IN_S = 0.14


def load_gemini_key() -> str:
    key = os.getenv("GEMINI_API_KEY") or ""
    if key:
        return key.strip()
    env_path = "/home/antigravity/reel-bot/.env"
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip()
    return ""


def synth_gemini_puck(beats: list, out_wav: str) -> str:
    """Single cohesive Gemini native TTS (Puck) call with reel-voice-director inline emotion cues."""
    key = load_gemini_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")

    lines = "\n".join([f"[{b['cue']}] {b['tts']}" for b in beats])
    prompt = (
        "Read the following short Hinglish Instagram Reel script as a relatable, warm, expressive young Indian male "
        "creator talking naturally to a close friend. Keep pacing crisp and engaging (~1.08x energy), zero textbook Hindi, "
        "no long awkward pauses between words, and follow every inline emotion cue naturally:\n\n"
        f"{lines}"
    )

    for model in ["gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": "Puck"}
                    }
                }
            }
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            for p in parts:
                inline = p.get("inlineData") or p.get("inline_data")
                if inline and inline.get("data"):
                    raw_bytes = base64.b64decode(inline["data"])
                    mime = inline.get("mimeType") or inline.get("mime_type") or "audio/L16;rate=24000"
                    if "L16" in mime or "pcm" in mime.lower():
                        sr_in = 24000
                        for tok in mime.split(";"):
                            tok = tok.strip()
                            if tok.startswith("rate="):
                                sr_in = int(tok.split("=", 1)[1])
                        with wave.open(out_wav, "wb") as wf:
                            wf.setnchannels(1)
                            wf.setsampwidth(2)
                            wf.setframerate(sr_in)
                            wf.writeframes(raw_bytes)
                    else:
                        tmp_bin = out_wav + ".bin"
                        with open(tmp_bin, "wb") as f:
                            f.write(raw_bytes)
                        subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", tmp_bin, out_wav])
                        os.remove(tmp_bin)
                    return model
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace").replace(key, "[REDACTED]")
            print(f"Gemini TTS {model} HTTP {e.code}: {body[:200]}", flush=True)
        except Exception as e:
            print(f"Gemini TTS {model} err: {str(e).replace(key, '[REDACTED]')}", flush=True)
    raise RuntimeError("All Gemini TTS models failed")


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


def tighten_pauses(x: np.ndarray, thr=0.012, max_gap_s=0.22, keep_gap_s=0.14) -> np.ndarray:
    """Gentle pause clamp keeping natural creator breathing while eliminating dead gaps."""
    win = int(SR * 0.015)
    if len(x) < win * 4:
        return x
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
                out_parts.append(x[i * win:(i + h) * win])
                out_parts.append(x[(j - (keep_w - h)) * win:j * win])
            else:
                out_parts.append(x[i * win:j * win])
            i = j
    if len(x) > n_win * win:
        out_parts.append(x[n_win * win:])
    return np.concatenate(out_parts) if out_parts else x


def master_puck(in_wav: str, out_wav: str):
    """Light, crisp broadcast polish preserving Gemini Puck's natural human texture."""
    af = (
        "highpass=f=75,"
        "equalizer=f=180:width_type=o:width=1.2:g=1.4,"
        "acompressor=threshold=-20dB:ratio=2.4:attack=10:release=120:makeup=1.8,"
        "alimiter=limit=0.92"
    )
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", in_wav,
        "-af", af, "-ar", str(SR), "-ac", "1", out_wav
    ])


def sfx_upi_chime():
    """Crisp two-note UPI payment received ding!"""
    d1, d2 = 0.14, 0.42
    t1 = np.linspace(0, d1, int(SR * d1), endpoint=False)
    t2 = np.linspace(0, d2, int(SR * d2), endpoint=False)
    n1 = (0.7 * np.sin(2 * np.pi * 1046.5 * t1) + 0.3 * np.sin(2 * np.pi * 2093.0 * t1)) * np.exp(-t1 * 12)
    n2 = (0.7 * np.sin(2 * np.pi * 1567.98 * t2) + 0.3 * np.sin(2 * np.pi * 3135.96 * t2)) * np.exp(-t2 * 7.5)
    return (np.concatenate([n1, n2]) * 0.28).astype(np.float32)


def sfx_scratch_drop(dur=0.38):
    """Record-scratch / wake-up snap drop."""
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 420.0 * np.exp(-t * 11.0) + 48.0
    ph = 2 * np.pi * np.cumsum(f) / SR
    nz = np.convolve(np.random.default_rng(7).standard_normal(len(t)).astype(np.float32), np.ones(10) / 10, mode="same")
    return ((0.65 * np.sin(ph) + 0.35 * nz) * np.exp(-t * 8.5) * 0.34).astype(np.float32)


def sfx_stamp_thud(dur=0.28):
    """Punchy rubber stamp slam for JHOOTH!"""
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 135.0 * np.exp(-t * 16.0) + 38.0
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 12.0) * 0.42).astype(np.float32)


def sfx_chime(freq=980.0, dur=0.32):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    return ((0.6 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(3 * np.pi * freq * t)) * np.exp(-t * 9.5) * 0.22).astype(np.float32)


def sfx_whoosh(dur=0.36):
    n = int(SR * dur)
    nz = np.convolve(np.random.default_rng(3).standard_normal(n).astype(np.float32), np.ones(14) / 14, mode="same")
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5
    return (nz * env * 0.24).astype(np.float32)


def add_sfx(buf: np.ndarray, sfx: np.ndarray, st_s: float, gain=1.0):
    i0 = int(st_s * SR)
    i1 = min(len(buf), i0 + len(sfx))
    if 0 <= i0 < len(buf) and i1 > i0:
        seg = sfx[:i1 - i0] * gain
        buf[i0:i1, 0] += seg
        buf[i0:i1, 1] += seg


def make_bgm(total_s: float, wake_t: float, turn_t: float, speech_env: np.ndarray) -> np.ndarray:
    n = len(speech_env)
    t = np.arange(n, dtype=np.float32) / SR

    # Playful bright chord before wake_t -> tense minor between wake_t..turn_t -> uplifting major after turn_t
    f_dream = np.where((t % 4.0) < 2.0, 261.63, 329.63)
    f_sad = np.where(((t - wake_t) % 4.0) < 2.0, 220.0, 174.61)
    f_hop = np.where(((t - turn_t) % 6.4) < 1.6, 261.63, np.where(((t - turn_t) % 6.4) < 3.2, 196.0,
            np.where(((t - turn_t) % 6.4) < 4.8, 220.0, 174.61)))

    ph_d = 2 * np.pi * np.cumsum(f_dream) / SR
    ph_s = 2 * np.pi * np.cumsum(f_sad) / SR
    ph_h = 2 * np.pi * np.cumsum(f_hop) / SR

    m_d = np.clip((wake_t - t) / 0.12, 0.0, 1.0)
    m_s = np.clip((t - wake_t) / 0.18, 0.0, 1.0) * np.clip((turn_t + 0.25 - t) / 0.6, 0.0, 1.0)
    m_h = np.clip((t - (turn_t - 0.2)) / 0.55, 0.0, 1.0)

    pad_d = (0.5 * np.sin(ph_d) + 0.28 * np.sin(ph_d * 1.25)) * 0.10
    pad_s = (0.5 * np.sin(ph_s) + 0.26 * np.sin(ph_s * 1.5)) * 0.115
    pad_h = (0.46 * np.sin(ph_h) + 0.30 * np.sin(ph_h * 1.25) + 0.20 * np.sin(ph_h * 1.5)) * 0.125

    pluck = np.zeros(n, dtype=np.float32)
    bt = 0.0
    while bt < total_s - 0.4:
        i0 = int(bt * SR)
        m = int(0.45 * SR)
        if i0 + m < n:
            tt = np.arange(m, dtype=np.float32) / SR
            base = float(f_dream[i0] if bt < wake_t else (f_sad[i0] if bt < turn_t else f_hop[i0]))
            note = (0.65 * np.sin(2 * np.pi * base * 2.0 * tt)) * np.exp(-tt * 6.0) * 0.075
            pluck[i0:i0 + m] += note
        bt += 0.38 if bt < wake_t else (0.56 if bt < turn_t else 0.40)

    L = (pad_d * m_d + pad_s * m_s + pad_h * m_h + pluck) * 1.02
    R = (pad_d * m_d + pad_s * m_s + pad_h * m_h + pluck) * 0.98

    # Soft rain during wake..turn
    rng = np.random.default_rng(42)
    rain = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(18) / 18, mode="same")
    rain_mask = m_s
    L += rain * rain_mask * 0.052
    R += np.roll(rain, 300) * rain_mask * 0.052

    duck = 1.0 - 0.42 * np.clip(speech_env * 6.8, 0.0, 1.0)
    L *= duck
    R *= duck

    fi, fo = min(n, int(SR * 0.22)), min(n, int(SR * 1.4))
    L[:fi] *= np.linspace(0, 1, fi)
    R[:fi] *= np.linspace(0, 1, fi)
    L[-fo:] *= np.linspace(1, 0, fo)
    R[-fo:] *= np.linspace(1, 0, fo)
    return np.stack([L, R], axis=1)


def main():
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day4.json"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output"
    os.makedirs(out_dir, exist_ok=True)
    with open(sp, "r", encoding="utf-8") as f:
        script = json.load(f)
    beats = script["beats"]

    tmp_in = os.path.join(out_dir, "_day4_puck_in.wav")
    tmp_m = os.path.join(out_dir, "_day4_puck_m.wav")
    raw_wav = os.path.join(out_dir, "day4_voice_raw.wav")

    used_model = synth_gemini_puck(beats, tmp_in)
    print(f"Synthesized Day 4 with {used_model} (Puck)!", flush=True)

    master_puck(tmp_in, tmp_m)
    voice = tighten_pauses(trim_silence(decode_mono(tmp_m)))
    voice = voice / (float(np.max(np.abs(voice))) + 1e-6) * 0.90
    for f_tmp in (tmp_in, tmp_m):
        if os.path.exists(f_tmp):
            os.remove(f_tmp)

    lead = np.zeros(int(LEAD_IN_S * SR), dtype=np.float32)
    tail = np.zeros(int(0.55 * SR), dtype=np.float32)
    voice_bus = np.concatenate([lead, voice, tail])
    n_samples = len(voice_bus)
    total_s = n_samples / SR

    with wave.open(raw_wav, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(voice_bus, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    # Single-pass faster-whisper word alignment
    from faster_whisper import WhisperModel
    pcm16k = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", raw_wav,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", "16000", "-"
    ])
    wm = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = wm.transcribe(np.frombuffer(pcm16k, dtype=np.float32), language="hi", word_timestamps=True, vad_filter=False)
    ww = [(w.start, w.end, w.word.strip()) for seg in segs for w in (seg.words or [])]
    print(f"Whisper found {len(ww)} words across {total_s:.2f}s", flush=True)

    # Flatten display words grouped by scene
    scene_order = ["dream", "wake", "jhooth", "turn", "qr", "cta"]
    all_disp = []
    sc_ranges = []
    cur = 0
    for sid in scene_order:
        ws = [w for b in beats if b["scene"] == sid for w in b["display_words"]]
        sc_ranges.append((sid, cur, cur + len(ws)))
        all_disp.extend(ws)
        cur += len(ws)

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
        print(f"Scene {sid:7s}: {sc_st:5.2f} -> {sc_en:5.2f} ({len(ws)} words)", flush=True)

    # Lip-sync RMS envelope
    n_frames = int(math.ceil(total_s * FPS))
    spf = SR / FPS
    amps = []
    for fi in range(n_frames):
        a, b = int(fi * spf), min(n_samples, int((fi + 1) * spf))
        r = float(np.sqrt(np.mean(voice_bus[a:b] ** 2))) if b > a else 0.0
        amps.append(round(min(1.0, r * 4.4), 3))

    st_map = {s["id"]: s["start"] for s in scenes_meta}
    wake_t = st_map["wake"]
    jhooth_t = st_map["jhooth"]
    turn_t = st_map["turn"]
    qr_t = st_map["qr"]
    cta_t = st_map["cta"]

    speech_env = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")
    mix = make_bgm(total_s, wake_t, turn_t, speech_env)
    mix[:, 0] += voice_bus
    mix[:, 1] += voice_bus

    # Signature Day 4 SFX cues
    add_sfx(mix, sfx_upi_chime(), 0.08, gain=0.90)
    add_sfx(mix, sfx_scratch_drop(), wake_t - 0.05, gain=0.88)
    # Stamp slam near end of jhooth scene ("JHOOTH!")
    jh_words = next(s["words"] for s in scenes_meta if s["id"] == "jhooth")
    stamp_t = jh_words[-1]["start"] if jh_words else jhooth_t + 1.8
    add_sfx(mix, sfx_stamp_thud(), stamp_t - 0.02, gain=0.92)
    add_sfx(mix, sfx_whoosh(), turn_t - 0.06, gain=0.68)
    add_sfx(mix, sfx_chime(980.0), turn_t + 0.02, gain=0.72)
    add_sfx(mix, sfx_chime(1180.0), qr_t + 0.04, gain=0.60)
    add_sfx(mix, sfx_chime(1320.0), cta_t + 0.04, gain=0.58)

    mix = np.tanh(mix * 1.03) * 0.94
    wav_path = os.path.join(out_dir, "voice_day4.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(mix, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    tpath = os.path.join(out_dir, "timings_day4.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump({
            "audio_path": wav_path,
            "tts_model": used_model,
            "duration": round(total_s, 3),
            "n_frames": n_frames,
            "fps": FPS,
            "amplitude": amps,
            "stamp_t": round(stamp_t, 3),
            "scenes": scenes_meta,
        }, f, ensure_ascii=False, indent=2)
    print(f"DONE Day 4 audio ({used_model} Puck): {wav_path} ({total_s:.2f}s, {n_frames} frames)")


if __name__ == "__main__":
    main()
