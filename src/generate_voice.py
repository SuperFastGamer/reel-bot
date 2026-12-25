import asyncio
import json
import os
import subprocess
import sys
import wave
import numpy as np
import edge_tts

ROOT = "/home/antigravity/reel-bot"
FPS = 30
SR = 44100


async def synth_scene(text: str, voice: str, rate: str, pitch: str, out_mp3: str, force: bool = False):
    if (not force) and os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 4000:
        return
    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            await comm.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 4000:
                return
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 5 attempts: {last_err}")


def mp3_to_trimmed_wav(in_mp3: str, out_wav: str):
    # Warm vocal EQ (gentle presence + low-mid warmth) + silence trim + loudness norm
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", in_mp3,
        "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,"
               "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.08,areverse,"
               "equalizer=f=180:width_type=o:width=1.2:g=2.5,"
               "equalizer=f=3200:width_type=o:width=1.4:g=1.5,"
               "loudnorm=I=-15:TP=-1.2:LRA=8",
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", out_wav
    ])


def read_wav_mono(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def write_wav_mono(path: str, samples: np.ndarray):
    clipped = np.clip(samples, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def piano_note(freq: float, dur_s: float, vel: float = 0.6) -> np.ndarray:
    """Warm felt-piano synthesis with soft harmonics and natural exponential decay."""
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    attack = np.minimum(1.0, t / 0.018)
    # Felt piano harmonics (softer upper harmonics for emotional sad-lofi tone)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 1.45)
        + 0.36 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 2.5)
        + 0.14 * np.sin(2 * np.pi * 3 * freq * t) * np.exp(-t * 3.8)
        + 0.04 * np.sin(2 * np.pi * 4 * freq * t) * np.exp(-t * 5.2)
    )
    return sig * attack * vel


