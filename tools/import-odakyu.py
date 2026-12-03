"""Build the Odakyu Odawara, Enoshima and Tama line routes.

新宿〜向ヶ丘遊園 uses the supplied BVE maps (local track: Map_L, express
track: Map_E).  The remaining sections come from the directional OSM route
relations.  This script writes intermediate parts to tools/cache/odakyu and
then calls tools/join-odakyu-routes.mjs, which joins them with the same
joinRoutes() the simulator uses for the other BVE + OSM lines.

usage: python tools/import-odakyu.py <dengo_thef folder>
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import heapq
import json
import math
from importlib.machinery import SourceFileLoader
from pathlib import Path
import re
import subprocess
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
CACHE = TOOLS / "cache/odakyu"
bve = SourceFileLoader("odakyu_bve", str(TOOLS / "import-shinshu-bve.py")).load_module()

BVE_DIR = "data/odakyuline_yuen/odakyuline_yuen/小田急小田原線【新宿～向ヶ丘遊園】"
ODAWARA = ("向ヶ丘遊園 生田 読売ランド前 百合ヶ丘 新百合ヶ丘 柿生 鶴川 玉川学園前 町田 相模大野 "
           "小田急相模原 相武台前 座間 海老名 厚木 本厚木 愛甲石田 伊勢原 鶴巻温泉 東海大学前 秦野 渋沢 "
           "新松田 開成 栢山 富水 螢田 足柄 小田原").split()
ENOSHIMA_A = "相模大野 東林間 中央林間 南林間 鶴間 大和 桜ヶ丘 高座渋谷 長後 湘南台 六会日大前 善行 藤沢本町 藤沢".split()
ENOSHIMA_B = "藤沢 本鵠沼 鵠沼海岸 片瀬江ノ島".split()
TAMA = "新百合ヶ丘 五月台 栗平 黒川 はるひ野 小田急永山 小田急多摩センター 唐木田".split()
RELATIONS = {"odawara": 9483158, "enoshima": 14489075, "tama": 9504629}
# Underground / covered and bridge sections of the supplied BVE part
# (BVE chainage from 新宿; the BVE structure set has no tunnel class).
BVE_TUNNELS = {"L": [(-300, 260), (3880, 5830)], "E": [(-300, 120), (3930, 5880)]}
BVE_BRIDGES = {"L": [(14420, 14880)], "E": [(14470, 14930)]}
RADIUS = 6371000
SCALE = RADIUS * math.pi / 180
AGENT = {"User-Agent": "Trackfinity Railways OSM route import"}


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def clean_name(name):
    return re.sub(r"[（(]OH-\d+[）)]", "", name).strip()


def bve_part(source, kind):
    master = source / BVE_DIR / f"Map_{kind}.txt"
    route, _ = bve.make_route(master, f"odakyu-bve-{kind.lower()}", "小田急小田原線")
    for index, st in enumerate(route["stations"]):
        st["name"] = clean_name(st["name"])
        st["code"] = "OH-%02d" % (index + 1)
        for key in ("arrival", "departure", "startTime", "arrivalSound", "departureSound"):
            st.pop(key, None)
        st["sourcePass"] = False
        st["doorSide"] = "left"
    names = [st["name"] for st in route["stations"]]
    if names[0] != "新宿" or names[-1] != "向ヶ丘遊園" or len(names) != 19:
        raise ValueError(f"Map_{kind}: unexpected stations {names}")
    route["stationLayouts"] = {name: layout for name, layout in route["stationLayouts"].items()}
    route["stationLayouts"] = {clean_name(k): v for k, v in route["stationLayouts"].items()}
    route["soundEvents"] = []
    route["structures"] = ([dict(kind="tunnel", sStart=a, sEnd=b) for a, b in BVE_TUNNELS[kind]] +
                           [dict(kind="bridge", sStart=a, sEnd=b) for a, b in BVE_BRIDGES[kind]])
    at = {st["name"]: st["s"] for st in route["stations"]}
    route["trafficSections"] = [
        dict(sStart=-300, sEnd=at["代々木上原"], tracks=2),
        dict(sStart=at["代々木上原"], sEnd=at["登戸"], tracks=4, source="小田急 複々線 代々木上原〜登戸"),
        dict(sStart=at["登戸"], sEnd=route["length"] + 300, tracks=2),
    ]
    # BVE local coordinates have an arbitrary heading: turn the section so the
    # 新宿→向ヶ丘遊園 chord follows the real bearing (OSM projection).
    first, last = route["stations"][0], route["stations"][-1]
    shinjuku, yuen = position_ll(35.6896, 139.7006), position_ll(35.6171, 139.5652)
    turn = (math.atan2(yuen[1] - shinjuku[1], yuen[0] - shinjuku[0])
            - math.atan2(last["z"] - first["z"], last["x"] - first["x"]))
    c, s = math.cos(turn), math.sin(turn)
    for p in route["points"]:
        p[1], p[2] = round(c * p[1] - s * p[2], 4), round(s * p[1] + c * p[2], 4)
    for st in route["stations"]:
        st["x"], st["z"] = round(c * st["x"] - s * st["z"], 4), round(s * st["x"] + c * st["z"], 4)
    route["geometryQuality"] = "提供BVE（%s線）の線形" % ("緩行" if kind == "L" else "急行")
    route["sources"] = ["umikyuT 小田急小田原線【新宿～向ヶ丘遊園】 BVE Map_%s.txt" % kind]
    return route


def tags(element):
    return {tag.get("k"): tag.get("v") for tag in element.findall("tag")}


def position(node):
    return (float(node.get("lon")) * SCALE * math.cos(math.radians(35.5)), float(node.get("lat")) * SCALE)


def position_ll(lat, lon):
    return (lon * SCALE * math.cos(math.radians(35.5)), lat * SCALE)


def document(relation_id):
    path = CACHE / f"{relation_id}-full.osm"
    if not path.exists():
        url = f"https://api.openstreetmap.org/api/0.6/relation/{relation_id}/full"
        with urlopen(Request(url, headers=AGENT), timeout=60) as response:
            data = response.read()
        ET.fromstring(data)
        path.write_bytes(data)
    return ET.parse(path).getroot()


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


def underground(attrs):
    return (attrs.get("tunnel") not in (None, "no", "building_passage")
            and attrs.get("level") != "0" and attrs.get("covered") != "yes")


def rail_height(attrs):
    if underground(attrs):
        return -8
    layer = attrs.get("layer", "0").split(";")[0]
    level = int(layer) if layer.lstrip("-").isdigit() else 0
    return min(18, max(5, level * 6)) if level > 0 or attrs.get("bridge") not in (None, "no") else 0


def curve_limits(points, length):
    """Speed limits from the sampled plan curvature (Odakyu curve classes)."""
    xs = [(p[0], p[1], p[2]) for p in points if 0 <= p[0] <= length]
    def at(s):
        i = max(1, min(len(xs) - 1, bisect_right([q[0] for q in xs], s)))
        a, b = xs[i - 1], xs[i]
        t = 0 if b[0] == a[0] else (s - a[0]) / (b[0] - a[0])
        return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t
    def limit(radius):
        for r, kmh in ((160, 45), (210, 55), (260, 60), (310, 65), (360, 70), (420, 75), (500, 85), (600, 95), (800, 105)):
            if radius < r:
                return kmh
        return None
    # Heading change over a 120 m chord: OSM vertex noise is averaged out and
    # each curve becomes one limit block (the lowest class found in it).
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
    limits = []
    for a, b, kmh in groups:
        if b - a < 30 and kmh >= 95:
            continue
        row = dict(sStart=round(max(0, a - 50), 1), sEnd=round(min(length, b + 30), 1), kmh=kmh)
        if limits and row["sStart"] <= limits[-1]["sEnd"]:
            limits[-1]["sEnd"] = row["sEnd"]
            limits[-1]["kmh"] = min(limits[-1]["kmh"], kmh)
        else:
            limits.append(row)
    return limits


def osm_part(key, relation_id, names, line):
    doc = document(relation_id)
    members = doc.find(f"./relation[@id='{relation_id}']").findall("member")
    nodes = {node.get("id"): node for node in doc.findall("node")}
    loc = {ref: position(node) for ref, node in nodes.items()}
    ways = {way.get("id"): way for way in doc.findall("way")}
    graph, edges = defaultdict(list), {}
    for member in members:
        if member.get("type") != "way" or member.get("ref") not in ways:
            continue
        way = ways[member.get("ref")]
        attrs = tags(way)
        if attrs.get("railway") != "rail":
            continue
        refs = [nd.get("ref") for nd in way.findall("nd")]
        for a, b in zip(refs, refs[1:]):
            d = math.dist(loc[a], loc[b])
            graph[a].append((b, d))
            graph[b].append((a, d))
            edges[a, b] = edges[b, a] = (way.get("id"), attrs)
    stops = {}
    for m in members:
        if m.get("type") == "node" and m.get("role", "").startswith("stop"):
            name = tags(nodes[m.get("ref")]).get("name")
            stops.setdefault(name, m.get("ref"))
    stop_ids = []
    for name in names:
        ref = stops[name]
        if ref not in graph:
            ref = min(graph, key=lambda r: math.dist(loc[r], loc[stops[name]]))
        stop_ids.append(ref)
    path = [stop_ids[0]]
    for a, b in zip(stop_ids, stop_ids[1:]):
        path.extend(shortest(graph, a, b)[1:])
    if len(path) != len(set(path)):
        raise ValueError(f"{key}: rail path repeats nodes")
    origin = loc[path[0]]
    points, stations, structures, runs = [], [], [], []
    s = 0
    seen = 0
    for i, ref in enumerate(path):
        if i:
            a = path[i - 1]
            way_id, attrs = edges[a, ref]
            before = s
            s += math.dist(loc[a], loc[ref])
            kind = "tunnel" if underground(attrs) else ("bridge" if attrs.get("bridge") not in (None, "no") else None)
            runs.append((before, s, rail_height(attrs)))
            if kind:
                if structures and structures[-1]["kind"] == kind and abs(structures[-1]["sEnd"] - before) < .001:
                    structures[-1]["sEnd"] = round(s, 3)
                else:
                    structures.append(dict(kind=kind, sStart=round(before, 3), sEnd=round(s, 3), osmWayId=int(way_id)))
        x, z = loc[ref][0] - origin[0], loc[ref][1] - origin[1]
        points.append([s, x, z, 0])
        if seen < len(stop_ids) and ref == stop_ids[seen]:
            n = nodes[stops[names[seen]]]
            stations.append(dict(name=names[seen], s=round(s, 3), x=round(x, 3), z=round(z, 3),
                                 lat=float(n.get("lat")), lon=float(n.get("lon")), doorSide="left",
                                 osmStopNodeId=int(stops[names[seen]]),
                                 stopPositionQuality="OSM directional stop position"))
            seen += 1
    if [st["name"] for st in stations] != names:
        raise ValueError(f"{key}: unexpected station sequence")
    length = s
    ends = [b for _, b, _ in runs]
    cumulative = [0]
    for a, b, h in runs:
        cumulative.append(cumulative[-1] + (b - a) * h)
    def integral(v):
        if v < 0:
            return v * runs[0][2]
        if v >= length:
            return cumulative[-1] + (v - length) * runs[-1][2]
        i = bisect_right(ends, v)
        return cumulative[i] + (v - runs[i][0]) * runs[i][2]
    def height(v):
        return (integral(v + 250) - integral(v - 250)) / 500
    for p in points:
        p[3] = height(p[0])
    for front in (True, False):
        a, b = points[:2] if front else points[-2:]
        q = points[0] if front else points[-1]
        d = -300 if front else 300
        extra = [q[0] + d, q[1] + (b[1] - a[1]) * d / (b[0] - a[0]), q[2] + (b[2] - a[2]) * d / (b[0] - a[0]), q[3]]
        points.insert(0, extra) if front else points.append(extra)
    grades = [[v, round(max(-35, min(35, (height(v + 10) - height(v - 10)) * 50)), 2)]
              for v in range(0, math.ceil(length), 60)]
    # Avoid duplicate vertices (very short OSM segments) which upset curve sampling.
    clean = []
    for p in points:
        if clean and p[0] - clean[-1][0] < .05:
            continue
        clean.append([round(v, 4) for v in p])
    for st in stations:
        st["height"] = round(height(st["s"]), 3)
    return dict(id=key, name=line, direction=f"{names[0]} → {names[-1]}", loop=False, length=round(length, 3),
                stations=stations, points=clean, structures=structures, limits=curve_limits(clean, length),
                grades=grades, signals=[], soundEvents=[], rollingNoise=[], proceduralBuildings=True,
                trafficSections=[dict(sStart=-300, sEnd=round(length + 300, 3), tracks=2)],
                geometryQuality="OpenStreetMap 下り線の線形と停止位置。高低差は推定",
                sources=[dict(title="OpenStreetMap contributors", url=f"https://www.openstreetmap.org/relation/{relation_id}",
                              license="ODbL-1.0")])


def draw_route_card():
    """Route-select card: the three lines drawn from the OSM relations."""
    from PIL import Image, ImageDraw
    lines = []
    for relation_id in RELATIONS.values():
        doc = document(relation_id)
        nodes = {n.get("id"): (float(n.get("lon")), float(n.get("lat"))) for n in doc.findall("node")}
        members = {m.get("ref") for m in doc.find(f"./relation[@id='{relation_id}']").findall("member") if m.get("type") == "way"}
        for way in doc.findall("way"):
            if way.get("id") in members and tags(way).get("railway") == "rail":
                lines.append([nodes[nd.get("ref")] for nd in way.findall("nd") if nd.get("ref") in nodes])
    xs = [p[0] for line in lines for p in line]
    ys = [p[1] for line in lines for p in line]
    k = math.cos(math.radians(35.5))
    scale = min(520 / ((max(xs) - min(xs)) * k), 440 / (max(ys) - min(ys)))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    def pixel(p):
        return (560 + (p[0] - cx) * k * scale, 270 - (p[1] - cy) * scale)
    canvas = Image.new("RGB", (960, 540), "#14263a")
    draw = ImageDraw.Draw(canvas)
    for width, color in ((22, "#1f3f5c"), (7, "#2f8fd8")):
        for line in lines:
            draw.line([pixel(p) for p in line], fill=color, width=width)
    canvas.save(ROOT / "dist/assets/final/odakyu-route-button-v26.webp", quality=87)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    opts = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    parts = {
        "bve-local": bve_part(opts.source, "L"),
        "bve-express": bve_part(opts.source, "E"),
        "odawara": osm_part("odakyu-osm", RELATIONS["odawara"], ODAWARA, "小田急小田原線"),
        "enoshima-a": osm_part("odakyu-enoshima-a", RELATIONS["enoshima"], ENOSHIMA_A, "小田急江ノ島線"),
        "enoshima-b": osm_part("odakyu-enoshima-b", RELATIONS["enoshima"], ENOSHIMA_B, "小田急江ノ島線"),
        "tama": osm_part("odakyu-tama", RELATIONS["tama"], TAMA, "小田急多摩線"),
    }
    for key, part in parts.items():
        write_json(CACHE / f"{key}.json", part)
        print(key, round(part["length"]), len(part["stations"]), len(part["points"]), len(part["limits"]),
              [round(st["s"]) for st in part["stations"]][:6])
    draw_route_card()
    subprocess.run(["node", str(TOOLS / "join-odakyu-routes.mjs"), str(CACHE)], check=True)


if __name__ == "__main__":
    main()
