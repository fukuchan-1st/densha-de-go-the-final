"""Build the JR Central Iida Line (豊橋〜辰野) from public data.

dengo_thef has no BVE route for the Iida Line (KOJIKATO/JR-C_ChuoLine/iida_hosenku1
is a two-station test map), so the line is made like the Meitetsu branches:

* plan line and stop positions: the OpenStreetMap route relation 1868056 (ODbL).
  Five stations missing from the relation (小坂井・豊川・長篠城・大嵐・伊那本郷)
  are taken from the station nodes beside the line.
* vertical profile: GSI (国土地理院) DEM PNG z14 tiles. Inside tunnels the rail runs
  straight between the two portals instead of following the mountain above.
* station track/platform order: inferred from the OSM rails and platforms that cross
  the station (diagram string, same notation as dist/meitetsu-branch-layouts.js).
* passing loops and double track: the 線路 column of the ja.wikipedia 飯田線 駅一覧
  (◇ = 行き違い可能, ｜ = 交換不可, || = 複線 豊橋〜豊川). Where OSM shows no
  second platform track at a passing station, the station gets 相対式2面2線.

usage: python tools/import-iida-osm.py
The OSM and DEM downloads are cached in tools/cache/iida.
"""
import importlib.util
import json
import math
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

TOOLS = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("meitetsu_import", TOOLS / "import-meitetsu-branches.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

RELATION = 1868056
CACHE = TOOLS / "cache/iida"
M.CACHE = CACHE
BOX = (34.74, 137.36, 36.0, 138.06)
M.BBOX[0] = BOX
WIKI = "https://ja.wikipedia.org/wiki/"

STATIONS = """豊橋 船町 下地 小坂井 牛久保 豊川 三河一宮 長山 江島 東上 野田城 新城 東新町 茶臼山 三河東郷 大海 鳥居 長篠城
本長篠 三河大野 湯谷温泉 三河槙原 柿平 三河川合 池場 東栄 出馬 上市場 浦川 早瀬 下川合 中部天竜 佐久間 相月 城西 向市場 水窪
大嵐 小和田 中井侍 伊那小沢 鶯巣 平岡 為栗 温田 田本 門島 唐笠 金野 千代 天竜峡 川路 時又 駄科 毛賀 伊那八幡 下山村 鼎 切石 飯田
桜町 伊那上郷 元善光寺 下市田 市田 下平 山吹 伊那大島 上片桐 伊那田島 高遠原 七久保 伊那本郷 飯島 田切 伊那福岡 小町屋 駒ヶ根
大田切 宮田 赤木 沢渡 下島 伊那市 伊那北 田畑 北殿 木ノ下 伊那松島 沢 羽場 伊那新町 宮木 辰野""".split()

# Towns where the scenery is drawn as a town (otherwise suburban near stations, mountain between).
TOWNS = [("豊橋", "豊川", "city"), ("新城", "新城", "suburban"), ("鼎", "桜町", "city"), ("伊那市", "伊那北", "city"),
         ("駒ヶ根", "駒ヶ根", "suburban"), ("辰野", "辰野", "suburban")]

# Track and platform order at each station, read from the 配線略図.net 飯田線 diagrams
# (https://www.haisenryakuzu.net/documents/jr/tokai/iida/, CC BY 4.0, surveyed 2019-08).
# Written left → right as the driver of a 豊橋 → 辰野 train sees it (top → bottom in those diagrams):
# D the down track, U the up track at passing stations, s other tracks, P a platform.
# 豊橋 is not listed: it keeps the order inferred from OpenStreetMap.
HAISEN = {
    "船町": "D P U", "下地": "D P U", "小坂井": "P D U P", "牛久保": "P D U P s", "豊川": "P D U P s",
    "三河一宮": "P D U P", "長山": "P D U P", "江島": "D P", "東上": "P D U P", "野田城": "P D U P", "新城": "s s P D U P",
    "東新町": "D P", "茶臼山": "P D", "三河東郷": "D P U", "大海": "P D U P", "鳥居": "P D", "長篠城": "P D",
    "本長篠": "D P U s", "三河大野": "D P U", "湯谷温泉": "D P", "三河槙原": "D P U", "柿平": "P D", "三河川合": "D P U s",
    "池場": "P D", "東栄": "D P U", "出馬": "P D", "上市場": "D P", "浦川": "D P U", "早瀬": "D P", "下川合": "P D",
    "中部天竜": "s s D P U s", "佐久間": "P D", "相月": "P D", "城西": "P D", "向市場": "D P", "水窪": "D P U",
    "大嵐": "D P U", "小和田": "P D", "中井侍": "D P", "伊那小沢": "P D U P", "鶯巣": "P D", "平岡": "D P U", "為栗": "P D",
    "温田": "D P U", "田本": "D P", "門島": "D P U", "唐笠": "D P", "金野": "P D", "千代": "D P",
    "天竜峡": "P D U P s", "川路": "P D", "時又": "P D U P", "駄科": "P D", "毛賀": "P D", "伊那八幡": "P D U P",
    "下山村": "D P", "鼎": "D P", "切石": "P D", "飯田": "s s s D P U s P", "桜町": "D P", "伊那上郷": "D P",
    "元善光寺": "P D U P", "下市田": "D P", "市田": "P D U P", "下平": "D P", "山吹": "P D", "伊那大島": "P D U P",
    "上片桐": "P D U P", "伊那田島": "P D", "高遠原": "P D", "七久保": "P D P U", "伊那本郷": "P D U P",
    "飯島": "P D U P", "田切": "D P", "伊那福岡": "P D U P", "小町屋": "P D", "駒ヶ根": "P D U P s s s", "大田切": "D P",
    "宮田": "P D U P", "赤木": "P D", "沢渡": "P D U P", "下島": "P D", "伊那市": "P D U P", "伊那北": "P D U P s",
    "田畑": "D P", "北殿": "P D U P", "木ノ下": "P D", "伊那松島": "P D U P", "沢": "D P", "羽場": "P D U P",
    "伊那新町": "D P U", "宮木": "P D", "辰野": "s s s s s P U D P s",
}


def corridor_elements():
    """Rails, platforms and station nodes within 400 m of the relation (Overpass, cached)."""
    path = CACHE / ("corridor-rails-" + "_".join(f"{v:.2f}" for v in BOX) + ".json")
    if not path.exists():
        query = (f'[out:json][timeout:250];rel({RELATION});way(r)->.line;'
                 '(way(around.line:400)["railway"~"^(rail|platform)$"];way(around.line:400)["public_transport"="platform"];'
                 'node(around.line:600)["railway"~"station|stop|halt"];node(around.line:400)["public_transport"="stop_position"];);'
                 'out body;>;out skel qt;')
        with urlopen(Request("https://maps.mail.ru/osm/tools/overpass/api/interpreter",
                             data=("data=" + quote(query)).encode(), headers=M.AGENT), timeout=300) as response:
            body = response.read()
        if b'"elements"' not in body[:400]:
            raise SystemExit("Overpass did not answer")
        path.write_bytes(body)
    return json.loads(path.read_text(encoding="utf-8"))["elements"]


def relation_ways():
    doc = M.relation_doc(RELATION)
    rel = doc.find(f"./relation[@id='{RELATION}']")
    return {m.get("ref") for m in rel.findall("member") if m.get("type") == "way"}


def tunnel_profile(route_rows, structures, grid, fill):
    """Rail inside a tunnel: straight between the ground at the two portals."""
    for item in structures:
        if item["kind"] != "tunnel":
            continue
        a, b = item["sStart"], item["sEnd"]
        ga = next((g for v, g in zip(reversed(grid), reversed(fill)) if v <= a), fill[0])
        gb = next((g for v, g in zip(grid, fill) if v >= b), fill[-1])
        for i, v in enumerate(grid):
            if a < v < b:
                fill[i] = ga + (gb - ga) * (v - a) / max(1, b - a)


def build():
    elements = corridor_elements()
    M._CORRIDOR[tuple(BOX)] = elements
    # Tunnels: level the DEM between portals. build() smooths `fill` after the water
    # levelling; we hook M.smooth (called once on the 10 m ground series) to apply ours first.
    original_smooth = M.smooth
    context = {}

    def smooth(values, window):
        if window == 81 and "structures" in context:
            values = list(values)
            tunnel_profile(None, context["structures"], context["grid"], values)
        return original_smooth(values, window)
    M.smooth = smooth

    # Stops: the relation's stop nodes; a station missing from the relation goes to the
    # node of the rail path between its neighbours that is nearest to the station node.
    net = M.build_network([RELATION])
    named = {n for n, _ in net["stops"]}
    known = {}
    for name in STATIONS:
        if name in named:
            known[name] = M.snap(net, M.find_stop(net, name, None))
    stops = dict(known)
    for i, name in enumerate(STATIONS):
        if name in stops:
            continue
        before = next(known[n] for n in reversed(STATIONS[:i]) if n in known)
        after = next(known[n] for n in STATIONS[i + 1:] if n in known)
        path = M.shortest(net["graph"], before, after)
        candidates = [str(e["id"]) for e in elements if e["type"] == "node" and e.get("tags", {}).get("name") == name
                      and e.get("tags", {}).get("railway") in ("station", "halt", "stop")]
        if not candidates:
            raise ValueError("OSM has no station node for " + name)
        here = net["loc"](candidates[0])
        stops[name] = min(path[1:-1], key=lambda r: math.dist(net["loc"](r), here))
    M.find_stop = lambda _net, name, previous, last=False: stops[name]
    M.snap = lambda _net, ref, previous=None: ref

    # A first pass finds the structures and the grid; the second builds with the tunnel levelling.
    spec_ = dict(name="飯田線", relations=[RELATION], maxKmh=85, platformM=130, bbox=BOX, tunnelSink=0.0, smoothWindow=81, maxGrade=25,
                 stations=[(name, "P D", name + "駅") for name in STATIONS])
    first = M.build("iida", spec_)
    length = first["length"]
    context["structures"] = [x for x in first["structures"] if x["kind"] == "tunnel"]
    context["grid"] = [i * 10.0 for i in range(int(length // 10) + 1)] + [length]
    route = M.build("iida", spec_)
    M.smooth = original_smooth
    return route, elements


def local_frame(route):
    pts = route["points"]
    keys = [p[0] for p in pts]
    from bisect import bisect_right

    def at(s):
        i = max(1, min(len(pts) - 1, bisect_right(keys, s)))
        a, b = pts[i - 1], pts[i]
        t = 0 if b[0] == a[0] else (s - a[0]) / (b[0] - a[0])
        return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t
    return at


def infer(route, elements):
    st0 = route["stations"][0]
    ox, oz = M.xy(st0["lat"], st0["lon"])
    ox, oz = ox - st0["x"], oz - st0["z"]
    loc = {}
    for e in elements:
        if e["type"] == "node":
            x, z = M.xy(e["lat"], e["lon"])
            loc[e["id"]] = (x - ox, z - oz)
    members = relation_ways()
    rails, platforms = [], []
    for e in elements:
        if e["type"] != "way" or "nodes" not in e:
            continue
        t = e.get("tags", {})
        coords = [loc[n] for n in e["nodes"] if n in loc]
        if len(coords) < 2:
            continue
        if t.get("railway") == "rail":
            if t.get("service") in ("yard", "spur") or t.get("usage") == "industrial":
                continue
            iida = str(e["id"]) in members or "飯田" in t.get("name", "") or t.get("usage") == "main"
            rails.append((coords, t, iida))
        elif t.get("railway") == "platform" or t.get("public_transport") == "platform":
            platforms.append((coords, t))
    at = local_frame(route)

    def frame(s):
        a, b = at(s - 25), at(s + 25)
        hx, hz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(hx, hz) or 1
        hx, hz = hx / n, hz / n
        return at(s), (hx, hz), (hz, -hx)  # right = heading rotated clockwise

    def crossings(s, pool):
        c, h, r = frame(s)
        out = []
        for coords, t, *rest in pool:
            for p, q in zip(coords, coords[1:]):
                ap = (p[0] - c[0]) * h[0] + (p[1] - c[1]) * h[1]
                aq = (q[0] - c[0]) * h[0] + (q[1] - c[1]) * h[1]
                if (ap > 0) == (aq > 0) or ap == aq:
                    continue
                u = ap / (ap - aq)
                x, z = p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u
                lat = (x - c[0]) * r[0] + (z - c[1]) * r[1]
                # parallel within 35 degrees
                dx, dz = q[0] - p[0], q[1] - p[1]
                d = math.hypot(dx, dz) or 1
                if abs(dx * h[0] + dz * h[1]) / d < .8:
                    continue
                out.append((lat, t, *rest))
        return out

    audit = []
    for st in route["stations"]:
        s = st["s"]
        probe = s - 45
        c, h, r = frame(probe)
        tracks = sorted({round(lat, 1) for lat, t, *_ in crossings(probe, rails) if abs(lat) < 22} | {0.0})
        merged = []
        for x in tracks:
            if merged and x - merged[-1] < 2.2:
                if abs(x) < abs(merged[-1]):
                    merged[-1] = x
                continue
            merged.append(x)
        tracks = merged
        plats = []
        for coords, t in platforms:
            along = [(p[0] - c[0]) * h[0] + (p[1] - c[1]) * h[1] + (probe - s) for p in coords]
            lats = [(p[0] - c[0]) * r[0] + (p[1] - c[1]) * r[1] for p in coords]
            if max(along) < -170 or min(along) > 40 or min(abs(v) for v in lats) > 25:
                continue
            closed = coords[0] == coords[-1] and len(coords) > 3
            mid = (min(lats) + max(lats)) / 2
            width = max(lats) - min(lats) if closed else None
            if width is not None and width > 14:
                continue
            plats.append((mid, width))
        # keep the platforms that do not overlap a track
        good = []
        for mid, width in sorted(plats):
            if any(abs(mid - x) < 1.6 for x in tracks):
                continue
            if any(abs(mid - g[0]) < 2.0 for g in good):
                continue
            good.append((mid, width))
        tokens = sorted([(x, "T") for x in tracks] + [(m, ("P", w)) for m, w in good], key=lambda v: v[0])
        # drop tracks further out than the outermost platform plus one track
        adjacent = set()
        for i, (x, kind) in enumerate(tokens):
            if kind == "T" and any(k != "T" for _, k in tokens[max(0, i - 1):i + 2]):
                adjacent.add(x)
        if not good:
            diagram, note = "P D", "OSMにホームなし(左側の単式と仮定)"
        else:
            mains = [x for x, k in tokens if k == "T" and x in adjacent]
            roles = {}
            if mains:
                roles[mains[0]] = "D"
                if len(mains) > 1:
                    roles[mains[1]] = "U"
            parts = []
            for x, kind in tokens:
                if kind == "T":
                    if x not in adjacent and abs(x) > 12:
                        continue
                    parts.append(roles.get(x, "s"))
                else:
                    w = kind[1]
                    parts.append("P" if w is None else f"P:{max(2.5, min(10, round(w, 1)))}")
            # trim side tracks outside the outermost platform
            while parts and parts[0] == "s":
                parts.pop(0)
            while parts and parts[-1] == "s":
                parts.pop()
            diagram, note = " ".join(parts), "OSMの線路・ホームから推定"
            if "D" not in diagram:
                diagram, note = "P D", "OSMの並びが読めない(左側の単式と仮定)"
        st["diagram"] = diagram
        st["layoutSource"] = WIKI + st["name"] + "駅"
        st["layoutNote"] = note
        audit.append((st["name"], diagram))

    # double track where an Iida Line rail runs 3–6 m beside the line for >= 800 m
    iida_rails = [r for r in rails if r[2]]
    length = route["length"]
    flags = []
    for v in range(0, int(length), 25):
        lats = [lat for lat, *_ in crossings(v, iida_rails)]
        flags.append(any(2.8 <= abs(lat) <= 6.5 for lat in lats))
    sections, start = [], None
    for i, f in enumerate(flags + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            if (i - start) * 25 >= 800:
                sections.append((start * 25, i * 25))
            start = None
    traffic, cursor = [], -300
    for a, b in sections:
        if a > cursor:
            traffic.append(dict(sStart=cursor, sEnd=a, tracks=1))
        traffic.append(dict(sStart=a, sEnd=b, tracks=2))
        cursor = b
    traffic.append(dict(sStart=cursor, sEnd=round(length + 300, 3), tracks=1))
    if traffic[0]["sStart"] == traffic[0]["sEnd"]:
        traffic.pop(0)
    return audit, traffic


def wiki_table():
    """駅名 -> 線路欄の記号 (◇ ｜ || ∨), from the ja.wikipedia 飯田線 article (cached)."""
    import re
    path = CACHE / "wiki-iida.txt"
    if not path.exists():
        url = "https://ja.wikipedia.org/w/index.php?title=" + quote("飯田線") + "&action=raw"
        with urlopen(Request(url, headers=M.AGENT), timeout=60) as response:
            path.write_bytes(response.read())
    text = path.read_text(encoding="utf-8")
    a = text.index("== 駅一覧 ==")
    b = text.index("|}", a)
    table = {}
    for row in text[a:b].split("\n|-"):
        m = re.search(r"\[\[([^\]|]+?)駅", row)
        if not m:
            continue
        cells = [re.sub(r'^\|(style="[^"]*"\|)?', "", c).strip() for c in row.split("\n") if c.startswith("|")]
        marks = [c.replace("<nowiki>||</nowiki>", "||") for c in cells if c in ("◇", "｜", "<nowiki>||</nowiki>", "∨")]
        name = re.sub(r"\s*\(.*\)$", "", m.group(1)).replace("駒ケ根", "駒ヶ根")
        if marks:
            table[name] = marks[-1]
    return table


def decide_layouts(route):
    table = wiki_table()
    for st in route["stations"]:
        mark = table.get(st["name"])
        if mark is None:
            raise ValueError("駅一覧に無い駅: " + st["name"])
        tokens = st["diagram"].split()
        st["trackMark"] = mark
        if st["name"] in HAISEN:
            st["diagram"] = HAISEN[st["name"]]
            st["passingLoop"] = "U" in st["diagram"].split()
            st["layoutNote"] = "配線略図.net 飯田線(2019年8月)の線路・ホームの並び"
            continue
        if mark in ("◇", "||", "∨"):
            st["passingLoop"] = True
            if "U" not in tokens:
                st["diagram"], st["layoutNote"] = "P D U P", "行き違い駅(駅一覧◇)、OSMに2線目なし→相対式2面2線と仮定"
        else:
            st["passingLoop"] = False
            plats = [t for t in tokens if t.startswith("P")]
            left = tokens.index(plats[0]) < tokens.index("D") if plats and "D" in tokens else True
            plat = plats[0] if plats else "P"
            st["diagram"] = f"{plat} D" if left else f"D {plat}"
        st["trackMark"] = mark


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    route, elements = build()
    audit, traffic = infer(route, elements)
    decide_layouts(route)
    audit = [(st["name"], st["diagram"]) for st in route["stations"]]
    toyokawa = next(st["s"] for st in route["stations"] if st["name"] == "豊川")
    traffic = [dict(sStart=-300, sEnd=round(toyokawa + 250, 1), tracks=2, source="駅一覧 複線 豊橋〜豊川"),
               dict(sStart=round(toyokawa + 250, 1), sEnd=round(route["length"] + 300, 3), tracks=1, source="駅一覧 単線 豊川〜辰野")]
    for st in route["stations"]:
        if st["name"] == "駒ヶ根":
            st["name"] = "駒ケ根"  # JR の駅名表記
    # Town stretches by station names (900 m beyond each end), so sliced and reversed routes keep them.
    zones = [dict(**{"from": a.replace("駒ヶ根", "駒ケ根"), "to": b.replace("駒ヶ根", "駒ケ根")}, kind=kind, margin=900) for a, b, kind in TOWNS]
    route["limits"] = M.merge_limits(route["limits"] + [dict(sStart=0, sEnd=route["length"], kmh=85)], route["length"])
    route.update(
        id="iida", name="飯田線", line="iida", direction="豊橋 → 辰野", company="JR東海",
        trafficSections=traffic, sceneryRegion="iida", sceneryZones=zones, proceduralBuildings=True,
        serviceSpeedKmh=85, platformLengthM=130,
        geometryQuality="OpenStreetMap の線形と停止位置、国土地理院 DEM の地形から推定した高低差",
        verticalProfileSource="GSI DEM PNG z14 (~10 m), 800 m smoothing, ±25‰; tunnels run straight between the portals; OSM bridge/viaduct tags lift the rail",
        importNotes=["dengo_thef に飯田線の BVE 路線データがないため公開データから作成(tools/import-iida-osm.py)。",
                     "駅の線路・ホームの並びは 配線略図.net「飯田線」(2019年8月調査)の配線略図から(豊橋は OSM の線路とホームから推定)。複線区間(豊橋〜豊川)は ja.wikipedia「飯田線」駅一覧の線路欄。",
                     "行き違い駅は左側の線を下り(豊橋→辰野)の線とした。速度制限は曲線半径からの推定と最高85km/h。",
                     "OSM の関係に停車位置がない 小坂井・豊川・長篠城・大嵐・伊那本郷 は駅の点の最寄りの線路に置いた。"],
        sources=[dict(title="OpenStreetMap contributors 飯田線 (relation 1868056)", url=f"https://www.openstreetmap.org/relation/{RELATION}", license="ODbL-1.0"),
                 dict(title="配線略図.net「飯田線」(きたまと作)", url="https://www.haisenryakuzu.net/documents/jr/tokai/iida/", license="CC BY 4.0"),
                 dict(title="ウィキペディア日本語版「飯田線」駅一覧(線路欄)", url=WIKI + "飯田線", license="CC BY-SA 4.0"),
                 dict(title="国土地理院 数値標高モデル(標高タイル)", url="https://maps.gsi.go.jp/development/ichiran.html#dem",
                      license="国土地理院コンテンツ利用規約")])
    M.write_json(M.OUT / "iida-route.json", route)
    print("length", round(route["length"]), "stations", len(route["stations"]), "points", len(route["points"]))
    print("traffic", [(round(x["sStart"]), round(x["sEnd"]), x["tracks"]) for x in traffic])
    print("tunnels", sum(1 for x in route["structures"] if x["kind"] == "tunnel"),
          "bridges", sum(1 for x in route["structures"] if x["kind"] == "bridge"))
    for st in route["stations"]:
        name, diagram = st["name"], st["diagram"]
        print(f"{name}\t{round(st['s'])}\t{round(st['height'])}\t{diagram}\t{st['layoutNote']}")


if __name__ == "__main__":
    main()
