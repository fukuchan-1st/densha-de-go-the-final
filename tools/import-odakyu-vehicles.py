"""Import the supplied Odakyu 1000, 3000 (1st batch), 4000 and 8000 vehicles.

運転台・性能・音は oer-meel 氏の BVE 車両データ、外観は umikyuT 氏の
小田急小田原線BVE路線に含まれる他列車モデル(Structures/odakyuT/train)。
Each recipe is checked with the simulator's own driveStep(): the train
must reach its maximum speed on level track in the top power notch.

usage: python tools/import-odakyu-vehicles.py <dengo_thef folder>
"""
import argparse
from collections import defaultdict
import json
import math
import struct
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
vehicles = SourceFileLoader("odakyu_vehicle_import", str(TOOLS / "import-added-trains.py")).load_module()
ASSETS = vehicles.ASSETS
OPPOSING = ROOT / "dist/assets/opposing"
ROUTE_DIR = "data/odakyuline_yuen/odakyuline_yuen/小田急小田原線【新宿～向ヶ丘遊園】"

CONFIGS = [
    dict(id="oer1000", name="小田急1000形", root="train/odakyu1000/oer-meel/odakyu1000", vehicle="Vehicle.txt",
         maxSpeed=100, model="1000", cropY=610, formations={6: ["head", "motor", "middle", "middle", "motor", "tail"],
                                                 10: ["head", "motor", "middle", "middle", "motor", "tail", "head", "motor", "motor", "tail"]}),
    dict(id="oer3000-1", name="小田急3000形1次車", root="train/oer3000v1_210302/oer-meel/odakyu3000_v1", vehicle="Vehicle.txt",
         maxSpeed=110, model="3000", formations={6: ["head", "motor", "middle", "motor", "middle", "tail"],
                                                 10: ["head", "motor", "middle", "motor", "middle", "tail", "head", "motor", "motor", "tail"]}),
    dict(id="oer4000", name="小田急4000形", root="train/odakyu4000/oer-meel/odakyu4000", vehicle="Vehicle1.txt",
         maxSpeed=110, model="4000", formations={10: ["head", "middle", "motor", "middle", "middle", "middle", "motor", "middle", "motor", "tail"]}),
    dict(id="oer8000", name="小田急8000形", root="train/oer8000_210302/oer-meel/odakyu8000", vehicle="VehicleAf_10r.txt",
         maxSpeed=100, model="8000", cropY=150, formations={6: ["head", "motor", "middle", "motor", "middle", "tail"],
                                                 10: ["head", "motor", "middle", "motor", "middle", "tail", "head", "motor", "motor", "tail"]}),
]
for config in CONFIGS:
    config.setdefault("mapping", {})

# ---------------------------------------------------------------- exteriors
namespace = {"__file__": str(TOOLS / "import-opposing-structures.py")}
exec((TOOLS / "import-opposing-structures.py").read_text(encoding="utf-8").split("e233head=")[0], namespace)
namespace["OUT"] = OPPOSING


def texture(path, name):
    if not name:
        return None
    import hashlib
    from PIL import Image
    candidate = path.parent / name.replace("\\", "/")
    if not candidate.exists():
        candidate = next((p for p in path.parent.rglob("*") if p.name.lower() == Path(name.replace("\\", "/")).name.lower()), None)
    if not candidate:
        return None
    key = "player-" + hashlib.sha256(candidate.read_bytes()).hexdigest()[:16] + ".webp"
    if not (OPPOSING / key).exists():
        image = Image.open(candidate).convert("RGBA")
        image.thumbnail((512, 512))
        image.save(OPPOSING / key, quality=82, method=6)
    return key


namespace["texture"] = texture


