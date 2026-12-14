# Dynamism playbook

"It feels static" almost always means one of three things, and `scripts/audit_motion.py` measures all three:

| Symptom | Audit flag | Fix |
|---|---|---|
| Slow start | `weak hook` | Start mid-action (see hooks below) |
| Dead moments | `static a–b s` | Constant camera drift, secondary motion, idle breathing, or a cut |
| Long shots | `slow cutting` | One idea per shot, punch-ins between cuts |

Targets for short-form (Reels, Shorts, TikTok): first-second energy above the typical energy of the video, no still run
over 0.8 s, average shot 1.5–3.5 s, an accent on every stressed word or drum hit.

## Hooks for frame 1 (pick one, never a fade-in)

| Hook | Recipe |
|---|---|
| Drop-in | Hero falls into frame with `bounce`, lands with `squash` and `impulse_shake` on the camera |
| Burst | Confetti/particles already in the air at frame 1 (start the emitter at t = −0.25 s) |
| Whip arrival | Camera starts 30–40% further away and snaps in (`whip(t, 0, 0.35, 0.6)`) |
| Mid-gesture | Character already at the peak of a big pose (arms up, pointing at camera) |
| Reveal | Lid/door/cover opening with `anticipate`, content popping with `back` and `stagger` |
| Low angle | Camera below the subject (contra-plongée) with a wide lens (24–30 mm), slight orbit |
| Question + object | Title asks a question while the object that answers it slams into frame |

## Camera vocabulary (`scripts/motion.py`)

| Move | Function | When |
|---|---|---|
| Push-in | `push_in(t, a, b, 0.08–0.15)` | Every shot, constant speed: builds attention |
| Orbit | `orbit(t, a, b, 6–40°)` | Objects and inserts; parallax shows depth |
| Whip arrival | `whip(t, t_cut, 0.2–0.35, 0.5)` | Start of every new shot |
| Crash zoom | `lens * crash_zoom(t, t_beat, 0.12–0.35, 0.15–0.2)` | Key word, punchline, number |
| Handheld | `shake(t, 0.002–0.006)` added to position | Always on, subtle; doubles for dialogues |
| Impact kick | `impulse_shake(t, t_hit, 0.02–0.05)` | Landings, stamps, slams |
| Dolly zoom | `dolly_zoom(k, d, lens_a, lens_b)` | Realisation moment, tension |
| Rack focus | animate `dof.focus_distance` between two subjects | Shift attention without a cut |

Lenses: 22–30 mm for energy and context (wide, distortion adds speed), 40–55 mm neutral, 70–100 mm for close-ups and
compressed, calm frames. f/2–2.8 for inserts (background melts), f/5.6+ when two subjects must be sharp.

## Rhythm

- Cut points come from content: a new speaker, a new idea, a number. Cut 0.05–0.1 s **before** the word, so the image
  lands with the sound.
- Between cuts, a punch-in (`crash_zoom`) on the stressed word keeps energy without changing shots.
- Alternate shot sizes (wide → close → insert → wide). Two similar shots in a row read as a jump, not a cut.
- Accents: `accent(t, beats)` gives a 0..1 pulse on each beat for nods, scale pulses, light flicks.
- Silence is a beat too: a hard stop with a held pose works once per video, not more.

## Motion principles in code

| Principle | Function | Typical values |
|---|---|---|
| Overshoot (arrivals) | `back(k)` | duration 0.35–0.5 s |
| Spring (wobble then rest) | `spring(t, 2–3 Hz, 5–8)` | UI pops, landings |
| Anticipation | `anticipate(k)` | 0.15 s wind-up before the move |
| Squash and stretch | `squash(t, t_hit, 0.25, 0.2–0.3)` | impacts, keeps volume |
| Stagger | `stagger(i, start, 0.06–0.12)` | groups of items, letters of a word layer |
| Follow-through | child rotation lagging parent by 0.05–0.1 s | hair, papers, antennas |
| Secondary motion | parent empty rotating (`ring.rotation_euler.z = speed * t`) | while the main action rests |
| Idle life | `breathe(t, 0.01–0.03, 2–4 s)` | everything that would otherwise be still |
| Drag | `drag_fall(t, v0)` | paper, confetti, leaves |

## Insert recipes (turn an idea into an object)

| Idea in the script | Object | Accent word |
|---|---|---|
| A percentage / fine / price | Two bars: total and the fraction rising with `back` | the number |
| A deadline / years / steps | Timeline rail: blocks popping in sequence, lock or flag at the end | the count |
| A rule broken / approved | Document sliding in, stamp falling with `anticipate` + `squash`, mark left behind | the verb |
| "What's inside" | Exploded view: layers separating one per word | each part's name |
| A comparison | Two objects on a seesaw or two pedestals rising to different heights | "versus" / the winner |
| A promise / result | Hero object rotating on a pedestal, rim light, parts popping with labels | the product name |

Labels for these come from `Anchor`s and are drawn by the editor, short (≤ 3 words), anchored on the object surface.

## Series variety (rule 8)

What made a daily series feel repetitive in practice: same room, same two inserts, same story shape, every day. The fix
is mechanical, because memory fails under a daily schedule:

1. **Log a signature per video:** set name, effect names, emotional arc, hero camera move. Keep it in the shot/plan file,
   so a script can read it.
2. **Gate before publishing:** reject when the set repeats one of the last 2 videos, when more than 1 effect repeats the
   previous video, or when nothing in the video is new (no set or effect ever used before).
3. **Make sets swappable:** keep the same blocking (character marks, a work surface at a fixed height, a free zone for
   inserts), so every camera plan and effect works in every set. A new set is then just environment, light, weather
   and time of day: kitchen at night with rain on the glass, school cafeteria with bunting, public office with a big
   clock, street market, delivery van at dawn.
4. **Rotate emotional arcs:** fear of losing what you built, the sleepless night, the first win, family pride, the
   delivery that matters to someone, the comeback after a mistake. The fact or tip is the key that resolves the story,
   not the story itself.

## Faces that talk

Simple faces read well even on clay characters: eye whites + dark iris + a tiny emissive catchlight, eyebrows, nose,
cheeks, and a mouth made of a center segment plus two corner pivots (rotate the corners up to smile, down to frown) and a
dark ellipse that opens below it. Animate only transforms (location, rotation, scale), so a per-frame keyframe loop
catches everything. Blink by scaling the eye group vertically to ~6% for ~0.15 s every 2–4 s (random, sometimes
double). Drive the mouth with the real voice:

```python
def envelope(path, per_second=100):  # loudness 0..1 every 10 ms
    import subprocess, numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32)
    n = 8000 // per_second
    rms = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1))
    return np.clip(rms / (np.percentile(rms, 95) + 1e-6), 0, 1.2)

# mouth open at video time t, for a line whose audio starts at `start` and plays at `rate`x:
# v = env[int((t - start) * rate * 100)]; open = clamp((v - 0.1) / 0.65)
```

Map emotions to a few numbers (brow height, brow tilt, eye openness, mouth curve, mouth open at rest) and blend them with
the same transition as the body pose.
