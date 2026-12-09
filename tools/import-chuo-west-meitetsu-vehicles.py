"""Bundle supplied local-only Chuo West and Meitetsu vehicle assets."""
import argparse
import gzip
import importlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import shutil

v = importlib.import_module("import-added-trains")
rtm = importlib.import_module("import-rtm-exteriors")
bve = importlib.import_module("import-yagan-bve")
TOOLS = Path(__file__).resolve().parent
# DigitalMeter.ini: ats216 = 速度/0.1、ats217-219 = 速度の百・十・一の位、ats116/117 = BC/MR(ats115/118 の写し)。
# DigitalNotch.ini: ats122/123 = 力行/制動ノッチ(ats119/120 の写し)。ats19 = 知らせ灯、ats2/ats6 = P電源/ATS-P 表示。
PANEL_315 = {"ats216": "speedKmh", "ats217": "speedHundreds", "ats218": "speedTens", "ats219": "speedOnes",
             "ats116": "brakeCylinderKpa", "ats117": "mainReservoirKpa", "ats122": "powerIndex", "ats123": "brakeIndex",
             "ats19": "doorClosed", "ats135": "always", "ats2": "always", "ats6": "always"}
# RealAnalogGauge: ats240 = 速度計(SpeedoMeter.csv の角度表)。ats115/118 = BC/MR、ats120 = 制動ノッチ、ats121 = 架線電圧。
PANEL_211_5000 = {"ats240": "speedGaugeAngleEncoded", "ats115": "brakeCylinderKpa", "ats118": "mainReservoirKpa",
                  "ats120": "brakeIndex", "ats121": "lineVoltage", "ats19": "doorClosed", "ats135": "always",
                  "ats2": "always", "ats6": "always"}
PANEL_SCALES = {"315": {"ats216": 10}}  # パネル値 = 速度 × 10

def finish_panel(recipe):
    """プラグイン値の倍率を針の目盛り範囲に戻し、速度の上位桁は BVE と同じく 0 を表示しない。"""
    for element in recipe["panel"]["elements"]:
        scale = PANEL_SCALES.get(recipe["id"], {}).get(element["subject"])
        if scale:
            for key in ("minimum", "maximum"):
                if key in element:
                    element[key] /= scale
    for digit in recipe["panel"].get("speedDigits", {}).values():
        if digit["place"] > 1:
            digit["blankLeading"] = True
    return recipe

CONFIG = [
    dict(id="mei1200", name="名鉄1200系", root=".", vehicle="mei1200_R/1514.txt", maxSpeed=120,
         mapping={}, assetRoots=("mei1200_R", "jiho")),
    dict(id="mei3120", name="名鉄3100系", root="train/mei3120F_yutayuki", vehicle="Vehicle_3120.txt", maxSpeed=120, mapping={}),
    # 315系・211系5000番台の計器は JR東海用プラグインのパネル番号(ats*)で動く。
    # DigitalMeter.ini / DigitalNotch.ini / RealAnalogGauge の割り当てに合わせて本作の値へ対応づける。
    dict(id="315", name="315系", root="data/kuusemi/315", vehicle="Vehicle_315-22.txt", maxSpeed=130,
         mapping=PANEL_315),
    dict(id="211-5000", name="211系5000番台", root="data/kuusemi/211-5000", vehicle="vehicle_4M4T_centralNS.txt", maxSpeed=110,
         mapping=PANEL_211_5000, calibrations={"ats240": "Ats/4M4T/x64/RealAnalogGauge/SpeedoMeter.csv"}),
]

def clock_assets(stage, source, clock_zip):
    shutil.copytree(source / "train/mei1200_R", stage / "mei1200_R", dirs_exist_ok=True)
    (stage / "jiho").mkdir()
    with ZipFile(clock_zip) as archive:
        for hour in range(1, 13):
            path = f"jiho/{hour}.wav"
            (stage / path).write_bytes(archive.read(path))

