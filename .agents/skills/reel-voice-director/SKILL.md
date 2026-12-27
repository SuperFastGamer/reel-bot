---
name: reel-voice-director
description: Direction rules for writing natural, expressive Hinglish Instagram Reel scripts and generating human-sounding, line-by-line TTS voiceovers (Gemini Puck primary, edge-tts fallback with prosody mapping & silence tightening).
---

# Reel Voice Director

Use this skill whenever scripting, polishing, or generating voiceover audio for Hinglish Instagram Reels (`#GamingPCIn100Days` or similar series).

## 1. Hinglish Writing Rules (Sound Like a Real Friend)
- **Conversational Indian Creator Tone:** Write like a relatable young Indian creator talking to a close friend — **never** textbook Hindi or stiff translated English.
- **Short, Breathable Lines:** Keep every spoken beat under **10–12 words**. One idea per line.
- **Natural Fillers (use sparingly, max 1 per 2 lines):** *yaar, bhai, sach bataun, dekho, bas, suno, matlab*.
- **Authentic Emotion & Stakes:** Show real numbers, real comments, and real reactions. Never invent fake excuses.
- **Rhythm Punctuation (for script readability):**
  - `...` → dramatic pause (shortened automatically for TTS so no dead gap)
  - `—` → sudden cut/contrast break
  - `!` → energetic lift / excitement
  - `?` → genuine questioning pitch rise

## 2. Inline Emotion & Vocal Cues
Tag each beat clearly in the script draft so direction stays explicit:
- `[serious]` — low, steady, grounded (hooks with raw numbers, truth bombs)
- `[calm]` — soft, warm, intimate (reflective moments, heartfelt thanks)
- `[sigh]` — vulnerable, tired, disappointed (₹0 fund, hate comments)
- `[excited]` — upbeat, smiling, rising energy (supporter shoutouts, wins, reveals)
- `[chuckle]` — light playful smirk (savage/funny comeback beats)

## 3. Target Pacing & Speed
- **Playback speed:** `1.05x–1.12x` (crisp Reels energy; never drag slow).
- **Beat-to-beat gaps:** **`0.07s–0.12s`** max (punchy retention flow).
- **Internal silence clamp (`tighten_pauses()`):** Any silence longer than `0.14s` must be clamped down to **`0.095s`** with smooth windowing so there are zero awkward word-to-word dead gaps.

## 4. Line-by-Line TTS Generation Pipeline
Always generate **one audio beat per line** so any flat line can be regenerated individually without redoing the whole Reel.

### Primary Engine: Gemini Native TTS (`Puck`)
- When `GEMINI_API_KEY` is configured:
  - Send **natural Hinglish** with a clear style prompt (e.g., *"Speak like a relatable young Indian male creator talking warmly to a friend..."*) and inline emotion cues (`[excited]`, `[sigh]`, `[chuckle]`, `[serious]`, `[calm]`).
  - Keep the same voice preset (`Puck`) across every beat of the episode for consistent identity.
  - Save each line in `output/_beat_cache/{tag}.wav` so individual flat lines can be re-taken cleanly.

### Fallback Engine: `edge-tts` (`hi-IN-MadhurNeural`)
- `edge-tts` does **NOT** understand inline tags like `[sigh]` or `[excited]` (it reads them literally!). **Always strip inline tags and translate them into prosody parameters:**
  - `[serious]` → `rate="+6%"`, `pitch="+0Hz"`, `volume_gain=1.00`, `pause_after_s=0.08`
  - `[calm]` → `rate="+4%"`, `pitch="+1Hz"`, `volume_gain=0.98`, `pause_after_s=0.08`
  - `[sigh]` → `rate="-2%"`, `pitch="-5Hz"`, `volume_gain=0.92`, `pause_after_s=0.11`
  - `[excited]` → `rate="+10%"`, `pitch="+5Hz"`, `volume_gain=1.06`, `pause_after_s=0.08`
  - `[chuckle]` → `rate="+8%"`, `pitch="+4Hz"`, `volume_gain=1.04`, `pause_after_s=0.08`
- **Strip excessive `...` and `—`** before sending text to `edge-tts` (use clean commas instead).
- Run `tighten_pauses()` on every trimmed beat (`max_gap_s=0.14`, `keep_gap_s=0.095`).
- Apply the **warm creator mic mastering chain** via `ffmpeg`:
  `highpass=f=85,equalizer=f=185:width_type=o:width=1.2:g=2.4,equalizer=f=3200:width_type=o:width=1.4:g=-1.6,equalizer=f=9000:width_type=o:width=1.5:g=1.8,acompressor=threshold=-18dB:ratio=3:attack=8:release=110:makeup=2.2,aecho=0.82:0.88:18:0.055,alimiter=limit=0.92`

## 5. Audio-Video Sync & Safety Gate
1. Run single-pass `faster-whisper` (`small`, CPU `int8`, decoded via `ffmpeg` to 16kHz float32) on the final mastered voiceover for exact word-level timestamps.
2. Double-check every on-screen Hinglish caption spelling against the approved script.
3. Layer emotion-matched BGM (minor piano + rain → major chord swell on turn) + subtle heartbeat/chime SFX ducked cleanly under voice.
4. **Never render before script approval, and never publish to Instagram before user approval of the preview.**
