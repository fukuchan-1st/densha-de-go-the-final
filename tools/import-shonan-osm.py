"""Build the Omiya–Yokohama simulator routes from the two directional OSM relations."""
import argparse
from bisect import bisect_right
from collections import defaultdict
import heapq
import importlib
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen
from shapely.geometry import LineString, Point
import xml.etree.ElementTree as ET

RELATIONS = {"shonan": 4684034, "shonan-north": 4684035}
PARALLEL = {
    "京浜東北線": (10358982, 10358983),
    "上野東京ライン・宇都宮線・高崎線・東海道線": (12200093, 12200178),
    "山手線": (1972920, 1972960),
    "埼京線": (21361896, 21361897),
    "東北新幹線": (9326156, 9349293),
    "東急東横線": (1947536, 9288982),
    "横須賀線": (21262315, 21262316),
    "南武線": (1834403, 9555849),
}
NAMES = "大宮 浦和 赤羽 池袋 新宿 渋谷 恵比寿 大崎 西大井 武蔵小杉 新川崎 横浜".split()
OUT = Path(__file__).resolve().parents[1] / "dist/assets/final"
RADIUS = 6371000
SCALE = RADIUS * math.pi / 180

def tags(element):
    return {tag.get("k"): tag.get("v") for tag in element.findall("tag")}

def position(node):
    return (float(node.get("lon")) * SCALE * math.cos(math.radians(35.65)),
            float(node.get("lat")) * SCALE)

def document(cache, relation_id):
    path = cache / f"{relation_id}-full.osm"
    if not path.exists():
        url = f"https://api.openstreetmap.org/api/0.6/relation/{relation_id}/full"
        request = Request(url, headers={"User-Agent": "Trackfinity Railways OSM route import"})
        with urlopen(request, timeout=45) as response:
            data = response.read()
        ET.fromstring(data)
        path.write_bytes(data)
    return ET.parse(path).getroot()

def connected_rail(graph, start, target):
    queue = [(0, start)]
    costs = {start: 0}
    previous = {}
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
            next_cost = cost + distance
            if next_cost < costs.get(there, math.inf):
                costs[there] = next_cost
                previous[there] = here
                heapq.heappush(queue, (next_cost, there))
    raise ValueError(f"No connected rail from OSM stop {start} to {target}")

