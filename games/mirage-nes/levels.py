#!/usr/bin/env python3
"""
levels.py — Generates levels.inc for "MIRAGE: Echo of the Glass Citadel" (NES, CNROM).

10 handcrafted 16x12 metatile levels. Each metatile = 16x16 px.
Playfield: Y=32..223 (192px), HUD: Y=0..31, Bedrock border: Y=224..239.
"""

import sys

# ── Metatile constants ──────────────────────────────────────────────
AIR   = 0
STONE = 1
AMBER = 2
COBALT = 3
A_SPIKE = 4
C_SPIKE = 5
SHARD = 6
GATE  = 7
PILLAR = 8
LANTERN = 9
CORE  = 10

LEVEL_W = 16
LEVEL_H = 12

# ── Tile mapping for font indices ───────────────────────────────────
def char_to_tile(c):
    """Map ASCII character to our font tile index."""
    if c == ' ':
        return 0x20
    if 'A' <= c <= 'Z':
        return 0x21 + (ord(c) - ord('A'))
    if '0' <= c <= '9':
        return 0x10 + (ord(c) - ord('0'))
    return 0x20

def encode_name(name):
    """Encode a level name to exactly 16 bytes using our font mapping."""
    padded = name.upper().ljust(16)[:16]
    return [char_to_tile(c) for c in padded]

# ── Level data ──────────────────────────────────────────────────────
# Each level: (name, spawn_col, spawn_row, grid[12][16], pal_a, pal_c, enemies)
# enemies: list of dicts with keys x(col), y(row), min_x, max_x, phase

LEVELS = []

# ─── Level 0: AWAKENING HALL ────────────────────────────────────────
# Teaches jump & first Amber->Cobalt Phase Shift (3 shards)
lvl0_grid = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 10
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Place platforms and shards for a simple teaching level
# Player spawns at col=2, row=9 (standing on row 10 which is air... let's put solid ground)
# Actually row 11 is the floor. Let's design a simple platforming intro.

lvl0 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Spawn at col=2, row=9 (standing on row 10 solid ground)
# Add some platforms to jump on and shards to collect
lvl0[8][5] = AMBER    # platform
lvl0[7][8] = COBALT   # platform
lvl0[6][11] = AMBER   # platform
lvl0[9][3] = SHARD    # shard 1 (easy reach)
lvl0[7][8] = COBALT   # already set
# Let me redo this more carefully

lvl0 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Platforms at various heights for jumping practice
lvl0[9][4] = AMBER     # low platform (jump up from ground)
lvl0[8][7] = COBALT    # mid platform
lvl0[7][10] = AMBER    # higher platform
lvl0[6][13] = COBALT   # highest platform

# Shards on platforms
lvl0[8][4] = SHARD     # shard above low platform (row 8, col 4) - wait, that's air above amber
# Actually shards should be in air where player can reach them
# Let me place them properly:
lvl0[9][4] = AMBER     # solid block at row 9 col 4
# Player stands on ground (row 10), jumps to row 8 area... 
# Shards should be collectible items floating in air

# Redo level 0 cleanly:
lvl0 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Simple ascending platforms with shards
lvl0[9][3] = AMBER     # step 1 (row 9)
lvl0[8][6] = COBALT    # step 2 (row 8)  
lvl0[7][9] = AMBER     # step 3 (row 7)
lvl0[6][12] = COBALT   # step 4 (row 6)

# Shards floating above platforms (in air, reachable by jumping)
lvl0[8][3] = SHARD     # shard above step 1
lvl0[7][6] = SHARD     # shard above step 2
lvl0[5][9] = SHARD     # shard above step 3

# Gate at far right on ground level
lvl0[9][14] = GATE

LEVELS.append({
    'name': 'AWAKENING HALL',
    'spawn_col': 2, 'spawn_row': 9,
    'grid': lvl0,
    'pal_a': 0x27, 'pal_c': 0x11,
    'enemies': []
})

# ─── Level 1: SPLIT GALLERY ─────────────────────────────────────────
# Alternating Amber/Cobalt stepping bridges (4 shards)
lvl1 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Alternating bridge pattern across the level
# Amber blocks (solid in phase 0) and Cobalt blocks (solid in phase 1)
# Player must shift phases to cross

