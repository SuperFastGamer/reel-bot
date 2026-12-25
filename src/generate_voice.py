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


def ffprobe_duration(path: str) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", path
    ]).decode().strip()
    return float(out)


async def synth_scene(text: str, voice: str, rate: str, out_mp3: str):
    if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 4000:
        return
    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
            await comm.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 4000:
                return
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 5 attempts: {last_err}")


def mp3_to_trimmed_wav(in_mp3: str, out_wav: str):
    # Trim dead silence at edges and normalize to 44.1kHz mono PCM
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", in_mp3,
        "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,"
               "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.08,areverse,"
               "loudnorm=I=-16:TP=-1.5:LRA=9",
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


def generate_subtle_bg_bed(total_samples: int, scene_bounds: list) -> np.ndarray:
    """Warm, subtle chord pad that shifts mood per scene (no copyrighted music)."""
    t = np.arange(total_samples, dtype=np.float32) / SR
    bed = np.zeros(total_samples, dtype=np.float32)
    # Chord progressions per scene mood: [hook, struggle, hope, cta]
    chords = [
        [261.63, 329.63, 392.00],  # C major (bright hook)
        [220.00, 261.63, 329.63],  # A minor (struggle)
        [293.66, 369.99, 440.00],  # D major (hope)
        [246.94, 311.13, 392.00],  # G/B warm uplifting CTA
    ]
    for i, (s0, s1) in enumerate(scene_bounds):
        a = int(s0 * SR)
        b = min(total_samples, int(s1 * SR))
        if b <= a:
            continue
        seg_t = t[a:b] - t[a]
        freqs = chords[i % len(chords)]
        sig = sum(np.sin(2 * np.pi * f * seg_t) * (0.45 / (idx + 1)) for idx, f in enumerate(freqs))
        # Soft gentle pulse
        pulse = 0.78 + 0.22 * np.sin(2 * np.pi * 2.0 * seg_t)
        sig *= pulse
        # Soft fade in/out for smooth crossfade
        n = b - a
        fade = min(int(0.25 * SR), n // 3)
        env = np.ones(n, dtype=np.float32)
        if fade > 0:
            env[:fade] = np.linspace(0, 1, fade)
            env[-fade:] = np.linspace(1, 0, fade)
        bed[a:b] += sig * env
    # Subtle soft kick on beats for hope & cta scenes
    for i in (2, 3):
        if i < len(scene_bounds):
            s0, s1 = scene_bounds[i]
            bt = s0
            while bt < s1 - 0.15:
                a = int(bt * SR)
                kl = min(int(0.12 * SR), total_samples - a)
                if kl > 0:
                    kt = np.arange(kl, dtype=np.float32) / SR
                    kick = np.sin(2 * np.pi * (90 * np.exp(-22 * kt) + 45) * kt) * np.exp(-28 * kt)
                    bed[a:a + kl] += kick * 0.65
                bt += 0.5
    return bed * 0.065  # Quiet background (~ -24 dB under voice)


async def main():
    script_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "src/script_day2.json")
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(os.path.join(ROOT, "state.json"), "r", encoding="utf-8") as f:
        state = json.load(f)

    voice = state.get("voice", "hi-IN-MadhurNeural")
    rate = state.get("voice_rate", "+8%")
    day = script["day"]
    out_dir = os.path.join(ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)

    pause = np.zeros(int(0.18 * SR), dtype=np.float32)
    tail = np.zeros(int(0.45 * SR), dtype=np.float32)
    lead = np.zeros(int(0.12 * SR), dtype=np.float32)

    chunks = [lead]
    cursor = len(lead) / SR
    scenes_meta = []
    bounds = []

    for idx, sc in enumerate(script["scenes"]):
        mp3 = os.path.join(out_dir, f"day{day}_{idx}_{sc['id']}.mp3")
        wav = os.path.join(out_dir, f"day{day}_{idx}_{sc['id']}.wav")
        await synth_scene(sc["tts"], voice, rate, mp3)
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
    bed = generate_subtle_bg_bed(len(voice_all), bounds)
    mixed = voice_all * 0.92 + bed
    # Peak limit gently
    peak = np.max(np.abs(mixed))
    if peak > 0.95:
        mixed *= 0.95 / peak

    mixed_wav = os.path.join(out_dir, f"voice_day{day}.wav")
    write_wav_mono(mixed_wav, mixed)

    # Compute per-frame RMS amplitude for mouth lip-sync (normalized 0..1)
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
