# Active Mistakes Queue (`@zero_to_gamingpc`)

## How This File Works
1. Whenever the user points out a mistake (audio, voice, pacing, captions, animation, visuals, layout, script, etc.), **log it here immediately** under `## Open Mistakes` with the exact date and episode.
2. **BEFORE creating or rendering ANY new Reel**, read this file and strictly fix every open item during scripting, audio generation, rendering, and frame verification.
3. **Once fixed AND verified visually/audibly**, **remove that item from `## Open Mistakes`** so this queue always stays clean and focused on unresolved issues only.

---

## Open Mistakes
- **[CRITICAL — 2026-12-31 / Day 6 Comment]** **PhonePe QR Code issue (`assets/upi_qr.png`):** `@im_rafi777` commented on Day 6 (*"Bhai apna QR Code Thik karo issues bata rha hai thabi ko paisa bhej nahi rha mai bhi nahi bhej para hu"*). Likely caused by tight cropping cutting off the white quiet-zone border around the QR matrix, or an outdated PhonePe QR. **Fix needed:** Replace with a fresh verified QR (keeping a clean white quiet-zone margin around all 4 sides, NO real name) OR guide users clearly to `UPI: hasanskali09@axl` until verified!
- **[HIGH — 2027-01-02 / Day 8 Reel]** **Voice tone shifted slightly from regular `Puck` voice:** `generate_day{6,7,8}_audio.py` reused `g5.synth_gemini_puck()`, whose style prompt says *"late at night then feeling hopeful by morning"*, making the voice sound slightly darker/different. **Fix needed for Day 9+:** Come back to the **regular, bright, consistent `Puck` creator voice** (write a clean dedicated `synth_gemini_puck_regular()` without Day 5's "late at night" prompt, neutral energetic Indian male creator tone, `1.08x` pacing, single continuous call) and verify it sounds like our regular voice before uploading!
