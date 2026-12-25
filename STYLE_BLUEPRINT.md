# gaming-pc-100day-reel-style Blueprint

Saved and wired into `src/generate_voice.py` and `src/render_reel.py`:
- **Format:** `1080x1920` Full HD 9:16, 30 fps, H.264 (`yuv420p`, CRF 17), AAC stereo 44.1 kHz (`256k`)
- **Length:** `16–22s` target (never drag past `25s`)
- **Fonts:** `Archivo Black` + `Noto Sans Black` fallback strictly for `₹` + `Plus Jakarta Sans Bold`
- **Voiceover:** Gemini TTS `Puck` preset automatically used whenever `GEMINI_API_KEY` is set (falls back cleanly to `edge-tts` `hi-IN-MadhurNeural` with WordBoundary karaoke timestamps otherwise)
- **SFX & Music:** Stereo melancholic piano → uplifting hopeful beat swell + soft filtered rain ambience + sparkle chime accents on turn/CTA/QR beats
- **Captions:** Lower safe zone (`y ≈ 1660–1740px`), bold white stroked text, active word inside `#FACC15` rounded yellow pill with black text
- **Mascot v2:** Exact hex colors, articulated 2-segment arms (`point`, `sad`, `cheer`, `namaste`, `wave_up`), cyan chest crest, glowing cyan RGB headphones, blinking eyes, audio RMS head nod & lip-flap
- **Strict QR Privacy:** Matrix-only tight crop (`assets/upi_qr.png`), zero real name displayed anywhere in video overlays
