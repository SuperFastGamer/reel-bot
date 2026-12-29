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
    """Single continuous Gemini native TTS (Puck) call so voice/tone NEVER shifts."""
    key = load_gemini_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing in .env")

    lines = "\n".join([f"[{b['cue']}] {b['tts']}" for b in beats])
    prompt = (
        "Read the following short Hinglish Instagram Reel script as a relatable, warm, emotional young Indian male "
        "creator talking honestly to a close friend late at night then feeling hopeful by morning. "
        "Keep pacing tight and natural (~1.08x energy), zero textbook Hindi, no long dead gaps between words, "
        "and follow every inline emotion cue naturally without reading the brackets aloud:\n\n"
        f"{lines}"
    )

    for model in ["gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Puck"}}
                }
            }
        }
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST"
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
                            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr_in)
                            wf.writeframes(raw_bytes)
                    else:
                        tmp_b = out_wav + ".bin"
                        with open(tmp_b, "wb") as f:
                            f.write(raw_bytes)
                        subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", tmp_b, out_wav])
                        os.remove(tmp_b)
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


def tighten_pauses(x: np.ndarray, thr=0.012, max_gap_s=0.20, keep_gap_s=0.12) -> np.ndarray:
    win = int(SR * 0.015)
    if len(x) < win * 4:
        return x
    n_win = len(x) // win
    rms = np.sqrt(np.mean(x[:n_win * win].reshape(n_win, win) ** 2, axis=1))
    is_sil = rms < thr
    max_w = max(1, int(round(max_gap_s / 0.015)))
    keep_w = max(1, int(round(keep_gap_s / 0.015)))
    out_parts, i = [], 0
    while i < n_win:
        if not is_sil[i]:
            j = i
            while j < n_win and not is_sil[j]:
                j += 1
            out_parts.append(x[i * win:j * win]); i = j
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
    af = (
        "highpass=f=75,"
        "equalizer=f=180:width_type=o:width=1.2:g=1.4,"
        "acompressor=threshold=-20dB:ratio=2.4:attack=10:release=120:makeup=1.8,"
        "alimiter=limit=0.92"
    )
    subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", in_wav, "-af", af, "-ar", str(SR), "-ac", "1", out_wav])


def sfx_chime(freq=980.0, dur=0.32):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    return ((0.6 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(3 * np.pi * freq * t)) * np.exp(-t * 9.5) * 0.22).astype(np.float32)


def sfx_heartbeat(dur=0.28):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 62.0 * np.exp(-t * 7.5) + 34.0
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 14.0) * 0.36).astype(np.float32)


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
        buf[i0:i1, 0] += seg; buf[i0:i1, 1] += seg


def make_bgm(total_s: float, rise_t: float, turn_t: float, speech_env: np.ndarray) -> np.ndarray:
    n = len(speech_env)
    t = np.arange(n, dtype=np.float32) / SR
    f_sad = np.where((t % 8.0) < 2.0, 220.0, np.where((t % 8.0) < 4.0, 174.61,
            np.where((t % 8.0) < 6.0, 146.83, 164.81)))
    f_hop = np.where(((t - turn_t) % 6.4) < 1.6, 261.63, np.where(((t - turn_t) % 6.4) < 3.2, 196.0,
            np.where(((t - turn_t) % 6.4) < 4.8, 220.0, 174.61)))
    ph_s = 2 * np.pi * np.cumsum(f_sad) / SR
    ph_h = 2 * np.pi * np.cumsum(f_hop) / SR
    m_s = np.clip((rise_t + 0.5 - t) / 0.9, 0.0, 1.0)
    m_h = np.clip((t - (rise_t - 0.3)) / 0.8, 0.0, 1.0)
    pad_s = (0.52 * np.sin(ph_s) + 0.25 * np.sin(ph_s * 1.5)) * 0.115
    pad_h = (0.46 * np.sin(ph_h) + 0.30 * np.sin(ph_h * 1.25) + 0.20 * np.sin(ph_h * 1.5)) * 0.125

    pluck = np.zeros(n, dtype=np.float32)
    bt = 0.0
    while bt < total_s - 0.4:
        i0 = int(bt * SR); m = int(0.55 * SR)
        if i0 + m < n:
            tt = np.arange(m, dtype=np.float32) / SR
            base = float(f_sad[i0] if bt < rise_t else f_hop[i0]) * 2.0
            pluck[i0:i0 + m] += 0.65 * np.sin(2 * np.pi * base * tt) * np.exp(-tt * 5.2) * 0.08
        bt += 0.56 if bt < rise_t else 0.40

    L = (pad_s * m_s + pad_h * m_h + pluck) * 1.02
    R = (pad_s * m_s + pad_h * m_h + pluck) * 0.98
    rng = np.random.default_rng(51)
    rain = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(18) / 18, mode="same")
    L += rain * m_s * 0.048
    R += np.roll(rain, 300) * m_s * 0.048

    duck = 1.0 - 0.42 * np.clip(speech_env * 6.8, 0.0, 1.0)
    L *= duck; R *= duck
    fi, fo = min(n, int(SR * 0.25)), min(n, int(SR * 1.4))
    L[:fi] *= np.linspace(0, 1, fi); R[:fi] *= np.linspace(0, 1, fi)
    L[-fo:] *= np.linspace(1, 0, fo); R[-fo:] *= np.linspace(1, 0, fo)
    return np.stack([L, R], axis=1)


