# Skills

Agent skills (SKILL.md format) for Claude Code and other agents that read the Agent Skills format.

| Skill | What it does |
|---|---|
| [`blender-video-layers`](skills/blender-video-layers/SKILL.md) | Any video layer from Blender driven by code — 3D shots, inserts, charts, transparent overlays — rendered on the GPU with label anchors, plus a motion vocabulary and an audit that flags weak hooks, static stretches and slow cuts |

## Install

```bash
npx skills add <owner>/<repo>                              # all skills
npx skills add <owner>/<repo> --skill blender-video-layers # just this one
```

Or copy `skills/blender-video-layers/` into `~/.claude/skills/` (personal) or `.claude/skills/` (project).

## Quick start

```bash
cd skills/blender-video-layers
python3 scripts/motion.py && python3 scripts/audit_motion.py --test && python3 scripts/contact_sheet.py --test
blender -b -P scripts/layer.py -- examples/hero_pop.py --frames 1,12,40,75   # check frames
blender -b -P scripts/layer.py -- examples/hero_pop.py                       # full render -> examples/renders/hero_pop/
python3 scripts/audit_motion.py examples/renders/hero_pop/preview.mp4        # dynamism audit
```

Requirements: Blender 4.2+ (tested on 5.2 LTS), ffmpeg, Python 3 with numpy and Pillow.

## License

MIT