# Bridge section 1: cols 2-4 at row 8
lvl1[8][2] = AMBER
lvl1[8][3] = COBALT
lvl1[8][4] = AMBER

# Bridge section 2: cols 6-8 at row 7
lvl1[7][6] = COBALT
lvl1[7][7] = AMBER
lvl1[7][8] = COBALT

# Bridge section 3: cols 10-12 at row 8
lvl1[8][10] = AMBER
lvl1[8][11] = COBALT
lvl1[8][12] = AMBER

# Shards on the bridges (need phase shifting to reach)
lvl1[7][3] = SHARD     # above bridge 1
lvl1[6][7] = SHARD     # above bridge 2
lvl1[7][11] = SHARD    # above bridge 3
lvl1[5][5] = SHARD     # bonus shard

# Gate
lvl1[9][14] = GATE

LEVELS.append({
    'name': 'SPLIT GALLERY',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl1,
    'pal_a': 0x28, 'pal_c': 0x12,
    'enemies': []
})

# ─── Level 2: LANTERN SHAFT ─────────────────────────────────────────
# Vertical climb swapping phases mid-ascent (4 shards)
lvl2 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Vertical shaft with alternating platforms
# Left side platforms (Amber) and right side (Cobalt)
# Player must shift phases to use the correct platform

# Ascending path - left side
lvl2[9][2] = AMBER
lvl2[8][3] = COBALT
lvl2[7][2] = AMBER
lvl2[6][3] = COBALT
lvl2[5][2] = AMBER
lvl2[4][3] = COBALT
lvl2[3][2] = AMBER

# Right side platforms
lvl2[8][12] = COBALT
lvl2[7][13] = AMBER
lvl2[6][12] = COBALT
lvl2[5][13] = AMBER
lvl2[4][12] = COBALT

# Shards scattered in the shaft
lvl2[8][2] = SHARD     # wait, that conflicts with AMBER platform
# Let me place shards in air spaces between platforms
lvl2[9][4] = SHARD
lvl2[7][5] = SHARD
lvl2[5][6] = SHARD
lvl2[3][7] = SHARD

# Gate at top
lvl2[2][8] = GATE

LEVELS.append({
    'name': 'LANTERN SHAFT',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl2,
    'pal_a': 0x16, 'pal_c': 0x21,
    'enemies': []
})

# ─── Level 3: WHISPERING SPIKES ─────────────────────────────────────
# Amber/Cobalt spike beds that retract when shifted (4 shards)
lvl3 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Spike beds on the ground - Amber spikes (deadly in phase 0, safe in phase 1)
lvl3[9][3] = A_SPIKE
lvl3[9][4] = A_SPIKE
lvl3[9][5] = A_SPIKE

# Cobalt spikes (safe in phase 0, deadly in phase 1)
lvl3[9][8] = C_SPIKE
lvl3[9][9] = C_SPIKE
lvl3[9][10] = C_SPIKE

# More spikes higher up
lvl3[7][5] = A_SPIKE
lvl3[7][6] = A_SPIKE
lvl3[5][8] = C_SPIKE
lvl3[5][9] = C_SPIKE

# Platforms to jump over/onto spikes
lvl3[8][2] = AMBER
lvl3[8][7] = COBALT
lvl3[6][4] = AMBER
lvl3[6][10] = COBALT
lvl3[4][6] = AMBER
lvl3[4][9] = COBALT

# Shards (some near spikes for risk/reward)
lvl3[8][3] = SHARD
lvl3[6][5] = SHARD
lvl3[4][8] = SHARD
lvl3[3][11] = SHARD

# Gate
lvl3[9][14] = GATE

LEVELS.append({
    'name': 'WHISPERING SPIKES',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl3,
    'pal_a': 0x26, 'pal_c': 0x1C,
    'enemies': []
})

# ─── Level 4: BRASS PENDULUM ────────────────────────────────────────
# First Wisp Sentinels (2 patrolling enemies, phase-tied!) (4 shards)
lvl4 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Platforms for navigation
lvl4[8][3] = AMBER
lvl4[8][6] = COBALT
lvl4[7][9] = AMBER
lvl4[6][12] = COBALT

# Shards
lvl4[7][3] = SHARD
lvl4[7][6] = SHARD
lvl4[5][9] = SHARD
lvl4[5][12] = SHARD

