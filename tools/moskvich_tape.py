"""Crosses of red tape on the headlights, as rally cars wear them: a small model of their own that follows the glass."""

import re

import numpy as np

MATERIAL = "moskvich2140_tape"
COLOR = [0.55, 0.015, 0.01, 1]
WIDTH, REACH = 0.028, 0.86  # metres; how far the arms go, as a share of the glass
LIFT = 0.004  # metres in front of the glass; the car's nose points to -y
STEPS = 8


def crosses(model: str) -> bytes:
    meshes = {side: _cross(_glass(model, side)) for side in "LR"}
    geometries = "".join(_geometry(f"{MATERIAL}_{side}", *mesh) for side, mesh in meshes.items())
    nodes = "".join(_node(f"{MATERIAL}_{side}") for side in meshes)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>
<library_effects><effect id="tape-effect"><profile_COMMON><technique sid="common"><lambert><diffuse>
<color>1 0 0 1</color></diffuse></lambert></technique></profile_COMMON></effect></library_effects>
<library_materials><material id="{MATERIAL}-material" name="{MATERIAL}"><instance_effect url="#tape-effect"/>
</material></library_materials>
<library_geometries>{geometries}</library_geometries>
<library_visual_scenes><visual_scene id="Scene" name="Scene"><node id="base00" name="base00" type="NODE">
<node id="start01" name="start01" type="NODE">{nodes}</node></node></visual_scene></library_visual_scenes>
<scene><instance_visual_scene url="#Scene"/></scene></COLLADA>
""".encode()


def on_headlights(jbeam: str) -> str:
    for side in "LR":
        glass = f'["moskvich2140_headlight_{side}", ["moskvich2140_headlight_{side}"]],'
        if jbeam.count(glass) != 1:
            raise ValueError(f"Expected one lamp in the {side} headlight, not {jbeam.count(glass)}")
        tape = f'["{MATERIAL}_{side}", ["moskvich2140_headlight_{side}"]],'
        jbeam = jbeam.replace(glass, f"{glass}\n         {tape}")
    return jbeam


def material() -> dict:
    stage = {"baseColorFactor": COLOR, "roughnessFactor": 0.5, "metallicFactor": 0}
    return {
        "name": MATERIAL,
        "mapTo": MATERIAL,
        "class": "Material",
        "version": 1.5,
        "activeLayers": 1,
        "Stages": [stage, {}, {}, {}],
        "doubleSided": True,
        "materialTag0": "beamng",
        "materialTag1": "vehicle",
    }


def _glass(model: str, side: str) -> np.ndarray:
    node = re.search(rf'<node id="moskvich2140_headlightglass_{side}".*?</node>', model, re.S)[0]
    mesh_id = re.search(r'<instance_geometry url="#([^"]+)"', node)[1]
    mesh = re.search(rf'<geometry id="{re.escape(mesh_id)}".*?</geometry>', model, re.S)[0]
    corners_at = re.search(r'semantic="POSITION" source="#([^"]+)"', mesh)[1]
    numbers = re.search(
        rf'<source id="{re.escape(corners_at)}".*?<float_array[^>]*>(.*?)</float_array>', mesh, re.S
    )[1]
    points = np.array(numbers.split(), dtype=float).reshape(-1, 3)
    matrix = np.array(re.search(r"<matrix[^>]*>(.*?)</matrix>", node, re.S)[1].split(), dtype=float)
    matrix = matrix.reshape(4, 4)
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def _cross(glass: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Corners and triangles of two strips from corner to corner."""
    low, high = glass.min(0)[[0, 2]], glass.max(0)[[0, 2]]
    middle, half = (low + high) / 2, (high - low) / 2 * REACH
    corners, triangles = [], []
    for slope in (1, -1):
        arm = half * [1, slope] / np.sqrt(2) * 1.15
        across = np.array([-arm[1], arm[0]]) / np.hypot(*arm) * WIDTH / 2
        start = len(corners)
        for share in np.linspace(-1, 1, STEPS + 1):
            for edge in (-1, 1):
                x, z = middle + arm * share + across * edge
                near = np.argsort(np.hypot(glass[:, 0] - x, glass[:, 2] - z))[:6]
                corners.append([x, glass[near, 1].min() - LIFT, z])
        for i in range(STEPS):
            a = start + 2 * i
            triangles += [[a, a + 1, a + 3], [a, a + 3, a + 2]]
    return np.array(corners), np.array(triangles)


def _geometry(name: str, corners: np.ndarray, triangles: np.ndarray) -> str:
    def source(kind: str, values: np.ndarray, axes: str) -> str:
        params = "".join(f'<param name="{axis}" type="float"/>' for axis in axes)
        listed = " ".join(f"{v:.5f}" for v in values.ravel())
        return (
            f'<source id="{name}-{kind}"><float_array id="{name}-{kind}-array" count="{values.size}">{listed}'
            f'</float_array><technique_common><accessor source="#{name}-{kind}-array" count="{len(values)}" '
            f'stride="{len(axes)}">{params}</accessor></technique_common></source>'
        )

    normals = np.tile([0.0, -1.0, 0.0], (len(corners), 1))
    order = " ".join(f"{i} {i} {i}" for i in triangles.ravel())
    return (
        f'<geometry id="{name}-mesh" name="{name}"><mesh>'
        f"{source('positions', corners, 'XYZ')}{source('normals', normals, 'XYZ')}"
        f"{source('map', corners[:, [0, 2]], 'ST')}"
        f'<vertices id="{name}-vertices"><input semantic="POSITION" source="#{name}-positions"/></vertices>'
        f'<triangles material="{MATERIAL}-material" count="{len(triangles)}">'
        f'<input semantic="VERTEX" source="#{name}-vertices" offset="0"/>'
        f'<input semantic="NORMAL" source="#{name}-normals" offset="1"/>'
        f'<input semantic="TEXCOORD" source="#{name}-map" offset="2" set="0"/>'
        f"<p>{order}</p></triangles></mesh></geometry>"
    )


def _node(name: str) -> str:
    return (
        f'<node id="{name}" name="{name}" type="NODE">'
        '<matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>'
        f'<instance_geometry url="#{name}-mesh" name="{name}"><bind_material><technique_common>'
        f'<instance_material symbol="{MATERIAL}-material" target="#{MATERIAL}-material"/>'
        "</technique_common></bind_material></instance_geometry></node>"
    )
