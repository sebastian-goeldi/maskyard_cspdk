import math

# Equality passes, as in the design-rule tables; the tolerance absorbs float noise.
_TOLERANCE = 1e-9


def check_min(name: str, value: float | None, minimum: float, source: str) -> None:
    """Check a dimension in um. None selects the cell's default geometry."""
    if value is None:
        return
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if value < minimum - _TOLERANCE:
        raise ValueError(
            f"{name}={value} um is below the {minimum} um minimum ({source})"
        )