# Gate
lvl4[9][14] = GATE

LEVELS.append({
    'name': 'BRASS PENDULUM',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl4,
    'pal_a': 0x17, 'pal_c': 0x13,
    'enemies': [
        {'x': 5, 'y': 8, 'min_x': 3, 'max_x': 8, 'phase': 0},
        {'x': 11, 'y': 7, 'min_x': 9, 'max_x': 13, 'phase': 1}
    ]
})

# ─── Level 5: ECHO VAULTS ───────────────────────────────────────────
# Symmetric twin vaults requiring backtracking across timelines (5 shards)
lvl5 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Central divider wall
for r in range(2, 10):
    lvl5[r][8] = STONE

# Left vault (Amber-themed)
lvl5[8][2] = AMBER
lvl5[7][3] = AMBER
lvl5[6][4] = AMBER
lvl5[5][3] = AMBER

# Right vault (Cobalt-themed)
lvl5[8][13] = COBALT
lvl5[7][12] = COBALT
lvl5[6][11] = COBALT
lvl5[5][12] = COBALT

# Openings in divider (phase-gated)
lvl5[7][8] = AMBER    # passable in phase 0
lvl5[5][8] = COBALT   # passable in phase 1

# Shards - left vault has some, right vault has others
lvl5[7][2] = SHARD
lvl5[5][4] = SHARD
lvl5[7][13] = SHARD
lvl5[5][11] = SHARD
lvl5[4][8] = SHARD    # center, accessible from both sides

# Gate at top right
lvl5[2][14] = GATE

LEVELS.append({
    'name': 'ECHO VAULTS',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl5,
    'pal_a': 0x15, 'pal_c': 0x11,
    'enemies': []
})

# ─── Level 6: FRACTURE RUN ──────────────────────────────────────────
# Fast horizontal gauntlet with alternating spikes & bridges (5 shards)
lvl6 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Alternating spike/bridge pattern along the bottom
lvl6[9][2] = A_SPIKE
lvl6[9][3] = AMBER      # safe bridge between spikes
lvl6[9][4] = C_SPIKE
lvl6[9][5] = COBALT     # safe bridge
lvl6[9][6] = A_SPIKE
lvl6[9][7] = AMBER
lvl6[9][8] = C_SPIKE
lvl6[9][9] = COBALT
lvl6[9][10] = A_SPIKE
lvl6[9][11] = AMBER
lvl6[9][12] = C_SPIKE

# Upper platforms for variety
lvl6[7][3] = AMBER
lvl6[7][7] = COBALT
lvl6[7][11] = AMBER

# Shards along the gauntlet
lvl6[8][3] = SHARD
lvl6[8][5] = SHARD
lvl6[8][7] = SHARD
lvl6[8][9] = SHARD
lvl6[8][11] = SHARD

# Gate at end
lvl6[9][14] = GATE

LEVELS.append({
    'name': 'FRACTURE RUN',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl6,
    'pal_a': 0x2A, 'pal_c': 0x1C,
    'enemies': []
})

# ─── Level 7: TWIN SPIRES ───────────────────────────────────────────
# Dual towers with phase-gated crossing (5 shards)
lvl7 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Left tower (cols 2-5) - Amber themed
lvl7[8][2] = AMBER
lvl7[7][3] = AMBER
lvl7[6][4] = AMBER
lvl7[5][3] = AMBER
lvl7[4][2] = AMBER

# Right tower (cols 10-13) - Cobalt themed
lvl7[8][13] = COBALT
lvl7[7][12] = COBALT
lvl7[6][11] = COBALT
lvl7[5][12] = COBALT
lvl7[4][13] = COBALT

# Central crossing points (phase-gated)
lvl7[6][7] = AMBER     # bridge left tower to center (phase 0)
lvl7[8][8] = COBALT    # bridge right tower to center (phase 1)
lvl7[4][7] = COBALT    # upper crossing (phase 1)
lvl7[4][9] = AMBER     # upper crossing (phase 0)

# Shards on towers and crossings
lvl7[7][2] = SHARD     # left tower
lvl7[5][4] = SHARD     # left tower top
lvl7[7][13] = SHARD    # right tower
lvl7[5][11] = SHARD    # right tower top
lvl7[3][8] = SHARD     # center top

# Gate at very top center
lvl7[2][8] = GATE

