"""Import the supplied Nagano E131 bodies into the local-only model catalog."""
import argparse
from collections import defaultdict
from itertools import product
import gzip
from hashlib import sha256
import importlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

models = importlib.import_module("import-rtm-exteriors")
FACES = {
    "north": ((1, 1, 0), (0, 1, 0), (0, 0, 0), (1, 0, 0)),
    "south": ((0, 1, 1), (1, 1, 1), (1, 0, 1), (0, 0, 1)),
    "west": ((0, 1, 0), (0, 1, 1), (0, 0, 1), (0, 0, 0)),
    "east": ((1, 1, 1), (1, 1, 0), (1, 0, 0), (1, 0, 1)),
    "up": ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)),
    "down": ((0, 0, 1), (1, 0, 1), (1, 0, 0), (0, 0, 0)),
}
BOX = np.array(list(product((0, 1), repeat=3)))
AXES = np.array([-1, 1, -1])
UV_CORNERS = np.array([[0, 0], [1, 0], [1, 1], [0, 1]])
FACE_CORNERS = {face: np.abs(np.asarray(corners) - [1, 0, 0]) for face, corners in FACES.items()}


def affine(node):
    # Bedrock's X mirror and Euler signs are expressed here in source
    # coordinates, before AXES maps the assembled car to the simulator.
    angles = np.asarray(node.get("rotation", [0, 0, 0])) * [-1, 1, -1]
    rotation = Rotation.from_euler("xyz", angles, degrees=True).as_matrix()
    pivot = np.array(node.get("pivot", [0, 0, 0]))
    return rotation, pivot - rotation @ pivot


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def door_bones(source):
    animations = load_json(source / "animations/mtc3151_1.animation.json")["animations"]
    prefix = "animation.mtc3151_1."
    names = set()
    for action in ("open_left", "open_right"):
        for name, animation in animations[prefix + action]["bones"].items():
            if name.lower().startswith("door") and isinstance(animation.get("position"), dict):
                names.add(name)
    return names


def read_parts(source, entity):
    geometry = load_json(source / f"models/entity/mtc3151_{entity}.json")["minecraft:geometry"][0]
    description = geometry["description"]
    dim = np.array([description["texture_width"], description["texture_height"]])
    skin = source / f"textures/entity/mtc8174_{entity}.png"
    if not skin.is_file():
        skin = source / f"textures/entity/mtc3151_{entity}.png"
    name = "e131-200-" + sha256(skin.read_bytes()).hexdigest()[:16] + ".webp"
    with Image.open(skin) as original:
        image = original.convert("RGBA")
        image.save(models.OUTPUT / name, lossless=True, method=4)
        alpha = np.asarray(image)[:, :, 3]
    material = {"color": [1, 1, 1], "alpha": 1, "texture": "local-rtm/" + name}
    transforms, parts, pantograph = {}, [], []
    bones = door_bones(source)
    pixels = np.array([alpha.shape[1], alpha.shape[0]])
    for bone in geometry["bones"]:
        label = bone["name"]
        parent = bone.get("parent")
        parent_rotation, parent_offset, door, roof_equipment = transforms.get(
            parent, (np.eye(3), np.zeros(3), None, False))
        roof_equipment = roof_equipment or label == "KZ_PS33_c1"
        rotation, offset = affine(bone)
        bone_rotation = parent_rotation @ rotation
        bone_offset = parent_rotation @ offset + parent_offset
        # The authored antenna bases float above the exported roof at y=48.13.
        # Move each mounting assembly as a unit so the stalk still meets its base.
        bone_offset[1] -= {"antenna_c2": 2.65, "antenna_c3": 2.65, "antenna_c4": 2.10}.get(label, 0)
        if label in bones and door is None:
            door = label
        transforms[label] = (bone_rotation, bone_offset, door, roof_equipment)
        faces = pantograph if roof_equipment else parts
        for cube in bone.get("cubes", []):
            rotation, shift = affine(cube)
            rotation = bone_rotation @ rotation
            shift = bone_rotation @ shift + bone_offset
            inflate = cube.get("inflate", 0)
            origin = np.array(cube["origin"]) - inflate
            size = np.array(cube["size"]) + 2 * inflate
            bounds = (origin + BOX * size) @ rotation.T + shift
            # Animated pieces parked far outside the carriage include
            # alternate controls and destination displays.
            if np.any(bounds.min(axis=0) < [-28, -13, -339]) or np.any(bounds.max(axis=0) > [28, 73, 16]):
                continue
            for face, face_uv in cube["uv"].items():
                coord = np.array(face_uv["uv"])
                extent = np.array(face_uv["uv_size"])
                quad = (origin + FACE_CORNERS[face] * size) @ rotation.T + shift
                turns = face_uv.get("uv_rotation", 0) // 90
                if face in ("up", "down"):
                    turns += 2
                tex = (coord + np.roll(UV_CORNERS, turns, axis=0) * extent) / dim
                # Blockbench can assign one palette texel to a whole face using
                # a zero UV extent, for example on the pantograph and its insulators.
                fixed = extent == 0
                tex[:, fixed] = (np.floor(coord[fixed] / dim[fixed] * pixels[fixed]) + .5) / pixels[fixed]
                middle = (tex.mean(axis=0) * pixels).astype(int)
                u, v = np.clip(middle, [0, 0], [alpha.shape[1] - 1, alpha.shape[0] - 1])
                glass = bool(8 < alpha[v, u] < 223)
                tex[:, 1] = 1 - tex[:, 1]
                for ids in ([0, 1, 2], [0, 2, 3]):
                    faces.append((quad[ids], tex[ids], glass, door))
    return parts, pantograph, material


