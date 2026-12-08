"""Motion vocabulary for code-driven animation. Pure Python (no bpy): usable in Blender, tests, or any renderer.

Every function maps time (seconds) or progress k (0..1) to a number. Compose them inside pose(t).
Run `python3 motion.py` for the self-check.
"""
import math


# ---------- easing: k in 0..1 -> 0..1 ----------
def clamp(k, lo=0.0, hi=1.0):
    return max(lo, min(hi, k))


def smooth(k):
    """Smoothstep: state changes (A -> B) that should feel calm."""
    k = clamp(k)
    return k * k * (3 - 2 * k)


def ease_out(k, p=3):
    """Fast start, soft landing: arrivals, camera settles."""
    return 1 - (1 - clamp(k)) ** p


def ease_in(k, p=3):
    """Slow start, fast end: exits, objects leaving frame."""
    return clamp(k) ** p


def back(k, s=1.70158):
    """Ease-out that overshoots ~10% and settles: pops, things that 'arrive'."""
    k = clamp(k) - 1
    return 1 + (s + 1) * k ** 3 + s * k ** 2


def anticipate(k, s=1.7):
    """Pulls back a little before going: wind-up before a punch, jump, launch."""
    k = clamp(k)
    return k * k * ((s + 1) * k - s)


def spring(t, freq=2.2, damping=6.0):
    """Damped spring from 0 to 1 over time t (seconds). Wobbles a few times then rests. Squash, landing, UI pop."""
    if t <= 0:
        return 0.0
    return 1 - math.exp(-damping * t) * math.cos(2 * math.pi * freq * t)


def bounce(k):
    """Ball-drop bounce: things falling onto a surface."""
    k = clamp(k)
    n, d = 7.5625, 2.75
    if k < 1 / d:
        return n * k * k
    if k < 2 / d:
        k -= 1.5 / d
        return n * k * k + 0.75
    if k < 2.5 / d:
        k -= 2.25 / d
        return n * k * k + 0.9375
    k -= 2.625 / d
    return n * k * k + 0.984375


# ---------- timing ----------
def window(t, a, b, fn=smooth):
    """Progress of t through [a, b] with an easing."""
    return fn((t - a) / (b - a)) if b > a else float(t >= a)


def pop(t, t0, dur=0.45, out_at=None, out_dur=0.3, floor=1e-4):
    """Scale for an element that pops in at t0 (overshoot) and optionally shrinks out at out_at.
    Never returns 0: a zero scale makes the matrix singular and breaks children and anchors."""
    k = back((t - t0) / dur) if t >= t0 else 0.0
    if out_at is not None:
        k *= 1 - ease_in((t - out_at) / out_dur, 2)
    return max(k, floor)


def stagger(i, start, step=0.08):
    """Start time of the i-th element in a cascade. 60–120 ms between items reads as one gesture."""
    return start + i * step


def squash(t, t_hit, dur=0.25, amount=0.25):
    """(xy, z) scale multipliers for an impact at t_hit: wide and flat, then back. Keeps volume."""
    if not t_hit <= t <= t_hit + dur:
        return 1.0, 1.0
    s = 1 + amount * math.sin(math.pi * (t - t_hit) / dur)
    return s, 1 / (s * s)


def drag_fall(t, v0, drag=3.2, g=3.0):
    """Position along one axis for paper/confetti with air drag: v0 up, slows, drifts down."""
    e = (1 - math.exp(-drag * t)) / drag
    return (v0 + g / drag) * e - g * t / drag


# ---------- life: keep things from ever being static ----------
def noise(t, seed=0.0, freq=1.0):
    """Smooth pseudo-noise in -1..1 (sum of incommensurate sines). Deterministic, no state."""
    x = t * freq + seed * 13.37
    return (math.sin(x * 2.1) * 0.5 + math.sin(x * 3.7 + 1.3) * 0.3 + math.sin(x * 7.3 + 2.9) * 0.2)


def breathe(t, amount=0.015, period=3.2, seed=0.0):
    """Idle scale/position offset: objects and characters 'alive' while nothing else happens."""
    return amount * math.sin(2 * math.pi * t / period + seed)


def shake(t, amp=0.004, freq=1.6, seed=0.0):
    """Handheld camera offset (x, y, z) in scene units. 0.002–0.006 at 1–2 m reads as a real operator."""
    return (amp * noise(t, seed, freq), amp * noise(t, seed + 1, freq), amp * 0.6 * noise(t, seed + 2, freq))


