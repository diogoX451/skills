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

Stickers on a sphere read as cheap. This is what works on clay characters:

- **Eyes:** an eyeball sunk ~40% into the head, with an iris and a pupil as spherical caps on its surface and a tiny
  emissive catchlight. **Aim both irises at one focus point ~1 m in front of the face:** eyes oriented by the
  skin normal of a round head diverge ~20° each and read as cross-eyed. Add **eyelids as skin-colored hemispherical caps** (slightly bigger radius, with solidify) that
  rotate around the eyeball center. Rotation about the side axis sets the lid height: front edge height = −sin(angle).
  Rotation about the front axis tilts it (sad: inner corner up; angry: inner corner down). Blink = upper lid down to
  −0.97 for ~0.15 s every 2–4 s; smile = lower lid up. Add a lash tube along the upper-lid rim.
- **Mouth:** one grid mesh whose rows are bands: lower lip, tongue, dark interior, upper teeth, upper lip. Teeth and
  tongue are fractions of the opening, so they never poke outside. Project every vertex onto the head surface, give
  the lips a small outward bump and sink their outer edge below the skin, so they blend in. Make **one shape key per
  mouth shape** plus a "smile" key with slider_min −1. Keyframe the key values every frame next to the transforms.
- **Lip sync:** [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync) (MIT, offline, ~0.2 s per second of
  audio) turns a wav into timed mouth shapes A–H/X. Its `-r phonetic` recognizer works for any language. Cross-fade
  each new shape in ~70 ms of audio time. If the voice plays sped up, map video time t to audio time (t − start) × rate.

```bash
rhubarb -q -r phonetic -f json -o line.json line.wav   # {"mouthCues": [{"start": 0.12, "end": 0.18, "value": "C"}, ...]}
```

- **Tunable:** keep every size, color, emotion and mouth shape in one JSON file. Render a contact sheet that shows
  every emotion and mouth shape close up in one image (one frame per item, tiled), and tune by looking at it. Emotions
  are a few numbers (brow height and tilt, lid openness, lower-lid raise, mouth curve, mouth open at rest) blended with
  the same transition as the body pose.
- **Fallback:** without Rhubarb, drive mouth openness from the loudness envelope (RMS every 10 ms, normalized by its 95th percentile).
