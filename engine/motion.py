import math

def clamp(val: float, min_val: float = 0.0, max_val: float = 1.0) -> float:
    return max(min_val, min(max_val, val))

def linear(t: float) -> float:
    return clamp(t)

def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - pow(1.0 - t, 3)

def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2

def interpolate(
    frame: int,
    input_range: tuple[int, int],
    output_range: tuple[float, float],
    easing=ease_out_cubic
) -> float:
    start_f, end_f = input_range
    start_v, end_v = output_range
    if frame <= start_f:
        return start_v
    if frame >= end_f:
        return end_v
    progress = (frame - start_f) / (end_f - start_f)
    return start_v + (end_v - start_v) * easing(progress)

def ease_out_quad(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) * (1.0 - t)

def ease_in_out_sine(t: float) -> float:
    t = clamp(t)
    return -(math.cos(math.pi * t) - 1.0) / 2.0

def spring(
    frame: int,
    fps: int = 30,
    delay_sec: float = 0.0,
    damping: float = 12.0,
    stiffness: float = 180.0
) -> float:
    t = (frame / fps) - delay_sec
    if t <= 0:
        return 0.0
    omega = math.sqrt(stiffness)
    zeta = damping / (2.0 * omega)
    if zeta < 1.0:
        omega_d = omega * math.sqrt(1.0 - zeta * zeta)
        val = 1.0 - math.exp(-zeta * omega * t) * (
            math.cos(omega_d * t) + (zeta * omega / omega_d) * math.sin(omega_d * t)
        )
    else:
        val = 1.0 - math.exp(-omega * t) * (1.0 + omega * t)
    return val

ANIMS = (
    "none", "cut", "fade",
    "slide_up", "slide_down", "slide_left", "slide_right",
    "zoom_in", "zoom_out", "scale_in", "pop", "rotate_in",
    "mask_reveal_left", "mask_reveal_right",
    "mask_reveal_up", "mask_reveal_down",
)

def anim_state(
    anim: str = "none",
    local_frame: int = 0,
    fps: int = 30,
    delay_sec: float = 0.0,
    distance: float = 60.0,
    duration_sec: float = 0.5,
) -> dict:
    """Ubah nama animasi + waktu jadi transform: dx, dy, scale, rotate, alpha, reveal."""
    st = {"dx": 0.0, "dy": 0.0, "scale": 1.0, "rotate": 0.0, "alpha": 1.0, "reveal": None}
    if not anim or anim in ("none", "cut"):
        return st

    start_f = delay_sec * fps
    span_f = max(1.0, duration_sec * fps)
    p = ease_out_cubic(clamp((local_frame - start_f) / span_f))
    soft = clamp(p * 1.6)

    if anim == "fade":
        st["alpha"] = p
    elif anim == "slide_up":
        st["dy"], st["alpha"] = (1.0 - p) * distance, soft
    elif anim == "slide_down":
        st["dy"], st["alpha"] = -(1.0 - p) * distance, soft
    elif anim == "slide_left":
        st["dx"], st["alpha"] = (1.0 - p) * distance, soft
    elif anim == "slide_right":
        st["dx"], st["alpha"] = -(1.0 - p) * distance, soft
    elif anim in ("zoom_in", "scale_in"):
        st["scale"], st["alpha"] = 0.85 + 0.15 * p, soft
    elif anim == "zoom_out":
        st["scale"], st["alpha"] = 1.15 - 0.15 * p, soft
    elif anim == "pop":
        s = spring(local_frame, fps=fps, delay_sec=delay_sec, damping=9.0, stiffness=220.0)
        st["scale"], st["alpha"] = 0.6 + 0.4 * s, clamp(s)
    elif anim == "rotate_in":
        st["rotate"], st["scale"], st["alpha"] = (1.0 - p) * -10.0, 0.9 + 0.1 * p, soft
    elif anim.startswith("mask_reveal_"):
        st["reveal"] = (anim.replace("mask_reveal_", ""), p)
    else:
        raise ValueError(f"Anim '{anim}' tidak dikenal. Pilihan: {', '.join(ANIMS)}")
    return st
