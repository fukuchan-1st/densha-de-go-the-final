"""Import the supplied Tsurumi service and both new JR vehicle variants."""
import argparse
import json
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
bve = SourceFileLoader("tsurumi_bve", str(TOOLS / "import-shinshu-bve.py")).load_module()
vehicles = SourceFileLoader("jr_vehicle_import", str(TOOLS / "import-added-trains.py")).load_module()
OUT = vehicles.ASSETS

CONFIGS = [
    dict(id="e131-1000", name="E131系1000番台", root="train/E131系",
         vehicle="1000-O.txt", maxSpeed=95, mapping={}),
    dict(id="e233-3000-original", name="E233系3000番台", root="train",
         assetRoots=("OriginalData", "ExternalData"), vehicle="OriginalData/Vehicle1.txt",
         maxSpeed=120, mapping={"ats11": "speedOnes", "ats12": "speedTens",
                                "ats13": "speedHundreds", "ats14": "speedKmh",
                                "ats91": "controlVoltage"}),
]

def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--e233-only", action="store_true")
    opts = parser.parse_args()
    if not opts.e233_only:
        master = opts.source / "data/JR鶴見線下り/Route/Map_1205.txt"
        route, parsed = bve.make_route(master, "tsurumi", "鶴見線")
        route["line"] = "tsurumi"
        route["proceduralBuildings"] = True
        route["serviceSpeedKmh"] = 85
        stations = {st["name"]: st for st in route["stations"]}
        branch = stations["浅野"]["s"]
        route["trafficSections"] = [
            dict(sStart=-300, sEnd=branch, tracks=2, source="Provided BVE main segment"),
            dict(sStart=branch, sEnd=route["length"]+300, tracks=1, source="Umi-Shibaura branch"),
        ]
        route["sources"].append("浅野学園鉄道研究部 BVE班 JR鶴見線下り 1205列車")
        route["importNotes"].append("提供データ収録区間は鶴見〜海芝浦。")
        bve.bundle_audio(route, parsed, OUT)
        write_json(OUT / "tsurumi-route.json", route)

        photo = master.parent.parent / "Loading/TsurumiE131.jpeg"
        if photo.exists():
            with vehicles.Image.open(photo) as image:
                image.thumbnail((1200, 800))
                image.convert("RGB").save(OUT / "tsurumi-route-button-v26.webp", quality=86)

    recipes_path = OUT / "vehicle-recipes.json"
    manifest_path = OUT / "vehicles/manifest.json"
    recipes = json.loads(recipes_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for config in CONFIGS:
        if opts.e233_only and config["id"] != "e233-3000-original":
            continue
        recipe, entries = vehicles.import_one(opts.source, config)
        if recipe["id"] == "e131-1000":
            root = opts.source / config["root"] / "Sound"
            recipe["sounds"]["door"] = {}
            for cue, name in (("openright", "Open-2.wav"), ("closeright", "Close.wav")):
                index = max(map(int, entries))+1
                file = f"{index}.mp3"
                subprocess.run(["ffmpeg","-loglevel","error","-y","-i",str(root/name),
                                "-codec:a","libmp3lame","-q:a","4",str(OUT/"vehicles"/recipe["id"]/file)],check=True)
                recipe["sounds"]["door"][cue] = dict(entryIndex=index, entryName=f"Sound/{name}")
                entries[str(index)] = dict(file=file)
        elif recipe["id"] == "e233-3000-original":
            recipe["packId"] = recipe["id"]
            recipe["id"] = "e233-3000"
            recipe["sourceArchive"] = "E233-3000_ver1.072 / OriginalData + ExternalData"
            recipe["rollingSoundIndexes"] = dict(long=0, slab25=3, ballast25=2, bridge=5, tunnel=6)
        recipes["trains"] = [entry for entry in recipes["trains"] if entry["id"] != recipe["id"]] + [recipe]
        manifest["trains"][recipe.get("packId", recipe["id"])] = entries
        print(recipe["id"], recipe["playableSpecs"]["carCount"], "cars,", len(entries), "assets;", recipe["missingReferences"])
    vehicles.helpers.replace_json(recipes_path, recipes)
    vehicles.helpers.replace_json(manifest_path, manifest)
    if not opts.e233_only:
        print(route["direction"], route["length"], len(route["stations"]), len(route["announcementFiles"]))

if __name__ == "__main__":
    main()

