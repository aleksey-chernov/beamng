"""Makes the Moskvich-2140 2.0 mod (by Orbit, for BeamNG 0.24) work in 0.41. The mod itself is not in this repo.

uv run python tools/repair_moskvich.py <downloaded zip> <user folder>/mods/moskvich2140.zip

The model comes precompiled in a format the game no longer reads, so that file is left out and the game
compiles the original again. Most materials exist only in the old script format, so they are converted."""

import json
import os
import re
import sys
import zipfile
from pathlib import Path

import moskvich_paint
import moskvich_plate
import moskvich_tape

from stunts.studio.game import install_folder

CAR = "vehicles/moskvich2140/"
OUTDATED = ("moskvich2140.cdae", "materials.cs")
GLASS = {"color": [0.05, 0.07, 0.06, 0.12], "map": None, "clear": True, "glow": False}
PLAIN = {"color": [0.12, 0.12, 0.12, 1], "map": None, "clear": False, "glow": False}
HEADLIGHTS = "Moskvich2140_blizn"  # always lit: the mod's own switch for them does nothing in this game version
HEADLIGHT_GLOW = [60, 44, 18]
CHROME = {"chrom_mesh", "zerkalo"}
LIVERIES = Path(__file__).parents[1] / "src/stunts/eralash/liveries.json"
PAINT = {
    "baseColorFactor": [1, 1, 1, 1],
    "metallicFactor": 0,
    "roughnessFactor": 0.45,
    "clearCoatFactor": 0.6,
    "clearCoatRoughnessFactor": 0.1,
}
GAME_PARTS = "content/vehicles/common.zip"
TYRES = "vehicles/common/tires/tires_14/tires_14x5.5/tires_{}_14x5.5_sport.jbeam"
RALLY_TORQUE = 2.2  # times the stock engine
RALLY_GRIP = {
    "F": 1.36,
    "R": 1.2,
}  # the game's noLoadCoef, 1.42 for its sport tyre; its own drift cars have 1.36
RALLY_PARTS = {
    "moskvich2140_differential_R": "moskvich2140_differential_R_welded",
    "moskvich2140_steering": "moskvich2140_steering_drift",
    "moskvich2140_swaybar_F": "moskvich2140_swaybar_F_race",
    "moskvich2140_swaybar_R": "moskvich2140_swaybar_R_race",
    "moskvich2140_brake_R": "moskvich2140_brake_R_race",
    "moskvich2140_engine_internals": "moskvich2140_engine_internals_ultra",
    "moskvich2140_engine": "moskvich2140_engine_rally",
    "tire_F_14x5.5": "moskvich2140_tyre_F_rally",
    "tire_R_14x5.5": "moskvich2140_tyre_R_rally",
}


def main(source: str, target: str) -> None:
    old = zipfile.ZipFile(source)
    files = {}
    for item in old.infolist():
        start = item.filename.find("/" + CAR)
        if not item.is_dir() and start >= 0:
            files[item.filename[start + 1 :]] = old.read(item)

    paint_the_body(files)
    for name in [name for name in files if name.endswith(".pc")]:
        variant = json.loads(files[name])
        variant.pop("paints", None)  # they would override the colour a stunt asks for
        files[name] = json.dumps(variant, indent=1).encode()
    add_rally_car(files)
    add_liveries(files)
    tape_headlights(files)
    files[CAR + "plate_ussr.png"] = moskvich_plate.picture()
    files[CAR + "plate_ussr.sktemplate.json"] = moskvich_plate.design(CAR + "plate_ussr.png")
    known = set()
    for name, data in files.items():
        if name.endswith("materials.json"):
            known |= {material.get("mapTo") or key for key, material in json.loads(data).items()}
    converted = convert(files, known)
    files[CAR + "converted.materials.json"] = json.dumps(converted, indent=1).encode()

    # The game opens any zip that appears in its mods folder at once, and calls a half-written one invalid.
    unfinished = (
        Path(target).parent.parent / "moskvich2140_unfinished.zip"
    )  # same disk, so moving is instant
    with zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED) as new:
        for name, data in files.items():
            if not name.endswith(OUTDATED):
                new.writestr(name, data)
    os.replace(unfinished, target)
    print(f"{len(converted)} materials converted, saved {target}")


