"""Render any code-defined 3D shot in Blender as a video layer (opaque frames or transparent RGBA), on the GPU,
plus anchors.json with the screen position of every label per frame (for 2D text drawn later in any editor).

Usage:
  blender -b -P layer.py -- path/to/shot.py [--draft] [--frames 1,24,60] [--engine eevee|cycles]
                                            [--transparent] [--samples N] [--out DIR] [--set key=value ...]

The shot file defines:
  CONFIG = {"seconds": 4, "size": [1080, 1920], "fps": 30, "engine": "eevee", "transparent": False}   # all optional
  def build(ctx) -> Shot: build the scene with the helpers below and return Shot(animated, pose, camera, anchors, ...)

Output (default <shot dir>/renders/<shot name>/): 0001.jpg… (or .png with alpha), anchors.json, scene.blend,
preview.mp4, and with --transparent also layer.mov (ProRes 4444) and layer.webm (VP9 alpha).
--frames renders only those frames into <out>/check/ for a quick look.
"""
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))


# ---------- colors and materials ----------
def rgb(hex_color, alpha=1.0):
    """'#RRGGBB' (sRGB) -> linear RGBA, which is what Blender sockets expect."""
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (alpha,)


def material(name, color, rough=0.6, emission=0.0, metal=0.0, transmission=0.0, specular=0.35, sheen=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nodes = m.node_tree.nodes
    b = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        b = nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None) or nodes.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = specular
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["Sheen Weight"].default_value = sheen
    if emission:
        b.inputs["Emission Color"].default_value = rgb(color)
        b.inputs["Emission Strength"].default_value = emission
    m.diffuse_color = rgb(color)
    return m


# ---------- geometry ----------
def link(obj, parent=None):
    bpy.context.scene.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    return obj


