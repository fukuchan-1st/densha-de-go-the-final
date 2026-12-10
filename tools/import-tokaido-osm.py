"""Build the Tokaido Line routes Tokyo–Atami–Maibara–Kyoto from directional OSM relations.

No BVE route data for these sections is in the supplied dengo_thef folder, so the
running line, stop positions, bridges/tunnels and platform outlines come from
OpenStreetMap (ODbL). Each direction is its own route so that the player always
runs on the mapped track of that direction, and the opposing direction becomes
the neighbouring track. The boarding platform is the mapped platform that adjoins
the running track at the stop, and the door side follows from which side it is on.

usage: python tools/import-tokaido-osm.py tools/cache/tokaido
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import heapq
import json
import math
from pathlib import Path
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from shapely.geometry import LineString, Point, Polygon

OUT = Path(__file__).resolve().parents[1] / "dist/assets/final"
RADIUS = 6371000
SCALE = RADIUS * math.pi / 180
AGENT = {"User-Agent": "Trackfinity Railways OSM route import"}

# Down direction (Tokyo → Kobe) and its reverse.
ROUTES = {
    "tokaido-east": dict(relations=[12014185], first="東京", last="熱海", other="tokaido-east-up",
                         company="JR東日本", length=(100000, 110000)),
    "tokaido-east-up": dict(relations=[12014184], first="熱海", last="東京", other="tokaido-east",
                            company="JR東日本", length=(100000, 110000)),
    "tokaido-central": dict(relations=[12015471, 12015474], first="熱海", last="米原", other="tokaido-central-up",
                            company="JR東海", length=(330000, 350000)),
    "tokaido-central-up": dict(relations=[12015475, 12015470], first="米原", last="熱海", other="tokaido-central",
                               company="JR東海", length=(330000, 350000)),
    "tokaido-biwako": dict(relations=[11789436], first="米原", last="京都", other="tokaido-biwako-up",
                           company="JR西日本", length=(64000, 72000)),
    "tokaido-biwako-up": dict(relations=[11789435], first="京都", last="米原", other="tokaido-biwako",
                              company="JR西日本", length=(64000, 72000)),
}
DIAGRAMS = {
    "JR東日本": "https://www.jreast.co.jp/estation/",
    "JR東海": "https://railway.jr-central.co.jp/station-guide/",
    "JR西日本": "https://www.jr-odekake.net/eki/",
}


# Stations whose platforms are not mapped in OSM (2026-12). Side relative to the
# direction of travel; both directions use the same side for these layouts.
UNMAPPED_PLATFORMS = {
    "早川": ("right", 8.0, 260, "https://ja.wikipedia.org/wiki/早川駅 (島式ホーム1面2線)"),
    "稲枝": ("left", 4.0, 300, "https://ja.wikipedia.org/wiki/稲枝駅 (相対式ホーム2面2線)"),
    "守山": ("left", 4.0, 300, "https://ja.wikipedia.org/wiki/守山駅_(滋賀県) (相対式ホーム2面2線)"),
}


def tags(element):
    return {tag.get("k"): tag.get("v") for tag in element.findall("tag")}


def station_name(raw):
    return raw.split("駅")[0] if "駅" in raw and "のりば" in raw else raw


def fetch(path, url):
    if not path.exists():
        for attempt in range(4):
            try:
                with urlopen(Request(url, headers=AGENT), timeout=90) as response:
                    data = response.read()
                ET.fromstring(data)
                path.write_bytes(data)
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
        time.sleep(1)
    return ET.parse(path).getroot()


class Projection:
    def __init__(self, lat):
        self.kx = SCALE * math.cos(math.radians(lat))

    def __call__(self, node):
        return (float(node.get("lon")) * self.kx, float(node.get("lat")) * SCALE)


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
            value = cost + distance
            if value < costs.get(there, math.inf):
                costs[there], previous[there] = value, here
                heapq.heappush(queue, (value, there))
    raise ValueError(f"No connected rail from {start} to {target}")


def underground(attrs):
    return (attrs.get("tunnel") not in (None, "no", "building_passage")
            and attrs.get("level") != "0" and attrs.get("covered") != "yes")


def rail_height(attrs):
    if underground(attrs):
        return 0
    layer = attrs.get("layer", "0").split(";")[0]
    level = int(layer) if layer.lstrip("-").isdigit() else 0
    return min(18, max(4, level * 5)) if level > 0 or attrs.get("bridge") not in (None, "no") else 0


def read_relations(cache, ids):
    nodes, ways, relations, stops = {}, {}, {}, []
    for rid in ids:
        doc = fetch(cache / f"{rid}-full.osm", f"https://api.openstreetmap.org/api/0.6/relation/{rid}/full")
        nodes.update({n.get("id"): n for n in doc.findall("node")})
        ways.update({w.get("id"): w for w in doc.findall("way")})
        relations.update({r.get("id"): r for r in doc.findall("relation")})
        members = doc.find(f"./relation[@id='{rid}']").findall("member")
        for i, m in enumerate(members):
            if m.get("role") != "stop" or m.get("type") != "node":
                continue
            name = station_name(tags(nodes[m.get("ref")]).get("name"))
            nxt = members[i + 1] if i + 1 < len(members) else None
            platform = (nxt.get("type"), nxt.get("ref")) if nxt is not None and nxt.get("role") == "platform" else None
            if stops and stops[-1]["name"] == name:
                continue
            stops.append(dict(name=name, node=m.get("ref"), platform=platform))
        running = [m.get("ref") for m in members if m.get("type") == "way" and m.get("role") in ("", "forward", "backward")]
        yield_ways = [ways[r] for r in running if r in ways]
        for way in yield_ways:
            way.set("_running", "1")
    return nodes, ways, relations, stops


def build(key, spec, cache):
    nodes, ways, relations, stops = read_relations(cache, spec["relations"])
    names = [s["name"] for s in stops]
    a, b = names.index(spec["first"]), names.index(spec["last"])
    stops = stops[a:b + 1]
    lat = sum(float(nodes[s["node"]].get("lat")) for s in stops) / len(stops)
    project = Projection(lat)
    loc = {ref: project(node) for ref, node in nodes.items()}
    graph, edges = defaultdict(list), {}
    for way in ways.values():
        attrs = tags(way)
        if way.get("_running") != "1" or attrs.get("railway") not in ("rail",):
            continue
        refs = [nd.get("ref") for nd in way.findall("nd")]
        for p, q in zip(refs, refs[1:]):
            d = math.dist(loc[p], loc[q])
            graph[p].append((q, d))
            graph[q].append((p, d))
            edges[p, q] = edges[q, p] = (way.get("id"), attrs)
    for stop in stops:
        if stop["node"] not in graph:
            here = loc[stop["node"]]
            stop["node"] = min(graph, key=lambda ref: math.dist(loc[ref], here))
    # Some relations have small gaps between member ways (琵琶湖線 near 河瀬).
    # Join the loose way ends of different pieces when they are within 50 m.
    def pieces():
        label = {}
        for start in graph:
            if start in label:
                continue
            todo = [start]
            while todo:
                here = todo.pop()
                if here not in label:
                    label[here] = start
                    todo.extend(q for q, _ in graph[here])
        return label
    label = pieces()
    ends = [ref for ref, adjacent in graph.items() if len(adjacent) == 1]
    # A longer gap (琵琶湖線 下り near 南彦根, ~480 m) is filled with the main-line
    # rails of the surrounding map area.
    for p in ends:
        for q in ends:
            if p < q and label[p] != label[q] and 50 <= math.dist(loc[p], loc[q]) < 1500:
                lats = [float(nodes[r].get("lat")) for r in (p, q)]
                lons = [float(nodes[r].get("lon")) for r in (p, q)]
                bbox = f"{min(lons) - .002:.5f},{min(lats) - .002:.5f},{max(lons) + .002:.5f},{max(lats) + .002:.5f}"
                area = fetch(cache / f"gap-{p}-{q}.osm", "https://api.openstreetmap.org/api/0.6/map?bbox=" + bbox)
                for node in area.findall("node"):
                    nodes.setdefault(node.get("id"), node)
                    loc.setdefault(node.get("id"), project(node))
                for way in area.findall("way"):
                    attrs = tags(way)
                    if attrs.get("railway") != "rail" or attrs.get("service") or attrs.get("usage") not in (None, "main"):
                        continue
                    refs = [nd.get("ref") for nd in way.findall("nd")]
                    for a, b in zip(refs, refs[1:]):
                        if (a, b) in edges:
                            continue
                        d = math.dist(loc[a], loc[b])
                        graph[a].append((b, d))
                        graph[b].append((a, d))
                        edges[a, b] = edges[b, a] = (way.get("id"), attrs)
    label = pieces()
    ends = [ref for ref, adjacent in graph.items() if len(adjacent) == 1]
    for p in ends:
        for q in ends:
            if label[p] != label[q] and math.dist(loc[p], loc[q]) < 50:
                d = math.dist(loc[p], loc[q])
                graph[p].append((q, d))
                graph[q].append((p, d))
                edges[p, q] = edges[q, p] = edges[p, graph[p][0][0]]
                label = pieces()
    path = [stops[0]["node"]]
    for p, q in zip(stops, stops[1:]):
        path.extend(shortest(graph, p["node"], q["node"])[1:])
    if len(path) != len(set(path)):
        raise ValueError(f"{key}: rail path repeats nodes")
    stop_index = {s["node"]: i for i, s in enumerate(stops)}
    points, stations, structures, limits, runs = [], [], [], [], []
    s, origin = 0, loc[path[0]]
    for i, ref in enumerate(path):
        if i:
            prev = path[i - 1]
            way_id, attrs = edges[prev, ref]
            before = s
            s += math.dist(loc[prev], loc[ref])
            kind = "tunnel" if underground(attrs) else ("bridge" if attrs.get("bridge") not in (None, "no") else None)
            runs.append((before, s, rail_height(attrs)))
            if kind:
                if structures and structures[-1]["kind"] == kind and abs(structures[-1]["sEnd"] - before) < .001:
                    structures[-1]["sEnd"] = round(s, 4)
                else:
                    structures.append(dict(kind=kind, sStart=round(before, 4), sEnd=round(s, 4), osmWayId=int(way_id)))
            speed = attrs.get("maxspeed", "")
            if speed.isdigit():
                speed = int(speed)
                if limits and limits[-1]["kmh"] == speed and abs(limits[-1]["sEnd"] - before) < .001:
                    limits[-1]["sEnd"] = round(s, 4)
                else:
                    limits.append(dict(sStart=round(before, 4), sEnd=round(s, 4), kmh=speed))
        x, z = loc[ref][0] - origin[0], loc[ref][1] - origin[1]
        points.append([s, x, z, 0])
        if ref in stop_index:
            stop = stops[stop_index[ref]]
            n = nodes[ref]
            stations.append(dict(name=stop["name"], s=round(s, 4), x=round(x, 4), z=round(z, 4),
                                 lat=float(n.get("lat")), lon=float(n.get("lon")), osmStopNodeId=int(ref),
                                 stopPositionQuality="OSM directional stop position"))
    if [st["name"] for st in stations] != [st["name"] for st in stops]:
        raise ValueError(f"{key}: station order mismatch {[st['name'] for st in stations]} {[(s['name'],s['node']) for s in stops]}")
    length = s
    if not spec["length"][0] < length < spec["length"][1]:
        raise ValueError(f"{key}: unexpected length {length:.0f} m")
    ends = [e for _, e, _ in runs]
    cumulative = [0]
    for begin, end, height in runs:
        cumulative.append(cumulative[-1] + (end - begin) * height)

    def integral(x):
        if x < 0:
            return x * runs[0][2]
        if x >= length:
            return cumulative[-1] + (x - length) * runs[-1][2]
        i = bisect_right(ends, x)
        return cumulative[i] + (x - runs[i][0]) * runs[i][2]

    def height(x):
        return (integral(x + 180) - integral(x - 180)) / 360

    for p in points:
        p[3] = height(p[0])
    # Drop collinear OSM vertices to keep the delivery size small.
    thin = [points[0]]
    for i in range(1, len(points) - 1):
        p0, p1, p2 = thin[-1], points[i], points[i + 1]
        if p2[0] - p0[0] > 120 or abs((p2[1] - p0[1]) * (p1[2] - p0[2]) - (p2[2] - p0[2]) * (p1[1] - p0[1])) / max(.01, math.dist(p0[1:3], p2[1:3])) > .05 \
                or any(abs(p1[0] - st["s"]) < .01 for st in stations):
            thin.append(p1)
    thin.append(points[-1])
    points = thin
    for front in (True, False):
        p, q = points[:2] if front else points[-2:]
        anchor = points[0] if front else points[-1]
        d = -300 if front else 300
        extra = [anchor[0] + d, anchor[1] + (q[1] - p[1]) * d / (q[0] - p[0]), anchor[2] + (q[2] - p[2]) * d / (q[0] - p[0]), anchor[3]]
        points.insert(0, extra) if front else points.append(extra)
    grades = [[x, round((height(x + 10) - height(x - 10)) * 50, 2)] for x in range(0, math.ceil(length), 60)]
    route = dict(id=key, name="東海道線", direction=f"{stations[0]['name']} → {stations[-1]['name']}", loop=False,
                 company=spec["company"], line="tokaido", length=round(length, 4), stations=stations,
                 points=[[round(v, 3) for v in p] for p in points], structures=structures, limits=limits, grades=grades,
                 signals=[], soundEvents=[], rollingNoise=[], proceduralBuildings=True, trafficSide="left",
                 leftTrafficVersion=5, trafficSections=[dict(sStart=-300, sEnd=round(length + 300, 4), tracks=2)],
                 drivingTrack=[[-300, 0], [round(length + 300, 4), 0]], corridorSceneryPrepared=True, serviceSpeedKmh=110,
                 geometryQuality="OSM directional track and stop positions; approximate vertical profile",
                 # 上り線ルートは列車選択で「逆方向」と表示する(走行処理には影響しない)。
                 **({"reverseDirection": True} if key.endswith("-up") else {}),
                 sources=[dict(title="OpenStreetMap contributors", license="ODbL-1.0",
                               url=f"https://www.openstreetmap.org/relation/{rid}") for rid in spec["relations"]])
    context = dict(project=project, origin=origin, loc=loc, nodes=nodes, ways=ways, relations=relations, stops=stops)
    return route, context


def route_line(route, origin, own_origin):
    return LineString([(x + own_origin[0] - origin[0], z + own_origin[1] - origin[1]) for _, x, z, _ in route["points"]])


def frame(line, along):
    p = line.interpolate(along)
    a, b = line.interpolate(max(0, along - 4)), line.interpolate(min(line.length, along + 4))
    dx, dz = b.x - a.x, b.y - a.y
    n = math.hypot(dx, dz) or 1
    return p, dz / n, -dx / n


def add_opposing(route, own, other):
    line = route_line(route, own["origin"], own["origin"])
    opposite = route_line(other["route"], own["origin"], other["origin"])
    knots = []
    L = route["length"]
    for chain in [-300, *range(-280, math.ceil(L + 300), 20), round(L + 300, 4)]:
        p, rx, rz = frame(line, chain + 300)
        cuts = LineString([(p.x + rx * 2.9, p.y + rz * 2.9), (p.x + rx * 120, p.y + rz * 120)]).intersection(opposite)
        options = [q for q in getattr(cuts, "geoms", [cuts]) if q.geom_type == "Point" and not q.is_empty]
        q = min(options, key=p.distance) if options else opposite.interpolate(opposite.project(p))
        offset = max(3.6, min(120, (q.x - p.x) * rx + (q.y - p.y) * rz))
        knots.append([chain, round(offset, 2)])
    route["neighborTracks"] = [dict(knots=knots, direction="opposing", trafficMain=True, mainCorridor=True,
                                    mappedTrack=True, line="東海道線")]


def outline_of(kind, ref, ctx, extra):
    """Polygon of an OSM platform way or multipolygon relation, in route coordinates."""
    ways, nodes, relations = {**ctx["ways"], **extra["ways"]}, {**ctx["nodes"], **extra["nodes"]}, {**ctx["relations"], **extra["relations"]}
    project, origin = ctx["project"], ctx["origin"]

    def way_shape(way):
        try:
            coords = [project(nodes[nd.get("ref")]) for nd in way.findall("nd")]
        except KeyError:
            return None
        coords = [(x - origin[0], z - origin[1]) for x, z in coords]
        if len(coords) < 2:
            return None
        if coords[0] == coords[-1] and len(coords) >= 4:
            return Polygon(coords).buffer(0)
        return LineString(coords).buffer(2.2, cap_style=2)

    if kind == "way" and ref in ways:
        return way_shape(ways[ref])
    if kind == "relation" and ref in relations:
        shapes = [way_shape(ways[m.get("ref")]) for m in relations[ref].findall("member")
                  if m.get("type") == "way" and m.get("role") == "outer" and m.get("ref") in ways]
        shapes = [s for s in shapes if s is not None]
        if shapes:
            from shapely.ops import unary_union
            return unary_union(shapes)
    return None


def cross_section(line, along, outline):
    p, dx, dz = frame(line, along)
    cross = LineString([(p.x - dx * 60, p.y - dz * 60), (p.x + dx * 60, p.y + dz * 60)])
    hit = outline.intersection(cross)
    parts = [g for g in getattr(hit, "geoms", [hit]) if g.geom_type == "LineString" and g.length > .15]
    if not parts:
        return None
    values = [sorted((x - p.x) * dx + (z - p.y) * dz for x, z in (g.coords[0], g.coords[-1])) for g in parts]
    return min(values, key=lambda v: min(abs(v[0]), abs(v[1])))


def platform_record(line, center, outline, boarding, osm_id, train_length):
    rings = list(getattr(outline, "geoms", [outline]))
    projected = [line.project(Point(v)) for poly in rings for v in poly.exterior.coords]
    lo, hi = min(projected), max(projected)
    if hi - lo < 35:
        return None
    samples = sorted({lo + .5, hi - .5, *range(math.ceil(lo), math.floor(hi), 8)})
    rows = [(x, v) for x in samples if (v := cross_section(line, x, outline))]
    if len(rows) < 2:
        return None
    if boarding:
        near = min(rows, key=lambda r: abs(r[0] - center))[1]
        side = 1 if sum(near) > 0 else -1
        # 乗降ホームは最低 3.4m(先細りの端でも停止位置で客が立てる幅。tests/platform-details と同じ基準)。
        rows = [(x, [1.58, 1.58 + max(3.4, v[1] - v[0])] if side > 0 else [-1.58 - max(3.4, v[1] - v[0]), -1.58])
                for x, v in rows]
    elif any(v[0] < 1.6 and v[1] > -1.6 for _, v in rows):
        return None
    edges = [[round(x - center, 2), round(v[0], 3), round(v[1], 3)] for x, v in rows]
    return dict(edges=edges, roof=[edges[0][0] + 9, edges[-1][0] - 9], boarding=boarding, osmPlatformId=int(osm_id))


def element_doc(doc):
    return dict(nodes={n.get("id"): n for n in doc.findall("node")}, ways={w.get("id"): w for w in doc.findall("way")},
                relations={r.get("id"): r for r in doc.findall("relation")})


def platform_shapes(cache, route, ctx, other_ctx):
    """Platform outlines of both directions' stops.

    The route relations name the boarding platform after each stop. Stations
    without one (琵琶湖線, a few JR East stops) use a small OSM map extract
    around the stop node instead.
    """
    shapes, empty = {}, dict(nodes={}, ways={}, relations={})

    def add(kind, ref, area):
        if (kind, ref) in shapes:
            return
        shape = outline_of(kind, ref, ctx, area)
        if shape is None and kind == "relation":
            area = element_doc(fetch(cache / f"platform-rel-{ref}.osm",
                                     f"https://api.openstreetmap.org/api/0.6/relation/{ref}/full"))
            shape = outline_of(kind, ref, ctx, area)
        if shape is not None and not shape.is_empty:
            shapes[(kind, ref)] = shape

    for source in (ctx, other_ctx):
        for stop in source["stops"]:
            if stop["platform"]:
                add(*stop["platform"], {**empty, **dict(nodes=source["nodes"], ways=source["ways"], relations=source["relations"])})
    for st, stop in zip(route["stations"], ctx["stops"]):
        if stop["platform"]:
            continue
        lon, lat = st["lon"], st["lat"]
        bbox = ",".join(f"{v:.5f}" for v in (lon - .0028, lat - .0021, lon + .0028, lat + .0021))
        area = element_doc(fetch(cache / f"area-{st['osmStopNodeId']}.osm", "https://api.openstreetmap.org/api/0.6/map?bbox=" + bbox))
        inside = {m.get("ref") for r in area["relations"].values() if is_platform(r) for m in r.findall("member")}
        for kind, table in (("way", area["ways"]), ("relation", area["relations"])):
            for ref, element in table.items():
                if is_platform(element) and (kind == "relation" or ref not in inside):
                    add(kind, ref, area)
    return shapes


def is_platform(element):
    t = tags(element)
    return t.get("railway") == "platform" or (t.get("public_transport") == "platform" and t.get("train") != "no"
                                               and t.get("bus") != "yes" and t.get("highway") != "bus_stop")


def apply_platforms(route, ctx, other_ctx, cache, train_length=310):
    path_start = route["points"][0][0]
    line = LineString([(x, z) for _, x, z, _ in route["points"]])
    layouts, audit = {}, []
    shapes = platform_shapes(cache, route, ctx, other_ctx)
    for st, stop in zip(route["stations"], ctx["stops"]):
        stop_point = Point(st["x"], st["z"])
        candidates = {k: v for k, v in shapes.items() if v.distance(stop_point) < 450}
        center = st["s"] - path_start
        # The boarding platform adjoins the running track at the stop.
        adjoining = []
        for key, shape in candidates.items():
            if shape.distance(stop_point) > 60:
                continue
            for probe in (center, center - 60, center - 120, center + 30):
                v = cross_section(line, probe, shape)
                if v and min(abs(v[0]), abs(v[1])) < 3.2 and not (v[0] < -1.2 and v[1] > 1.2):
                    adjoining.append((shape.distance(stop_point) - (5 if key == (stop["platform"] or (None, None)) else 0), key))
                    break
        if not adjoining and stop["platform"] and stop["platform"] in candidates:
            adjoining.append((0, stop["platform"]))
        approximate = False
        if not adjoining:
            # The relation path takes the through track (河瀬・稲枝・守山・大津・早川):
            # use the nearest mapped platform and treat it as beside the stopping track.
            near = sorted((shape.distance(stop_point), key) for key, shape in candidates.items()
                          if shape.distance(stop_point) < 80 and cross_section(line, center, shape))
            if near:
                adjoining.append(near[0])
                approximate = True
        if not adjoining and st["name"] in UNMAPPED_PLATFORMS:
            side, width, length, source = UNMAPPED_PLATFORMS[st["name"]]
            inner, outer = (1.58, 1.58 + width) if side == "right" else (-1.58 - width, -1.58)
            edges = [[x, inner, outer] for x in range(-length + 12, 13, 8)]
            st["doorSide"] = side
            st["stopPositionQuality"] = "OSM stop position; platform from the published station structure"
            layouts[st["name"]] = dict(platforms=[dict(edges=edges, roof=[edges[0][0] + 9, edges[-1][0] - 9], boarding=True)],
                                       diagramSource=source, basis="Platform not mapped in OSM; arrangement from the published station structure")
            audit.append((st["name"], side, 1, "structure"))
            continue
        if not adjoining:
            audit.append((st["name"], "no adjoining platform"))
            continue
        _, board_key = min(adjoining)
        board_shape = candidates[board_key]
        projected = [line.project(Point(v)) for poly in getattr(board_shape, "geoms", [board_shape]) for v in poly.exterior.coords]
        far = max(projected) + path_start
        original = st["s"]
        st["s"] = round(max(original, min(far - 12, original + 260)), 4)
        st["osmOriginalS"] = round(original, 4)
        st["stopPositionQuality"] = "Near the far end of the mapped boarding platform"
        center = st["s"] - path_start
        platforms = []
        for key, shape in candidates.items():
            if shape.distance(line.interpolate(center)) > 70:
                continue
            record = platform_record(line, center, shape, key == board_key, key[1], train_length)
            if record:
                platforms.append(record)
        board = next((p for p in platforms if p["boarding"]), None)
        if board is None:
            audit.append((st["name"], "boarding platform too short"))
            continue
        closest = min(board["edges"], key=lambda e: abs(e[0]))
        st["doorSide"] = "right" if closest[1] > 0 else "left"
        layouts[st["name"]] = dict(platforms=platforms, diagramSource=DIAGRAMS[route["company"]],
                                   basis="OpenStreetMap platform outlines fitted to the directional running track")
        if approximate:
            layouts[st["name"]]["basis"] = "Nearest mapped platform moved beside the stopping track (the mapped route takes the through track)"
        audit.append((st["name"], st["doorSide"], len(platforms), "approximate" if approximate else "adjoining"))
    route["stationLayouts"] = layouts
    shift = route["stations"][0]["s"]
    move_chainage(route, shift)
    return audit


def move_chainage(route, shift):
    moved = lambda rows: [[round(s - shift, 3), *rest] for s, *rest in rows]
    for key in ("points", "drivingTrack", "grades"):
        route[key] = moved(route[key])
    for track in route["neighborTracks"]:
        track["knots"] = moved(track["knots"])
    for key in ("structures", "limits", "trafficSections"):
        for span in route[key]:
            span["sStart"], span["sEnd"] = round(span["sStart"] - shift, 3), round(span["sEnd"] - shift, 3)
    for st in route["stations"]:
        st["s"] = round(st["s"] - shift, 3)
        if "osmOriginalS" in st:
            st["osmOriginalS"] = round(st["osmOriginalS"] - shift, 3)
    route["length"] = route["stations"][-1]["s"]
    route["drivingTrack"] = [[-300, 0], [round(route["length"] + 300, 3), 0]]
    route["trafficSections"] = [dict(sStart=-300, sEnd=round(route["length"] + 300, 3), tracks=2)]


def draw_card(routes, name, color="#5caddb"):
    from PIL import Image, ImageDraw
    canvas = Image.new("RGB", (960, 540), "#17282e")
    draw = ImageDraw.Draw(canvas)
    shapes = []
    for route, origin in routes:
        shapes.append([(origin[0] + p[1], -(origin[1] + p[2])) for p in route["points"]])
    xs = [x for s in shapes for x, _ in s]
    ys = [y for s in shapes for _, y in s]
    scale = min(490 / (max(xs) - min(xs)), 465 / (max(ys) - min(ys)))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    pixel = lambda x, y: (550 + (x - cx) * scale, 270 + (y - cy) * scale)
    for shape in shapes:
        draw.line([pixel(*p) for p in shape[::4]], fill="#264d52", width=26)
    for shape in shapes:
        draw.line([pixel(*p) for p in shape[::4]], fill=color, width=7)
    for (route, origin), shape in zip(routes, shapes):
        for i, st in enumerate(route["stations"]):
            x, y = pixel(origin[0] + st["x"], -(origin[1] + st["z"]))
            r = 7 if i in (0, len(route["stations"]) - 1) else 3
            draw.ellipse((x - r, y - r, x + r, y + r), fill="#ffe4c2", outline="#17282e", width=2)
    canvas.save(OUT / name, quality=87)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    built = {}
    for key, spec in ROUTES.items():
        route, ctx = build(key, spec, args.cache)
        built[key] = dict(route=route, ctx=ctx, origin=ctx["origin"])
        print(key, round(route["length"]), len(route["stations"]), len(route["points"]))
    for key, item in built.items():
        add_opposing(item["route"], item, built[ROUTES[key]["other"]])
    report = {}
    for key, item in built.items():
        report[key] = apply_platforms(item["route"], item["ctx"], built[ROUTES[key]["other"]]["ctx"], args.cache)
    # Card images use a shared projection; the absolute origins put the sections in place.
    world = lambda key: (built[key]["origin"][0], built[key]["origin"][1])
    draw_card([(built["tokaido-east"]["route"], world("tokaido-east"))], "tokaido-east-route-button-v26.webp", "#f08a3c")
    draw_card([(built["tokaido-central"]["route"], world("tokaido-central"))], "tokaido-central-route-button-v26.webp", "#f0a030")
    draw_card([(built[k]["route"], world(k)) for k in ("tokaido-east", "tokaido-central", "tokaido-biwako")],
              "tokaido-through-route-button-v26.webp", "#5caddb")
    for key, item in built.items():
        route = item["route"]
        (OUT / f"{key}-route.json").write_text(json.dumps(route, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    (args.cache / "platform-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for key, rows in report.items():
        missing = [r for r in rows if len(r) == 2 or r[-1] in ("approximate", "structure")]
        print(key, "stations", len(rows), "missing", missing)


if __name__ == "__main__":
    main()