def import_vehicles(source, clock_zip):
    recipes_path, manifest_path = v.ASSETS/"vehicle-recipes.json", v.ASSETS/"vehicles/manifest.json"
    recipes, manifest = [json.loads(p.read_text(encoding="utf-8")) for p in (recipes_path,manifest_path)]
    def save(recipe, entries):
        recipes["trains"] = [row for row in recipes["trains"] if row["id"]!=recipe["id"]] + [recipe]
        manifest["trains"][recipe["id"]] = entries
        print(recipe["id"], len(entries), "assets", recipe["missingReferences"][:7], flush=True)
    with TemporaryDirectory() as temp:
        stage = Path(temp)
        clock_assets(stage, source, clock_zip)
        for cfg in CONFIG:
            recipe, entries = v.import_one(stage if cfg["id"]=="mei1200" else source, cfg)
            finish_panel(recipe)
            if cfg["id"]=="mei1200":
                chimes = {}
                target = v.ASSETS/"vehicles"/"mei1200"
                for hour in range(1,13):
                    relative = f"jiho/{hour}.wav"
                    filename = f"hour-{hour}.wav"
                    index = 1000+hour
                    shutil.copyfile(stage/relative,target/filename)
                    entries[str(index)] = {"file":filename}
                    chimes[hour] = {"entryIndex":index,"entryName":relative,"mixCategory":"se"}
                recipe["sourceArchive"] = "mei1200_R + 時報セット"
                recipe["hourChimes"] = chimes
            save(recipe, entries)
    # The route package supplies a 2000 exterior but no player cab.
    prototype = next(x for x in recipes["trains"] if x["id"]=="mei3120")
    specs = {**prototype["playableSpecs"], "carCount":4, "carLengthM":19, "maxSpeedKmh":120}
    blank = dict(this={"origin":[800,300]}, crop={"x":0,"y":0,"width":1600,"height":900}, elements=[])
    save(dict(id="mei2000", name="名鉄2000系", sourceArchive="20211119", panel=blank,
              packId="mei3120", playableSpecs=specs, sourceSpecs={}, sounds={"door":prototype["sounds"].get("door",{})}, motorNoise={}, performance={},
              notchLabels=prototype["notchLabels"], subjectMappings={"vehicle":{},"common":{}},
              missingReferences=[], notes=["提供外装を使用。運転台・走行音は未収録。ドア音と編成性能は暫定値。"]), {})
    v.helpers.replace_json(recipes_path, recipes)
    v.helpers.replace_json(manifest_path, manifest)

def import_meitetsu_exteriors(source):
    folder = source / "data/20211119/名鉄名古屋本線"
    rows = {row[0]:row[1] for row in bve.rows(folder/"str.csv") if len(row)>1 and row[1]}
    parser_path = TOOLS / "import-opposing-structures.py"
    ns = {"__file__":str(parser_path)}
    exec(compile(parser_path.read_text(encoding="utf-8").split("e233head=")[0], str(parser_path), "exec"), ns)
    old_out = rtm.OUTPUT
    old_out.mkdir(parents=True,exist_ok=True)
    ns["OUT"] = old_out
    chuo = source / "data/kuusemi/Chuo West Line/Structures/RONS BVE/211-5000"
    manifest = old_out / 'manifest.json'
    current = json.loads(manifest.read_text(encoding='utf8'))['models'] if manifest.is_file() else {}
    models = {}
    for ident, keys in {"mei1200":["1000","1060","1260","1210","1460","1410"],
                        "mei3120":["3160","3260"], "mei2000":["2001","2051","2151","2101"],
                        "211-5000":["211-5000Mc.x","210-5000M.x","211-5000T.x","210-5000Tc.x"]}.items():
        if ident in {'mei1200', 'mei3120'} and current.get(ident, {}).get('variants', {}).get('head', {}).get('indexFile'):
            continue  # Preserve the RTM body when refreshing BVE assets.
        roles = ["head", *[f"car{i}" for i in range(2,len(keys))], "tail"]
        variants = {}
        for role, key in zip(roles,keys,strict=True):
            path = chuo / key if ident=="211-5000" else folder / rows[key].replace("\\","/")
            variant = ns["convert"](ident,role,[path])
            asset = old_out/variant["file"]
            gz = asset.with_suffix(".bin.gz")
            gz.write_bytes(gzip.compress(asset.read_bytes(),compresslevel=6,mtime=0))
            asset.unlink()
            variant["file"] = "local-rtm/"+gz.name
            variant["source"] = [str(path.relative_to(source/"data"))]
            variant["authoredGlass"] = True
            for group in variant["groups"]:
                if texture := group["material"]["texture"]:
                    group["material"]["texture"] = "local-rtm/"+texture
            variants[role] = variant
        # The .x bodies are already aligned to the orientation of their BVE formation.
        formations={len(roles):roles}
        if ident=="211-5000":
            formations[8]=roles*2
        if ident=="mei3120":
            formations[6]=roles*3
        models[ident] = dict(rtm=True, variants=variants, carCount=len(roles), formations=formations)
    if ns["missing"]:
        print("Missing exterior texture references:", len(ns["missing"]), ns["missing"][:5])
    rtm.save_models(models)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("clock_zip",type=Path)
    parser.add_argument("--exteriors-only",action="store_true")
    args=parser.parse_args()
    if not args.exteriors_only:
        import_vehicles(args.source,args.clock_zip)
    import_meitetsu_exteriors(args.source)

if __name__=="__main__":
    main()