def route_from_relation(doc, key, relation_id, names=None, length_range=(45000,65000), line_name="湘南新宿ライン"):
    members = doc.find(f"./relation[@id='{relation_id}']").findall("member")
    nodes = {node.get("id"): node for node in doc.findall("node")}
    loc = {ref: position(node) for ref, node in nodes.items()}
    ways = {way.get("id"): way for way in doc.findall("way")}
    station_nodes = {tags(nodes[m.get("ref")]).get("name"): m.get("ref")
                     for m in members if m.get("type") == "node" and m.get("role") == "stop"}
    if names is None:
        names = NAMES if key == "shonan" else NAMES[::-1]
    stop_ids = [station_nodes[name] for name in names]
    graph, edges = defaultdict(list), {}
    for member in members:
        if member.get("type") != "way":
            continue
        way = ways[member.get("ref")]
        attrs = tags(way)
        if attrs.get("railway") != "rail":
            continue
        points = [nd.get("ref") for nd in way.findall("nd")]
        for a, b in zip(points, points[1:]):
            distance = math.dist(loc[a], loc[b])
            graph[a].append((b, distance))
            graph[b].append((a, distance))
            edges[a, b] = edges[b, a] = (way.get("id"), attrs)
    path = [stop_ids[0]]
    for a, b in zip(stop_ids, stop_ids[1:]):
        path.extend(connected_rail(graph, a, b)[1:])
    if len(path) != len(set(path)):
        raise ValueError(f"{key}: rail path repeats nodes")
    points, stations, structures, limits, runs = [], [], [], [], []
    s = 0
    origin = loc[path[0]]
    for i, ref in enumerate(path):
        if i:
            a = path[i-1]
            way_id, attrs = edges[a, ref]
            before = s
            s += math.dist(loc[a], loc[ref])
            kind = "tunnel" if underground(attrs) else (
                "bridge" if attrs.get("bridge") not in (None, "no") else None)
            elevation = rail_height(attrs)
            runs.append((before, s, elevation))
            if kind:
                if structures and structures[-1]["kind"] == kind and abs(structures[-1]["sEnd"]-before) < .001:
                    structures[-1]["sEnd"] = round(s, 4)
                else:
                    structures.append(dict(kind=kind, sStart=round(before,4), sEnd=round(s,4), osmWayId=int(way_id)))
            speed = attrs.get("maxspeed", "")
            if speed.isdigit():
                speed = int(speed)
                if limits and limits[-1]["kmh"] == speed and abs(limits[-1]["sEnd"]-before) < .001:
                    limits[-1]["sEnd"] = round(s,4)
                else:
                    limits.append(dict(sStart=round(before,4), sEnd=round(s,4), kmh=speed))
        x, z = loc[ref][0]-origin[0], loc[ref][1]-origin[1]
        points.append([s, x, z, 0])
        if ref in stop_ids:
            n = nodes[ref]
            stations.append(dict(name=names[stop_ids.index(ref)], s=round(s,4), x=round(x,4), z=round(z,4),
                                 lat=float(n.get("lat")), lon=float(n.get("lon")), osmStopNodeId=int(ref),
                                 stopPositionQuality="OSM directional stop position"))
    if [st["name"] for st in stations] != names or not length_range[0] < s < length_range[1]:
        raise ValueError(f"{key}: unexpected station sequence or length {s:.1f} m")
    length = s
    ends = [b for _, b, _ in runs]
    cumulative_height = [0]
    for begin, end, height in runs:
        cumulative_height.append(cumulative_height[-1]+(end-begin)*height)
    def integral(s):
        if s < 0:
            return s*runs[0][2]
        if s >= length:
            return cumulative_height[-1]+(s-length)*runs[-1][2]
        i = bisect_right(ends, s)
        return cumulative_height[i]+(s-runs[i][0])*runs[i][2]
    def approximate_height(s):
        return (integral(s+180)-integral(s-180))/360
    for p in points:
        p[3] = approximate_height(p[0])
    for front in (True, False):
        a, b = points[:2] if front else points[-2:]
        q = points[0] if front else points[-1]
        d = -300 if front else 300
        extra = [q[0]+d, q[1]+(b[1]-a[1])*d/(b[0]-a[0]), q[2]+(b[2]-a[2])*d/(b[0]-a[0]), q[3]]
        if front:
            points.insert(0, extra)
        else:
            points.append(extra)
    grades = [[s, round((approximate_height(s+10)-approximate_height(s-10))*50,2)]
              for s in range(0, math.ceil(length), 60)]
    return dict(id=key, name=line_name, direction=f"{names[0]} → {names[-1]}", loop=False,
                length=round(length,4), stations=stations, points=[[round(v,4) for v in p] for p in points],
                structures=structures, limits=limits, grades=grades, signals=[], soundEvents=[], rollingNoise=[],
                projectedOrigin=list(origin), runningWayIds=sorted({edges[a,b][0] for a,b in zip(path,path[1:])}), proceduralBuildings=True, trafficSide="left", leftTrafficVersion=5,
                trafficSections=[dict(sStart=-300, sEnd=round(length+300,4), tracks=2)],
                drivingTrack=[[-300,0], [round(length+300,4),0]], corridorSceneryPrepared=True,
                geometryQuality="OSM directional track and stop positions; approximate vertical profile",
                sources=[dict(title="OpenStreetMap contributors", url=f"https://www.openstreetmap.org/relation/{relation_id}",
                              license="ODbL-1.0"),
                         dict(title=f"JR東日本 {line_name}時刻表",
                              url="https://timetables.jreast.co.jp/2612/timetable-v/102d1p.html" if line_name=="湘南新宿ライン"
                                  else "https://timetables.jreast.co.jp/2612/timetable-v/661d1p.html")])

def underground(attrs):
    return (attrs.get("tunnel") not in (None, "no", "building_passage")
            and attrs.get("level") != "0" and attrs.get("covered") != "yes")

def rail_height(attrs):
    if underground(attrs):
        return 0
    layer = attrs.get("layer", "0").split(";")[0]
    level = int(layer) if layer.lstrip("-").isdigit() else 0
    return min(18,max(4,level*5)) if level > 0 or attrs.get("bridge") not in (None,"no") else 0

