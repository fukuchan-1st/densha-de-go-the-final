"""Apply surveyed-map platform outlines to both Shonan–Shinjuku running paths."""
import argparse
import importlib
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from shapely.geometry import LineString, Point, Polygon

osm = importlib.import_module("import-shonan-osm")
# JR East diagram IDs, followed by the corresponding JR OSM platform outlines.
MAPS = [
    (350, [244528641, 350039774, 350039778, 350039781, 182161835]),
    (259, [182161849, 182161847, 313854531]),
    (34, [157633579, 157633577, 157633576, 402747955]),
    (108, [144131743, 144131744, 144126028, 144125985]),
    (866, [155285254, 155285270, 155269858, 155285271, 155285277]),
    (808, [249149490, 753152571]),
    (290, [726566705, 726566706]),
    (319, [146060234, 146060233, 70705027, 726566375]),
    (1149, [365183585, 238043557]),
    (1527, [1172693983, 225000881]),
    (858, [1494465658]),
    (1638, [247826817, 247826818, 247826819, 247826820]),
]


def station_data(cache, index, st):
    cache.mkdir(parents=True,exist_ok=True)
    path = cache/f"platform-station-{index:02d}.osm"
    if not path.exists():
        lon,lat=st["lon"],st["lat"]
        bbox=",".join(f"{v:.6f}" for v in (lon-.0055,lat-.0045,lon+.0055,lat+.0045))
        request=Request("https://api.openstreetmap.org/api/0.6/map?bbox="+bbox,
                        headers={"User-Agent":"Trackfinity Railways station scenery import"})
        with urlopen(request,timeout=45) as response:
            content=response.read()
        ET.fromstring(content)
        path.write_bytes(content)
    return path


def read_platforms(source, origin, ids):
    document = ET.parse(source).getroot() if isinstance(source, Path) else source
    positions = {n.get("id"): osm.position(n) for n in document.findall("node")}
    references = {m.get("ref"): osm.tags(rel).get("ref")
                  for rel in document.findall("relation")
                  if osm.tags(rel).get("railway") == "platform"
                  for m in rel.findall("member") if m.get("role") == "outer"}
    for way in document.findall("way"):
        id = int(way.get("id"))
        if id not in ids:
            continue
        vertices = [(x-origin[0], z-origin[1]) for x,z in
                    (positions[nd.get("ref")] for nd in way.findall("nd"))]
        outline = Polygon(vertices).buffer(0)
        if outline.is_empty:
            continue
        tags = osm.tags(way)
        yield id, outline, tags.get("local_ref") or tags.get("ref") or references.get(str(id))


def edges_at(line, distance, outline):
    p, dx, dz = osm.frame(line, distance)
    cross = LineString([(p.x-dx*120, p.y-dz*120), (p.x+dx*120, p.y+dz*120)])
    intersection = outline.intersection(cross)
    segments = [g for g in getattr(intersection, "geoms", [intersection])
                if g.geom_type == "LineString" and g.length > .15]
    if not segments:
        return None
    segment = max(segments, key=lambda g:g.length)
    return sorted((x-p.x)*dx+(z-p.y)*dz for x,z in [segment.coords[0], segment.coords[-1]])


def station_platform(st, line, outline, id, number, boarding, train_length=300, path_start=-300):
    center = st["s"] - path_start
    # Project the actual platform endpoints, then sample its cross section.
    rings = list(getattr(outline, "geoms", [outline]))
    samples = [line.project(Point(v)) for p in rings for v in p.exterior.coords]
    lo,hi = min(samples),max(samples)
    if boarding:
        lo,hi = min(lo,max(0,center-train_length-3)),max(hi,min(line.length,center+10))
    samples = sorted({lo+.5, hi-.5, center, *range(math.ceil(lo),math.floor(hi),5)})
    actual = [(s,bounds) for s in samples if (bounds:=edges_at(line,s,outline))]
    if not actual:
        return None
    if boarding:
        near = min(actual,key=lambda row:abs(row[0]-center))[1]
        side = 1 if sum(near)>0 else -1
        physical = []
        for s in samples:
            bounds = edges_at(line,s,outline)
            if bounds is None:
                bounds = min(actual,key=lambda row:abs(row[0]-s))[1]
            width = max(2.8,bounds[1]-bounds[0])
            bounds = [1.58,1.58+width] if side>0 else [-1.58-width,-1.58]
            physical.append((s,bounds))
        actual = physical
    edges = [[round(s-center,2),round(bounds[0],3),round(bounds[1],3)] for s,bounds in actual]
    if edges[-1][0]-edges[0][0]<35:
        return None
    return dict(edges=edges,roof=[edges[0][0]+9,edges[-1][0]-9],boarding=boarding,
                platformNumbers=number,osmPlatformWayId=id)