def generate_sad_lofi_bgm(total_samples: int, scene_bounds: list) -> np.ndarray:
    """Emotional Hindi-sad-lofi felt piano + warm sub-bass pad (copyright-safe)."""
    bgm = np.zeros(total_samples, dtype=np.float32)
    # Classic soulful minor progression: Am -> F -> C -> G (deep, nostalgic, relatable)
    # Scene 3 (hope) lifts slightly warmer to F -> G -> C -> Am
    prog = [
        # (bass_hz, [arp_notes_hz])
        (110.00, [220.00, 261.63, 329.63, 392.00]),  # Am7
        (87.31,  [174.61, 220.00, 261.63, 329.63]),  # Fmaj7
        (130.81, [196.00, 261.63, 329.63, 392.00]),  # C
        (98.00,  [196.00, 246.94, 293.66, 392.00]),  # G
    ]
    hope_prog = [
        (87.31,  [220.00, 261.63, 329.63, 440.00]),  # Fmaj7 warm
        (98.00,  [246.94, 293.66, 392.00, 493.88]),  # G uplifting
        (130.81, [261.63, 329.63, 392.00, 523.25]),  # C bright
        (110.00, [220.00, 261.63, 329.63, 392.00]),  # Am7 resolve
    ]

    bar_dur = 3.2
    total_dur = total_samples / SR
    cur = 0.0
    bar_idx = 0
    while cur < total_dur:
        # Pick hopeful voicing during scene 3 (hope)
        in_hope = len(scene_bounds) >= 3 and (scene_bounds[2][0] <= cur < scene_bounds[2][1])
        bass_f, notes = (hope_prog if in_hope else prog)[bar_idx % 4]

        # Warm cello/bass pad (matches Day 1's rich 40-200Hz warmth!)
        b_start = int(cur * SR)
        b_len = min(int(bar_dur * SR), total_samples - b_start)
        if b_len > 0:
            bt = np.arange(b_len, dtype=np.float32) / SR
            env = np.minimum(1.0, bt / 0.35) * np.minimum(1.0, (bar_dur - bt).clip(min=0) / 0.45)
            pad = (
                0.65 * np.sin(2 * np.pi * bass_f * bt)
                + 0.25 * np.sin(2 * np.pi * bass_f * 2 * bt)
                + 0.12 * np.sin(2 * np.pi * bass_f * 1.5 * bt)
            ) * env * 0.42
            bgm[b_start:b_start + b_len] += pad

        # Slow emotional broken-piano melody
        for ni, nf in enumerate(notes):
            nt = cur + ni * 0.52
            ns = int(nt * SR)
            if ns >= total_samples:
                break
            np_sig = piano_note(nf, min(2.4, total_dur - nt), vel=0.34 if ni > 0 else 0.42)
            ne = min(total_samples, ns + len(np_sig))
            bgm[ns:ne] += np_sig[:ne - ns]

        # Delicate high teardrop note on bar 0 & 2 for extra emotional pull
        if bar_idx % 2 == 0:
            ht = cur + 1.85
            hs = int(ht * SR)
            if hs < total_samples:
                h_freq = 659.25 if not in_hope else 783.99  # E5 / G5
                h_sig = piano_note(h_freq, min(2.0, total_dur - ht), vel=0.20)
                he = min(total_samples, hs + len(h_sig))
                bgm[hs:he] += h_sig[:he - hs]

        cur += bar_dur
        bar_idx += 1

    # Soft feedback delay/reverb tail for lush dreamy feel
    for delay_s, gain in [(0.24, 0.26), (0.48, 0.15), (0.76, 0.08)]:
        d = int(delay_s * SR)
        if d < total_samples:
            bgm[d:] += bgm[:-d] * gain

    # Subtle gentle master fade-out on last 1.2s
    fade = min(int(1.2 * SR), total_samples // 6)
    bgm[-fade:] *= np.linspace(1.0, 0.0, fade)

    # Normalize gently so it sits warmly under voiceover (-15 dB)
    rms = float(np.sqrt(np.mean(bgm ** 2)) + 1e-6)
    target_rms = 0.042
    return bgm * (target_rms / rms)


def load_custom_bgm(path: str, total_samples: int) -> np.ndarray:
    tmp_wav = os.path.join(ROOT, "output/_custom_bgm_tmp.wav")
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", path,
        "-t", f"{total_samples / SR:.3f}",
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", tmp_wav
    ])
    y = read_wav_mono(tmp_wav)
    if len(y) < total_samples:
        y = np.pad(y, (0, total_samples - len(y)))
    y = y[:total_samples]
    rms = float(np.sqrt(np.mean(y ** 2)) + 1e-6)
    y = y * (0.048 / rms)
    fade = min(int(1.4 * SR), total_samples // 5)
    y[-fade:] *= np.linspace(1.0, 0.0, fade)
    return y


async def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    script_path = args[0] if args else os.path.join(ROOT, "src/script_day2.json")

    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(os.path.join(ROOT, "state.json"), "r", encoding="utf-8") as f:
        state = json.load(f)

    voice = state.get("voice", "hi-IN-MadhurNeural")
    rate = state.get("voice_rate", "+6%")
    pitch = state.get("voice_pitch", "+6Hz")
    custom_bgm = state.get("custom_bgm")
    day = script["day"]
    out_dir = os.path.join(ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)

    pause = np.zeros(int(0.22 * SR), dtype=np.float32)
    tail = np.zeros(int(0.55 * SR), dtype=np.float32)
    lead = np.zeros(int(0.14 * SR), dtype=np.float32)

    chunks = [lead]
    cursor = len(lead) / SR
    scenes_meta = []
    bounds = []

    for idx, sc in enumerate(script["scenes"]):
        mp3 = os.path.join(out_dir, f"day{day}_v3_{idx}_{sc['id']}.mp3")
        wav = os.path.join(out_dir, f"day{day}_v3_{idx}_{sc['id']}.wav")
        await synth_scene(sc["tts"], voice, rate, pitch, mp3, force=force)
        mp3_to_trimmed_wav(mp3, wav)
        samples = read_wav_mono(wav)
        dur = len(samples) / SR
        start = cursor
        end = start + dur + (len(pause) / SR if idx < len(script["scenes"]) - 1 else len(tail) / SR)
        scenes_meta.append({
            "id": sc["id"],
            "start": round(start, 3),
            "speech_end": round(start + dur, 3),
            "end": round(end, 3),
            "duration": round(end - start, 3),
        })
        bounds.append((start, end))
        chunks.append(samples)
        chunks.append(pause if idx < len(script["scenes"]) - 1 else tail)
        cursor = end
        print(f"Scene {idx+1} ({sc['id']}): {dur:.2f}s (slot {start:.2f}–{end:.2f}s)")

    voice_all = np.concatenate(chunks)
    if custom_bgm and os.path.exists(custom_bgm):
        print(f"Using custom BGM: {custom_bgm}")
        bgm = load_custom_bgm(custom_bgm, len(voice_all))
    else:
        print("Generating emotional sad-lofi felt piano + warm bass BGM...")
        bgm = generate_sad_lofi_bgm(len(voice_all), bounds)

    # Gentle sidechain-style ducking: BGM lifts slightly during pauses, softens during speech
    env_win = int(0.18 * SR)
    voice_energy = np.convolve(np.abs(voice_all), np.ones(env_win) / env_win, mode="same")
    duck = np.clip(1.0 - voice_energy * 2.8, 0.55, 1.0)
    mixed = voice_all * 0.94 + bgm * duck

    peak = np.max(np.abs(mixed))
    if peak > 0.95:
        mixed *= 0.95 / peak

    mixed_wav = os.path.join(out_dir, f"voice_day{day}.wav")
    write_wav_mono(mixed_wav, mixed)

    total_dur = len(voice_all) / SR
    n_frames = int(np.ceil(total_dur * FPS))
    spf = SR // FPS
    amp = []
    for fi in range(n_frames):
        seg = voice_all[fi * spf:(fi + 1) * spf]
        if len(seg) == 0:
            amp.append(0.0)
        else:
            rms = float(np.sqrt(np.mean(seg ** 2)))
            amp.append(round(min(1.0, rms * 5.2), 3))

    meta = {
        "day": day,
        "voice": voice,
        "rate": rate,
        "pitch": pitch,
        "fps": FPS,
        "duration": round(total_dur, 3),
        "n_frames": n_frames,
        "audio_path": mixed_wav,
        "scenes": scenes_meta,
        "amplitude": amp,
    }
    meta_path = os.path.join(out_dir, f"timings_day{day}.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"TOTAL DURATION: {total_dur:.2f}s | {n_frames} frames | Saved {mixed_wav}")


if __name__ == "__main__":
    asyncio.run(main())
