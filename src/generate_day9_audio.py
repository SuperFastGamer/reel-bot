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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate_day5_audio as g5
import generate_day6_audio as g6

SR, FPS, LEAD_IN_S = g5.SR, g5.FPS, g5.LEAD_IN_S


def synth_gemini_puck_regular(beats: list, out_wav: str) -> str:
    """Dedicated REGULAR, bright, consistent Gemini Puck creator voice (NO late-night Day 5 prompt!)."""
    key = g5.load_gemini_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing in .env")

    lines = "\n".join([f"[{b['cue']}] {b['tts']}" for b in beats])
    prompt = (
        "Read this short Hinglish Instagram Reel script in your natural, regular, upbeat young Indian male "
        "creator voice talking directly to friends. Keep the tone bright, clear, warm, and consistent from "
        "start to finish (NO whispery or sleepy late-night tone). Use crisp natural pacing (~1.08x), "
        "zero textbook Hindi, no long pauses between words, and follow each bracketed emotion cue naturally "
        "without reading the brackets aloud:\n\n"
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


def main():
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/src/script_day9.json"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/output"
    os.makedirs(out_dir, exist_ok=True)
    with open(sp, "r", encoding="utf-8") as f:
        script = json.load(f)
    beats = script["beats"]

    tmp_in = os.path.join(out_dir, "_day9_puck_in.wav")
    tmp_m = os.path.join(out_dir, "_day9_puck_m.wav")
    raw_wav = os.path.join(out_dir, "day9_voice_raw.wav")

    used_model = synth_gemini_puck_regular(beats, tmp_in)
    print(f"Synthesized Day 9 with REGULAR {used_model} (Puck)!", flush=True)
    g5.master_puck(tmp_in, tmp_m)
    voice = g5.tighten_pauses(g5.trim_silence(g5.decode_mono(tmp_m)))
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
    scene_order = ["hook", "top1", "challenges", "part", "cta"]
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
        print(f"Scene {sid:10s}: {sc_st:5.2f} -> {sc_en:5.2f} ({sc_en-sc_st:4.2f}s, {len(ws)}w)", flush=True)

    n_frames = int(math.ceil(total_s * FPS))
    spf = SR / FPS
    amps = [round(min(1.0, (float(np.sqrt(np.mean(voice_bus[int(fi*spf):min(n_samples, int((fi+1)*spf))] ** 2))) if min(n_samples, int((fi+1)*spf)) > int(fi*spf) else 0.0) * 4.4), 3) for fi in range(n_frames)]

    st_map = {s["id"]: s["start"] for s in scenes_meta}
    speech_env = np.convolve(np.abs(voice_bus), np.ones(2205) / 2205.0, mode="same")
    mix = g6.make_bgm_upbeat(total_s, st_map["top1"], speech_env)
    mix[:, 0] += voice_bus; mix[:, 1] += voice_bus
    g5.add_sfx(mix, g5.sfx_whoosh(), 0.05, gain=0.70)
    g5.add_sfx(mix, g5.sfx_chime(1046.5), st_map["top1"] + 0.03, gain=0.76)
    g5.add_sfx(mix, g5.sfx_chime(920.0), st_map["challenges"] + 0.03, gain=0.62)
    g5.add_sfx(mix, g5.sfx_whoosh(), st_map["part"] - 0.05, gain=0.70)
    g5.add_sfx(mix, g5.sfx_chime(1180.0), st_map["part"] + 0.03, gain=0.74)
    g5.add_sfx(mix, g5.sfx_chime(1320.0), st_map["cta"] + 0.04, gain=0.68)

    mix = np.tanh(mix * 1.03) * 0.94
    wav_path = os.path.join(out_dir, "voice_day9.wav")
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(mix, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

    tpath = os.path.join(out_dir, "timings_day9.json")
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump({"audio_path": wav_path, "tts_model": used_model, "voice_profile": "regular_puck",
                   "duration": round(total_s, 3), "n_frames": n_frames, "fps": FPS,
                   "amplitude": amps, "scenes": scenes_meta}, f, ensure_ascii=False, indent=2)
    print(f"DONE Day 9 audio (REGULAR {used_model} Puck): {wav_path} ({total_s:.2f}s, {n_frames} frames)")


if __name__ == "__main__":
    main()
