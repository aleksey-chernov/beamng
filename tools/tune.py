"""Send cars over the ramp one after another. Usage: tune.py [car | car=speed ...]"""
import sys
from run_stunt import describe, load_stunt, prepare, run_car
stunt = load_stunt()
prepare()
for a in sys.argv[1:] or stunt["speeds"]:
    car, _, speed = a.partition("=")
    print(f"{a:14}", describe(run_car(car, stunt, float(speed) if speed else None)), flush=True)
