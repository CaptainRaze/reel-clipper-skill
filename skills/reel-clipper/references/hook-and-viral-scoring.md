# Hook Engineering & Viral Scoring Rubric

Every clip selected by `reel-clipper` must earn the viewer's attention in the **first 3 seconds** and hold retention to the final frame.

## 1. Viral Moment Scoring (100 Points)

Score every candidate 25–90s segment across five dimensions:

| Dimension | Weight | What Makes It Score High |
|---|---|---|
| **Hook Power** | 30 | Opens with a bold/contrarian claim, curiosity gap, shocking stat, emotional spike, or direct question |
| **Standalone Clarity** | 20 | Viewer needs **zero** context from earlier in the video; no dangling "that thing we just saw" |
| **Emotional / Value Density** | 25 | Clear insight, story twist, laugh, debate, or actionable "save this" takeaway |
| **Retention & Pacing** | 15 | Tight cut boundaries, minimal dead air/filler, strong narrative arc (Hook → Tension → Payoff) |
| **Loop / Share Potential** | 10 | Ends on a punchline, reflection, or phrase that loops cleanly back into the first 3 seconds |

Target **75+** for exported reels. Discard anything below 60 unless the source video is short.

### High-Signal Moments to Prioritize
- **YouTube Heatmap Peaks** (`metadata.json → heatmap_peaks`): Segments where real viewers replayed the most.
- **Numbered Lists / Secrets**: "The 3 mistakes...", "Nobody tells you this about..."
- **Contrarian Takes**: "Stop doing X — it's ruining your Y."
- **Before / After Transformations**: Clear tension resolved inside 45 seconds.
- **Quotable One-Liners**: Punchy sentences that viewers screenshot or share in DMs.

### Moments to Cut or Avoid
- Channel intros ("Hey guys, welcome back to the channel, smash subscribe...")
- Slow throat-clearing, sponsor reads, rambling tangents
- Inside jokes requiring 5 minutes of prior lore
- Abrupt mid-sentence endings

## 2. First-3-Second Hook Strategies

Every reel uses at least one (ideally two stacked together):

### Strategy A — `direct_hook`
Start right on the sharpest sentence — trim every leading filler word (`"um"`, `"so"`, `"basically"`, `"actually"`).
- Bad open: *"So, yeah, I was talking to my friend yesterday and he told me that..."*
- Good open: *"My friend lost ₹5 lakh in one week because of this single habit."*

### Strategy B — `cold_open_teaser` (Highest Retention Lift)
When the clip's best moment happens near the end (a shocking reveal, laugh, or takeaway):
1. Set `hook_teaser` to that **2.0–3.0s** peak line: `{"start": 176.2, "end": 178.9}`.
2. Set `flash_transition: true` (inserts a crisp 0.10s white flash between teaser and main clip).
3. Start the main clip cleanly at the setup so viewers stay to see *how* it happened!

### Strategy C — `hook_banner` (Scroll-Stop Visual Anchor)
Overlay a high-contrast 4–8 word headline in the top safe zone from `0.0s` to `3.2s` (`hook_text`):
- Match the user's chosen caption language!
  - English: `"THE 1 HABIT THAT 10X'D MY FOCUS"`
  - Hinglish: `"YE 1 GALTI 90% LOG KARTE HAIN"`
  - Hindi: `"ये 1 गलती सब करते हैं"`
- Use curiosity, specificity, or stakes — never summarize the whole punchline!
