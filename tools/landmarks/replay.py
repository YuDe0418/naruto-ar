"""Timing checks on a fixed synthetic schedule, not a live success estimate."""

from unittest.mock import Mock
from ar.practice import Practice, SEQUENCES
from core.landmarks import UNKNOWN
from core.recognition import SealDwell


def negative_events(y, pred):
    stable = SealDwell()
    events = 0
    for i, label in enumerate(pred[y == UNKNOWN]):
        for j in range(3):
            event = stable.update(None if label == UNKNOWN else int(label), (3 * i + j) / 15)
            events += event is not None
    return events


def sequences(y, pred):
    # Ten fixed trials per route. Each sign cycles through its recorded burst.
    # Insert a short non-sign transition. A missed sign cannot stall the feed.
    results = {}
    for goal, route in SEQUENCES.items():
        success = wrong = 0
        for offset in range(10):
            audio = Mock()
            audio.intro.return_value = 0.0
            state = Practice()
            state.background = True
            step = 0
            for sign in route:
                for label, n in ((UNKNOWN, 3), (sign, 15)):
                    frames = pred[y == label]
                    for j in range(n):
                        t = step / 15
                        index = (offset + j // 3) % len(frames)
                        value = int(frames[index])
                        state.seal(None if value == UNKNOWN else value, 1.0, t, t, audio)
                        state.tick(t)
                        step += 1
                    if state.busy:
                        break
                if state.busy:
                    break
            success += int(state.spell == goal)
            wrong += int(state.busy and state.spell != goal)
        results[goal.name] = dict(success=success, wrong=wrong, trials=10)
    return results