def apply_platforms(route, cache):
    path_start = route["points"][0][0]
    prior_shift = route.get("platformAnchorOffset",0)
    first = route["stations"][0]
    origin = (first["lon"]*osm.SCALE*math.cos(math.radians(35.65))-first["x"],
              first["lat"]*osm.SCALE-first["z"])
    line = LineString([(x,z) for _,x,z,_ in route["points"]])
    route["sources"] = [s for s in route["sources"] if not isinstance(s,dict) or
                        s.get("kind") not in ("station-platforms","station-diagrams")]
    route["sources"].append(dict(title="OpenStreetMap contributors · JR platform outlines", license="ODbL-1.0",
        kind="station-platforms",url="https://www.openstreetmap.org/"))
    for st in route["stations"]:
        index = osm.NAMES.index(st["name"])
        map_id, ways = MAPS[index]
        source = f"https://www.jreast.co.jp/estation/stations/{map_id}.html"
        original = st.get("osmOriginalS",st["s"]+prior_shift)-prior_shift
        p = line.interpolate(original-path_start)
        mapped = list(read_platforms(station_data(cache,index,st),origin,ways))
        boarding, outline, _ = min(mapped,key=lambda row:row[1].distance(p))
        polygons = getattr(outline,"geoms",[outline])
        last = max(line.project(Point(v)) for poly in polygons for v in poly.exterior.coords)+path_start
        st["osmOriginalS"] = round(original+prior_shift,4)
        st["s"] = round(max(original,last-12),4)
        st["stopPositionQuality"] = "15-car stop near the far end of the mapped boarding platform"
        platforms = [platform for id,outline,ref in mapped
                     if (platform:=station_platform(st,line,outline,id,ref,id==boarding,path_start=path_start))]
        board = next(p for p in platforms if p["boarding"])
        closest=min(board["edges"],key=lambda e:abs(e[0]))
        st["doorSide"] = "right" if closest[1]>0 else "left"
        route["stationLayouts"][st["name"]] = dict(platforms=platforms,diagramSource=source,
            basis="JR East station arrangement; OpenStreetMap platform outlines fitted to the running track")
        route["sources"].append(dict(title=f"JR東日本 {st['name']}駅構内図",url=source,kind="station-diagrams"))
    shift = route["stations"][0]["s"]
    route["platformAnchorOffset"] = round(prior_shift+shift,4)
    move_chainage(route,shift)


def move_chainage(route, shift):
    def moved(rows):
        return [[round(s-shift,4),*rest] for s,*rest in rows]

    for key in ("points","drivingTrack","grades"):
        route[key]=moved(route[key])
    for track in route["neighborTracks"]:
        for key in ("knots","heightKnots"):
            if key in track:
                track[key]=moved(track[key])
        if track.get("trafficMain"):
            rows=track["knots"]
            while len(rows)>2 and rows[1][0]<=-300:
                rows.pop(0)
            a,b=rows[:2]
            rows[0]=[-300,round(a[1]+(b[1]-a[1])*(-300-a[0])/(b[0]-a[0]),3)]
    for key in ("structures","limits","trafficSections"):
        for span in route[key]:
            for end in ("sStart","sEnd"):
                span[end]=round(span[end]-shift,4)
    for key in ("stations","signals","soundEvents","rollingNoise"):
        for obj in route[key]:
            if "s" in obj:
                obj["s"]=round(obj["s"]-shift,4)
    route["length"]=route["stations"][-1]["s"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache",type=Path)
    args=parser.parse_args()
    for key in osm.RELATIONS:
        out=osm.OUT/f"{key}-route.json"
        data=json.loads(out.read_text(encoding="utf-8"))
        apply_platforms(data,args.cache)
        out.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    main()

