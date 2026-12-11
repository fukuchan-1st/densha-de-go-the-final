"""Build the Meitetsu branch lines that join the Nagoya main line from public data.

dengo_thef has BVE data only for the Nagoya main line (神宮前〜名鉄名古屋), so the
branch lines are made from public data:

* plan line and stop positions: OpenStreetMap directional route relations (ODbL)
  plus the surrounding rails where a relation has a gap (枇杷島分岐点).
* vertical profile: GSI (国土地理院) DEM PNG tiles, with OSM bridge/viaduct/tunnel
  tags lifting or lowering the rail above the terrain.
* station track/platform order: Japanese Wikipedia station articles ("駅構造"),
  written as a diagram string per station (see dist/meitetsu-branch-layouts.js).
* curve speed limits: from the plan curvature (same classes as the Odakyu import).

usage: python tools/import-meitetsu-branches.py [line ...]
The OSM and DEM downloads are cached in tools/cache/meitetsu.
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import concurrent.futures
import heapq
import io
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
OUT = ROOT / "dist/assets/final"
CACHE = TOOLS / "cache/meitetsu"
AGENT = {"User-Agent": "Trackfinity Railways OSM route import"}
RADIUS = 6371000
SCALE = RADIUS * math.pi / 180
COS = math.cos(math.radians(35.3))
WIKI = "https://ja.wikipedia.org/wiki/"

# Diagram strings: tracks and platforms seen from the driver of this route's
# direction (first station → last station), left to right.
#  D = this direction's main track, U = the other direction's main track,
#  d/u = loops beside D/U, s = other tracks, P = platform (P:8 = width 8 m).
# Source: ja.wikipedia.org station articles (駅構造, のりば), read 2026-12.
# The left/right order of 2面4線 and larger stations is inferred from the
# のりば tables; it is marked "推定" in the route notes.
LINES = {
    "meitetsu-inuyama": dict(
        name="名鉄犬山線", relations=[11851628, 11725280], maxKmh=110, platformM=170,
        stations=[
            ("名鉄名古屋", "P D P:8 U P", "名鉄名古屋駅"),  # 3面2線(地下)
            ("栄生", "D P U", "栄生駅"),
            ("東枇杷島", "P D U P", "東枇杷島駅"),
            ("下小田井", "P D U P", "下小田井駅"),
            ("中小田井", "P D U P", "中小田井駅"),
            ("上小田井", "D P s s P U", "上小田井駅"),  # 2・3番線は鶴舞線
            ("西春", "d P D U P u", "西春駅"),
            ("徳重・名古屋芸大", "P D U P", "徳重・名古屋芸大駅"),
            ("大山寺", "P D U P", "大山寺駅_(愛知県)"),
            ("岩倉", "D P d u P U", "岩倉駅_(愛知県)"),
            ("石仏", "P D U P", "石仏駅"),
            ("布袋", "d P D U P u", "布袋駅"),
            ("江南", "D P U", "江南駅_(愛知県)"),
            ("柏森", "D P u U P", "柏森駅"),
            ("扶桑", "d P D U P u", "扶桑駅"),
            ("木津用水", "P D U P", "木津用水駅"),
            ("犬山口", "P D U P", "犬山口駅"),
            ("犬山", "D P U s P s s P s", "犬山駅"),  # 3面6線、1番線=下り 2番線=上り
            ("犬山遊園", "P D U P", "犬山遊園駅"),
            ("新鵜沼", "P D U P s s P s", "新鵜沼駅"),
        ],
        # 枇杷島分岐点の三角線と犬山の構内、新鵜沼の終端。
        extraLimits=[("名鉄名古屋", 0, 350, 45), ("犬山", 250, 200, 60), ("新鵜沼", 320, 0, 45)],
        street=dict(after="犬山遊園", before="新鵜沼", until=2000, kmh=25, name="犬山橋(道路併用)",
                    source=WIKI + "犬山橋"),
        bridgeKmh=dict(after="犬山遊園", before="新鵜沼", kmh=60),
    ),
    "meitetsu-kakamigahara": dict(
        name="名鉄各務原線", relations=[11865952], maxKmh=100, platformM=125,
        stations=[
            ("名鉄岐阜", "D P U", "名鉄岐阜駅"),  # 各務原線は地上の櫛形1面2線
            ("田神", "P D U P", "田神駅"),
            ("細畑", "P D U P", "細畑駅"),
            ("切通", "P D U P", "切通駅"),
            ("手力", "P D U P", "手力駅"),
            ("高田橋", "P D U P", "高田橋駅"),
            ("新加納", "P D U P", "新加納駅"),
            ("新那加", "D P U", "新那加駅"),
            ("市民公園前", "P D U P", "市民公園前駅"),
            ("各務原市役所前", "P D U P", "各務原市役所前駅"),
            ("六軒", "P D U P", "六軒駅_(岐阜県)"),
            ("三柿野", "P D s P U", "三柿野駅"),  # 2面3線、1番線は単式
            ("二十軒", "P D U P", "二十軒駅"),
            ("名電各務原", "P D U P", "名電各務原駅"),
            ("苧ヶ瀬", "P D U P", "苧ヶ瀬駅"),
            ("羽場", "P D U P", "羽場駅_(岐阜県)"),
            ("鵜沼宿", "D P U", "鵜沼宿駅"),
            ("新鵜沼", "P D U P s s P s", "新鵜沼駅"),
        ],
        extraLimits=[("名鉄岐阜", 0, 260, 35), ("三柿野", 200, 200, 70), ("新鵜沼", 320, 0, 45)],
    ),
    # 名鉄名古屋→神宮前は名古屋本線(豊橋方面)、神宮前→常滑は常滑線、常滑→中部国際空港は空港線。
    "meitetsu-tokoname": dict(
        name="名鉄常滑線・空港線", relations=[11851820, 11862706, 11852485], maxKmh=120, platformM=170,
        junctionStops="last",
        bbox=(34.84, 136.78, 35.20, 136.95),
        stations=[
            ("名鉄名古屋", "P D P:8 U P", "名鉄名古屋駅"),
            ("山王", "D P U", "山王駅 (愛知県)"),  # 島式1面2線
            ("金山", "d P D U P u", "金山駅 (愛知県)"),  # 島式2面4線(方向別、左右は推定)
            ("神宮前", "d P D U P u", "神宮前駅"),  # 島式2面4線(左右は推定)
            ("豊田本町", "D P U", "豊田本町駅"),  # 島式1面2線
            ("道徳", "P D U P", "道徳駅"),
            ("大江", "D P d u P U", "大江駅 (愛知県)"),  # 2面4線、外側が本線・内側が待避線(築港線ホームは省略)
            ("大同町", "P D U P", "大同町駅"),
            ("柴田", "P D U P", "柴田駅 (愛知県)"),  # 相対式2面2線(推定)
            ("名和", "P D U P", "名和駅 (愛知県)"),
            ("聚楽園", "P D s U P u", "聚楽園駅"),  # 2面3線: 下りは相対式+通過線、上りは島式(一線通過)
            ("新日鉄前", "P D U P", "新日鉄前駅"),
            ("太田川", "d P D U P u", "太田川駅"),  # 常滑線は2階の2面4線(左右は推定)
            ("尾張横須賀", "P D U P", "尾張横須賀駅"),
            ("寺本", "P D U P", "寺本駅"),
            ("朝倉", "P D U P", "朝倉駅 (愛知県)"),
            ("古見", "P D U P", "古見駅 (愛知県)"),
            ("長浦", "P D U P", "長浦駅 (愛知県)"),
            ("日長", "P D U P", "日長駅"),
            ("新舞子", "P D U P", "新舞子駅"),
            ("大野町", "P D U P", "大野町駅"),
            ("西ノ口", "d P D U P u", "西ノ口駅"),  # 島式2面4線
            ("蒲池", "P D U P", "蒲池駅 (愛知県)", "蒲池駅"),
            ("榎戸", "P D U P", "榎戸駅 (愛知県)"),
            ("多屋", "P D U P", "多屋駅"),
            ("常滑", "d P D U P u", "常滑駅"),  # 島式2面4線
            ("りんくう常滑", "P D U P", "りんくう常滑駅"),
            ("中部国際空港", "D P s P U", "中部国際空港駅"),  # 頭端式2面3線(並びは推定)
        ],
        extraLimits=[("名鉄名古屋", 0, 350, 45), ("神宮前", 300, 300, 70), ("太田川", 250, 250, 95),
                     ("常滑", 250, 250, 85), ("中部国際空港", 400, 0, 45)],
    ),
    # 名鉄名古屋→須ヶ口は名古屋本線(岐阜方面)、須ヶ口→津島は津島線。
    "meitetsu-tsushima": dict(
        name="名鉄津島線", relations=[11851628, 11875682], maxKmh=100, platformM=170,
        junctionStops="last",
        stations=[
            ("名鉄名古屋", "P D P:8 U P", "名鉄名古屋駅"),
            ("栄生", "D P U", "栄生駅"),
            ("東枇杷島", "P D U P", "東枇杷島駅"),
            ("西枇杷島", "P D U P", "西枇杷島駅"),
            ("二ツ杁", "P D s s U P", "二ツ杁駅"),  # 相対式ホーム+通過線(本線にホームなし)
            ("新川橋", "P D U P", "新川橋駅"),
            ("須ヶ口", "d P D U P u", "須ヶ口駅"),  # 島式2面4線、方向別(左右は推定)
            ("甚目寺", "P D U P", "甚目寺駅"),
            ("七宝", "P D U P", "七宝駅"),
            ("木田", "P D U P", "木田駅"),
            ("青塚", "P D U P", "青塚駅"),
            ("勝幡", "P D U P", "勝幡駅"),
            ("藤浪", "P D U P", "藤浪駅"),
            ("津島", "D P U", "津島駅"),  # 島式1面2線(尾西線と共用)
        ],
        extraLimits=[("名鉄名古屋", 0, 350, 45), ("須ヶ口", 300, 300, 55), ("津島", 300, 0, 45)],
    ),
}


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def tags(element):
    return {tag.get("k"): tag.get("v") for tag in element.findall("tag")}


def relation_doc(relation_id):
    path = CACHE / f"{relation_id}-full.osm"
    if not path.exists():
        url = f"https://api.openstreetmap.org/api/0.6/relation/{relation_id}/full"
        with urlopen(Request(url, headers=AGENT), timeout=90) as response:
            path.write_bytes(response.read())
    return ET.parse(path).getroot()


DEFAULT_BBOX = (35.15, 136.72, 35.45, 137.00)
BBOX = [DEFAULT_BBOX]  # the line being built sets its own corridor box
_CORRIDOR = {}


def corridor():
    """All mapped rails and station nodes of the corridor (Overpass, cached per box)."""
    box = tuple(BBOX[0])
    if box in _CORRIDOR:
        return _CORRIDOR[box]
    path = CACHE / ("corridor-rails.json" if box == DEFAULT_BBOX else
                    "corridor-rails-" + "_".join(f"{v:.2f}" for v in box) + ".json")
    if not path.exists():
        query = (f'[out:json][timeout:250][bbox:{box[0]},{box[1]},{box[2]},{box[3]}];(way["railway"="rail"];'
                 'node["railway"~"station|stop|halt"];node["public_transport"="stop_position"];);out body;>;out skel qt;')
        data = ("data=" + __import__("urllib.parse").parse.quote(query)).encode()
        servers = ["https://maps.mail.ru/osm/tools/overpass/api/interpreter",
                   "https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
        for attempt in range(6):
            try:
                with urlopen(Request(servers[attempt % len(servers)], data=data, headers=AGENT), timeout=300) as response:
                    body = response.read()
                if b'"elements"' in body[:400]:
                    path.write_bytes(body)
                    break
            except Exception as error:  # busy server: try the next one
                print("overpass retry", attempt, error, flush=True)
        else:
            raise SystemExit("Overpass did not answer")
    _CORRIDOR[box] = json.loads(path.read_text(encoding="utf-8"))["elements"]
    return _CORRIDOR[box]


def xy(lat, lon):
    return (lon * SCALE * COS, lat * SCALE)


def shortest(graph, start, target):
    queue, costs, previous = [(0, start)], {start: 0}, {}
    while queue:
        cost, here = heapq.heappop(queue)
        if cost != costs[here]:
            continue
        if here == target:
            path = [target]
            while path[-1] != start:
                path.append(previous[path[-1]])
            return path[::-1]
        for there, distance in graph[here]:
            if cost + distance < costs.get(there, math.inf):
                costs[there] = cost + distance
                previous[there] = here
                heapq.heappush(queue, (cost + distance, there))
    raise ValueError(f"No connected rail from {start} to {target}")


def build_network(relations):
    """Relation ways at their length; other corridor rails cost 4× (gap filling only)."""
    lat, lon, attrs_of, graph, primary, stops = {}, {}, {}, defaultdict(list), set(), []
    for element in corridor():
        if element["type"] == "node":
            lat[str(element["id"])], lon[str(element["id"])] = element["lat"], element["lon"]
    rel_ways = {}
    for relation_id in relations:
        doc = relation_doc(relation_id)
        nodes = {n.get("id"): n for n in doc.findall("node")}
        for ref, n in nodes.items():
            lat[ref], lon[ref] = float(n.get("lat")), float(n.get("lon"))
        ways = {w.get("id"): w for w in doc.findall("way")}
        for member in doc.find(f"./relation[@id='{relation_id}']").findall("member"):
            if member.get("type") == "way" and member.get("ref") in ways:
                way = ways[member.get("ref")]
                if tags(way).get("railway") == "rail":
                    rel_ways[way.get("id")] = ([nd.get("ref") for nd in way.findall("nd")], tags(way))
            elif member.get("type") == "node" and member.get("role", "").startswith("stop"):
                n = nodes.get(member.get("ref"))
                if n is not None:
                    stops.append((tags(n).get("name"), member.get("ref")))
    other = {}
    for element in corridor():
        if element["type"] == "way" and str(element["id"]) not in rel_ways and "nodes" in element:
            t = element.get("tags", {})
            if t.get("railway") == "rail" and t.get("service") not in ("yard", "spur"):
                other[str(element["id"])] = ([str(n) for n in element["nodes"]], t)
    loc = lambda ref: xy(lat[ref], lon[ref])
    for weight, ways in ((1, rel_ways), (4, other)):
        for way_id, (refs, attrs) in ways.items():
            refs = [r for r in refs if r in lat]
            for a, b in zip(refs, refs[1:]):
                d = math.dist(loc(a), loc(b))
                graph[a].append((b, d * weight))
                graph[b].append((a, d * weight))
                attrs_of.setdefault((a, b), (way_id, attrs))
                attrs_of.setdefault((b, a), (way_id, attrs))
                if weight == 1:
                    primary.update((a, b))
    return dict(lat=lat, lon=lon, loc=loc, graph=graph, edges=attrs_of, primary=primary, stops=stops)


def find_stop(net, name, previous, last=False):
    """Node of the stop position of this direction (relation member, else corridor).
    last: a station shared by two relations (junction) uses the later relation's stop."""
    lat, lon = net["lat"], net["lon"]
    for stop_name, ref in (reversed(net["stops"]) if last else net["stops"]):
        if stop_name == name:
            return ref
    candidates = []
    for element in corridor():
        if element["type"] == "node" and element.get("tags", {}).get("name") == name:
            candidates.append(str(element["id"]))
    if not candidates:
        raise ValueError(f"OSM has no stop for {name}")
    if previous:
        return min(candidates, key=lambda r: math.dist(net["loc"](r), net["loc"](previous)))
    return candidates[0]


