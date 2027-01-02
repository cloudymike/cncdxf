"""Spindle timing for the single-tool Cubiko batch dialect."""

STRATEGIES = ("per_shape", "continuous")


def check_strategy(strategy):
    if strategy not in STRATEGIES:
        raise ValueError("Expected spindle_strategy per_shape or continuous")


def shape_cycles(blocks, strategy):
    """Verify native boundaries and return only redundant cycle line numbers.

    blocks contains (source line number, parsed words) for executable lines.
    Motion, modal state and actual cutting depths are screened by validate().
    """
    check_strategy(strategy)
    lift = [("G", 0), ("Z", 12)]
    start = [("M", 3)]
    dwell = [("G", 4), ("P", 2)]
    stop = [("M", 5)]
    header = [[("G", 21)], [("G", 90)],
              [("G", 17), ("G", 40), ("G", 54), ("G", 94), ("M", 5)],
              lift, [("S", 10000)]]
    footer = [lift, stop, [("G", 0), ("X", 0), ("Y", 0)], [("M", 5), ("M", 2)]]
    words = [w for _, w in blocks]
    if words[:5] != header or words[-4:] != footer:
        raise ValueError("Expected Cubiko setup, final retract, stop, return and end")
    omit = set()
    i = 5
    first = True
    while i < len(words) - 4:
        if [k for k, _ in words[i]] != ["G", "X", "Y"] or words[i][0] != ("G", 0):
            raise ValueError("Expected high XY positioning before shape")
        i += 1
        if first or strategy == "per_shape":
            if words[i:i+2] != [start, dwell]:
                raise ValueError("Expected M3 and two-second startup dwell")
            if not first:
                omit.update((blocks[i][0], blocks[i+1][0]))
            i += 2
        if words[i] != [("G", 0), ("Z", 1)]:
            raise ValueError("Expected shape approach at Z +1 mm")
        i += 1
        cut = False
        while i < len(words) and words[i] != lift:
            w = words[i]
            if any(k in "MS" or (k == "G" and v in (0, 4)) for k, v in w):
                raise ValueError("Unexpected spindle, dwell or rapid inside shape")
            cut |= any(k == "Z" and v < 0 for k, v in w)
            i += 1
        if not cut:
            raise ValueError("Expected cutting depth before retract")
        first = False
        if i == len(words) - 4:
            return omit
        i += 1
        if strategy == "per_shape":
            if i >= len(words) or words[i] != stop:
                raise ValueError("Expected per-shape stop at Z +12 mm")
            omit.add(blocks[i][0])
            i += 1
    raise ValueError("Missing complete final shape")
