# Pitfalls seen in production

| Symptom | Cause | Fix |
|---|---|---|
| "Feels static" | Eased camera moves come to rest before the cut; long shots; idle characters | Constant-speed push-in/orbit, `breathe`, secondary motion, cut on each idea. Run `audit_motion.py` |
| Weak first second | Establishing shot or fade-in | Start mid-action (`references/dynamism.md`, hooks) |
| Render slow "even with a GPU" | Cycles path tracing in a closed room (3–4 s/frame at 1080×1920) while the GPU is at ~98% | EEVEE with ray tracing (~0.5–0.8 s/frame); Cycles only for glass/liquids |
| First EEVEE frame takes ~15 s | Shader compilation | Normal; following frames are fast |
| Image blown out | Studio-strength lights inside a closed set bounce a lot | Lower lights and world strength, negative exposure, check one frame |
| Light accent color looks pale | AgX compresses bright, light tones | Use a more saturated accent in 3D than in the 2D brand palette |
| Children or labels jump/vanish | Object scaled to exactly 0 (singular matrix) | Floor scale at 1e-4 (`pop` does it) |
| Motion blur smears two shots on a cut | Blur samples the previous camera position | `Shot(cuts=True)`: step keys + blur from frame start |
| Another character's hand enters the shot | Wide poses leave the measured volume | Move the off-screen character or the camera; check frames at every wide pose |
| Character shows its back in the two-shot | Body orientation set for one camera only | Turn the body 3/4 to the camera that uses it most, head toward the speaker |
| Labels behind the title or captions | Camera target at the object's center | Put the target below the object so it rises in frame; check with `contact_sheet.py --forbid` |
| Effect fires at the wrong time after editing the script | Trigger word changed; STT writes numbers as words ("thirty") | Look up the word in the timings again (`Beats.at`) |
| Gestures out of sync after regenerating the voice | Scene built from old timings | Re-render the layer whenever the audio changes |
| Hand edits in the `.blend` disappear | The runner rebuilds the scene from code | Put the change in the shot file |