def add_rally_car(files: dict[str, bytes]) -> None:
    """The stock car with a strong engine and what the game's drift cars have: much steering lock and a locked axle."""
    engine = part(files[CAR + "moskvich2140_engine.jbeam"].decode(), "moskvich2140_engine_2.4")
    engine = more_torque(engine.replace("engine_2.4", "engine_rally", 1))
    game = zipfile.ZipFile(install_folder() / GAME_PARTS)
    tyres = [rally_tyre(game, end, grip) for end, grip in RALLY_GRIP.items()]
    parts = ",\n".join([engine, *tyres])
    files[CAR + "moskvich2140_rally.jbeam"] = f"{{\n{parts}\n}}\n".encode()
    car = json.loads(files[CAR + "Stock (M).pc"])
    car["parts"].update(RALLY_PARTS)
    files[CAR + "Stunt.pc"] = json.dumps(car, indent=1).encode()


def add_liveries(files: dict[str, bytes]) -> None:
    """A paint design for each livery, and the stunt car wearing it as <name>.pc."""
    model = CAR + "moskvich2140.dae"
    files[model] = moskvich_paint.lay_out(files[model])
    designs = moskvich_paint.load(LIVERIES)
    materials, parts = {}, {}
    for name, design in designs.items():
        texture = f"{CAR}{name}_b.color.png"
        files[texture] = moskvich_paint.picture(design)
        skin = moskvich_paint.material(name, "/" + texture, PAINT)
        materials[skin["name"]] = skin
        parts[f"moskvich2140_skin_{name}"] = moskvich_paint.part(name)
        car = json.loads(files[CAR + "Stunt.pc"])
        car["parts"]["paint_design"] = f"moskvich2140_skin_{name}"
        files[f"{CAR}{name}.pc"] = json.dumps(car, indent=1).encode()
    files[CAR + "eralash.materials.json"] = json.dumps(materials, indent=1).encode()
    files[CAR + "eralash_skins.jbeam"] = json.dumps(parts, indent=1).encode()


def tape_headlights(files: dict[str, bytes]) -> None:
    lamps = CAR + "moskvich2140_headlights.jbeam"
    files[lamps] = moskvich_tape.on_headlights(files[lamps].decode("utf-8", "replace")).encode()
    files[CAR + "moskvich2140_tape.dae"] = moskvich_tape.crosses(
        files[CAR + "moskvich2140.dae"].decode()
    )
    tape = {moskvich_tape.MATERIAL: moskvich_tape.material()}
    files[CAR + "tape.materials.json"] = json.dumps(tape, indent=1).encode()


def rally_tyre(game: zipfile.ZipFile, end: str, grip: float) -> str:
    name = f"tire_{end}_185_70_14_sport"
    tyre = part(game.read(TYRES.format(end)).decode(), name)
    tyre = tyre.replace(name, f"moskvich2140_tyre_{end}_rally", 1)
    return tyre.replace('"noLoadCoef":1.42', f'"noLoadCoef":{grip}')


def part(jbeam: str, name: str) -> str:
    """The text of one part, brackets counted because the game's files are not strict JSON."""
    start = jbeam.index(f'"{name}"')
    depth = 0
    for i in range(jbeam.index("{", start), len(jbeam)):
        depth += {"{": 1, "}": -1}.get(jbeam[i], 0)
        if depth == 0:
            return jbeam[start : i + 1]
    raise ValueError(f"{name} has no end")


def more_torque(engine: str) -> str:
    curve = re.compile(r'("torque"\s*:\s*\[)((?:\s*\[[^\]]*\],?)+)')
    return curve.sub(lambda found: found[1] + scale_rows(found[2]), engine, count=1)


