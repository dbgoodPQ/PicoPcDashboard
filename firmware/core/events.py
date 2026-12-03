"""Input event types produced by the encoder and consumed by apps.
Events are tuples: (type, value)
"""
ROTATE = 1  # value = detents moved (+ clockwise, - counter-clockwise)
CLICK = 2   # short press released
LONG = 3    # long press (fires while still held) => "back"