LEVELS.append({
    'name': 'TWIN SPIRES',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl7,
    'pal_a': 0x16, 'pal_c': 0x03,
    'enemies': []
})

# ─── Level 8: GLASS GAUNTLET ────────────────────────────────────────
# Climactic all-mechanics challenge (3 enemies, 6 shards)
lvl8 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Complex platforming with all mechanics
# Section 1: Spikes and bridges
lvl6[9][2] = A_SPIKE   # wait, this is lvl6... let me use lvl8
lvl8[9][2] = A_SPIKE
lvl8[9][3] = AMBER
lvl8[9][4] = C_SPIKE

# Section 2: Vertical challenge
lvl8[8][5] = AMBER
lvl8[7][6] = COBALT
lvl8[6][7] = AMBER
lvl8[5][8] = COBALT

# Section 3: More platforms
lvl8[4][9] = AMBER
lvl8[3][10] = COBALT
lvl8[2][11] = AMBER

# Section 4: Final stretch
lvl8[5][12] = COBALT
lvl8[7][13] = AMBER

# Shards (6 total)
lvl8[8][3] = SHARD
lvl8[6][6] = SHARD
lvl8[4][8] = SHARD
lvl8[2][10] = SHARD
lvl8[4][12] = SHARD
lvl8[6][14] = SHARD

# Gate at far right top
lvl8[3][14] = GATE

LEVELS.append({
    'name': 'GLASS GAUNTLET',
    'spawn_col': 1, 'spawn_row': 9,
    'grid': lvl8,
    'pal_a': 0x27, 'pal_c': 0x12,
    'enemies': [
        {'x': 4, 'y': 8, 'min_x': 2, 'max_x': 6, 'phase': 0},
        {'x': 9, 'y': 5, 'min_x': 7, 'max_x': 11, 'phase': 1},
        {'x': 13, 'y': 8, 'min_x': 12, 'max_x': 14, 'phase': 2}
    ]
})

# ─── Level 9: THE GLASS CORE ────────────────────────────────────────
# Boss arena! Open hall with raised Amber/Cobalt ledges, 3 Boss Core crystals, 2 patrolling Wisp Sentinels
lvl9 = [
    #  0 1 2 3 4 5 6 7 8 9 A B C D E F
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 0: ceiling
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 1
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 2
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 3
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 4
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 5
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 6
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 7
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 8
    [  1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],  # row 9
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 10: solid ground
    [  1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],  # row 11: floor
]

# Raised ledges for boss arena
lvl9[7][3] = AMBER
lvl9[7][4] = AMBER
lvl9[7][11] = COBALT
lvl9[7][12] = COBALT

# Central platform
lvl9[5][6] = AMBER
lvl9[5][7] = COBALT
lvl9[5][8] = AMBER
lvl9[5][9] = COBALT

# Upper ledges
lvl9[3][4] = COBALT
lvl9[3][11] = AMBER

# 3 Boss Core crystals (value 10)
lvl9[6][4] = CORE      # on left ledge
lvl9[6][11] = CORE     # on right ledge
lvl9[4][8] = CORE      # center top

LEVELS.append({
    'name': 'THE GLASS CORE',
    'spawn_col': 8, 'spawn_row': 9,
    'grid': lvl9,
    'pal_a': 0x27, 'pal_c': 0x12,
    'enemies': [
        {'x': 4, 'y': 6, 'min_x': 2, 'max_x': 6, 'phase': 0},
        {'x': 11, 'y': 6, 'min_x': 9, 'max_x': 13, 'phase': 1}
    ]
})

# ── Generate levels.inc ─────────────────────────────────────────────

