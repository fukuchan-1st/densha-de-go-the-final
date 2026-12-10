"""313系(train/313-8506)の運転台・効果音・性能を取り込み、中央西線の 313系シナリオを登録する。

使い方: python tools/import-chuo-west-313.py <dengo_thef>

素材は BVE4 形式(Train.dat / panel2.cfg / sound.cfg)。panel2.cfg と sound.cfg は BVE5 と同じ書式なので
import-added-trains.py の panel_for / audio_for をそのまま使い、Train.dat から次の値を作る。
- #ACCELERATION(各ノッチの a0,a1,v1,v2,e)→ 速度別加速度表(performance.power.force)
- #MOTOR_P1/P2・#MOTOR_B1/B2(0.2km/h 刻み、音番号・音程%・音量/128)→ motorNoise の volume / frequency 表
- #PERFORMANCE の減速度、#PRESSURE の常用/非常 BC 圧、#HANDLE のノッチ数、#CAR の編成、#COCKPIT の視点
運転台の計器は step.dll のパネル番号で動く:
  ats40 = 力行ノッチ表示(0=N, 1〜5=P1〜P5)、ats30 = 制動ノッチ表示(1=抑速, 2〜8=B1〜B7, 9=非常)、
  ats2 = P電源、ats6 = ATS-P(常時点灯)。速度・BC/MR・時計・戸閉灯は BVE 標準の kmph/bc/mr/hour/min/sec/door。
"""
import argparse
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
added = importlib.import_module("import-added-trains")

ROOT = Path(__file__).resolve().parents[1]
PANEL_313 = {"ats40": "powerIndex", "ats30": "brakeIndex", "ats2": "always", "ats6": "always"}
CONFIG = dict(id="313", name="313系", root="train/313-8506/313-8506", vehicle="Train.dat", maxSpeed=120,
              mapping=PANEL_313)
# 中央西線で 313系が受け持つ普通・快速。路線データは既存の名古屋発マップを使い、多治見から中津川へ延長される。
CHOICES = [
    ["chuo-west-637m", "313", "普通 637M", {"from": "名古屋", "to": "多治見", "pattern": "source", "carCount": 4}],
    # 夜の普通。1607M(元データは高蔵寺まで)は延長区間が上り線位置を走るため、多治見まで元データがある 5771M を使う。
    ["chuo-west-5771m", "313", "普通 5771M", {"from": "名古屋", "to": "多治見", "pattern": "source", "carCount": 4}],
    ["chuo-west-2705m", "313", "快速 2705M", {"from": "名古屋", "to": "多治見", "pattern": "source", "carCount": 6}],
]


def sections(path):
    result, name = {}, None
    for line in path.read_text(encoding="cp932").splitlines():
        line = line.split(";", 1)[0].strip()
        if line.startswith("#"):
            name = line[1:].strip().upper()
            result[name] = []
        elif name and line:
            result[name].append([float(value) for value in line.split(",")])
    return result


def acceleration(curve, kmh):
    """openBVE の Train.dat 加速度式(km/h/s)。"""
    a0, a1, v1, v2, e = curve
    if a1 <= 0:
        return 0.0
    if kmh < v1:
        return a0 + (a1 - a0) * kmh / v1
    if kmh < v2:
        return a1 * v1 / kmh
    return a1 * v1 * v2 ** (e - 1) / kmh ** e


def motor_tables(tracks, label, sounds):
    """2本の音トラックを、音番号ごとの列(BVE5 の motornoise 表と同じ形)へまとめる。"""
    columns = max(sounds) + 1
    volume_rows, pitch_rows = [], []
    last_pitch = [1.0] * columns
    for row in range(0, min(len(track) for track in tracks), 5):  # 1km/h ごと
        volume = [0.0] * columns
        for track in tracks:
            index, pitch, gain = track[row]
            index = int(index)
            if 0 <= index < columns and gain > 0 and gain / 128 >= volume[index]:
                volume[index] = round(gain / 128, 4)
                last_pitch[index] = round(pitch / 100, 4)
        speed = round(row * 0.2, 1)
        volume_rows.append([speed, *volume])
        pitch_rows.append([speed, *last_pitch])
    source = "Train.dat #" + label
    return {"volume": {"source": source, "labels": [], "rows": volume_rows},
            "frequency": {"source": source, "labels": [], "rows": pitch_rows}}


