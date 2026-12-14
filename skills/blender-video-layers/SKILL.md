---
name: blender-video-layers
description: 'Create any video layer with Blender driven by code — 3D shots, product hero shots, explainer inserts, animated charts, transparent overlays — rendered on the GPU (EEVEE or Cycles) with label anchors for 2D text in any editor (Remotion, After Effects, Premiere, ffmpeg). Built around dynamism: a hook on frame 1, something moving in every frame, camera energy (whip-in, push-in, orbit, crash zoom, handheld), beat-synced accents, variety across a series (new set, new effect, new emotional arc every video), plus an audit that measures motion and flags static stretches, weak hooks and slow cuts. Use when asked for 3D animation, Blender shots, "make it more dynamic/animated", Reels/Shorts/TikTok 3D, or a reusable motion layer.'
---

# Blender video layers

Make a video layer in Blender from a Python file: you write the scene and a `pose(t)` function, the runner keys every
frame, renders on the GPU and writes `anchors.json` (screen position of each label per frame). What the layer shows is up
to the project; this skill gives the runner, the motion vocabulary and the rules that keep it from looking static.

Requirements: Blender 4.2+ (tested on 5.2 LTS) on PATH as `blender`, ffmpeg, Python 3 with numpy and Pillow for the audits.

## Workflow

1. **Beat sheet first.** List the beats with times (from voice word timings, music beats or a fixed rhythm). Each beat gets
   one visible change: a cut, a pop, a punch-in, an impact. Write the hook for second 0 before anything else.
2. **Shot file.** Copy `examples/hero_pop.py`. Define `CONFIG` and `build(ctx) -> Shot`:
   - build geometry with the helpers in `scripts/layer.py` (`box`, `cylinder`, `sphere`, `torus`, `empty`, `material`,
     `import_model`, `studio`, `light`, `world`);
   - `pose(t)` sets every animated object for second `t` — a pure function of time, no state between frames;
   - `camera(cam, t)` moves the camera (or leave it static only if the subject moves a lot);
   - `Anchor(text, at(obj, local), style, start, end)` for every label the editor will draw. **No text inside the 3D.**
3. **Check frames:** `blender -b -P scripts/layer.py -- shot.py --frames 1,15,45,90` (~1 s per frame on EEVEE), then
   `python3 scripts/contact_sheet.py renders/shot/check` and look at the sheet.
4. **Render:** `blender -b -P scripts/layer.py -- shot.py` → frames, `preview.mp4`, `anchors.json`, `scene.blend`.
   Alpha layer for compositing: `--transparent` (+ `--set studio=none` or your own option) → `layer.mov` (ProRes 4444)
   and `layer.webm` (VP9 alpha). Draft at half size: `--draft`. Engine: `--engine eevee|cycles`.
5. **Audit before showing anyone:**
   - `python3 scripts/audit_motion.py final.mp4` — hook, static runs, cut rhythm (exit 1 if flagged). Use `--region` to
     measure only the 3D area when captions also move;
   - `python3 scripts/contact_sheet.py renders/shot --forbid 0-300 --forbid 1500-1920 --right 150` — labels out of the
     title/caption/UI bands of your platform.
6. Composite in your editor using the layer and the anchors (`references/compositing.md`).

## Dynamism rules (the part people notice)

Measured on real Reels: a version with 25% of frames moving and 2–4 s still stretches was called "static"; after these
rules it rose to 55%, with a first second at 3× the typical motion energy (it was barely above it). Details and recipes in `references/dynamism.md`.

1. **Frame 1 is already moving.** Start mid-action: falling object, burst, camera arriving (`whip`), character mid-gesture.
   Never a fade-in or a still establishing shot. Hook energy (first second) must beat the typical energy of the video.
2. **Nothing is ever still for more than ~0.8 s.** Inside a shot the camera keeps a constant-speed push-in or orbit
   (`push_in`, `orbit`) plus handheld `shake`; idle objects `breathe`; secondary elements orbit, float or spin.
3. **Every beat gets an accent** on the exact word or drum: `pop` with overshoot, `squash` on impacts, `crash_zoom`,
   `impulse_shake`, light flick. Use `Beats.at("word")` with STT word timings.
4. **Cut on every new idea**, average shot ≤ 3.5 s for short-form. Cuts are hard (`Shot(cuts=True)`), and each new shot
   arrives with a `whip` (camera 20–35% further away, settling in 0.5 s).
5. **Ease with intention:** `back`/`spring` for arrivals, `anticipate` before launches, `ease_in` for exits, `smooth` only for
   calm state changes. Linear only for constant drifts. Stagger groups by 60–120 ms (`stagger`).
6. **Physicality:** squash on landing, overshoot on pops, drag on paper/confetti (`drag_fall`), motion blur on (default).
7. **Depth:** shallow depth of field on inserts (f/2–2.8), foreground/background layers, low or high angles for the hook.
8. **Never the same video twice (series).** In a recurring series the audience notices the same set, the same effects and the
   same story beat before they notice the topic. Log each video's set, effects and emotional arc. The next one changes the
   set, reuses at most one effect and brings at least one thing never seen before (a set, an effect, a camera move). Check
   it with a script before publishing, not by memory. Characters need eyes and a mouth that moves with the voice: viewers
   bond with faces. See "Series variety" and "Faces that talk" in `references/dynamism.md`.

## Craft defaults

- Look: AgX "Medium High Contrast". Light tones wash out under AgX: pick accent colors one step more saturated than the
  brand swatch and check on a frame.
- Engine: EEVEE with ray tracing for scenes and characters (~0.5–0.8 s/frame at 1080×1920 on an RTX 4070); Cycles for
  glass, liquids and caustics (3–4 s/frame; 32–64 samples with denoise is usually enough).
- Never scale to exactly 0 (`pop` floors at 1e-4): a singular matrix breaks children and anchors.
- Keep objects in real-world sizes (meters); an insert prop is 0.1–0.6 m and the camera 1–4 m away.
- Anything animated that is not location/rotation/scale (light energy, node values) goes in `Shot.extras`.
- The runner rebuilds the scene from code every time: edits made by hand in the `.blend` are lost; move them to the shot file.

## Files

| File | What |
|---|---|
| `scripts/layer.py` | Runner + scene helpers (Blender) |
| `scripts/motion.py` | Easing, timing, camera energy, beat sync (pure Python, self-test: `python3 motion.py`) |
| `scripts/audit_motion.py` | Dynamism audit for any video (`--test` self-check) |
| `scripts/contact_sheet.py` | Contact sheet + label layout check (`--test` self-check) |
| `examples/hero_pop.py` | Hook, impact, anticipation, stagger, constant camera, second beat — passes the audit |
| `references/dynamism.md` | Hook patterns, camera vocabulary, rhythm, recipes |
| `references/compositing.md` | Using the layer and anchors in Remotion, After Effects/Premiere, ffmpeg |
| `references/pitfalls.md` | Problems seen in production and the fix |