def snap(net, ref, previous=None):
    """Nearest node on the relation rails (the track of this direction)."""
    if ref in net["primary"]:
        return ref
    here = net["loc"](ref)
    pool = net["primary"] or net["graph"].keys()
    return min(pool, key=lambda r: math.dist(net["loc"](r), here))


def underground(attrs):
    return attrs.get("tunnel") not in (None, "no", "building_passage") and attrs.get("covered") != "yes"


def bridge(attrs):
    return attrs.get("bridge") not in (None, "no")


# ---------------------------------------------------------------- GSI DEM
Z = 14
N = 2 ** Z


def dem_tiles(keys):
    from PIL import Image
    (CACHE / "gsi").mkdir(parents=True, exist_ok=True)

    def get(key):
        tx, ty = key
        path = CACHE / "gsi" / f"{Z}-{tx}-{ty}.png"
        if not path.exists():
            try:
                with urlopen(Request(f"https://cyberjapandata.gsi.go.jp/xyz/dem_png/{Z}/{tx}/{ty}.png", headers=AGENT),
                             timeout=30) as response:
                    path.write_bytes(response.read())
            except Exception:
                return key, None
        return key, Image.open(path).convert("RGB")

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        return dict(pool.map(get, keys))


def tile_key(lat, lon):
    return (int((lon + 180) / 360 * N), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N))


