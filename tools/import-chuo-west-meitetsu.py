"""Import the provided Chuo West and Meitetsu BVE routes for the local edition."""
import argparse
import importlib
import json
from pathlib import Path

bve = importlib.import_module("import-shinshu-bve")
OUT = Path(__file__).resolve().parents[1] / "dist/assets/final"
LOCAL_211 = {"637M", "637M_r", "5771M"}
SHINANO = {"1002M": (2, 8), "1012M": (12, 8), "2016M": (16, 10)}

MEITETSU = {"9": ("mei2000", "ミュースカイ9号"), "11": ("mei2000", "ミュースカイ11号"),
            "161": ("mei1200", "特急161列車"), "311": ("mei1200", "特急311列車"),
            "1621": ("mei3120", "急行1621列車")}

def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8")

def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("data", type=Path)
    arg.add_argument("line", choices=("chuo-west", "meitetsu", "shinano"))
    arg.add_argument("maps", nargs="+")
    opts = arg.parse_args()
    if opts.line == "chuo-west":
        directory = opts.data / "kuusemi/Chuo West Line"
        targets = [(path+".txt", "chuo-west" if path=="137M" else "chuo-west-"+path.lower(),
                    "383" if path in {"1011M","8031M","9913M"} else "211-5000" if path in LOCAL_211 else "315",
                    ("特急しなの" if path in {"1011M","8031M","9913M"} else "普通" if path in ({"137M","1607M"} | LOCAL_211) else "快速")+" "+path)
                   for path in opts.maps]
    elif opts.line == "meitetsu":
        directory = opts.data / "20211119/名鉄名古屋本線"
        targets = [("Map-"+num+".txt", "meitetsu" if num=="161" else "meitetsu-"+num, *MEITETSU[num]) for num in opts.maps]
    else:
        directory = opts.data / "KOJIKATO/JR-C/JR-C_ChuoLine"
        targets = [(num+".txt", "shinano-west-"+num.lower(), "383", f"特急しなの{SHINANO[num][0]}号") for num in opts.maps]
    choices = []
    for filename, ident, vehicle, service in targets:
        line = "meitetsu" if opts.line == "meitetsu" else "chuo-west"
        name = "名鉄名古屋本線" if line=="meitetsu" else "中央西線"
        route, parsed = bve.make_route(directory / filename, ident, name, ("ticsg86.txt",) if line=="meitetsu" else ())
        route["line"] = line
        route["leftTrafficVersion"] = 5
        route["proceduralBuildings"] = True
        for track in route["neighborTracks"]:
            knots = track["knots"]
            if (knots[-1][0]-knots[0][0]>300 and 2.7<=abs(knots[len(knots)//2][1])<=6
                    and not track.get("height")):
                track.update(direction="opposing", mainCorridor=True)
        if line == "meitetsu":
            for station in route["stations"]:
                if station["name"] == "名古屋":
                    station["name"] = "名鉄名古屋"
            if "名古屋" in route["stationLayouts"]:
                route["stationLayouts"]["名鉄名古屋"] = route["stationLayouts"].pop("名古屋")
            route["direction"] = route["direction"].replace("名古屋", "名鉄名古屋")
        route["serviceSpeedKmh"] = 120 if line=="meitetsu" else 130
        route["sceneryRegion"] = "urban" if line=="meitetsu" or opts.line=="chuo-west" else "kiso"
        route["night"] = filename in {"1607M.txt", "5771M.txt"}
        route["weather"] = "rain" if filename.endswith("_r.txt") or filename=="5923M.txt" else "clear"
        if "sound" in parsed.lists:
            bve.bundle_audio(route, parsed, OUT)
        for event in route["soundEvents"]:
            event["routeId"] = ident
            event["file"] = route.get("announcementFiles", {}).get(event["key"])
        route["soundEvents"] = [event for event in route["soundEvents"] if event["file"]]
        first, last = route["stations"][0], route["stations"][-1]
        # The player starts from an already boarded service. Keep the BVE departure as its anchor.
        if not first["startTime"]:
            first["startTime"] = first["arrival"] or first["departure"]
        for st in route["stations"]:
            if st["sourcePass"]:
                st["passTime"], st["departure"] = st["departure"], None
            if st["name"] in {"塩尻大門","山王"}:
                st["displayOnly"] = True
        write(OUT / (ident+"-route.json"), route)
        option = {"from":first["name"], "to":last["name"], "pattern":"source"}
        if opts.line == "shinano":
            option["carCount"] = SHINANO[Path(filename).stem][1]
        if line == "meitetsu":
            option.update(carCount=4 if vehicle=="mei2000" else 6, carLengthM=20 if vehicle=="mei1200" else 19)
        choices.append([ident, vehicle, service, option])
        print(ident, route["direction"], route["length"], len(route["stations"]), len(route["limits"]), flush=True)
    if opts.line == "chuo-west":
        # 313系の普通・快速は既存の名古屋発マップを使う(import-chuo-west-313.py の CHOICES)。
        produced = {choice[0] for choice in choices}
        choices += [row for row in importlib.import_module("import-chuo-west-313").CHOICES if row[0] in produced]
    write(OUT / (opts.line+"-services.json"), choices)

if __name__ == "__main__":
    main()