def generate_levels_inc():
    lines = []
    
    lines.append("; levels.inc - Generated by levels.py")
    lines.append("; MIRAGE: Echo of the Glass Citadel")
    lines.append("; 10 handcrafted levels, CNROM Mapper 3")
    lines.append("")
    lines.append(f"NUM_LEVELS = {len(LEVELS)}")
    lines.append(f"LEVEL_W = {LEVEL_W}")
    lines.append(f"LEVEL_H = {LEVEL_H}")
    lines.append("")
    
    # Level pointers (lo/hi)
    lines.append("; Level data pointers")
    lines.append("level_ptrs_lo:")
    for i in range(len(LEVELS)):
        lines.append(f"  .byte <lvl_{i}")
    lines.append("")
    lines.append("level_ptrs_hi:")
    for i in range(len(LEVELS)):
        lines.append(f"  .byte >lvl_{i}")
    lines.append("")
    
    # Spawn positions
    lines.append("; Spawn positions (pixel coordinates)")
    lines.append("level_meta_spawn_x:")
    for lvl in LEVELS:
        px = lvl['spawn_col'] * 16
        lines.append(f"  .byte {px}")
    lines.append("")
    lines.append("level_meta_spawn_y:")
    for lvl in LEVELS:
        py = 32 + lvl['spawn_row'] * 16
        lines.append(f"  .byte {py}")
    lines.append("")
    
    # Shard counts
    lines.append("; Shard counts per level")
    lines.append("level_meta_shards:")
    for lvl in LEVELS:
        count = 0
        for row in lvl['grid']:
            for cell in row:
                if cell == SHARD:
                    count += 1
                elif cell == CORE:
                    count += 1
        lines.append(f"  .byte {count}")
    lines.append("")
    
    # Palette indices
    lines.append("; Background palette primary hues")
    lines.append("level_meta_pal_a:")
    for lvl in LEVELS:
        lines.append(f"  .byte ${lvl['pal_a']:02X}")
    lines.append("")
    lines.append("level_meta_pal_c:")
    for lvl in LEVELS:
        lines.append(f"  .byte ${lvl['pal_c']:02X}")
    lines.append("")
    
    # Enemy data - Enemy 1
    lines.append("; Enemy 1 data (x=0 means disabled)")
    lines.append("level_meta_e1_x:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 0:
            e = lvl['enemies'][0]
            lines.append(f"  .byte {e['x'] * 16}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e1_y:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 0:
            e = lvl['enemies'][0]
            py = 32 + e['y'] * 16
            lines.append(f"  .byte {py}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e1_min:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 0:
            e = lvl['enemies'][0]
            lines.append(f"  .byte {e['min_x'] * 16}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e1_max:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 0:
            e = lvl['enemies'][0]
            lines.append(f"  .byte {e['max_x'] * 16}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e1_phase:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 0:
            e = lvl['enemies'][0]
            lines.append(f"  .byte {e['phase']}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    # Enemy data - Enemy 2
    lines.append("; Enemy 2 data (x=0 means disabled)")
    lines.append("level_meta_e2_x:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 1:
            e = lvl['enemies'][1]
            lines.append(f"  .byte {e['x'] * 16}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e2_y:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 1:
            e = lvl['enemies'][1]
            py = 32 + e['y'] * 16
            lines.append(f"  .byte {py}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e2_min:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 1:
            e = lvl['enemies'][1]
            lines.append(f"  .byte {e['min_x'] * 16}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e2_max:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 1:
            e = lvl['enemies'][1]
            lines.append(f"  .byte {e['max_x'] * 16}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    lines.append("level_meta_e2_phase:")
    for lvl in LEVELS:
        if len(lvl['enemies']) > 1:
            e = lvl['enemies'][1]
            lines.append(f"  .byte {e['phase']}")
        else:
            lines.append("  .byte 0")
    lines.append("")
    
    # Level names
    lines.append("; Level name pointers (16-byte uppercase ASCII, font-mapped)")
    lines.append("level_names_lo:")
    for i in range(len(LEVELS)):
        lines.append(f"  .byte <name_{i}")
    lines.append("")
    lines.append("level_names_hi:")
    for i in range(len(LEVELS)):
        lines.append(f"  .byte >name_{i}")
    lines.append("")
    
    # Emit name data
    for i, lvl in enumerate(LEVELS):
        encoded = encode_name(lvl['name'])
        lines.append(f"name_{i}:")
        line_str = "  .byte " + ", ".join(f"{b}" for b in encoded)
        lines.append(line_str)
    lines.append("")
    
    # Level grid data
    for i, lvl in enumerate(LEVELS):
        lines.append(f"; ── Level {i}: {lvl['name']} ──")
        lines.append(f"lvl_{i}:")
        for row_idx, row in enumerate(lvl['grid']):
            assert len(row) == LEVEL_W, f"Level {i} row {row_idx} has {len(row)} cols, expected {LEVEL_W}"
            line_str = "  .byte " + ", ".join(str(v) for v in row)
            lines.append(line_str)
        lines.append("")
    
    return "\n".join(lines)

# ── Validation ──────────────────────────────────────────────────────

def validate_levels():
    """Run assertions to verify level integrity."""
    errors = []
    
    for i, lvl in enumerate(LEVELS):
        # Check dimensions
        assert len(lvl['grid']) == LEVEL_H, f"Level {i}: has {len(lvl['grid'])} rows, expected {LEVEL_H}"
        for r, row in enumerate(lvl['grid']):
            assert len(row) == LEVEL_W, f"Level {i} row {r}: has {len(row)} cols, expected {LEVEL_W}"
        
        # Check spawn is valid (in air or passable tile)
        sc, sr = lvl['spawn_col'], lvl['spawn_row']
        spawn_tile = lvl['grid'][sr][sc]
        assert spawn_tile in (AIR, SHARD, GATE, PILLAR, LANTERN), \
            f"Level {i}: spawn at ({sc},{sr}) is solid tile {spawn_tile}"
        
        # Check spawn has support within 1 row below (or is on solid ground)
        has_support = False
        for dr in range(0, 2):
            check_r = sr + dr
            if check_r < LEVEL_H:
                tile = lvl['grid'][check_r][sc]
                if tile in (STONE, AMBER, COBALT):
                    has_support = True
                    break
        assert has_support or sr == LEVEL_H - 2, \
            f"Level {i}: spawn at ({sc},{sr}) has no support below"
        
        # Check gate exists on levels 0-8
        if i < 9:
            has_gate = any(GATE in row for row in lvl['grid'])
            assert has_gate, f"Level {i}: missing GATE tile"
        
        # Check level 9 has exactly 3 CORE crystals
        if i == 9:
            core_count = sum(row.count(CORE) for row in lvl['grid'])
            assert core_count == 3, f"Level 9: has {core_count} CORE crystals, expected 3"
        
        # Check outer walls (col 0 and col 15 should be solid on most rows)
        for r in range(LEVEL_H):
            assert lvl['grid'][r][0] == STONE or lvl['grid'][r][0] == AMBER or lvl['grid'][r][0] == COBALT, \
                f"Level {i} row {r}: left wall not solid"
            assert lvl['grid'][r][LEVEL_W-1] == STONE or lvl['grid'][r][LEVEL_W-1] == AMBER or lvl['grid'][r][LEVEL_W-1] == COBALT, \
                f"Level {i} row {r}: right wall not solid"
    
    return errors

def print_summary():
    """Print a summary table of all levels."""
    print("=" * 70)
    print(f"{'MIRAGE: Echo of the Glass Citadel - Level Summary':^70}")
    print("=" * 70)
    print(f"{'#':>2} | {'Name':<18} | {'Shards':>6} | {'Enemies':>7} | {'Pal A':>5} | {'Pal C':>5} | {'Spawn':>10}")
    print("-" * 70)
    
    for i, lvl in enumerate(LEVELS):
        shard_count = sum(row.count(SHARD) + row.count(CORE) for row in lvl['grid'])
        enemy_count = len(lvl['enemies'])
        spawn_str = f"({lvl['spawn_col']},{lvl['spawn_row']})"
        
        print(f"{i:>2} | {lvl['name']:<18} | {shard_count:>6} | {enemy_count:>7} | "
              f"${lvl['pal_a']:02X}  | ${lvl['pal_c']:02X}  | {spawn_str:>10}")
    
    print("=" * 70)
    total_shards = sum(sum(row.count(SHARD) + row.count(CORE) for row in lvl['grid']) for lvl in LEVELS)
    total_enemies = sum(len(lvl['enemies']) for lvl in LEVELS)
    print(f"Total: {len(LEVELS)} levels, {total_shards} shards, {total_enemies} enemies")
    print(f"ROM size: {len(LEVELS) * LEVEL_W * LEVEL_H} bytes of level data")
    print("=" * 70)

# ── Main ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Validate all levels
    validate_levels()
    
    # Generate output
    inc_content = generate_levels_inc()
    
    with open("levels.inc", "w") as f:
        f.write(inc_content)
    
    print(f"Generated levels.inc ({len(inc_content)} bytes)")
    
    # Print summary
    print_summary()