def import_313(base):
    bundle = added.Bundle(base, CONFIG)
    train = bundle.source / "Train.dat"
    data = sections(train)
    panel = added.panel_for(bundle, bundle.source / "panel2.cfg")
    for digit in panel.get("speedDigits", {}).values():
        digit["blankLeading"] = True
    sounds = added.audio_for(bundle, bundle.source / "sound.cfg")
    motor_ids = sorted(int(key) for key in sounds.get("motor", {}))
    motor_noise = {"power": motor_tables([data["MOTOR_P1"], data["MOTOR_P2"]], "MOTOR_P1/P2", motor_ids),
                   "brake": motor_tables([data["MOTOR_B1"], data["MOTOR_B2"]], "MOTOR_B1/B2", motor_ids)}
    _, notches, brakes, _ = (int(row[0]) for row in data["HANDLE"][:4])
    curves = [row for row in data["ACCELERATION"][:notches]]
    force_rows = [[kmh, *[round(acceleration(curve, kmh), 4) for curve in curves]] for kmh in range(0, 131)]
    performance = {"power": {"force": {"source": "Train.dat #ACCELERATION", "labels": [f"P{i}" for i in range(1, notches + 1)],
                                       "rows": force_rows, "method": "openBVE の a0,a1,v1,v2,e 式で求めた km/h/s(比率として使用)"}}}
    service = float(data["PERFORMANCE"][0][0])
    bc_service, bc_emergency, mr_low, mr_high = (float(row[0]) for row in data["PRESSURE"][:4])
    motor_mass, motors, trailer_mass, trailers, car_length, front_motor = (row[0] for row in data["CAR"][:6])
    cockpit = [row[0] / 1000 for row in data["COCKPIT"][:3]]
    holding = 1  # step.dll は制動1段目を抑速として扱う(制動表示のコマ1が「抑速」)。
    rates = [0.0, 0.0, *[round(i / (brakes - holding), 4) for i in range(1, brakes - holding + 1)], round(bc_emergency / bc_service, 4)]
    specs = {"powerNotches": notches, "brakeNotches": brakes, "holdingNotches": 0, "carCount": int(motors + trailers),
             "massKg": (motor_mass * motors + trailer_mass * trailers) * 1000, "carLengthM": round(car_length),
             "doorCloseSeconds": 4.0, "firstCar": "M" if front_motor else "T",
             "viewpoint": {"x": str(cockpit[0]), "y": str(cockpit[1]), "z": str(cockpit[2])},
             "startingAccelerationKmhPerSecondApprox": curves[-1][0],
             "startingAccelerationMethod": "Train.dat #ACCELERATION 最高ノッチの a0",
             "brakeSystem": {"kind": "ECB", "maxServiceKpa": bc_service, "pressureRates": rates,
                             "reservoirLowerKpa": mr_low, "reservoirUpperKpa": mr_high},
             "serviceBrakeKmhPerSecond": service, "serviceBrakeSource": "Train.dat #PERFORMANCE first value"}
    labels = ["EB", *[f"B{i}" for i in range(brakes - holding, 0, -1)], "抑速", "N", *[f"P{i}" for i in range(1, notches + 1)]]
    recipe = {"id": CONFIG["id"], "name": CONFIG["name"], "sourceArchive": "313-8506", "sourceVehicle": "Train.dat",
              "sourceSpecs": specs, "playableSpecs": {**specs, "maxSpeedKmh": CONFIG["maxSpeed"]}, "notchLabels": labels,
              "panel": panel, "sounds": sounds, "motorNoise": motor_noise, "performance": performance,
              "subjectMappings": {"common": added.COMMON, "vehicle": PANEL_313}, "missingReferences": bundle.missing,
              "serviceBrakeKmhPerSecond": service,
              "emergencyBrakeKmhPerSecond": round(service * bc_emergency / bc_service, 2),
              "notes": ["提供BVE4データ(313-8506)の運転台・効果音・Train.dat 性能を参照。step.dll のATS処理は再現範囲外。",
                        "モーター音は Train.dat の #MOTOR 表(0.2km/h刻み)を 1km/h ごとに読み替えた。"],
              "rollingSoundIndexes": {"long": 0, "slab25": 1, "ballast25": 2, "bridge": 3, "tunnel": 4}}
    return recipe, bundle.entries


def add_choices():
    path = ROOT / "dist/assets/final/chuo-west-services.json"
    choices = [row for row in json.loads(path.read_text(encoding="utf-8")) if row[1] != "313"]
    choices += [row for row in CHOICES if (ROOT / f"dist/assets/final/{row[0]}-route.json").is_file()]
    path.write_text(json.dumps(choices, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--choices-only", action="store_true")
    args = parser.parse_args()
    if not args.choices_only:
        recipes_path, manifest_path = added.ASSETS / "vehicle-recipes.json", added.ASSETS / "vehicles/manifest.json"
        recipes, manifest = [json.loads(p.read_text(encoding="utf-8")) for p in (recipes_path, manifest_path)]
        target = added.ASSETS / "vehicles" / CONFIG["id"]
        if target.is_dir():
            for old in target.iterdir():
                old.unlink()
        recipe, entries = import_313(args.source.resolve(strict=True))
        recipes["trains"] = [row for row in recipes["trains"] if row["id"] != recipe["id"]] + [recipe]
        manifest["trains"][recipe["id"]] = entries
        added.helpers.replace_json(recipes_path, recipes)
        added.helpers.replace_json(manifest_path, manifest)
        print(recipe["id"], len(recipe["panel"]["elements"]), "panel elements", len(entries), "assets",
              recipe["missingReferences"])
    add_choices()


if __name__ == "__main__":
    main()
