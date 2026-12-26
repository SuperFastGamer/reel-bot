import base64
import json
import os
import re
import subprocess
import sys
import urllib.request
import wave
import numpy as np

ROOT = "/home/antigravity/reel-bot"
FPS = 30
SR = 44100


def synth_single_call_puck(full_text: str, out_wav: str):
    """Synthesize the ENTIRE Reel voiceover in ONE single Gemini Puck call (0% voice shift across scenes!)."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set in environment!")
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent"
    prompt = (
        "Read this entire Hinglish reel script in ONE consistent, confident, relatable young Indian male gamer voice (hi-IN). "
        "Keep the exact same voice identity and tone throughout. Start slightly amused/calm on the hater comment hook, "
        "deliver the funny roast playfully with crisp energy, lift into proud upbeat confidence on the likes jump, "
        "and end warm and hyped on the HUSTLE call-to-action. "
        "Read only the exact script lines naturally with short pauses between sentences:\n\n"
        + full_text
    )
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
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    raw_pcm = base64.b64decode(b64)
    tmp_pcm = out_wav + ".pcm"
    with open(tmp_pcm, "wb") as f:
        f.write(raw_pcm)
    # Trim outer silence, apply gentle vocal warmth/presence + pitch-preserving slight tightening (atempo=1.10)
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error",
        "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", tmp_pcm,
        "-af", "silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.04,"
               "areverse,silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.08,areverse,"
               "atempo=1.10,"
               "equalizer=f=180:width_type=o:width=1.2:g=1.8,"
               "equalizer=f=3400:width_type=o:width=1.3:g=1.6,"
               "loudnorm=I=-14.5:TP=-1.2:LRA=8",
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", out_wav
    ])
    os.remove(tmp_pcm)


def read_wav_mono(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def write_wav_stereo(path: str, left: np.ndarray, right: np.ndarray):
    l = np.clip(left, -0.99, 0.99)
    r = np.clip(right, -0.99, 0.99)
    st = np.empty(len(l) * 2, dtype=np.int16)
    st[0::2] = (l * 32767.0).astype(np.int16)
    st[1::2] = (r * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(st.tobytes())


def detect_scene_splits(wav_path: str, total_dur: float, n_scenes: int, weights: list) -> list:
    """Find natural sentence pauses near target proportional cuts using ffmpeg silencedetect."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", wav_path, "-af", "silencedetect=n=-30dB:d=0.22", "-f", "null", "-"],
        capture_output=True, text=True
    )
    mids = []
    cur_s = None
    for line in proc.stderr.splitlines():
        m1 = re.search(r"silence_start:\s*([0-9.]+)", line)
        m2 = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m1:
            cur_s = float(m1.group(1))
        elif m2 and cur_s is not None:
            e = float(m2.group(1))
            if 0.6 < cur_s and e < total_dur - 0.6:
                mids.append((cur_s + e) / 2.0)
            cur_s = None

    # Target cut points weighted by word count per scene
    tot_w = sum(weights)
    targets = []
    acc = 0.0
    for w in weights[:-1]:
        acc += w / tot_w
        targets.append(acc * total_dur)

    cuts = [0.0]
    used = set()
    for tgt in targets:
        best = None
        best_d = 999.0
        for idx, m in enumerate(mids):
            if idx in used or m <= cuts[-1] + 1.8 or m >= total_dur - 1.5:
                continue
            dd = abs(m - tgt)
            if dd < best_d and dd < 2.2:
                best_d = dd
                best = (idx, m)
        if best is not None:
            used.add(best[0])
            cuts.append(best[1])
        else:
            cuts.append(max(cuts[-1] + 2.0, min(total_dur - 1.8, tgt)))
    cuts.append(total_dur)
    return cuts


