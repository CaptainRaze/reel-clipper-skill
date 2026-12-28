# 9:16 Safe-Zone Blueprint (1080×1920)

Every rendered reel enforces this exact safe-zone layout so **no hook, speaker eyeline, caption, or visual overlay is ever covered** by Instagram Reels, YouTube Shorts, or TikTok UI overlays.

```text
+---------------------------------------------+ y = 0
|          DON'T PUT ANYTHING HERE            | Top danger zone: y 0–290 (~15%)
+---------------------------------------------+ y = 290
|  +---------------------------+              |
|  |       [ TEXT HOOK ]       |   B          | Hook zone:       y 310–510 (~16%–27%)
|  |    (or top image card)    |   U          |                  (MarginV=320, Alignment=8)
|  +---------------------------+   T          |
|                                  T          |
|  [ ======== EYELINE ======== ]   O          | Eyeline zone:    y 690–795 (~36%–41%)
|                                  N          |                  (target 38.5% / y≈740px)
|         SAFE ZONE                S          |
|                                             | Right buttons:   x 865–1080 (~20% / 215px)
|  +---------------------------+              |                  (MarginR=215, MarginL=95)
|  |       [ CAPTIONS ]        |              | Captions zone:   y 1125–1275 (~59%–66%)
|  +---------------------------+              |                  (MarginV=665, Alignment=2)
|  +---------------------------+              |
|  |        [ IMAGES ]         |              | Images zone:     y 1295–1610 (~67%–84%)
|  +---------------------------+              |                  (optional overlay_image)
+---------------------------------------------+ y = 1630
|          DON'T PUT ANYTHING HERE            | Bottom danger:   y 1630–1920 (~15%)
+---------------------------------------------+ y = 1920
```

## Exact Pixel Coordinates (`1080×1920`)

| Element | Y Range | X Range | Implementation |
|---|---|---|---|
| **Top Danger Zone** | `0 → 290` | `0 → 1080` | Kept empty (status bar / Reels header) |
| **Text Hook Banner** | `310 → 510` | `95 → 865` | `HookBanner` style: `Alignment=8, MarginV=320, MarginL=95, MarginR=215` |
| **Speaker Eyeline** | `690 → 795` *(center `740`)* | centered near `x=480` | `smart-crop` aligns `face_eye_y` to `38.5%` & `face_x` to `480px`; `blur-pad` places 16:9 frame at `y=530` |
| **Real-Time Captions** | `1125 → 1275` *(bottom `1255`)* | `95 → 865` | `Caption` style: `Alignment=2, MarginV=665, MarginL=95, MarginR=215`, max 3 words / 19 chars |
| **Images / B-Roll Zone** | `1295 → 1610` *(alt top: `320 → 560`)* | `140 → 820` | Optional `clip.overlay_image` (`path`, `start`, `end`, `position`: `"bottom"` \| `"top"`) |
| **Right Buttons Danger Zone** | `290 → 1630` | `865 → 1080` | Cleared by `MarginR=215` (Like / Comment / Share / Audio icon rail) |
| **Bottom Danger Zone** | `1630 → 1920` | `0 → 1080` | Kept empty (username, description, audio ticker) |

## Optional Image / B-Roll Overlay in `clip_plan.json`

```json
"overlay_image": {
  "path": "work/chart.png",
  "start": 4.0,
  "end": 8.5,
  "position": "bottom"
}
```

- `"bottom"` places the visual inside `y: 1295–1610`, centered horizontally at `x = 480` (right below captions, safely above the bottom danger zone).
- `"top"` places it inside `y: 320–560`, ideal after the 0–3.2s hook banner fades out.
