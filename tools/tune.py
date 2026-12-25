"""Send cars over the ramp one after another, at the slow-motion rate used for filming
(flights differ slightly at normal speed). Usage: tune.py [--live] [car | car=speed ...]
--live runs at normal speed, for watching."""

import sys

from run_stunt import describe, load_stunt, prepare, run_car

args = [a for a in sys.argv[1:] if a != "--live"]
scale = 1 if "--live" in sys.argv else 10 / 30  # filming runs at rate 5 x RUN_FACTOR 2, over 30 fps
stunt = load_stunt()
prepare()
for a in args or stunt["speeds"]:
    car, _, speed = a.partition("=")
    print(
        f"{a:14}",
        describe(run_car(car, stunt, float(speed) if speed else None, timeScale=scale)),
        flush=True,
    )
