# Using the layer in an editor

The 3D never carries text. The editor draws titles, captions and labels with real fonts, and labels follow the objects
using `anchors.json`.

## Outputs

| File | Use |
|---|---|
| `0001.jpg…` / `0001.png…` | Frame sequence (PNG has alpha with `--transparent`) |
| `preview.mp4` | H.264 for review |
| `layer.mov` | ProRes 4444 with alpha: After Effects, Premiere, DaVinci, Final Cut |
| `layer.webm` | VP9 with alpha: browsers, Remotion `<OffthreadVideo transparent>`, web players |
| `anchors.json` | Label positions per frame |
| `scene.blend` | Open in Blender to inspect; changes must go back to the shot file |

## anchors.json

```json
{
  "shot": "hero_pop", "fps": 30, "width": 1080, "height": 1920, "frames": 105, "transparent": false,
  "anchors": [
    {"text": "Part A", "style": "callout", "start": 1.65, "end": null,
     "points": [[540.2, 812.0, 3.41], ...]}
  ]
}
```

`points[f]` = `[x, y, depth]` in pixels for frame `f` (0-based, top-left origin); depth < 0 means behind the camera.
`style` is a free tag: map it to your own components (callout line, value above, small label below…).

## Remotion

```tsx
const data = await (await fetch(staticFile("renders/hero_pop/anchors.json"))).json();   // in calculateMetadata
// in the component:
const f = useCurrentFrame();
<Img src={staticFile(`renders/hero_pop/${String(f + 1).padStart(4, "0")}.jpg`)} />
{data.anchors.filter(a => f >= a.start * data.fps && (a.end == null || f < a.end * data.fps)).map(a => {
  const [x, y] = a.points[Math.min(f, a.points.length - 1)];
  return <Label key={a.text} x={x} y={y} text={a.text} enterFrame={Math.round(a.start * data.fps)} />;
})}
```

For a transparent layer over other footage use `layer.webm` with `<OffthreadVideo transparent src=... />`, or the PNG sequence.

## After Effects / Premiere / DaVinci

Import `layer.mov` (alpha is straight/unmultiplied). For labels, convert `anchors.json` to keyframes with a small script
or expression (one null per anchor; position = points[frame]). Frame rate must match `fps`.

## ffmpeg overlay

```bash
ffmpeg -i background.mp4 -i renders/shot/layer.mov -filter_complex "[0][1]overlay=0:0:format=auto" -c:v libx264 -crf 18 out.mp4
```

## Safe areas

Every platform covers part of the frame with UI. Decide the bands per project and check them with
`contact_sheet.py --forbid y0-y1 --right px`. Typical 9:16 values: top 0–250 (status, title), bottom from ~1500 (caption,
buttons), right 150 px (like/comment/share column).