def line_for(route, origin):
    own_origin=route["projectedOrigin"]
    return LineString([(x+own_origin[0]-origin[0], z+own_origin[1]-origin[1])
                       for _,x,z,_ in route["points"]])

def frame(line, along):
    p=line.interpolate(along)
    a,b=line.interpolate(max(0,along-4)),line.interpolate(min(line.length,along+4))
    dx,dz=b.x-a.x,b.y-a.y
    length=math.hypot(dx,dz)
    return p,dz/length,-dx/length

def chain_height(route, chain):
    points=route["points"]
    i=max(0,min(len(points)-2,bisect_right(points,chain,key=lambda p:p[0])-1))
    a,b=points[i:i+2]
    return a[3]+(b[3]-a[3])*(chain-a[0])/(b[0]-a[0])

def add_opposing(route, other):
    origin=route["projectedOrigin"]
    line, opposite=line_for(route,origin),line_for(other,origin)
    knots=[]
    for chain in [-300,*range(-280,math.ceil(route["length"]+300),20),round(route["length"]+300,4)]:
        p,rx,rz=frame(line,chain+300)
        cuts=LineString([(p.x+rx*2.9,p.y+rz*2.9),(p.x+rx*120,p.y+rz*120)]).intersection(opposite)
        options=[q for q in getattr(cuts,"geoms",[cuts]) if q.geom_type=="Point" and not q.is_empty]
        q=min(options,key=p.distance) if options else opposite.interpolate(opposite.project(p))
        offset=max(3.2,min(120,(q.x-p.x)*rx+(q.y-p.y)*rz))
        knots.append([chain,round(offset,3)])
    route["neighborTracks"]=[dict(knots=knots,direction="opposing",trafficMain=True,mainCorridor=True,mappedTrack=True, line="湘南新宿ライン")]
    route["stationLayouts"]={}
    for st in route["stations"]:
        st["doorSide"]="left"
        route["stationLayouts"][st["name"]]=dict(platforms=[dict(edges=[[-315,-7.3,-1.58],[25,-7.3,-1.58]],
            roof=[-285,5],boarding=True,basis="Approximate side platform beside the OSM directional stop")])

def parallel_ways(cache, excluded):
    found={}
    for name, ids in PARALLEL.items():
        for relation_id in ids:
            doc=document(cache, relation_id)
            nodes={n.get("id"): position(n) for n in doc.findall("node")}
            members={m.get("ref") for m in doc.find(f"./relation[@id='{relation_id}']").findall("member")
                     if m.get("type")=="way"}
            for way in doc.findall("way"):
                ref,attrs=way.get("id"),tags(way)
                if ref in excluded or ref not in members or attrs.get("railway")!="rail" or underground(attrs):
                    continue
                if ref in found:
                    found[ref][0].add(name)
                else:
                    found[ref]=({name},[nodes[n.get("ref")] for n in way.findall("nd")],rail_height(attrs))
    # Route relations list scheduled paths. The station extract adds the other
    # platform tracks and the points between them that are visible from track 3.
    omiya_cache = cache / "omiya-tracks.osm"
    if not omiya_cache.exists():
        url = "https://api.openstreetmap.org/api/0.6/map?bbox=139.618,35.893,139.635,35.914"
        with urlopen(Request(url, headers={"User-Agent": "Trackfinity Railways OSM route import"}), timeout=45) as response:
            data = response.read()
        ET.fromstring(data)
        omiya_cache.write_bytes(data)
    omiya = ET.parse(omiya_cache).getroot()
    positions = {node.get("id"):position(node) for node in omiya.findall("node")}
    for way in omiya.findall("way"):
        ref, attrs = way.get("id"),tags(way)
        if ref in excluded or ref in found or attrs.get("railway") != "rail" or underground(attrs):
            continue
        name, track = attrs.get("name"), attrs.get("railway:track_ref")
        if not (name or track) and attrs.get("service") in ("yard", "spur", "siding"):
            continue
        points = [positions[nd.get("ref")] for nd in way.findall("nd")]
        name = f"大宮駅{track}番線" if track else (name or "大宮駅構内")
        found[ref] = ({name}, points, rail_height(attrs))
    return found

