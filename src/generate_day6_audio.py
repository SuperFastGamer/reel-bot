import json
import math
import os
import subprocess
import sys
import wave
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate_day5_audio as g5

SR, FPS, LEAD_IN_S = g5.SR, g5.FPS, g5.LEAD_IN_S


def make_bgm_upbeat(total_s: float, battle_t: float, speech_env: np.ndarray) -> np.ndarray:
    n = len(speech_env)
    t = np.arange(n, dtype=np.float32) / SR
    f_a = np.where((t % 4.0) < 2.0, 220.0, 261.63)
    f_b = np.where(((t - battle_t) % 6.4) < 1.6, 261.63, np.where(((t - battle_t) % 6.4) < 3.2, 196.0,
          np.where(((t - battle_t) % 6.4) < 4.8, 220.0, 174.61)))
    ph_a = 2 * np.pi * np.cumsum(f_a) / SR
    ph_b = 2 * np.pi * np.cumsum(f_b) / SR
    m_a = np.clip((battle_t + 0.3 - t) / 0.6, 0.0, 1.0)
    m_b = np.clip((t - (battle_t - 0.25)) / 0.55, 0.0, 1.0)
    pad = (0.45 * np.sin(ph_a) + 0.24 * np.sin(ph_a * 1.5)) * 0.09 * m_a + (0.46 * np.sin(ph_b) + 0.28 * np.sin(ph_b * 1.25)) * 0.115 * m_b
    pluck = np.zeros(n, dtype=np.float32)
    bt = 0.0
    while bt < total_s - 0.35:
        i0 = int(bt * SR); m = int(0.36 * SR)
        if i0 + m < n:
            tt = np.arange(m, dtype=np.float32) / SR
            base = float(f_a[i0] if bt < battle_t else f_b[i0]) * 2.0
            pluck[i0:i0 + m] += 0.65 * np.sin(2 * np.pi * base * tt) * np.exp(-tt * 6.8) * 0.075
        bt += 0.38 if bt < battle_t else 0.34
    L = (pad + pluck) * 1.02; R = (pad + pluck) * 0.98
    duck = 1.0 - 0.42 * np.clip(speech_env * 6.8, 0.0, 1.0)
    L *= duck; R *= duck
    fi, fo = min(n, int(SR * 0.2)), min(n, int(SR * 1.2))
    L[:fi] *= np.linspace(0, 1, fi); R[:fi] *= np.linspace(0, 1, fi)
    L[-fo:] *= np.linspace(1, 0, fo); R[-fo:] *= np.linspace(1, 0, fo)
    return np.stack([L, R], axis=1)


def main():
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day6.json"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output"
    os.makedirs(out_dir, exist_ok=True)
    with open(sp, "r", encoding="utf-8") as f:
        script = json.load(f)
    beats = script["beats"]

    tmp_in = os.path.join(out_dir, "_day6_puck_in.wav")
    tmp_m = os.path.join(out_dir, "_day6_puck_m.wav")
    raw_wav = os.path.join(out_dir, "day6_voice_raw.wav")

    used_model = g5.synth_gemini_puck(beats, tmp_in)
    print(f"Synthesized Day 6 with {used_model} (Puck)!", flush=True)
    g5.master_puck(tmp_in, tmp_m)
    voice = g5.tighten_pauses(g5.trim_silence(g5.decode_mono(tmp_m)))
    voice = voice / (float(np.max(np.abs(voice))) + 1e-6) * 0.90
    for f_tmp in (tmp_in, tmp_m):
        if os.path.exists(f_tmp):
            os.remove(f_tmp)

    lead = np.zeros(int(LEAD_IN_S * SR), dtype=np.float32)
    tail = np.zeros(int(0.48 * SR), dtype=np.float32)
    voice_bus = np.concatenate([lead, voice, tail])
    n_samples = len(voice_bus)
    total_s = n_samples / SR

    with wave.open(raw_wav, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(voice_bus, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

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

    all_words = [(w.start, w.end, w.word.strip()) for s in segs_list for w in (s.words or [])]
    scene_order = ["hook", "status", "battle", "top1", "cta"]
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
        print(f"Scene {sid:7s}: {sc_st:5.2f} -> {sc_en:5.2f} ({sc_en-sc_st:4.2f}s, {len(ws)}w)", flush=True)

    n_frames = int(math.ceil(total_s * FPS))
    spf = SR / FPS
    amps = [round(min(1.0, (float(np.sqrt(np.mean(voice_bus[int(fi*spf):min(n_samples, int((fi+1)*spf))] ** 2))) if min(n_samples, int((fi+1)*spf)) > int(fi*spf) else 0.0) * 4.4), 3) for fi in range(n_frames)]

    st_map = {s["id"]: s["start"] for s in scenes_meta}
    speech_env = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")
    mix = make_bgm_upbeat(total_s, st_map["battle"], speech_env)
    mix[:, 0] += voice_bus; mix[:, 1] += voice_bus
    g5.add_sfx(mix, g5.sfx_whoosh(), 0.04, gain=0.65)
    g5.add_sfx(mix, g5.sfx_chime(980.0), st_map["status"] + 0.03, gain=0.62)
    g5.add_sfx(mix, g5.sfx_whoosh(), st_map["battle"] - 0.05, gain=0.68)
    g5.add_sfx(mix, g5.sfx_chime(1180.0), st_map["top1"] + 0.04, gain=0.62)
    g5.add_sfx(mix, g5.sfx_chime(1320.0), st_map["cta"] + 0.04, gain=0.60)

    mix = np.tanh(mix * 1.03) * 0.94
    wav_path = os.path.join(out_dir, "voice_day6.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(mix, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    tpath = os.path.join(out_dir, "timings_day6.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump({"audio_path": wav_path, "tts_model": used_model, "duration": round(total_s, 3),
                   "n_frames": n_frames, "fps": FPS, "amplitude": amps, "scenes": scenes_meta}, f, ensure_ascii=False, indent=2)
    print(f"DONE Day 6 audio ({used_model} Puck): {wav_path} ({total_s:.2f}s, {n_frames} frames)")


if __name__ == "__main__":
    main()
