from math import exp


def response(dt: float, seconds: float = 0.05) -> float:
    """EMA weight for a moving anchor in monotonic seconds."""
    return 1.0 - exp(-max(0.0, dt) / seconds)
