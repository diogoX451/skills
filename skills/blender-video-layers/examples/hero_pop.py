"""Example shot: a hero object that is already moving on frame 1 (hook), lands with squash and a camera kick,
opens with anticipation, and pops three parts out in a stagger while the camera never stops (push-in, orbit, handheld).

  blender -b -P scripts/layer.py -- examples/hero_pop.py --frames 1,12,40,70      # quick check
  blender -b -P scripts/layer.py -- examples/hero_pop.py                          # full render
  blender -b -P scripts/layer.py -- examples/hero_pop.py --transparent --set studio=none   # alpha layer
"""
import math
import random

from mathutils import Matrix, Vector

from layer import Anchor, Shot, at, box, empty, look_at, material, sphere, studio
from motion import (accent, anticipate, back, bounce, breathe, crash_zoom, ease_out, impulse_shake, orbit, pop, push_in,
                    shake, squash, stagger, whip, window)

CONFIG = {"seconds": 3.5, "size": [1080, 1920], "fps": 30, "engine": "eevee"}

PALETTE = {"main": "#0E5F66", "accent": "#E9A23B", "soft": "#D6ECEC", "alert": "#C93B3B", "paper": "#FBF7EF"}
T_LAND, T_OPEN, T_PARTS, T_PUNCH, T_BEAT2 = 0.32, 1.05, 1.35, 1.35, 2.5


def build(ctx):
    studio(ctx.opts.get("studio", "light"), backdrop="#F4F1EA", accent=PALETTE["soft"], target=(0, 0, 0.5))

    hero = empty("hero")
    box("body", (0.7, 0.7, 0.5), material("main", PALETTE["main"], rough=0.55), base=True, bevel=0.05, parent=hero)
    lid = empty("lid", (0, 0, 0.5), hero)
    box("lid_mesh", (0.76, 0.76, 0.1), material("accent", PALETTE["accent"], rough=0.5), base=True, bevel=0.03, parent=lid)

    ring = empty("ring", (0, 0, 0), hero)  # parts orbit the hero: secondary motion while the main action rests
    parts = []
    for i, color in enumerate((PALETTE["accent"], PALETTE["alert"], PALETTE["paper"])):
        p = empty(f"part{i}", (0, 0, 0.35), ring)
        sphere(f"part{i}_mesh", 0.13, material(f"part{i}", color, rough=0.45), parent=p)
        parts.append(p)
    targets = [Vector((-0.55, -0.1, 1.05)), Vector((0.0, -0.15, 1.35)), Vector((0.55, -0.1, 1.05))]

    rnd = random.Random(4)  # burst of bits on landing: motion everywhere on the first beat
    bits = []
    for i in range(40):
        b = box(f"bit{i}", (0.05, 0.03, 0.004), material(f"bit{i % 4}", list(PALETTE.values())[i % 4], rough=0.5), bevel=0)
        a, v = rnd.uniform(0, 2 * math.pi), rnd.uniform(1.2, 2.4)
        bits.append((b, Vector((math.cos(a) * v, math.sin(a) * v * 0.6, rnd.uniform(1.5, 3.0))), rnd.uniform(-12, 12)))

    def pose(t):
        # 1. hook: falling from above on frame 1, bounce on landing
        drop = 1 - bounce(t / T_LAND) if t < T_LAND * 2.2 else 0.0
        hero.location = (0, 0, 1.6 * max(0.0, drop if t < T_LAND else 0.08 * drop))
        xy, z = squash(t, T_LAND, 0.25, 0.28)
        hero.scale = (xy * (1 + breathe(t, 0.01)), xy * (1 + breathe(t, 0.01)), z)
        hero.rotation_euler.z = 0.6 * (1 - ease_out(t / 1.2)) + 0.15 * math.sin(t * 0.8)
        # 2. lid: wind-up (anticipation) then flies up and tilts away
        k = anticipate(window(t, T_OPEN - 0.15, T_OPEN + 0.35, lambda x: x))
        lid.location.z = 0.5 + 0.9 * k
        lid.rotation_euler.x = -0.9 * max(0.0, k)
        lid.scale = (pop(t, -1, out_at=T_OPEN + 0.5),) * 3
        # 3. parts: staggered pop out with overshoot, then orbit and float; second beat at T_BEAT2 pulses them
        ring.rotation_euler.z = 1.1 * max(0.0, t - T_PARTS) ** 1.2
        pulse = 1 + 0.35 * accent(t, [stagger(i, T_BEAT2, 0.06) for i in range(3)], 0.09)
        for i, p in enumerate(parts):
            t0 = stagger(i, T_PARTS, 0.09)
            k = back((t - t0) / 0.5) if t >= t0 else 0.0
            p.location = Vector((0, 0, 0.35)).lerp(targets[i], k) + Vector((0, 0, breathe(t, 0.06, 1.4, i)))
            p.scale = (pop(t, t0, 0.4) * pulse,) * 3
        # 4. bits: burst at landing with drag, rest on the floor
        for b, v, spin in bits:
            dt = t - T_LAND
            if dt <= 0:
                b.scale = (1e-4,) * 3
                continue
            e = (1 - math.exp(-3.0 * dt)) / 3.0
            z = 0.2 + (v.z + 1.0) * e - dt
            b.location = (v.x * e, v.y * e, max(0.002, z))
            b.rotation_euler = (spin * dt, spin * 0.7 * dt, spin * 0.3 * dt) if z > 0.002 else (0, 0, spin)
            b.scale = (1, 1, 1)

    target = Vector((0, 0, 0.75))

    def camera(cam, t):
        arm = Vector((1.3, -3.6, 1.15)) * whip(t, 0.0, 0.35, 0.6) * push_in(t, 0, ctx.seconds, 0.12)
        arm.rotate(Matrix.Rotation(orbit(t, 0, ctx.seconds, 40), 3, "Z"))
        kick = impulse_shake(t, T_LAND, 0.05) + impulse_shake(t, T_BEAT2, 0.025)
        cam.location = target + arm + Vector(shake(t, 0.006)) + Vector((0, 0, kick))
        look_at(cam, target + Vector((0, 0, kick * 0.5)))
        cam.data.lens = 40 * crash_zoom(t, T_PUNCH, 0.18, 0.2) * crash_zoom(t, T_BEAT2, 0.12, 0.15)
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = (cam.location - target).length
        cam.data.dof.aperture_fstop = 2.8

    anchors = [Anchor(name, at(p), "callout", stagger(i, T_PARTS, 0.09) + 0.3) for i, (name, p) in
               enumerate(zip(("Part A", "Part B", "Part C"), parts))]
    return Shot(animated=[hero, lid, ring, *parts, *(b for b, _, _ in bits)], pose=pose, camera=camera, anchors=anchors)