def main():
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day5.json"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output"
    os.makedirs(out_dir, exist_ok=True)
    with open(sp, "r", encoding="utf-8") as f:
        script = json.load(f)
    beats = script["beats"]

    tmp_in = os.path.join(out_dir, "_day5_puck_in.wav")
    tmp_m = os.path.join(out_dir, "_day5_puck_m.wav")
    raw_wav = os.path.join(out_dir, "day5_voice_raw.wav")

    used_model = synth_gemini_puck(beats, tmp_in)
    print(f"Synthesized Day 5 with {used_model} (Puck)!", flush=True)
    master_puck(tmp_in, tmp_m)
    voice = tighten_pauses(trim_silence(decode_mono(tmp_m)))
    voice = voice / (float(np.max(np.abs(voice))) + 1e-6) * 0.90
    for f_tmp in (tmp_in, tmp_m):
        if os.path.exists(f_tmp):
            os.remove(f_tmp)

    lead = np.zeros(int(LEAD_IN_S * SR), dtype=np.float32)
    tail = np.zeros(int(0.50 * SR), dtype=np.float32)
    voice_bus = np.concatenate([lead, voice, tail])
    n_samples = len(voice_bus)
    total_s = n_samples / SR

    with wave.open(raw_wav, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(voice_bus, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    # Fast Whisper base model (~12s!) for exact segment alignment
    from faster_whisper import WhisperModel
    pcm16k = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", raw_wav,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", "16000", "-"
    ])
    wm = WhisperModel("base", device="cpu", compute_type="int8")
    segs, _ = wm.transcribe(np.frombuffer(pcm16k, dtype=np.float32), language="hi", word_timestamps=True, vad_filter=False)
    segs_list = list(segs)
    for s in segs_list:
        print(f"SEG [{s.start:5.2f} -> {s.end:5.2f}] {s.text}", flush=True)

    # Save exact segments to json so we can build crisp scenes even if word count differs
    all_words = [(w.start, w.end, w.word.strip()) for s in segs_list for w in (s.words or [])]
    scene_order = ["midnight", "zero", "comments", "turn", "top1", "cta"]
    all_disp, sc_ranges, cur = [], [], 0
    for sid in scene_order:
        ws = [w for b in beats if b["scene"] == sid for w in b["display_words"]]
        sc_ranges.append((sid, cur, cur + len(ws)))
        all_disp.extend(ws)
        cur += len(ws)

    n_d, n_w = len(all_disp), len(all_words)
    mapped_all = []
    for i, dw in enumerate(all_disp):
        j0 = min(n_w - 1, int(round(i * (n_w - 1) / max(1, n_d - 1))))
        j1 = min(n_w - 1, int(round((i + 1) * (n_w - 1) / max(1, n_d))))
        st = all_words[j0][0]
        en = max(st + 0.08, all_words[max(j0, j1)][1])
        if mapped_all and st < mapped_all[-1]["start"] + 0.05:
            st = mapped_all[-1]["start"] + 0.05; en = max(en, st + 0.07)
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
        print(f"Scene {sid:8s}: {sc_st:5.2f} -> {sc_en:5.2f} ({sc_en-sc_st:4.2f}s, {len(ws)}w)", flush=True)

    n_frames = int(math.ceil(total_s * FPS))
    spf = SR / FPS
    amps = [round(min(1.0, (float(np.sqrt(np.mean(voice_bus[int(fi*spf):min(n_samples, int((fi+1)*spf))] ** 2))) if min(n_samples, int((fi+1)*spf)) > int(fi*spf) else 0.0) * 4.4), 3) for fi in range(n_frames)]

    st_map = {s["id"]: s["start"] for s in scenes_meta}
    speech_env = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")
    mix = make_bgm(total_s, st_map["comments"], st_map["turn"], speech_env)
    mix[:, 0] += voice_bus; mix[:, 1] += voice_bus
    add_sfx(mix, sfx_heartbeat(), 0.12, gain=0.85)
    add_sfx(mix, sfx_heartbeat(), st_map["comments"] - 0.25, gain=0.82)
    add_sfx(mix, sfx_whoosh(), st_map["turn"] - 0.06, gain=0.68)
    add_sfx(mix, sfx_chime(980.0), st_map["turn"] + 0.02, gain=0.72)
    add_sfx(mix, sfx_chime(1180.0), st_map["top1"] + 0.04, gain=0.60)
    add_sfx(mix, sfx_chime(1320.0), st_map["cta"] + 0.04, gain=0.58)

    mix = np.tanh(mix * 1.03) * 0.94
    wav_path = os.path.join(out_dir, "voice_day5.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(mix, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    tpath = os.path.join(out_dir, "timings_day5.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump({"audio_path": wav_path, "tts_model": used_model, "duration": round(total_s, 3),
                   "n_frames": n_frames, "fps": FPS, "amplitude": amps, "scenes": scenes_meta}, f, ensure_ascii=False, indent=2)
    print(f"DONE Day 5 audio ({used_model} Puck): {wav_path} ({total_s:.2f}s, {n_frames} frames)")


if __name__ == "__main__":
    main()
