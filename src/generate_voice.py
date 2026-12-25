import asyncio
import base64
import json
import os
import subprocess
import sys
import urllib.request
import wave
import numpy as np
import edge_tts

ROOT = "/home/antigravity/reel-bot"
FPS = 30
SR = 44100


def try_gemini_puck_tts(text: str, out_wav: str, scene_id: str = "hook") -> bool:
    """Use exact Gemini TTS 'Puck' voice whenever GEMINI_API_KEY is configured."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return False
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent"
    mood_map = {
        "hook": "Speak softly, vulnerably, slightly sad and honest, like a young Indian male gamer (hi-IN).",
        "struggle": "Start soft and emotional, then warm up with a tiny spark of hope like remembering your father's words.",
        "turn": "Speak with determined, uplifting, motivating energy — proud comeback moment!",
        "follow": "Speak gratefully and excitedly, inviting viewers like a close friend.",
        "qr": "Speak warmly, sincerely, and gratefully with upbeat energy.",
    }
    direction = mood_map.get(scene_id, "Speak warmly like a relatable young Indian male gamer (hi-IN).")
    prompt = f"{direction}\nSay only this exact line naturally with slight Hindi emotion:\n{text}"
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
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
        raw_pcm = base64.b64decode(b64)
        tmp_pcm = out_wav + ".pcm"
        with open(tmp_pcm, "wb") as f:
            f.write(raw_pcm)
        subprocess.check_call([
            "ffmpeg", "-y", "-v", "error",
            "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", tmp_pcm,
            "-af", "silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.04,"
                   "areverse,silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.06,areverse,"
                   "loudnorm=I=-14.5:TP=-1.2:LRA=8",
            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", out_wav
        ])
        os.remove(tmp_pcm)
        return True
    except Exception as e:
        print(f"Gemini Puck TTS fallback triggered: {str(e).replace(key, '[REDACTED]')}")
        return False


async def synth_edge_tts_with_words(text: str, voice: str, rate: str, pitch: str, out_mp3: str):
    """Synthesize via edge-tts and capture exact WordBoundary timestamps for karaoke pills."""
    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
            word_events = []
            audio_bytes = bytearray()
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    audio_bytes.extend(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    # offset & duration are in 100-nanosecond ticks
                    word_events.append({
                        "start": chunk["offset"] / 1e7,
                        "dur": chunk["duration"] / 1e7,
                        "text": chunk["text"],
                    })
            if len(audio_bytes) > 4000:
                with open(out_mp3, "wb") as f:
                    f.write(audio_bytes)
                return word_events
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 5 attempts: {last_err}")


def mp3_to_trimmed_wav(in_mp3: str, out_wav: str):
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", in_mp3,
        "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,"
               "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse,"
               "equalizer=f=180:width_type=o:width=1.2:g=2.2,"
               "equalizer=f=3400:width_type=o:width=1.3:g=1.6,"
               "loudnorm=I=-14.5:TP=-1.2:LRA=8",
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", out_wav
    ])


def read_wav_mono(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def write_wav_stereo(path: str, left: np.ndarray, right: np.ndarray):
    l = np.clip(left, -0.99, 0.99)
    r = np.clip(right, -0.99, 0.99)
    stereo = np.empty(len(l) * 2, dtype=np.int16)
    stereo[0::2] = (l * 32767.0).astype(np.int16)
    stereo[1::2] = (r * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())


def piano_note(freq: float, dur_s: float, vel: float = 0.55) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    att = np.minimum(1.0, t / 0.015)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 1.6)
        + 0.34 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 2.6)
        + 0.12 * np.sin(2 * np.pi * 3 * freq * t) * np.exp(-t * 3.9)
    )
    return sig * att * vel


def chime_sfx(freqs=(880.0, 1174.66, 1567.98), dur_s=0.65, gain=0.18) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sig = np.zeros(n, dtype=np.float32)
    for i, f in enumerate(freqs):
        delay = int(i * 0.055 * SR)
        if delay < n:
            st = t[:n - delay]
            sig[delay:] += np.sin(2 * np.pi * f * st) * np.exp(-st * 7.5) * (1.0 / (i + 1))
    return sig * gain


def rain_ambience(n_samples: int) -> np.ndarray:
    """Soft filtered pink-ish rain ambience for struggle scene."""
    rng = np.random.default_rng(7)
    white = rng.standard_normal(n_samples).astype(np.float32)
    # Moving-average low-pass + light high-pass for smooth gentle rainfall hiss
    lp = np.convolve(white, np.ones(18, dtype=np.float32) / 18.0, mode="same")
    hp = lp - np.convolve(lp, np.ones(140, dtype=np.float32) / 140.0, mode="same")
    env = np.ones(n_samples, dtype=np.float32)
    fd = min(int(0.35 * SR), n_samples // 3)
    env[:fd] = np.linspace(0, 1, fd)
    env[-fd:] = np.linspace(1, 0, fd)
    return hp * env * 0.28


def build_stereo_music_and_sfx(total_samples: int, scene_map: dict):
    """Soft melancholic piano (~16%) swelling into hopeful beat (~23%) + rain + chimes."""
    ml = np.zeros(total_samples, dtype=np.float32)
    mr = np.zeros(total_samples, dtype=np.float32)
    turn_t = scene_map["turn"]["start"] if "turn" in scene_map else total_samples / SR * 0.4

    sad_prog = [
        (110.00, [220.00, 261.63, 329.63, 392.00]),  # Am7
        (87.31,  [174.61, 220.00, 261.63, 329.63]),  # Fmaj7
        (130.81, [196.00, 261.63, 329.63, 392.00]),  # C
        (98.00,  [196.00, 246.94, 293.66, 392.00]),  # G
    ]
    hope_prog = [
        (87.31,  [220.00, 261.63, 329.63, 440.00]),  # Fmaj7
        (98.00,  [246.94, 293.66, 392.00, 493.88]),  # G
        (130.81, [261.63, 329.63, 392.00, 523.25]),  # C
        (110.00, [220.00, 261.63, 329.63, 440.00]),  # Am7
    ]

    bar_dur = 2.4
    total_dur = total_samples / SR
    cur = 0.0
    bi = 0
    while cur < total_dur:
        bright = cur >= turn_t - 0.1
        bass_f, notes = (hope_prog if bright else sad_prog)[bi % 4]
        vol = 1.0 if bright else 0.70

        bs = int(cur * SR)
        bl = min(int(bar_dur * SR), total_samples - bs)
        if bl > 0:
            bt = np.arange(bl, dtype=np.float32) / SR
            env = np.minimum(1.0, bt / 0.25) * np.minimum(1.0, np.clip(bar_dur - bt, 0, None) / 0.35)
            pad = (0.7 * np.sin(2 * np.pi * bass_f * bt) + 0.22 * np.sin(2 * np.pi * 2 * bass_f * bt)) * env * 0.34 * vol
            ml[bs:bs + bl] += pad
            mr[bs:bs + bl] += pad

        for ni, nf in enumerate(notes):
            nt = cur + ni * 0.42
            ns = int(nt * SR)
            if ns >= total_samples:
                break
            sig = piano_note(nf, min(2.0, total_dur - nt), vel=(0.36 if ni == 0 else 0.28) * vol)
            ne = min(total_samples, ns + len(sig))
            pan_l = 0.85 if ni % 2 == 0 else 0.55
            pan_r = 0.55 if ni % 2 == 0 else 0.85
            ml[ns:ne] += sig[:ne - ns] * pan_l
            mr[ns:ne] += sig[:ne - ns] * pan_r

        # Uplifting soft kick + shaker pulse after the emotional turn!
        if bright:
            for k in range(4):
                kt0 = cur + k * 0.6
                ka = int(kt0 * SR)
                kl = min(int(0.11 * SR), total_samples - ka)
                if kl > 0:
                    kt = np.arange(kl, dtype=np.float32) / SR
                    kick = np.sin(2 * np.pi * (95 * np.exp(-26 * kt) + 46) * kt) * np.exp(-28 * kt) * 0.36
                    ml[ka:ka + kl] += kick
                    mr[ka:ka + kl] += kick

        cur += bar_dur
        bi += 1

    # Soft stereo delay/reverb tail
    d1 = int(0.21 * SR)
    if d1 < total_samples:
        ml[d1:] += mr[:-d1] * 0.24
        mr[d1:] += ml[:-d1] * 0.22

    # Normalize music bed (~16% before turn, swelling to ~23% after turn)
    rms = float(np.sqrt(np.mean((ml + mr) ** 2) * 0.5) + 1e-6)
    target = 0.088
    ml *= target / rms
    mr *= target / rms

    # Gentle fade-out over last 2.4s
    fd = min(int(2.4 * SR), total_samples // 3)
    fade_curve = np.linspace(1.0, 0.0, fd)
    ml[-fd:] *= fade_curve
    mr[-fd:] *= fade_curve

    # SFX Layer 1: Filtered rain ambience in struggle scene
    if "struggle" in scene_map:
        rs = int(scene_map["struggle"]["start"] * SR)
        re = min(total_samples, int(scene_map["struggle"]["end"] * SR))
        if re > rs:
            rn = rain_ambience(re - rs)
            ml[rs:re] += rn * 0.85
            mr[rs:re] += np.roll(rn, 350) * 0.85

    # SFX Layer 2: Crisp sparkle/chime accents on turn flash, follow CTA, QR pop-in
    for key, freqs, g in [
        ("turn", (784.0, 1046.5, 1318.5, 1568.0), 0.20),
        ("follow", (659.25, 987.77, 1318.5), 0.14),
        ("qr", (880.0, 1174.66, 1760.0), 0.16),
    ]:
        if key in scene_map:
            cs = int(scene_map[key]["start"] * SR)
            ch = chime_sfx(freqs, dur_s=0.65, gain=g)
            ce = min(total_samples, cs + len(ch))
            ml[cs:ce] += ch[:ce - cs] * 0.9
            mr[cs:ce] += ch[:ce - cs]

    return ml, mr


def align_display_words(display_words: list, word_events: list, slot_start: float, speech_dur: float):
    """Map exact TTS WordBoundary timestamps to Roman-script Hinglish display words."""
    n = len(display_words)
    if n == 0:
        return []
    # If edge-tts returned real word events, proportionally map timing across display_words
    if word_events:
        first_t = word_events[0]["start"]
        last_t = word_events[-1]["start"] + word_events[-1]["dur"]
        span = max(0.2, last_t - first_t)
        out = []
        for i, dw in enumerate(display_words):
            idx_e = min(len(word_events) - 1, int(i * len(word_events) / n))
            # Blend real boundary start with proportional position inside speech_dur
            ws = slot_start + ((word_events[idx_e]["start"] - first_t) / span) * speech_dur
            if i < n - 1:
                next_e = min(len(word_events) - 1, int((i + 1) * len(word_events) / n))
                we = slot_start + ((word_events[next_e]["start"] - first_t) / span) * speech_dur
            else:
                we = slot_start + speech_dur
            if we <= ws + 0.08:
                we = ws + max(0.14, speech_dur / n)
            out.append({"word": dw, "start": round(ws, 3), "end": round(we, 3)})
        return out
    # Clean fallback: character-weight proportional timing
    weights = [max(2, len(w)) for w in display_words]
    tot = sum(weights)
    cur = slot_start
    out = []
    for w, wt in zip(display_words, weights):
        d = speech_dur * (wt / tot)
        out.append({"word": w, "start": round(cur, 3), "end": round(cur + d, 3)})
        cur += d
    return out


async def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    script_path = args[0] if args else os.path.join(ROOT, "src/script_day2.json")
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(os.path.join(ROOT, "state.json"), "r", encoding="utf-8") as f:
        state = json.load(f)

    voice = state.get("voice", "hi-IN-MadhurNeural")
    rate = state.get("voice_rate", "+14%")
    pitch = state.get("voice_pitch", "+8Hz")
    day = script["day"]
    out_dir = os.path.join(ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)

    lead = np.zeros(int(0.08 * SR), dtype=np.float32)
    pause = np.zeros(int(0.14 * SR), dtype=np.float32)
    tail = np.zeros(int(0.45 * SR), dtype=np.float32)

    chunks = [lead]
    cursor = len(lead) / SR
    scenes_meta = []
    scene_map = {}
    used_engine = "edge-tts"

    for idx, sc in enumerate(script["scenes"]):
        mp3 = os.path.join(out_dir, f"day{day}_v4_{idx}_{sc['id']}.mp3")
        wav = os.path.join(out_dir, f"day{day}_v4_{idx}_{sc['id']}.wav")
        word_events = []
        if try_gemini_puck_tts(sc["tts"], wav, sc["id"]):
            used_engine = "gemini-puck"
        else:
            word_events = await synth_edge_tts_with_words(sc["tts"], voice, rate, pitch, mp3)
            mp3_to_trimmed_wav(mp3, wav)

        samples = read_wav_mono(wav)
        dur = len(samples) / SR
        start = cursor
        gap = len(pause) / SR if idx < len(script["scenes"]) - 1 else len(tail) / SR
        end = start + dur + gap

        words_timed = align_display_words(sc["display_words"], word_events, start, dur)
        meta_entry = {
            "id": sc["id"],
            "start": round(start, 3),
            "speech_end": round(start + dur, 3),
            "end": round(end, 3),
            "duration": round(end - start, 3),
            "words": words_timed,
        }
        scenes_meta.append(meta_entry)
        scene_map[sc["id"]] = meta_entry
        chunks.append(samples)
        chunks.append(pause if idx < len(script["scenes"]) - 1 else tail)
        cursor = end
        print(f"Scene {idx+1} ({sc['id']}): {dur:.2f}s (slot {start:.2f}–{end:.2f}s, {len(words_timed)} words)")

    voice_all = np.concatenate(chunks)
    ml, mr = build_stereo_music_and_sfx(len(voice_all), scene_map)

    # Subtle sidechain ducking under speech
    ew = int(0.16 * SR)
    v_env = np.convolve(np.abs(voice_all), np.ones(ew, dtype=np.float32) / ew, mode="same")
    duck = np.clip(1.0 - v_env * 2.4, 0.58, 1.0)

    out_l = voice_all * 0.94 + ml * duck
    out_r = voice_all * 0.94 + mr * duck
    peak = max(float(np.max(np.abs(out_l))), float(np.max(np.abs(out_r))))
    if peak > 0.95:
        out_l *= 0.95 / peak
        out_r *= 0.95 / peak

    mixed_wav = os.path.join(out_dir, f"voice_day{day}_v4.wav")
    write_wav_stereo(mixed_wav, out_l, out_r)

    total_dur = len(voice_all) / SR
    n_frames = int(np.ceil(total_dur * FPS))
    spf = SR // FPS
    amp = [round(min(1.0, float(np.sqrt(np.mean(voice_all[fi * spf:(fi + 1) * spf] ** 2))) * 5.2), 3)
           if len(voice_all[fi * spf:(fi + 1) * spf]) > 0 else 0.0
           for fi in range(n_frames)]

    meta = {
        "day": day,
        "engine": used_engine,
        "voice": "Puck" if used_engine == "gemini-puck" else voice,
        "fps": FPS,
        "duration": round(total_dur, 3),
        "n_frames": n_frames,
        "audio_path": mixed_wav,
        "scenes": scenes_meta,
        "amplitude": amp,
    }
    meta_path = os.path.join(out_dir, f"timings_day{day}_v4.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"ENGINE={used_engine} | TOTAL={total_dur:.2f}s | {n_frames} frames | Saved {mixed_wav}")


if __name__ == "__main__":
    asyncio.run(main())