# --- Situation-Matched Procedural SFX Library ---
def sfx_notif_pop(gain=0.28) -> np.ndarray:
    """Crisp IG comment notification pop (double harmonic blip)."""
    n = int(0.22 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    b1 = np.sin(2 * np.pi * (580 + 420 * np.exp(-32 * t)) * t) * np.exp(-26 * t)
    d = int(0.065 * SR)
    b2 = np.zeros(n, dtype=np.float32)
    b2[d:] = np.sin(2 * np.pi * 1046.5 * t[:n - d]) * np.exp(-22 * t[:n - d]) * 0.7
    return (b1 + b2) * gain


def sfx_censor_bleep(dur_s=0.24, gain=0.14) -> np.ndarray:
    """Playful short TV censor bleep (1000 Hz) for '****'."""
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.minimum(1.0, t / 0.01) * np.minimum(1.0, (dur_s - t) / 0.015)
    return np.sin(2 * np.pi * 1000.0 * t) * env * gain


def sfx_bass_boom(gain=0.38) -> np.ndarray:
    """Crisp savage punchline bass drop / boom."""
    n = int(0.55 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    freq = 150.0 * np.exp(-9.0 * t) + 42.0
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return np.sin(phase) * np.exp(-6.5 * t) * gain


def sfx_whoosh(dur_s=0.38, gain=0.22) -> np.ndarray:
    """Smooth rising transition whoosh into golden sunburst turn."""
    rng = np.random.default_rng(11)
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    lp = np.convolve(noise, np.ones(14, dtype=np.float32) / 14.0, mode="same")
    env = np.sin(np.pi * t / dur_s) ** 1.4
    return lp * env * gain


def sfx_chime(freqs=(784.0, 1046.5, 1318.5, 1568.0), dur_s=0.65, gain=0.18) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, dtype=np.float32)
    for i, f in enumerate(freqs):
        d = int(i * 0.055 * SR)
        if d < n:
            st = t[:n - d]
            out[d:] += np.sin(2 * np.pi * f * st) * np.exp(-st * 6.8) / (i + 1)
    return out * gain


def sfx_coin_clink(gain=0.22) -> np.ndarray:
    """Sparkly metallic coin clink for ₹1 QR beat."""
    n = int(0.45 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    c1 = np.sin(2 * np.pi * 2489.0 * t) * np.exp(-16 * t)
    c2 = np.sin(2 * np.pi * 3729.0 * t) * np.exp(-18 * t) * 0.6
    return (c1 + c2) * gain


def add_sfx(ml: np.ndarray, mr: np.ndarray, at_s: float, sig: np.ndarray, pan=0.0):
    a = max(0, int(at_s * SR))
    if a >= len(ml):
        return
    b = min(len(ml), a + len(sig))
    gl = float(np.sqrt(0.5 * (1.0 - pan)))
    gr = float(np.sqrt(0.5 * (1.0 + pan)))
    ml[a:b] += sig[:b - a] * gl
    mr[a:b] += sig[:b - a] * gr


def piano_note(freq: float, dur_s: float, vel=0.45) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    att = np.minimum(1.0, t / 0.012)
    return (np.sin(2 * np.pi * freq * t) * np.exp(-t * 1.9)
            + 0.30 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 2.9)) * att * vel


def build_dynamic_bgm_and_sfx(total_samples: int, scene_map: dict):
    """Situation-matched BGM:
    - hook/roast: gritty dark tension pulse (A minor bass groove)
    - pride/top1/cta: energetic confident beat drop (C/G/Am/F + punchy kick & soft hats)
    + rich synced SFX hits at exact scene transitions!
    """
    ml = np.zeros(total_samples, dtype=np.float32)
    mr = np.zeros(total_samples, dtype=np.float32)
    turn_t = scene_map["pride"]["start"]
    total_dur = total_samples / SR

    # 1) Hook & Roast: Dark moody bass tension groove
    t = np.arange(total_samples, dtype=np.float32) / SR
    t_end = int(min(total_samples, turn_t * SR))
    if t_end > 0:
        tt = t[:t_end]
        pulse = 0.65 + 0.35 * np.sin(2 * np.pi * 2.2 * tt)
        drone = (0.75 * np.sin(2 * np.pi * 55.0 * tt) + 0.25 * np.sin(2 * np.pi * 110.0 * tt)) * pulse * 0.32
        fade_out = min(int(0.25 * SR), t_end // 3)
        drone[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)
        ml[:t_end] += drone
        mr[:t_end] += drone
        # Subtle tense tick-hat every 0.45s
        tick_t = 0.25
        rng = np.random.default_rng(5)
        while tick_t < turn_t - 0.15:
            ka = int(tick_t * SR)
            kl = min(int(0.035 * SR), t_end - ka)
            if kl > 0:
                tk = rng.standard_normal(kl).astype(np.float32) * np.exp(-np.linspace(0, 14, kl)) * 0.08
                ml[ka:ka + kl] += tk
                mr[ka:ka + kl] += tk
            tick_t += 0.45

    # 2) Pride / Top 1 / CTA: Confident uplifting beat drop!
    prog = [
        (130.81, [261.63, 329.63, 392.00, 523.25]),  # C
        (98.00,  [246.94, 293.66, 392.00, 493.88]),  # G
        (110.00, [220.00, 261.63, 329.63, 440.00]),  # Am
        (87.31,  [220.00, 261.63, 329.63, 392.00]),  # Fmaj7
    ]
    bar_dur = 2.0
    cur = turn_t
    bi = 0
    rng2 = np.random.default_rng(9)
    while cur < total_dur:
        bass_f, notes = prog[bi % 4]
        bs = int(cur * SR)
        bl = min(int(bar_dur * SR), total_samples - bs)
        if bl > 0:
            bt = np.arange(bl, dtype=np.float32) / SR
            env = np.minimum(1.0, bt / 0.12) * np.minimum(1.0, np.clip(bar_dur - bt, 0, None) / 0.25)
            pad = (0.72 * np.sin(2 * np.pi * bass_f * bt) + 0.2 * np.sin(2 * np.pi * 2 * bass_f * bt)) * env * 0.30
            ml[bs:bs + bl] += pad
            mr[bs:bs + bl] += pad
        for ni, nf in enumerate(notes):
            nt = cur + ni * 0.48
            ns = int(nt * SR)
            if ns >= total_samples:
                break
            ps = piano_note(nf, min(1.5, total_dur - nt), vel=0.34 if ni == 0 else 0.26)
            ne = min(total_samples, ns + len(ps))
            ml[ns:ne] += ps[:ne - ns] * (0.85 if ni % 2 == 0 else 0.55)
            mr[ns:ne] += ps[:ne - ns] * (0.55 if ni % 2 == 0 else 0.85)
        # Punchy soft kick on beats 0 & 2, crisp hat on off-beats
        for k in range(4):
            kt0 = cur + k * 0.5
            ka = int(kt0 * SR)
            if k in (0, 2):
                kl = min(int(0.13 * SR), total_samples - ka)
                if kl > 0:
                    kt = np.arange(kl, dtype=np.float32) / SR
                    kick = np.sin(2 * np.pi * (105 * np.exp(-26 * kt) + 46) * kt) * np.exp(-22 * kt) * 0.48
                    ml[ka:ka + kl] += kick
                    mr[ka:ka + kl] += kick
            ha = int((kt0 + 0.25) * SR)
            hl = min(int(0.03 * SR), total_samples - ha)
            if hl > 0:
                hat = rng2.standard_normal(hl).astype(np.float32) * np.exp(-np.linspace(0, 16, hl)) * 0.08
                ml[ha:ha + hl] += hat * 0.7
                mr[ha:ha + hl] += hat
        cur += bar_dur
        bi += 1

    # Normalize music gently (~18% bed under voice)
    rms = float(np.sqrt(np.mean((ml + mr) ** 2) * 0.5) + 1e-6)
    ml *= 0.085 / rms
    mr *= 0.085 / rms

    # Smooth fade-out last 1.8s
    fd = min(int(1.8 * SR), total_samples // 4)
    fc = np.linspace(1.0, 0.0, fd)
    ml[-fd:] *= fc
    mr[-fd:] *= fc

    # 3) Situation-Matched SFX Hits!
    add_sfx(ml, mr, scene_map["hook"]["start"] + 0.05, sfx_notif_pop(0.32), pan=-0.1)
    add_sfx(ml, mr, scene_map["hook"]["start"] + scene_map["hook"]["duration"] * 0.58, sfx_censor_bleep(0.22, 0.13), pan=0.0)
    add_sfx(ml, mr, scene_map["roast"]["end"] - 0.55, sfx_bass_boom(0.36), pan=0.0)
    add_sfx(ml, mr, scene_map["pride"]["start"] - 0.22, sfx_whoosh(0.38, 0.26), pan=0.0)
    add_sfx(ml, mr, scene_map["pride"]["start"], sfx_chime((784.0, 1046.5, 1318.5, 1568.0), 0.68, 0.20), pan=0.1)
    add_sfx(ml, mr, scene_map["top1"]["start"], sfx_chime((587.3, 880.0, 1174.66, 1760.0), 0.78, 0.20), pan=-0.1)
    add_sfx(ml, mr, scene_map["cta"]["start"] + 0.08, sfx_coin_clink(0.24), pan=0.15)
    add_sfx(ml, mr, scene_map["cta"]["start"] + 0.28, sfx_coin_clink(0.20), pan=-0.15)

    return ml, mr


def align_words(display_words: list, start: float, end: float) -> list:
    weights = [max(2, len(w)) for w in display_words]
    tot = sum(weights)
    cur = start
    out = []
    span = max(0.3, end - start)
    for w, wt in zip(display_words, weights):
        d = span * (wt / tot)
        out.append({"word": w, "start": round(cur, 3), "end": round(cur + d, 3)})
        cur += d
    return out


def main():
    script_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "src/script_reply_savage.json")
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)

    out_dir = os.path.join(ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)
    voice_wav = os.path.join(out_dir, "reply_savage_voice_raw.wav")

    print("Synthesizing ENTIRE Savage Reply script in ONE single Gemini Puck TTS call...")
    synth_single_call_puck(script["full_tts"], voice_wav)

    voice = read_wav_mono(voice_wav)
    # Add tiny lead (0.12s) and tail (0.55s)
    lead = np.zeros(int(0.12 * SR), dtype=np.float32)
    tail = np.zeros(int(0.55 * SR), dtype=np.float32)
    voice_all = np.concatenate([lead, voice, tail])
    total_dur = len(voice_all) / SR

    weights = [len(sc["display_words"]) for sc in script["scenes"]]
    cuts = detect_scene_splits(voice_wav, len(voice) / SR, len(script["scenes"]), weights)
    # Shift by lead offset
    cuts = [round(c + 0.12, 3) for c in cuts]
    cuts[0] = 0.0
    cuts[-1] = round(total_dur, 3)

    scenes_meta = []
    scene_map = {}
    for i, sc in enumerate(script["scenes"]):
        s0, s1 = cuts[i], cuts[i + 1]
        entry = {
            "id": sc["id"],
            "start": s0,
            "end": s1,
            "duration": round(s1 - s0, 3),
            "words": align_words(sc["display_words"], s0 + 0.06, s1 - 0.06),
        }
        scenes_meta.append(entry)
        scene_map[sc["id"]] = entry
        print(f"Scene {i+1} ({sc['id']}): {s0:.2f}s – {s1:.2f}s ({entry['duration']:.2f}s, {len(entry['words'])} words)")

    ml, mr = build_dynamic_bgm_and_sfx(len(voice_all), scene_map)
    # Sidechain speech ducking so voice is ALWAYS crystal clear
    ew = int(0.16 * SR)
    venv = np.convolve(np.abs(voice_all), np.ones(ew, dtype=np.float32) / ew, mode="same")
    duck = np.clip(1.0 - venv * 2.5, 0.56, 1.0)

    out_l = voice_all * 0.94 + ml * duck
    out_r = voice_all * 0.94 + mr * duck
    peak = max(float(np.max(np.abs(out_l))), float(np.max(np.abs(out_r))))
    if peak > 0.95:
        out_l *= 0.95 / peak
        out_r *= 0.95 / peak

    mixed_wav = os.path.join(out_dir, "voice_reply_savage.wav")
    write_wav_stereo(mixed_wav, out_l, out_r)

    n_frames = int(np.ceil(total_dur * FPS))
    spf = SR // FPS
    amp = [round(min(1.0, float(np.sqrt(np.mean(voice_all[fi * spf:(fi + 1) * spf] ** 2))) * 5.0), 3)
           if fi * spf < len(voice_all) else 0.0 for fi in range(n_frames)]

    meta = {
        "id": script["id"],
        "engine": "gemini-puck-single-call",
        "voice": "Puck",
        "fps": FPS,
        "duration": round(total_dur, 3),
        "n_frames": n_frames,
        "audio_path": mixed_wav,
        "scenes": scenes_meta,
        "amplitude": amp,
    }
    meta_path = os.path.join(out_dir, "timings_reply_savage.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"DONE! Single-call Puck audio: {total_dur:.2f}s | {n_frames} frames | Saved {mixed_wav}")


if __name__ == "__main__":
    main()