def add_parallel(route, other, ways):
    origin=route["projectedOrigin"]
    line,opposite=line_for(route,origin),line_for(other,origin)
    area=line.buffer(90)
    ox,oz=origin
    for way_id,(names,shape,height) in ways.items():
        rail=LineString([(x-ox,z-oz) for x,z in shape])
        if rail.length<15 or not area.intersects(rail):
            continue
        clipped=rail.intersection(area)
        for segment in getattr(clipped,"geoms",[clipped]):
            if segment.geom_type!="LineString" or segment.length<15:
                continue
            count=max(1,math.ceil(segment.length/12))
            run=[]
            def save_run():
                if len(run)<2 or abs(run[-1][0]-run[0][0])<16:
                    return
                order=sorted(run)
                route["neighborTracks"].append(dict(
                    knots=[[chain,x] for chain,x,_ in order],
                    heightKnots=[[chain,y] for chain,_,y in order],
                    direction="scenery",sceneryParallel=True,mappedTrack=True,
                    line="・".join(sorted(names)),osmWayId=int(way_id)))
            for i in range(count+1):
                q=segment.interpolate(i/count,normalized=True)
                along=line.project(q)
                p,rx,rz=frame(line,along)
                chain=round(along-300,3)
                offset=(q.x-p.x)*rx+(q.y-p.y)*rz
                delta=height-chain_height(route,chain)
                if abs(offset)<2.8 or (opposite.distance(q)<2.5 and abs(delta)<2.5):
                    save_run()
                    run=[]
                    continue
                if run and (abs(chain-run[-1][0])<5 or abs(chain-run[-1][0])>30 or abs(offset-run[-1][1])>10
                        or len(run)>1 and (chain-run[-1][0])*(run[-1][0]-run[-2][0])<0):
                    save_run()
                    run=[]
                run.append((chain,round(offset,3),round(delta,3)))
            save_run()

def draw_route_card(route):
    from PIL import Image, ImageDraw
    positions = [(p[1], -p[2]) for p in route["points"]]
    x_values, y_values = zip(*positions)
    min_x,min_y,max_x,max_y = min(x_values),min(y_values),max(x_values),max(y_values)
    canvas = Image.new("RGB", (960, 540), "#17282e")
    draw = ImageDraw.Draw(canvas)
    scale = min(490/(max_x-min_x), 465/(max_y-min_y))
    def pixel(x,y):
        return (550+(x-(min_x+max_x)/2)*scale, 270+(y-(min_y+max_y)/2)*scale)
    draw.line([pixel(x,y) for x,y in positions], fill="#264d52", width=26)
    draw.line([pixel(x,y) for x,y in positions], fill="#ef754d", width=7)
    for index, station in enumerate(route["stations"]):
        x,y = pixel(station["x"], -station["z"])
        r = 8 if index in (0,len(route["stations"])-1) else 4
        draw.ellipse((x-r,y-r,x+r,y+r),fill="#ffe4c2",outline="#17282e",width=2)
    canvas.save(OUT/"shonan-route-button-v26.webp", quality=87)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    routes = {key: route_from_relation(document(args.cache, id), key, id) for key, id in RELATIONS.items()}
    draw_route_card(routes["shonan"])
    origins = {key: dict(projectedOrigin=rt["projectedOrigin"], points=rt["points"]) for key, rt in routes.items()}
    excluded = {ref for route in routes.values() for ref in route.pop("runningWayIds")}
    parallels = parallel_ways(args.cache, excluded)
    platform_builder = importlib.import_module("rebuild-shonan-platforms")
    for key, other in (("shonan","shonan-north"),("shonan-north","shonan")):
        route = routes[key]
        add_opposing(route, origins[other])
        add_parallel(route, origins[other], parallels)
        route.pop("projectedOrigin")
        route["sources"].append(dict(title="OSM parallel railway route relations",
            license="ODbL-1.0", relationIds=[id for ids in PARALLEL.values() for id in ids]))
        platform_builder.apply_platforms(route,args.cache)
        (OUT / f"{key}-route.json").write_text(json.dumps(route, ensure_ascii=False, separators=(",",":"))+"\n", encoding="utf-8")
        print(key, route["length"], len(route["stations"]), len(route["points"]),
              len(route["structures"]), [st["s"] for st in route["stations"]])

if __name__ == "__main__":
    main()

