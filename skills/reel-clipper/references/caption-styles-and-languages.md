# Caption Styles, Safe Zones & Multilingual / Hinglish Guide

## 1. Built-In Real-Time Caption Styles

`generate_ass.py` produces word-by-word animated `.ass` captions rendered at `1080×1920` (9:16) with active-word pop scaling and color emphasis:

| Style | Look | Best For |
|---|---|---|
| `hormozi` *(default)* | Bold uppercase white text, thick black outline, bright yellow active word pop, green emphasis words | Business, creator tips, podcasts, finance, motivational clips |
| `neon` | Bold uppercase with electric cyan active word & magenta power words | Tech, AI, gaming, energetic commentary |
| `minimal` | Clean sentence-case white with soft cream highlight & subtle shadow | Storytelling, lifestyle, cinematic vlogs, interviews |
| `boxed` | Rounded dark translucent pill box behind text with amber active highlight | Busy/bright backgrounds, outdoor clips, travel reels |

## 2. 9:16 Mobile Safe Zones (1080×1920)

Full diagram and pixel table: [safe-zone-blueprint.md](./safe-zone-blueprint.md).

Instagram Reels, YouTube Shorts, and TikTok reserve red danger zones around the edges:
- **Top danger zone (`y: 0–290`)**: status bar / "Reels" header → kept completely empty!
- **Text Hook zone (`y: 310–510`)**: `HookBanner` sits at `Alignment=8, MarginV=320` (centered inside the safe zone).
- **Eyeline zone (`y: 690–795`)**: `smart-crop` and `blur-pad` align speaker eyes around `38.5%` (`y≈740px`).
- **Captions zone (`y: 1125–1275`)**: **NOT at the top, NOT at the bottom!** Default `margin_v = 665` (`Alignment=2` → bottom edge `y=1255px`), right in the mid-lower sweet spot.
- **Images / B-roll zone (`y: 1295–1610`)**: reserved below captions for optional `overlay_image` cards.
- **Right buttons danger zone (`x: 865–1080`)**: like, comment, share, remix buttons → `MarginR = 215` (and `MarginL = 95`).
- **Bottom danger zone (`y: 1630–1920`)**: username, caption, audio ticker → kept completely empty!

Keep caption chunks to **3 words max** (≈19 characters) so every line stays strictly inside the `770px` safe-zone width without clipping behind right-side buttons.

## 3. Hinglish Caption Rules (Hindi Written in English Script)

When the user selects **Hinglish**:
1. Run `transcribe.py --language hinglish` so Whisper preserves accurate word timings even when Hindi & English are mixed.
2. Transliterate Devanagari words to **natural, modern Indian social-media Hinglish** — NOT clunky academic spelling:
   - Good: `"Toh bhai aaj hum baat karenge ki growth kaise double karein!"`
   - Avoid: `"To bhaai aaj ham baat karenge ki vriddhi kaise dugni karen"`
3. Keep English loanwords in proper English spelling (`video`, `content`, `algorithm`, `growth`, `mistake`, `followers`, `income`).
4. Common natural spellings to stay consistent:
   - `है` → `hai`, `हैं` → `hain`, `नहीं` → `nahi`, `क्या` → `kya`, `क्यों` → `kyunki`/`kyun`
   - `यह/ये` → `ye`, `वह/वो` → `wo`, `मैं` → `main`, `आप` → `aap`, `तुम` → `tum`
   - `बहुत` → `bahut`, `अगर` → `agar`, `लेकिन` → `lekin`, `सिर्फ` → `sirf`
   - `करना` → `karna`, `सकते` → `sakte`, `रहा/रही` → `raha`/`rahi`, `गया` → `gaya`
5. Preserve every word's exact `start` and `end` timestamp so the real-time word-by-word highlight stays locked to the speaker's voice!

## 4. Other Languages & Fonts

| Script | Recommended Font | Fallback Default in `generate_ass.py` |
|---|---|---|
| Latin (English, Hinglish, Spanish, French, Portuguese, etc.) | `Montserrat ExtraBold`, `Poppins Bold`, `Inter Bold` | `Arial Black` |
| Devanagari (Hindi, Marathi) | `Noto Sans Devanagari` | `Nirmala UI` |
| Arabic / Urdu | `Noto Sans Arabic` | `Arial` |
| CJK (Chinese, Japanese, Korean) | `Noto Sans CJK SC/JP/KR` | `Microsoft YaHei` |

Pass `--font "<Font Name>"` to `render_reel.py` or `generate_ass.py` if you want a custom installed font.

## 5. Emphasis Highlighting

Set `"highlight": true` on high-impact words inside `clip_plan.json` (numbers like `90%`, `10x`, `$1000`, `₹5L`; emotional triggers like `STOP`, `SECRET`, `MISTAKE`, `FREE`, `VIRAL`, `GALTI`, `SACH`). Don't highlight every word — **1–2 power words per chunk** looks sharp and intentional.