def terrain(samples):
    """GSI DEM height (m) at (lat, lon) samples; gaps (water/no data) are None."""
    tiles = dem_tiles({tile_key(a, b) for a, b in samples})
    out = []
    for la, lo in samples:
        x = (lo + 180) / 360 * N * 256
        y = (1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * N * 256
        image = tiles.get((int(x) // 256, int(y) // 256))
        if image is None:
            out.append(None)
            continue
        r, g, b = image.getpixel((int(x) % 256, int(y) % 256))
        v = (r << 16) + (g << 8) + b
        out.append(None if v == 8388608 else (v if v < 8388608 else v - 16777216) * .01)
    return out


def smooth(values, window):
    half = window // 2
    out = []
    for i in range(len(values)):
        part = values[max(0, i - half):i + half + 1]
        out.append(sum(part) / len(part))
    return out


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- curves
def curve_limits(points, length):
    """Speed limits from the plan curvature (Odakyu import classes)."""
    xs = [(p[0], p[1], p[2]) for p in points if 0 <= p[0] <= length]
    keys = [q[0] for q in xs]

    def at(s):
        i = max(1, min(len(xs) - 1, bisect_right(keys, s)))
        a, b = xs[i - 1], xs[i]
        t = 0 if b[0] == a[0] else (s - a[0]) / (b[0] - a[0])
        return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t

    def limit(radius):
        for r, kmh in ((110, 35), (160, 45), (210, 55), (260, 60), (310, 65), (360, 70), (420, 75), (500, 85), (600, 95), (800, 105)):
            if radius < r:
                return kmh
        return None

    groups = []
    for s in range(0, int(length), 10):
        a, b, c = at(s - 60), at(s), at(s + 60)
        h1 = math.atan2(b[1] - a[1], b[0] - a[0])
        h2 = math.atan2(c[1] - b[1], c[0] - b[0])
        turn = abs((h2 - h1 + math.pi) % (2 * math.pi) - math.pi)
        kmh = limit(60 / turn if turn > 1e-6 else math.inf)
        if kmh is None:
            continue
        if groups and s - groups[-1][1] <= 40:
            groups[-1][1] = s
            groups[-1][2] = min(groups[-1][2], kmh)
        else:
            groups.append([s, s, kmh])
    rows = []
    for a, b, kmh in groups:
        if b - a < 30 and kmh >= 95:
            continue
        row = dict(sStart=round(max(0, a - 50), 1), sEnd=round(min(length, b + 30), 1), kmh=kmh)
        if rows and row["sStart"] <= rows[-1]["sEnd"]:
            rows[-1]["sEnd"] = row["sEnd"]
            rows[-1]["kmh"] = min(rows[-1]["kmh"], kmh)
        else:
            rows.append(row)
    return rows


def merge_limits(rows, length):
    cuts = sorted({0, length, *(x for r in rows for x in (r["sStart"], r["sEnd"]))})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        m = (a + b) / 2
        found = [r["kmh"] for r in rows if r["sStart"] <= m < r["sEnd"]]
        if not found:
            continue
        kmh = min(found)
        if out and out[-1]["kmh"] == kmh and abs(out[-1]["sEnd"] - a) < .01:
            out[-1]["sEnd"] = round(b, 1)
        else:
            out.append(dict(sStart=round(a, 1), sEnd=round(b, 1), kmh=kmh))
    return out


# ---------------------------------------------------------------- route
def build(key, spec):
    BBOX[0] = spec.get("bbox", DEFAULT_BBOX)
    net = build_network(spec["relations"])
    names = [row[0] for row in spec["stations"]]
    osm_names = [row[3] if len(row) > 3 else row[0] for row in spec["stations"]]
    stop_ids, previous = [], None
    for name in osm_names:
        named = any(n == name for n, _ in net["stops"])
        raw = find_stop(net, name, previous, spec.get("junctionStops") == "last") if name != "名鉄名古屋" or named else None
        if raw is None:
            # 名鉄名古屋 has an unnamed stop in the main-line relation: take the
            # stop of the down platform end nearest the station node.
            station = next(str(e["id"]) for e in corridor() if e["type"] == "node"
                           and e.get("tags", {}).get("name") == "名鉄名古屋" and e.get("tags", {}).get("railway") == "station")
            unnamed = [ref for n, ref in net["stops"] if n is None]
            raw = min(unnamed, key=lambda r: math.dist(net["loc"](r), net["loc"](station)))
        stop_ids.append(snap(net, raw))
        previous = stop_ids[-1]
    path = [stop_ids[0]]
    for a, b in zip(stop_ids, stop_ids[1:]):
        path.extend(shortest(net["graph"], a, b)[1:])
    if len(path) != len(set(path)):
        for name, a, b in zip(names[1:], stop_ids, stop_ids[1:]):
            seg = shortest(net["graph"], a, b)
            d = sum(math.dist(net["loc"](u), net["loc"](v)) for u, v in zip(seg, seg[1:]))
            print("  ", name, round(d), round(math.dist(net["loc"](a), net["loc"](b))))
        raise ValueError(f"{key}: rail path repeats nodes")
    loc = net["loc"]
    origin = loc(path[0])
    rows, structures, seen, s = [], [], 0, 0.0
    stations = []
    for i, ref in enumerate(path):
        attrs = {}
        if i:
            a = path[i - 1]
            way_id, attrs = net["edges"][a, ref]
            before = s
            s += math.dist(loc(a), loc(ref))
            kind = "tunnel" if underground(attrs) else ("bridge" if bridge(attrs) else None)
            if kind:
                layer = attrs.get("layer", "1").split(";")[0]
                if structures and structures[-1]["kind"] == kind and abs(structures[-1]["sEnd"] - before) < .001:
                    structures[-1]["sEnd"] = round(s, 3)
                else:
                    structures.append(dict(kind=kind, sStart=round(before, 3), sEnd=round(s, 3), osmWayId=int(way_id),
                                           viaduct=attrs.get("bridge") == "viaduct" or attrs.get("bridge:structure") == "viaduct",
                                           layer=int(layer) if layer.lstrip("-").isdigit() else 1))
        x, z = loc(ref)[0] - origin[0], loc(ref)[1] - origin[1]
        rows.append([s, x, z, net["lat"][ref], net["lon"][ref]])
        if seen < len(stop_ids) and ref == stop_ids[seen]:
            stations.append(dict(name=names[seen], s=round(s, 3), x=round(x, 3), z=round(z, 3),
                                 lat=net["lat"][ref], lon=net["lon"][ref], doorSide="left",
                                 diagram=spec["stations"][seen][1], layoutSource=WIKI + spec["stations"][seen][2],
                                 osmStopNodeId=int(ref), stopPositionQuality="OSM directional stop position"))
            seen += 1
    if [st["name"] for st in stations] != names:
        raise ValueError(f"{key}: unexpected station sequence {[st['name'] for st in stations]}")
    length = s
    # Merge short gaps between structure pieces of one bridge or tunnel.
    merged = []
    for item in structures:
        if merged and merged[-1]["kind"] == item["kind"] and item["sStart"] - merged[-1]["sEnd"] < 15:
            merged[-1]["sEnd"] = item["sEnd"]
            merged[-1]["viaduct"] = merged[-1]["viaduct"] or item["viaduct"]
        else:
            merged.append(dict(item))
    structures = [x for x in merged if x["sEnd"] - x["sStart"] >= 6]

    # ---- vertical profile on a 10 m grid
    def sample(v):
        i = max(1, min(len(rows) - 1, bisect_right([r[0] for r in rows], v)))
        a, b = rows[i - 1], rows[i]
        t = 0 if b[0] == a[0] else (v - a[0]) / (b[0] - a[0])
        return [a[k] + (b[k] - a[k]) * t for k in range(5)]
    grid = [i * 10.0 for i in range(int(length // 10) + 1)] + [length]
    raw = terrain([(sample(v)[3], sample(v)[4]) for v in grid])
    known = [h for h in raw if h is not None]
    fill = []
    for i, h in enumerate(raw):
        fill.append(h if h is not None else (fill[-1] if fill else known[0]))
    # A long bridge over the sea (no DEM data, e.g. 中部国際空港連絡橋): split the
    # sea stretch off as its own water bridge; the rest stays a land viaduct.
    split = []
    for item in structures:
        runs, start = [], None
        if item["kind"] == "bridge":
            for i, v in enumerate(grid):
                inside = item["sStart"] <= v <= item["sEnd"]
                if inside and raw[i] is None:
                    start = v if start is None else start
                elif start is not None:
                    runs.append((start, grid[i - 1]))
                    start = None
            if start is not None:
                runs.append((start, item["sEnd"]))
        runs = [(a, b) for a, b in runs if b - a >= 200]
        cursor = item["sStart"]
        for a, b in runs:
            a, b = max(item["sStart"], a - 20), min(item["sEnd"], b + 20)
            if a - cursor >= 6:
                split.append({**item, "sStart": round(cursor, 3), "sEnd": round(a, 3)})
            split.append({**item, "sStart": round(a, 3), "sEnd": round(b, 3), "viaduct": False, "sea": True})
            cursor = b
        if item["sEnd"] - cursor >= 6:
            split.append({**item, "sStart": round(cursor, 3)})
    structures = split
    water = []
    for item in structures:
        if item["kind"] != "bridge":
            continue
        a, b = item["sStart"], item["sEnd"]
        inside = [fill[i] for i, v in enumerate(grid) if a <= v <= b]
        banks = [g for v, g in zip(grid, fill) if a - 60 <= v <= a - 20 or b + 20 <= v <= b + 60]
        if item.get("sea") or inside and banks and 60 <= b - a < 700 and min(inside) < sum(banks) / len(banks) - 2.5:
            item["water"] = True
            water.append((a, b))
    # The rail crosses a river at bank level: level the terrain under the bridge
    # (raw DEM, before smoothing) between the two banks, then smooth.
    for a, b in water:
        ga = max((g for v, g in zip(grid, fill) if a - 50 <= v <= a - 10), default=None)
        gb = max((g for v, g in zip(grid, fill) if b + 10 <= v <= b + 50), default=None)
        ga = ga if ga is not None else gb if gb is not None else fill[0]
        gb = gb if gb is not None else ga  # bridge runs to the end of the line (airport island)
        for i, v in enumerate(grid):
            if a - 10 <= v <= b + 10:
                fill[i] = ga + (gb - ga) * (v - a + 10) / (b - a + 20)
    ground = smooth(fill, spec.get("smoothWindow", 31))  # ~300 m
    rail, clearance, lifts, dips, sinks = [], [], [], [], []
    for i, v in enumerate(grid):
        lift = 0.0
        dip = 0.0  # ground drawn below a river bridge
        for item in structures:
            a, b = item["sStart"], item["sEnd"]
            if item["kind"] == "tunnel":
                continue
            if item.get("water"):
                dip = max(dip, 7.5 * min(ease((v - a) / 30), ease((b - v) / 30)))
            elif item["viaduct"] or b - a >= 120:
                # ramps long enough to stay near 30 per mille (smoothstep peak = 1.5 h / L)
                h, ramp = (7.0, 350) if item["layer"] <= 1 else (12.0, 600)
                lift = max(lift, h * min(ease((v - a + ramp) / ramp), ease((b + ramp - v) / ramp)))
            else:  # short bridge over a road or a stream: embankment
                lift = max(lift, 4.5 * min(ease((v - a + 230) / 230), ease((b + 230 - v) / 230)))
        sink = 0.0
        for item in structures:
            if item["kind"] == "tunnel":
                a, b = item["sStart"], item["sEnd"]
                sink = max(sink, spec.get("tunnelSink", 9.0) * min(ease((v - a + 420) / 420), ease((b + 420 - v) / 420)))
        lifts.append(lift)
        dips.append(dip)
        sinks.append(sink)
    # Raised spans less than 400 m apart (a viaduct and the next road bridge) keep
    # the rail raised in between instead of dipping to the ground and back.
    gap = 40  # grid steps of 10 m
    filled = list(lifts)
    raised = [i for i, h in enumerate(lifts) if h >= 3.0]
    for j, k in zip(raised, raised[1:]):
        if 1 < k - j <= gap:
            level = min(lifts[j], lifts[k])
            for i in range(j + 1, k):
                filled[i] = max(filled[i], level)
    for i in range(len(grid)):
        rail.append(ground[i] + filled[i] - sinks[i])
        clearance.append(filled[i] + dips[i])
    step = spec.get("maxGrade", 35) / 100  # per 10 m step
    for _ in range(3):  # keep within 35 per mille over 10 m steps
        for i in range(1, len(rail)):
            rail[i] = max(rail[i - 1] - step, min(rail[i - 1] + step, rail[i]))
        for i in range(len(rail) - 2, -1, -1):
            rail[i] = max(rail[i + 1] - step, min(rail[i + 1] + step, rail[i]))
    base = rail[0] - clearance[0]
    ground_level = [r - c - base for r, c in zip(rail, clearance)]
    rail_level = [r - base for r in rail]

    def at(series, v):
        i = max(1, min(len(grid) - 1, bisect_right(grid, v)))
        a, b = grid[i - 1], grid[i]
        t = 0 if b == a else (v - a) / (b - a)
        return series[i - 1] + (series[i] - series[i - 1]) * t

    # Points every 10 m (plus every OSM vertex), so the ground datum and the
    # elevatedTrack clearance (10 m grid) add up to the smooth rail profile.
    stations_s = sorted({*grid, *(r[0] for r in rows)})
    points = []
    for v in stations_s:
        if points and v - points[-1][0] < .5:
            continue
        q = sample(v)
        points.append([round(v, 3), round(q[1], 3), round(q[2], 3), round(at(ground_level, v), 3)])
    for front in (True, False):
        a, b = points[:2] if front else points[-2:]
        q = points[0] if front else points[-1]
        d = -300 if front else 300
        extra = [q[0] + d, round(q[1] + (b[1] - a[1]) * d / (b[0] - a[0]), 3), round(q[2] + (b[2] - a[2]) * d / (b[0] - a[0]), 3), q[3]]
        points.insert(0, extra) if front else points.append(extra)
    elevated = [[-300, 0]] + [[round(v, 1), round(c, 2)] for v, c in zip(grid, clearance)] + [[round(length + 300, 1), 0]]
    # compact the elevation series: keep changes only
    compact = [elevated[0]]
    for i in range(1, len(elevated) - 1):
        if abs(elevated[i][1] - elevated[i - 1][1]) > .01 or abs(elevated[i + 1][1] - elevated[i][1]) > .01:
            compact.append(elevated[i])
    compact.append(elevated[-1])
    grades = []
    for v in range(0, math.ceil(length), 50):
        g = (at(rail_level, v + 25) - at(rail_level, v - 25)) * 20
        grades.append([v, round(max(-35, min(35, g)), 1)])
    for st in stations:
        st["height"] = round(at(rail_level, st["s"]), 3)

    # ---- limits
    limits = curve_limits(points, length)
    at_station = {st["name"]: st["s"] for st in stations}
    for name, before, after, kmh in spec.get("extraLimits", []):
        sv = at_station[name]
        limits.append(dict(sStart=max(0, sv - before), sEnd=min(length, sv + after), kmh=kmh))
    street = None
    if spec.get("bridgeKmh") or spec.get("street"):
        rule = spec.get("street") or spec["bridgeKmh"]
        a, b = at_station[rule["after"]], at_station[rule["before"]]
        river = max((x for x in structures if x["kind"] == "bridge" and a < x["sStart"] < b),
                    key=lambda x: x["sEnd"] - x["sStart"])
        river["truss"] = True
        river["name"] = "犬山橋(木曽川橋梁)"
        if spec.get("bridgeKmh"):
            limits.append(dict(sStart=river["sStart"] - 60, sEnd=river["sEnd"] + 60, kmh=spec["bridgeKmh"]["kmh"]))
        if spec.get("street"):
            rule = spec["street"]
            street = dict(kind="street", sStart=round(max(a + 60, river["sStart"] - 110), 1),
                          sEnd=round(min(b - 200, river["sEnd"] + 90), 1), until=rule["until"], kmh=rule["kmh"],
                          name=rule["name"], source=rule["source"],
                          note="2000年3月28日に道路が下流の新橋へ移るまで、道路の中央を複線で走った併用区間(前後の取付部の長さは推定)")
    limits = merge_limits(limits, length)
    for item in structures:
        item.pop("layer", None)
        item.pop("sea", None)
        if not item["viaduct"]:
            item.pop("viaduct")
    if street:
        structures.append(street)
        structures.sort(key=lambda x: x["sStart"])
    return dict(
        id=key, name=spec["name"], line="meitetsu", meitetsuBranch=True,
        direction=f"{names[0]} → {names[-1]}", loop=False, length=round(length, 3),
        stations=stations, points=points, elevatedTrack=compact, structures=structures, limits=limits, grades=grades,
        signals=[], soundEvents=[], rollingNoise=[], proceduralBuildings=True, sceneryRegion="urban",
        serviceSpeedKmh=spec["maxKmh"], platformLengthM=spec["platformM"], night=False, weather="clear",
        trafficSections=[dict(sStart=-300, sEnd=round(length + 300, 3), tracks=2, source=spec["name"] + " 全線複線")],
        geometryQuality="OpenStreetMap の線形と停止位置、国土地理院 DEM の地形から推定した高低差",
        verticalProfileSource="GSI DEM PNG z14 (~10 m), 300 m smoothing; OSM bridge/viaduct/tunnel tags lift or lower the rail; ±35‰",
        importNotes=["dengo_thef に BVE データがないため公開データから作成。",
                     "駅の線路・ホームの並びは各駅記事の駅構造から。2面4線以上の駅の左右の並びは推定。",
                     "ホーム長・線路間隔・分岐の位置は運転用の推定。"],
        sources=[dict(title="OpenStreetMap contributors", url=f"https://www.openstreetmap.org/relation/{r}", license="ODbL-1.0")
                 for r in spec["relations"]] + [
            dict(title="国土地理院 数値標高モデル(標高タイル)", url="https://maps.gsi.go.jp/development/ichiran.html#dem",
                 license="国土地理院コンテンツ利用規約"),
            dict(title="ウィキペディア日本語版 各駅記事の駅構造", url=WIKI + spec["name"],
                 license="CC BY-SA 4.0")])


# Scenarios: [route, vehicle, service, option]. Pre-2000 cars (1200系 1991年、
# 3100系 1993年) run the street-shared 犬山橋; 2000系 (2004年) the present bridge.
SERVICES = [
    ["meitetsu-inuyama", "mei1200", "特急(犬山線)", dict(from_="名鉄名古屋", to="新鵜沼", pattern="名鉄犬山線特急", carCount=6, carLengthM=20, startTime="10:13:00")],
    ["meitetsu-inuyama", "mei3120", "急行(犬山線)", dict(from_="名鉄名古屋", to="新鵜沼", pattern="名鉄犬山線急行", carCount=6, carLengthM=19, startTime="11:05:00")],
    ["meitetsu-inuyama", "mei3120", "急行(犬山線)", dict(from_="新鵜沼", to="名鉄名古屋", pattern="名鉄犬山線急行", carCount=6, carLengthM=19, startTime="14:21:00")],
    ["meitetsu-inuyama", "mei2000", "ミュースカイ(犬山線)", dict(from_="名鉄名古屋", to="新鵜沼", pattern="名鉄犬山線ミュースカイ", carCount=4, carLengthM=19, startTime="09:42:00")],
    ["meitetsu-inuyama", "mei2000", "ミュースカイ(犬山線)", dict(from_="新鵜沼", to="名鉄名古屋", pattern="名鉄犬山線ミュースカイ", carCount=4, carLengthM=19, startTime="16:02:00")],
    ["meitetsu-inuyama", "mei3120", "普通(犬山線)", dict(from_="名鉄名古屋", to="犬山", pattern="all", carCount=4, carLengthM=19, startTime="12:31:00")],
    ["meitetsu-kakamigahara", "mei3120", "普通(各務原線)", dict(from_="名鉄岐阜", to="新鵜沼", pattern="all", carCount=4, carLengthM=19, startTime="10:20:00")],
    ["meitetsu-kakamigahara", "mei3120", "普通(各務原線)", dict(from_="新鵜沼", to="名鉄岐阜", pattern="all", carCount=4, carLengthM=19, startTime="13:48:00")],
    ["meitetsu-tokoname", "mei2000", "ミュースカイ(常滑線)", dict(from_="名鉄名古屋", to="中部国際空港", pattern="名鉄常滑線ミュースカイ", carCount=4, carLengthM=19, startTime="09:10:00")],
    ["meitetsu-tokoname", "mei2000", "ミュースカイ(常滑線)", dict(from_="中部国際空港", to="名鉄名古屋", pattern="名鉄常滑線ミュースカイ", carCount=4, carLengthM=19, startTime="15:07:00")],
    ["meitetsu-tokoname", "mei1200", "特急(常滑線)", dict(from_="名鉄名古屋", to="中部国際空港", pattern="名鉄常滑線特急", carCount=6, carLengthM=20, startTime="10:31:00")],
    ["meitetsu-tokoname", "mei1200", "特急(常滑線)", dict(from_="中部国際空港", to="名鉄名古屋", pattern="名鉄常滑線特急", carCount=6, carLengthM=20, startTime="13:37:00")],
    ["meitetsu-tokoname", "mei3120", "急行(常滑線)", dict(from_="名鉄名古屋", to="常滑", pattern="名鉄常滑線急行", carCount=6, carLengthM=19, startTime="11:46:00")],
    ["meitetsu-tokoname", "mei3120", "普通(常滑線)", dict(from_="神宮前", to="常滑", pattern="all", carCount=4, carLengthM=19, startTime="12:12:00")],
    ["meitetsu-tsushima", "mei3120", "急行(津島線)", dict(from_="名鉄名古屋", to="津島", pattern="名鉄津島線急行", carCount=6, carLengthM=19, startTime="10:46:00")],
    ["meitetsu-tsushima", "mei3120", "急行(津島線)", dict(from_="津島", to="名鉄名古屋", pattern="名鉄津島線急行", carCount=6, carLengthM=19, startTime="14:05:00")],
    ["meitetsu-tsushima", "mei3120", "普通(津島線)", dict(from_="名鉄名古屋", to="津島", pattern="all", carCount=4, carLengthM=19, startTime="11:21:00")],
]


def update_services():
    path = OUT / "meitetsu-services.json"
    current = json.loads(path.read_text(encoding="utf-8"))
    keep = [row for row in current if not row[0].startswith(tuple(LINES))]
    rows = [[r, v, s, {("from" if k == "from_" else k): x for k, x in o.items()}] for r, v, s, o in SERVICES]
    write_json(path, keep + rows)
    return len(keep), len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lines", nargs="*", default=list(LINES))
    opts = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    for key in opts.lines:
        route = build(key, LINES[key])
        write_json(OUT / f"{key}-route.json", route)
        print(key, round(route["length"]), len(route["stations"]), len(route["points"]), len(route["limits"]),
              [x["kind"] + ":" + str(round(x["sStart"])) + "-" + str(round(x["sEnd"])) for x in route["structures"] if x["kind"] != "bridge" or x.get("water") or x.get("viaduct")],
              flush=True)
    print("services", update_services())


if __name__ == "__main__":
    main()