def export(id, role, groups, sources):
    stride = 8
    vertices, indices, lookup, metadata = [], [], {}, []
    points = [v[i:i + 3] for v in groups.values() for i in range(0, len(v), 8)]
    low = [min(p[c] for p in points) for c in range(3)]
    high = [max(p[c] for p in points) for c in range(3)]
    center = [(low[c] + high[c]) / 2 for c in range(3)]
    for material, values in groups.items():
        start = len(indices)
        for i in range(0, len(values), 8):
            v = list(values[i:i + 8])
            v[0] -= center[0]
            v[2] -= center[2]
            key = struct.pack("<" + "f" * stride, *v)
            if key not in lookup:
                lookup[key] = len(vertices) // stride
                vertices.extend(v)
            indices.append(lookup[key])
        metadata.append({"start": start, "count": len(indices) - start, "material": json.loads(material)})
    file, indexfile = f"player-{id}-{role}.bin", f"player-{id}-{role}.idx"
    (OPPOSING / file).write_bytes(struct.pack("<" + "e" * len(vertices), *vertices))
    (OPPOSING / indexfile).write_bytes(struct.pack("<" + "I" * len(indices), *indices))
    return {"file": file, "indexFile": indexfile, "componentType": "float16", "stride": stride, "groups": metadata,
            "vertices": len(vertices) // stride, "bounds": [low, high], "source": sources}


def import_exterior(source, config):
    folder = source / ROUTE_DIR / "Structures/odakyuT/train" / config["model"]
    roles = {"head": "t.x", "motor": "cp.x", "middle": "c.x", "tail": "h.x"}
    variants = {}
    for role, name in roles.items():
        groups = defaultdict(list)
        for key, values in namespace["mesh"](folder / name).items():
            groups[key].extend(values)
        variants[role] = export(config["id"], role, groups, [f"{ROUTE_DIR}/Structures/odakyuT/train/{config['model']}/{name}"])
    return {"carCount": max(config["formations"]), "variants": variants, "formations": {str(k): v for k, v in config["formations"].items()},
            "formation": config["formations"][max(config["formations"])], "frontRotation": 0, "tailRotation": 0,
            "source": "umikyuT 小田急小田原線【新宿～向ヶ丘遊園】 BVE 他列車モデル"}


# ------------------------------------------------------------- performance
def power_check(recipe):
    """Run the simulator's own physics until the top notch stops gaining speed."""
    script = """
import {driveStep,createJourney,controlsFor} from './dist/final-model.js';
const recipe=JSON.parse(process.argv[1]);const c=controlsFor(recipe);
const st={s:0,v:0,notch:c.max,doors:false,elapsed:0};let t=0,mark={};
while(t<600){driveStep(st,recipe,.1,0);t+=.1;const k=Math.floor(st.v*3.6/10)*10;if(!(k in mark))mark[k]=Math.round(t);}
console.log(JSON.stringify({top:Math.round(st.v*36)/10,max:recipe.playableSpecs.maxSpeedKmh,marks:mark}));
"""
    light = {k: recipe[k] for k in ("notchLabels", "playableSpecs", "performance")}
    out = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(light)], cwd=ROOT,
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def repair_power(recipe):
    """Use the standard notch-proportional estimate when the source table cannot reach top speed."""
    result = power_check(recipe)
    if result["top"] >= result["max"] - .5:
        return result
    power = recipe["performance"].get("power", {})
    if "force" in power:
        power["sourceForceUnused"] = {"labels": power["force"].get("labels"), "rows": power["force"]["rows"],
                                      "reason": "最高速度まで加速できないため不使用"}
        del power["force"]
    recipe["notes"].append("力行は標準の求め方(段数比例・速度で減衰)。提供の引張力表では最高速度に届かないため。")
    return power_check(recipe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    opts = parser.parse_args()
    recipes_path, manifest_path = ASSETS / "vehicle-recipes.json", ASSETS / "vehicles/manifest.json"
    recipes = json.loads(recipes_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    exteriors = json.loads((OPPOSING / "manifest.json").read_text(encoding="utf-8"))
    for config in CONFIGS:
        recipe, entries = vehicles.import_one(opts.source, config)
        recipe["line"] = "odakyu"
        if "cropY" in config:  # 計器の上端が画面の半分より下に来るよう運転台を下げる
            recipe["panel"]["crop"]["y"] = config["cropY"]
        recipe["exteriorSource"] = "umikyuT 小田急小田原線BVE 他列車モデル"
        recipe["notes"].append("運転台・音・性能は oer-meel 氏の小田急車両データ。ATSプラグイン(OdakyuAts.dll)の表示は再現範囲外。")
        check = repair_power(recipe)
        recipe["powerCheck"] = check
        recipes["trains"] = [t for t in recipes["trains"] if t["id"] != recipe["id"]] + [recipe]
        manifest["trains"][recipe["id"]] = entries
        exteriors["models"][recipe["id"]] = import_exterior(opts.source, config)
        print(recipe["id"], recipe["sourceSpecs"]["carCount"], "cars", len(entries), "assets;",
              "notches", recipe["notchLabels"], "accel", recipe["playableSpecs"]["startingAccelerationKmhPerSecondApprox"],
              "top", check["top"], "/", check["max"], "time to", {k: v for k, v in check["marks"].items() if int(k) % 20 == 0},
              "missing", len(recipe["missingReferences"]), flush=True)
    vehicles.helpers.replace_json(recipes_path, recipes)
    vehicles.helpers.replace_json(manifest_path, manifest)
    (OPPOSING / "manifest.json").write_text(json.dumps(exteriors, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