def impulse_shake(t, t_hit, amp=0.03, dur=0.35, freq=18.0):
    """Camera kick on an impact/beat: strong, decays fast."""
    if not t_hit <= t <= t_hit + dur:
        return 0.0
    k = (t - t_hit) / dur
    return amp * (1 - k) ** 2 * math.sin(2 * math.pi * freq * (t - t_hit))


# ---------- camera energy ----------
def whip(t, t_cut, extra=0.22, dur=0.5):
    """Arm-length multiplier after a cut: camera arrives from further away and snaps into place."""
    return 1 + extra * (1 - ease_out((t - t_cut) / dur)) if t >= t_cut else 1 + extra


def crash_zoom(t, t0, amount=0.35, dur=0.18):
    """Focal-length multiplier for a fast punch-in on a beat (lens * crash_zoom)."""
    return 1 + amount * ease_out((t - t0) / dur, 4) if t >= t0 else 1.0


def push_in(t, t_start, t_end, amount=0.08):
    """Distance multiplier for a push-in at constant speed during a shot. Constant on purpose: an eased move
    comes to rest before the cut and reads as a frozen frame (audit_motion flags it)."""
    return 1 - amount * clamp((t - t_start) / max(1e-6, t_end - t_start))


def orbit(t, t_start, t_end, degrees=10.0):
    """Orbit angle (radians) swept at constant speed during a shot, centered on the shot middle."""
    return math.radians(degrees) * (clamp((t - t_start) / max(1e-6, t_end - t_start)) - 0.5)


def dolly_zoom(k, start_dist, start_lens, end_lens):
    """(distance, lens) keeping the subject the same size while the background warps (vertigo)."""
    lens = start_lens + (end_lens - start_lens) * smooth(k)
    return start_dist * lens / start_lens, lens


# ---------- sync to voice / music ----------
class Beats:
    """Word or beat times. Accepts [{"word": str, "start": float}, ...] or [(word, start), ...]; rate divides times
    (voice sped up 1.3x in the editor -> rate=1.3)."""

    def __init__(self, items, rate=1.0):
        self.items = [((w["word"], w["start"]) if isinstance(w, dict) else tuple(w)) for w in items]
        self.items = [(str(w).lower().strip(".,!?:;\"'"), s / rate) for w, s in self.items]

    def at(self, prefix, default=None, after=0.0):
        """Time of the first word starting with prefix (lowercase; STT usually writes numbers as words)."""
        prefix = prefix.lower()
        return next((s for w, s in self.items if w.startswith(prefix) and s >= after), default)

    def times(self):
        return [s for _, s in self.items]


def accent(t, beat_times, width=0.07, lead=0.04):
    """0..1 pulse peaking just after each beat: head nods, bounces, light flickers on words or drums."""
    return max((math.exp(-((t - b - lead) / width) ** 2) for b in beat_times), default=0.0)


if __name__ == "__main__":
    assert smooth(0) == 0 and smooth(1) == 1 and abs(smooth(0.5) - 0.5) < 1e-9
    assert max(back(k / 100) for k in range(101)) > 1.05, "back must overshoot"
    assert abs(back(1) - 1) < 1e-9 and min(anticipate(k / 100) for k in range(101)) < 0, "anticipate must wind up"
    assert abs(spring(5.0) - 1) < 1e-6 and spring(0) == 0
    assert abs(bounce(1) - 1) < 1e-9
    assert pop(0, 1) == 1e-4 and pop(10, 1) == 1.0 and pop(10, 1, out_at=5) == 1e-4
    assert squash(0.5, 0.375) != (1.0, 1.0) and squash(2, 0) == (1.0, 1.0)
    assert whip(0, 1) == 1.22 and abs(whip(5, 1) - 1) < 1e-9
    assert crash_zoom(0, 1) == 1 and abs(crash_zoom(2, 1) - 1.35) < 1e-9
    assert all(abs(noise(t / 10)) <= 1 for t in range(200))
    d, lens = dolly_zoom(1, 2.0, 35, 70)
    assert abs(d - 4.0) < 1e-9 and lens == 70
    b = Beats([{"word": "Thirty", "start": 2.6}, ("percent,", 3.9)], rate=1.3)
    assert b.at("thirt") == 2.0 and b.at("perc") == 3.0 and b.at("nope", 9) == 9
    assert accent(2.04, b.times()) > 0.99 and accent(10, b.times()) < 1e-6
    print("motion ok")