def _mesh(name, bm, mat, loc, parent, bevel=0.0, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = link(bpy.data.objects.new(name, me), parent)
    obj.location = loc
    if mat:
        obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.harden_normals = bevel, 4, True
    if smooth:
        obj.data.shade_smooth()
    return obj


def box(name, size, mat=None, loc=(0, 0, 0), bevel=0.02, base=False, parent=None):
    """Rounded box. base=True puts the origin on the bottom face so scale.z grows it upward (bars, blocks)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2] + (size[2] / 2 if base else 0)))
    return _mesh(name, bm, mat, loc, parent, bevel=min(bevel, min(size) * 0.45) if bevel else 0)


def cylinder(name, radius, height, mat=None, loc=(0, 0, 0), sides=48, parent=None, bevel=0.0, radius_top=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius,
                          radius2=radius if radius_top is None else radius_top, depth=height)
    return _mesh(name, bm, mat, loc, parent, bevel)


def sphere(name, radius, mat=None, loc=(0, 0, 0), parent=None, segments=32, rings=20):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    return _mesh(name, bm, mat, loc, parent)


def torus(name, radius, thickness, mat=None, loc=(0, 0, 0), parent=None, seg=64, sub=20):
    bm = bmesh.new()
    rings = [[bm.verts.new(((radius + thickness * math.cos(b)) * math.cos(a), (radius + thickness * math.cos(b)) * math.sin(a),
                            thickness * math.sin(b))) for b in (2 * math.pi * j / sub for j in range(sub))]
             for a in (2 * math.pi * i / seg for i in range(seg))]
    for i in range(seg):
        for j in range(sub):
            bm.faces.new((rings[i][j], rings[(i + 1) % seg][j], rings[(i + 1) % seg][(j + 1) % sub], rings[i][(j + 1) % sub]))
    return _mesh(name, bm, mat, loc, parent)


def empty(name, loc=(0, 0, 0), parent=None):
    obj = link(bpy.data.objects.new(name, None), parent)
    obj.location = loc
    return obj


def import_model(path, parent=None):
    """Import .glb/.gltf/.obj/.fbx and parent everything to one empty you can animate."""
    before = set(bpy.data.objects)
    ext = Path(path).suffix.lower()
    {".glb": bpy.ops.import_scene.gltf, ".gltf": bpy.ops.import_scene.gltf,
     ".obj": bpy.ops.wm.obj_import, ".fbx": bpy.ops.import_scene.fbx}[ext](filepath=str(path))
    root = empty(Path(path).stem, parent=parent)
    for o in set(bpy.data.objects) - before:
        if o.parent is None and o is not root:
            o.parent = root
    return root


# ---------- camera and light ----------
def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def light(name, energy, color="#FFFFFF", loc=(0, -3, 4), target=(0, 0, 0.5), size=2.0, kind="AREA"):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, rgb(color)[:3]
    if kind == "AREA":
        d.shape, d.size = "DISK", size
    elif kind == "SPOT":
        d.spot_size, d.spot_blend = 0.6, 0.4
    obj = link(bpy.data.objects.new(name, d))
    obj.location = loc
    look_at(obj, target)
    return obj


def world(color="#FFFFFF", strength=0.5):
    w = bpy.context.scene.world or bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    w.color = rgb(color)[:3]
    if w.node_tree is None:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = rgb(color)
    bg.inputs["Strength"].default_value = strength
    return bg


def cyclorama(color, radius=5.0, width=80.0, wall_y=10.0, height=40.0):
    """Infinite studio backdrop: floor curving into a wall, no horizon in frame."""
    prof = [(-40.0, 0.0), (wall_y - radius, 0.0)]
    prof += [(wall_y - radius + radius * math.cos(a), radius + radius * math.sin(a))
             for a in (-math.pi / 2 + math.pi / 2 * i / 16 for i in range(1, 17))] + [(wall_y, height)]
    vs = [(x, y, z) for x in (-width / 2, width / 2) for (y, z) in prof]
    n = len(prof)
    me = bpy.data.meshes.new("cyclorama")
    me.from_pydata(vs, [], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)])
    obj = link(bpy.data.objects.new("cyclorama", me))
    obj.data.materials.append(material("backdrop", color, rough=0.9, specular=0.1))
    obj.data.shade_smooth()
    return obj


def studio(style="light", backdrop="#F4F1EA", accent="#CFE8E6", target=(0, 0, 0.6)):
    """Three-point light. style: light (soft day), dark (low key with colored rim), none (lights only, for alpha layers)."""
    if style not in ("none",):
        cyclorama(backdrop)
    if style == "dark":
        light("key", 500, "#FFF4E6", (-3.5, -4.0, 5.5), target, 3.0)
        light("rim", 900, accent, (3.0, 3.5, 3.5), target, 1.5)
        light("rim2", 300, accent, (-3.5, 3.0, 2.0), target, 2.0)
        world(backdrop, 0.15)
    else:
        light("key", 700, "#FFF8EE", (-3.5, -4.5, 6.0), target, 4.0)
        light("fill", 180, accent, (4.5, -3.5, 2.5), target, 3.0)
        light("rim", 350, "#FFFFFF", (2.0, 4.5, 4.5), target, 2.0)
        world(backdrop, 0.6)


# ---------- shot ----------
@dataclass
class Anchor:
    text: str
    point: Callable[[], Vector]   # world position in the current frame, e.g. at(obj, (0, 0, 0.1))
    style: str = "callout"        # free tag for your compositor: callout | value | label | ...
    start: float = 0.0
    end: float | None = None


def at(obj, local=(0, 0, 0)):
    """Anchor point helper: a point in obj's local space, evaluated every frame."""
    return lambda: obj.matrix_world @ Vector(local)


@dataclass
class Shot:
    animated: list                       # objects whose location/rotation/scale change
    pose: Callable[[float], None]        # set everything for second t (pure function of t)
    camera: Callable | None = None       # (cam, t): set cam.location/rotation/data.lens/dof; None = static default
    anchors: list = field(default_factory=list)
    extras: list = field(default_factory=list)  # (datablock, data_path) keyed every frame: light energy, node values...
    cuts: bool = False                   # camera jumps between shots: step keys, blur only forward


@dataclass
class Ctx:
    fps: int
    seconds: float
    width: int
    height: int
    here: Path                           # folder of the shot file (for assets)
    cam: object
    opts: dict                           # --set key=value pairs (strings)


def gpu_cycles():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.refresh_devices()
        found = [d for d in prefs.devices if d.type == kind]
        if found:
            for d in prefs.devices:
                d.use = d.type == kind
            bpy.context.scene.cycles.device = "GPU"
            return f"{kind} {found[0].name}"
    print("[layer] WARNING: no GPU for Cycles, rendering on CPU (slow). Prefer --engine eevee.", flush=True)
    return "CPU"


def configure(cfg, out: Path, draft: bool):
    s = bpy.context.scene
    s.render.fps = cfg["fps"]
    s.frame_start, s.frame_end = 1, max(1, round(cfg["seconds"] * cfg["fps"]))
    s.render.resolution_x, s.render.resolution_y = cfg["size"]
    s.render.resolution_percentage = 50 if draft else 100
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = cfg.get("look", "AgX - Medium High Contrast")
    s.view_settings.exposure = cfg.get("exposure", 0.0)
    s.render.film_transparent = cfg["transparent"]
    fmt = s.render.image_settings
    if cfg["transparent"]:
        fmt.file_format, fmt.color_mode = "PNG", "RGBA"
    else:
        fmt.file_format, fmt.quality = "JPEG", 95
    s.render.filepath = str(out / "####")
    s.render.use_motion_blur = cfg.get("motion_blur", True) and not draft
    s.render.motion_blur_shutter = cfg.get("shutter", 0.5)
    if cfg["engine"] == "eevee":
        s.render.engine = "BLENDER_EEVEE"
        s.eevee.taa_render_samples = 16 if draft else cfg.get("samples", 64)
        s.eevee.use_raytracing = True
        return f"EEVEE {s.eevee.taa_render_samples} samples"
    s.render.engine = "CYCLES"
    dev = gpu_cycles()
    cy = s.cycles
    cy.samples = 24 if draft else cfg.get("samples", 64)
    cy.use_adaptive_sampling, cy.adaptive_threshold = True, 0.03
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces = 6, 3, 2, 4
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.use_denoising, cy.denoiser = True, "OPENIMAGEDENOISE"
    s.render.use_persistent_data = True
    return f"Cycles {dev} {cy.samples} samples"


def load_shot(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    spec.loader.exec_module(mod)
    return mod


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        raise SystemExit(__doc__)
    flag = lambda name: args[args.index(name) + 1] if name in args else None  # noqa: E731
    path = Path(args[0]).resolve()
    draft = "--draft" in args
    frames = [int(q) for q in flag("--frames").split(",")] if flag("--frames") else []
    opts = dict(a.split("=", 1) for i, a in enumerate(args) if i and args[i - 1] == "--set")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mod = load_shot(path)
    cfg = {"seconds": 4, "size": [1080, 1920], "fps": 30, "engine": "eevee", "transparent": False, **getattr(mod, "CONFIG", {})}
    cfg["engine"] = flag("--engine") or cfg["engine"]
    cfg["transparent"] = cfg["transparent"] or "--transparent" in args
    if flag("--samples"):
        cfg["samples"] = int(flag("--samples"))
    out = Path(flag("--out")).resolve() if flag("--out") else path.parent / "renders" / path.stem
    if frames:
        out = out / "check"
    if out.exists():
        shutil.rmtree(out)  # each render replaces the previous one of the same shot; use --out to keep versions
    out.mkdir(parents=True)

    s = bpy.context.scene
    cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
    cam.location, cam.data.lens = (0, -6, 1.6), 50
    look_at(cam, (0, 0, 0.8))
    s.camera = cam
    w, h = cfg["size"]
    shot: Shot = mod.build(Ctx(cfg["fps"], cfg["seconds"], w, h, path.parent, cam, opts))
    info = configure(cfg, out, draft)
    if shot.cuts:
        s.render.motion_blur_position = "START"  # blur never mixes two shots across a cut

    prefs = bpy.context.preferences.edit
    points = [[] for _ in shot.anchors]
    for f in range(s.frame_start, s.frame_end + 1):
        t = (f - 1) / cfg["fps"]
        shot.pose(t)
        if shot.camera:
            shot.camera(cam, t)
        for o in shot.animated:
            for prop in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(prop, frame=f)
        prefs.keyframe_new_interpolation_type = "CONSTANT" if shot.cuts else "BEZIER"
        for prop in ("location", "rotation_euler", "scale"):
            cam.keyframe_insert(prop, frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        if cam.data.dof.use_dof:
            cam.data.keyframe_insert("dof.focus_distance", frame=f)
            cam.data.keyframe_insert("dof.aperture_fstop", frame=f)
        prefs.keyframe_new_interpolation_type = "BEZIER"
        for block, data_path in shot.extras:
            block.keyframe_insert(data_path, frame=f)
        bpy.context.view_layer.update()
        for i, a in enumerate(shot.anchors):
            p = world_to_camera_view(s, cam, a.point())
            points[i].append([round(p.x * w, 1), round((1 - p.y) * h, 1), round(p.z, 3)])

    (out / "anchors.json").write_text(json.dumps({
        "shot": path.stem, "fps": cfg["fps"], "width": w, "height": h, "frames": s.frame_end, "transparent": cfg["transparent"],
        "anchors": [{"text": a.text, "style": a.style, "start": a.start, "end": a.end, "points": points[i]}
                    for i, a in enumerate(shot.anchors)],
    }, ensure_ascii=False), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"))

    ext = "png" if cfg["transparent"] else "jpg"
    if frames:
        for q in frames:
            s.frame_set(q)
            s.render.filepath = str(out / f"{q:04d}.{ext}")
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"[layer] frame {q}: {time.time() - t0:.1f}s ({info})", flush=True)
        print(f"[layer] check frames -> {out}", flush=True)
        return

    print(f"[layer] {path.stem}: {s.frame_end} frames, {w}x{h}, {info}", flush=True)
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    print(f"[layer] rendered in {time.time() - t0:.0f}s -> {out}", flush=True)
    if not shutil.which("ffmpeg"):
        return
    seq = ["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(cfg["fps"]), "-i", str(out / f"%04d.{ext}")]
    even = ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
    subprocess.run(seq + even + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "preview.mp4")], check=False)
    if cfg["transparent"]:
        subprocess.run(seq + ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(out / "layer.mov")], check=False)
        subprocess.run(seq + ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", str(out / "layer.webm")], check=False)


if __name__ == "__main__":
    main()
