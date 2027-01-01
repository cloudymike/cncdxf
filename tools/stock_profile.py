"""Shared provisional stock-depth calculation; not a physical clearance check."""
from decimal import Decimal, InvalidOperation, ROUND_CEILING

DEFAULT_THICKNESS_MM = "1.9"
DEFAULT_OVERCUT_MM = "0.2"


def _dimension(value, name):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a finite decimal number") from exc
    if not number.is_finite() or not 0 <= number <= 27:
        raise ValueError(f"{name} must be finite and between 0 and 27 mm")
    return number


def final_z_for_stock(thickness=DEFAULT_THICKNESS_MM, overcut=DEFAULT_OVERCUT_MM):
    """Return signed work Z, rounded outward to the export's 0.001 mm grid."""
    stock = _dimension(thickness, "Stock thickness")
    allowance = _dimension(overcut, "Overcut")
    if stock <= 0:
        raise ValueError("Stock thickness must be positive")
    depth = (stock + allowance).quantize(Decimal("0.001"), rounding=ROUND_CEILING)
    # The controller's reported 39 mm stroke minus the minimum 12 mm retract.
    # This is only a theoretical span limit, not proof of reachable coordinates.
    if depth > 27:
        raise ValueError("Depth plus 12 mm retract exceeds reported 39 mm Z stroke")
    return -depth


def depth_text(depth):
    """Preserve a decimal point in DXF2GCODE configuration values."""
    text = format(depth, "f").rstrip("0").rstrip(".")
    return text if "." in text else text + ".0"
