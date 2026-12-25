"""Spawn each car in stunts/cars.json and store how far its reference point sits from its centreline.
Usage: measure_cars.py [name ...]"""

import json
import sys

from run_stunt import CARS, load_cars, load_stunt, prepare, run_car

cars, stunt = load_cars(), {**load_stunt(), "time": 0.1}
prepare()
for n in sys.argv[1:] or list(cars):
    r = run_car(n, stunt, 0)
    cars[n]["refOffsetX"] = round(-r["cg"]["r"], 3)
    print(n, cars[n]["refOffsetX"], "cg height", round(r["cgHeight"], 3), flush=True)
CARS.write_text("{\n" + ",\n".join(f'  "{n}": {json.dumps(c)}' for n, c in cars.items()) + "\n}\n")
