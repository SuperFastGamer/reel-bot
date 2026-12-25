# reel-bot (@zero_to_gamingpc)

Automated daily Instagram Reel generator for the **Day X/100 — ₹80K Gaming PC** series.

## Structure
- `strategy.md` — Performance log, visual audits, action items, and current day inputs
- `state.json` — Machine-readable counters (`day`, `fund_raised`, `last_reel` stats)
- `assets/pc_setup.png` — Gaming PC tower + monitor cutout
- `assets/upi_qr.png` — Real PhonePe UPI QR code (`hasanskali09@axl`)
- `src/script_dayN.json` — 4-beat Hinglish script (TTS in Devanagari + outlined Roman Hinglish subtitles + caption)
- `src/generate_voice.py` — Generates Hinglish voiceover (`edge-tts` `hi-IN-MadhurNeural`), trims edges, mixes a subtle mood-reactive chord bed, and computes per-frame RMS amplitude for lip-sync
- `src/render_reel.py` — Renders 720×1280 (9:16, 30 fps) 2D flat-vector animation with 2× supersampling, rotating sunbursts, rain, confetti, floating sticker pills, lip-synced hero character, and real assets

## Run
```bash
python3 src/generate_voice.py src/script_day2.json
python3 src/render_reel.py src/script_day2.json output/timings_day2.json output/reel_day2.mp4
```

## Notes
- Zapier **Instagram for Business** (`publish_video`) accepts a publicly reachable HTTPS URL for the MP4 and posts to `instagramPageId: "17841468132838005"` (`@zero_to_gamingpc`).
- Zapier's token covers **likes**, **comments**, and **publishing**, but not `instagram_manage_insights` (**views/reach/shares/saved** require a separate Meta Graph API insights token).
