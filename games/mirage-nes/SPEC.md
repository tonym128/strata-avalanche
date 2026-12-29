# MIRAGE: Echo of the Glass Citadel (NES, Mapper 3 CNROM)

## Concept & "New Tech" Hook
- **Character:** **KILN** — a cracked porcelain automaton with a floating brass lantern heart, awakening inside a fractured glass citadel split across two overlapping timelines.
- **Unique NES Hardware Tech:** **Live single-write CNROM (Mapper 3) CHR-bank Phase Shifting!**
  - One write to `$8000` (with bus-conflict-safe lookup table in ROM!) instantly swaps the entire 8 KB CHR pattern table between:
    - **Bank 0 (AMBER / Solid Timeline):** warm carved stone, brass gears, sunlight shafts, solid stone blocks, glowing Amber lanterns.
    - **Bank 1 (COBALT / Echo Timeline):** shattered astral crystal, drifting stars, spectral arches, hollow Echo outlines that solidify into crystalline bridges.
    - **Bank 2 (UI / Title / Ending / Boss FX):** ornate citadel title crest, big serif title font, kiln portrait/lantern emblem, boss core sigils.
    - **Bank 3 (Final Core / Distortion):** cracked glass fracture overlays, pulsing core energy rings, endgame celebration graphics.
  - Combined with live palette morphing (amber/gold vs. indigo/cyan) and a brief **phase-shift hitstop + pulse SFX** (changing the audio arpeggio timbre!).
- **Gameplay:** Crisp, exciting precision-platforming + phase-puzzle action:
  - **D-Pad:** Run left/right with snappy acceleration & friction.
  - **A:** Jump (variable height, **coyote time**, **jump buffering**).
  - **B (or SELECT):** **Phase Shift** between Amber (0) and Cobalt (1) — instantly swaps solid/pass-through tiles, shifts enemy states, pulses lantern light, and morphs music harmony.
  - **Goal each level:** Collect the required **Shards** (unlocks the **Citadel Gate**) and reach the Gate to advance through **all 10 levels**.
  - **Hazards & Enemies:** Amber Spikes, Cobalt Rifts, patrolling **Pendulum/Wisp Sentinels** (solid/harmful only in their matching phase!), and in **Level 10**, the **Architect's Core** (phase-locked crystal boss requiring 3 phase-timed hits to shatter!).
- **10 Handcrafted Levels:**
  1. **01 — Awakening Hall:** gentle intro, teaches jumping & first Phase Shift.
  2. **02 — Split Gallery:** alternating Amber/Cobalt stepping bridges.
  3. **03 — Lantern Shaft:** vertical ascent swapping mid-jump!
  4. **04 — Whispering Spikes:** safe-phase spike traversal & timing.
  5. **05 — Brass Pendulum:** first patrolling Wisp Sentinels (phase through or dodge!).
  6. **06 — Echo Vaults:** multi-shard puzzle requiring backtracking across timelines.
  7. **07 — Fracture Run:** fast crumbling-rhythm bridge sprint.
  8. **08 — Twin Spires:** dual vertical towers joined by phase gates.
  9. **09 — Glass Gauntlet:** intense all-mechanics finale before the core.
  10. **10 — The Glass Core:** Boss arena! Architect's Core cycles Amber/Cobalt shields; hit all 3 phase crystals to shatter it and reach the ending!

## Memory & Mapper Layout (CNROM, Mapper 3, 32 KB PRG + 32 KB CHR)
- iNES header: PRG = 2 × 16 KB (32 KB), CHR = 4 × 8 KB (32 KB), Mapper 3, Vertical mirroring (or Horizontal; fixed 1-screen room layout per level = zero scroll glitches, rock-solid HUD on top 2 rows!).
- **Bus-conflict safety:** Use a 4-byte table `bank_tbl: .byte 0, 1, 2, 3` and write `sta bank_tbl, x` (`X = bank`).
- **Tile IDs (shared contract between `chr.py`, `levels.py`, and `main.s`):**
  - `$00`: Empty / Air (sky/bg)
  - `$01`: Always-Solid Block (bedrock/walls)
  - `$02`: Amber-Solid Block (solid in Phase 0, ghost outline in Phase 1)
  - `$03`: Cobalt-Solid Block (ghost outline in Phase 0, solid in Phase 1)
  - `$04`: Spike / Hazard (Amber-active in Phase 0, harmless/retracted in Phase 1 — or always-hazard in `$04` and Cobalt hazard in `$05`)
  - `$05`: Cobalt Spike / Rift (harmless in Phase 0, active in Phase 1)
  - `$06`: Shard (collectible crystal)
  - `$07`: Citadel Gate (exit — opens once all Shards in level are collected)
  - `$08`: Cracked Glass / Decorative Pillar (passable visual depth)
  - `$09`: Lantern Sconce (passable decorative light)
  - `$0A`: Boss Core / Phase Crystal (Level 10 hit target)
  - `$10–$1F`: HUD digits `0–9` and icons (heart, shard, phase gem, dash)
  - `$20–$5F`: Crisp uppercase font (`A–Z`, `:`, `-`, `!`, `.`, `,`) for title, story beats, HUD, and victory!
  - **Sprite tiles (`$80–$9F`):** KILN idle/run1/run2/jump/hurt (4-tile 16×16 meta-sprite!), floating lantern spark, Wisp Sentinel (2 frames), Shard sparkle, Core orb.
- **Room Grid:** `16 columns × 13 rows` of **16×16 pixel metatiles** (256×208 px playfield) below a **32 px HUD** (4 tile rows) — fits the entire 256×240 NES screen cleanly with crisp readability!