def center_body(parts):
    for points, uv, glass, door in parts:
        for body, texture in clip_end(points, uv, -285):
            yield body, texture, glass, door
        for end, texture in clip_end(points, uv, -35):
            reflected = end[[0, 2, 1]].copy()
            reflected[:, 2] = -320 - reflected[:, 2]
            yield reflected, texture[[0, 2, 1]], glass, None


def clip_end(points, texture, plane):
    polygon = np.column_stack((points, texture))
    if polygon[:, 2].max() < plane:
        return
    trimmed = []
    for a, b in zip(polygon, np.roll(polygon, -1, axis=0)):
        if a[2] >= plane:
            trimmed.append(a)
        if (a[2] >= plane) != (b[2] >= plane):
            trimmed.append(a + (b - a) * ((plane - a[2]) / (b[2] - a[2])))
    for i in range(1, len(trimmed) - 1):
        triangle = np.array([trimmed[0], trimmed[i], trimmed[i + 1]])
        yield triangle[:, :3], triangle[:, 3:]


def separate_door_leaves(parts):
    static, moving = [], defaultdict(list)
    for record in parts:
        if record[3]:
            moving[record[3]].append(record)
        else:
            static.append(record)
    for door, records in moving.items():
        ordered = sorted(records, key=lambda record: record[0][:, 2].mean())
        last, slot = None, 0
        for points, uv, glass, _ in ordered:
            z = points[:, 2].mean()
            if last is not None and z - last > 32:
                slot += 1
            static.append((points, uv, glass, (door, slot)))
            last = z
    return static


def export(role, parts, material, source):
    groups, door_points = defaultdict(list), defaultdict(list)
    parts = separate_door_leaves(parts)
    for points, _, _, door in parts:
        if door:
            door_points[door].append(points)
    leaves = {}
    for side in (-1, 1):
        ordered = []
        for door, points in door_points.items():
            center = np.concatenate(points).mean(axis=0)
            if int(np.sign(-center[0])) == side and abs(center[0]) > 18:
                ordered.append(((-160 - center[2]) / 16, door))
        ordered.sort()
        for left, right in zip(ordered[::2], ordered[1::2]):
            if not .2 < right[0] - left[0] < 1.5:
                continue
            for direction, (_, door) in ((-1, left), (1, right)):
                leaves[door] = {"side": side, "center": float(round((left[0] + right[0]) / 2, 4)),
                                "direction": direction, "travel": .64}
    for points, uv, glass, door in parts:
        points = (points + [0, 10, 160]) * AXES / 16
        normal = models.normal(points.tolist())
        if normal is not None:
            groups[(glass, door if door in leaves else None)].extend(
                (*point, *normal, *tex) for point, tex in zip(points, uv))
    key = "e131-200-nagano-restored-" + role
    vertices, indices, ranges, seen = [], [], [], {}
    for (glass, door), group in groups.items():
        start = len(indices)
        for vertex in group:
            packed = tuple(round(value, 5) for value in vertex)
            if packed not in seen:
                seen[packed] = len(vertices)
                vertices.append(packed)
            indices.append(seen[packed])
        item = {"start": start, "count": len(group), "material": {**material, "glass": glass}}
        if door:
            item["doorLeaf"] = leaves[door]
        ranges.append(item)
    # Keep millimetre-sized panel overlaps distinct at the ends of a 20 m car.
    for suffix, data, dtype in (("bin", vertices, "<f4"), ("idx", indices, "<u4")):
        (models.OUTPUT / f"{key}.{suffix}.gz").write_bytes(
            gzip.compress(np.asarray(data, dtype=dtype).tobytes(), compresslevel=6, mtime=0))
    print(role, len(indices) // 3, "triangles;", len(leaves), "animated door leaves")
    return {"file": f"local-rtm/{key}.bin.gz", "indexFile": f"local-rtm/{key}.idx.gz", "stride": 8,
            "componentType": "float32", "groups": ranges, "source": source, "authoredGlass": True}


def install(source):
    models.OUTPUT.mkdir(parents=True, exist_ok=True)
    head, pantograph, front_skin = read_parts(source, 1)
    tail, rear_equipment, rear_skin = read_parts(source, 4)
    roles = ["head", "middle", "tail"]
    models.save_models({"e131": {
        "source": "Nagano E131-200 resource pack",
        "rtm": True, "carCount": 3, "formations": {3: roles, 6: roles * 2},
        "roleRotations": dict.fromkeys(roles, 0),
        "variants": {
            "head": export("head", head + pantograph, front_skin, "models/entity/mtc3151_1.json"),
            "middle": export("middle", list(center_body(head)) + pantograph, front_skin, "cabless derivative of mtc3151_1"),
            "tail": export("tail", tail + rear_equipment, rear_skin, "models/entity/mtc3151_4.json"),
        }
    }})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resource_pack", type=Path)
    install(parser.parse_args().resource_pack)


if __name__ == "__main__":
    main()