def scale_rows(rows: str) -> str:
    return re.sub(
        r"\[\s*(\d+)\s*,\s*(\d+)\s*\]",
        lambda row: f"[{row[1]}, {int(row[2]) * RALLY_TORQUE:.0f}]",
        rows,
    )


def paint_the_body(files: dict[str, bytes]) -> None:
    """The mod's paint uses a colour map that does not fit the model, which turns every car red."""
    name = CAR + "main.materials.json"
    materials = json.loads(files[name])
    body = next(m for m in materials.values() if m.get("mapTo") == "moskvich2140_body")
    body.update(Stages=[{**PAINT, "instanceDiffuse": True}, {}, {}, {}], activeLayers=1)
    files[name] = json.dumps(materials, indent=1).encode()


def convert(files: dict[str, bytes], known: set[str]) -> dict:
    script = files[CAR + "materials.cs"].decode("utf-8", "replace")
    model = files[CAR + "moskvich2140.dae"].decode("utf-8", "replace")
    old = {}
    for body in re.findall(r"singleton\s+Material\([^)]*\)\s*\{(.*?)\n\}", script, re.S):
        if name := field(body, "mapTo"):
            old[name] = read(body)
    used = set(re.findall(r'<material id="[^"]*" name="([^"]*)"', model))
    materials = {}
    for name in sorted((used | set(old)) - known):
        base = re.sub(r"\.\d+$", "", name)
        if base in known:
            continue  # the body paint; the game maps numbered copies to it
        # the old window texture is brown and shows up nearly opaque in the new renderer
        is_glass = "glass" in name and not name.startswith("Moskvich2140")
        look = GLASS if is_glass else old.get(name) or old.get(base) or PLAIN
        materials[material_name(name)] = material(name, base, look)
    return materials


def field(body: str, name: str) -> str | None:
    found = re.search(rf'^\s*{re.escape(name)}\s*=\s*"([^"]*)"', body, re.M)
    return found and found.group(1)


def read(body: str) -> dict:
    color = field(body, "diffuseColor[0]")
    return {
        "color": [float(part) for part in color.split()] if color else [1, 1, 1, 1],
        "map": field(body, "diffuseMap[0]") or field(body, "colorMap[0]"),
        "clear": field(body, "translucent") == "1",
        "glow": field(body, "glow[0]") == "1",
    }


def material_name(name: str) -> str:
    """The game finds the material of a lit lamp by its name, so those keep the one the mod uses."""
    return name if name.startswith("Moskvich2140_") else f"moskvich2140_{name}"


def material(name: str, base: str, look: dict) -> dict:
    red, green, blue, alpha = look["color"]
    is_chrome = base in CHROME
    stage = {
        "baseColorFactor": [red, green, blue, 1],
        "opacityFactor": alpha if look["clear"] else 1,
        "metallicFactor": 1 if is_chrome else 0,
        "roughnessFactor": 1 if look["clear"] else 0.15 if is_chrome else 0.7,
    }
    if look["map"]:
        path = look["map"]
        stage["baseColorMap"] = path if path.startswith("/") else "/" + path
    if look["glow"]:
        stage["emissiveFactor"] = [red, green, blue]
    if base == HEADLIGHTS:
        stage["emissiveFactor"] = HEADLIGHT_GLOW
    return {
        "name": material_name(name),
        "mapTo": name,
        "class": "Material",
        "version": 1.5,
        "activeLayers": 1,
        "Stages": [stage, {}, {}, {}],
        "doubleSided": True,
        "translucent": look["clear"],
        "castShadows": not look["clear"],
        "dynamicCubemap": not look["clear"],  # or the windows mirror the ground in white streaks
        "translucentBlendOp": "PreMulAlpha" if look["clear"] else "None",
        "materialTag0": "beamng",
        "materialTag1": "vehicle",
    }


if __name__ == "__main__":
    main(*sys.argv[1:])
