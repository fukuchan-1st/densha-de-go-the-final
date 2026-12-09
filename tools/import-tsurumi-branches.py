"""Build the Tsurumi Line main line and Okawa branch from directional OSM routes."""
import argparse
import importlib
import json
import math
from pathlib import Path

from shapely.geometry import LineString

osm=importlib.import_module("import-shonan-osm")
platforms=importlib.import_module("rebuild-shonan-platforms")
COMMON="鶴見 国道 鶴見小野 弁天橋 浅野 安善".split()
MAIN=COMMON+"武蔵白石 浜川崎 昭和 扇町".split()
OKAWA=COMMON+["大川"]
SERVICES=[
    ("tsurumi-ogimachi",11776970,MAIN),("tsurumi-ogimachi-up",11776973,MAIN[::-1]),
    ("tsurumi-okawa",11776971,OKAWA),("tsurumi-okawa-up",11777033,OKAWA[::-1]),
]


def geometry(route, other, scenery=False):
    origin=route["projectedOrigin"]
    line=osm.line_for(route,origin)
    adjacent=osm.line_for(other,origin)
    track=[]
    for s in range(-300,math.floor(route["length"])+300,8):
        p,dx,dz=osm.frame(line,s+300)
        q=adjacent.interpolate(adjacent.project(p))
        delta=(q.x-p.x)*dx+(q.y-p.y)*dz
        # A shared track is one rail path. A branch running at an angle cannot
        # be represented as an offset after it leaves this corridor.
        distance=abs(delta) if scenery else delta
        if 2.9<=distance<=45 and p.distance(q)-distance<1.1:
            track.append([s,round(delta,3)])
        else:
            if len(track)>2:
                yield track
            track=[]
    if len(track)>2:
        yield track


def match_platforms(route,doc,id):
    chosen=doc.find(f"./relation[@id='{id}']")
    ids=[int(m.get("ref")) for m in chosen.findall("member") if m.get("role")=="platform"]
    outlines={way:(polygon,ref) for way,polygon,ref in platforms.read_platforms(
        doc,route["projectedOrigin"],ids)}
    if len(ids)!=len(route["stations"]):
        raise ValueError("Station/platform order differs in OSM relation")
    line=osm.line_for(route,route["projectedOrigin"])
    route["stationLayouts"]={}
    for st,way in zip(route["stations"],ids,strict=True):
        polygon,ref=outlines.get(way,(None,None))
        platform=platforms.station_platform(st,line,polygon,way,ref,True,train_length=58) if polygon else None
        if platform:
            closest=min(platform["edges"], key=lambda row:abs(row[0]))
            st["doorSide"]="right" if closest[1]>0 else "left"
        else:
            platform=dict(edges=[[-70,-5.4,-1.56],[10,-5.4,-1.56]],roof=[-50,3],boarding=True)
            st["doorSide"]="left"
        route["stationLayouts"][st["name"]]=dict(platforms=[platform])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache",type=Path)
    args=parser.parse_args()
    routes=[]
    for key,id,names in SERVICES:
        doc=osm.document(args.cache,id)
        route=osm.route_from_relation(doc,key,id,names,(4600,8200),"鶴見線")
        route.update(line="tsurumi",serviceSpeedKmh=85)
        match_platforms(route,doc,id)
        routes.append(route)
    umi_id=11777029
    umi=osm.route_from_relation(osm.document(args.cache,umi_id),"tsurumi-umi",umi_id,
                                COMMON[:-1]+["新芝浦","海芝浦"],(3900,5000),"鶴見線")
    for i,route in enumerate(routes):
        runs=list(geometry(route,routes[i^1]))
        route["neighborTracks"]=[dict(knots=knots,direction="opposing",trafficMain=True,mappedTrack=True,
                                     mainCorridor=True,line="鶴見線") for knots in runs]
        for other,label in [(routes[i^2],"大川支線" if i<2 else "鶴見線本線"),(umi,"海芝浦支線")]:
            shared=next(st["s"] for st in route["stations"] if st["name"]==("浅野" if label=="海芝浦支線" else "安善"))
            for span in geometry(route,other,scenery=True):
                diverging=[row for row in span if (row[0]-shared)*(1 if i%2==0 else -1)>0]
                if len(diverging)>2:
                    route["neighborTracks"].append(dict(knots=diverging,direction="scenery",mappedTrack=True,line=label))
        cuts=sorted({-300,round(route["length"]+300,4),*(s for knots in runs for s in (knots[0][0],knots[-1][0]))})
        route["trafficSections"]=[dict(sStart=a,sEnd=b,tracks=2 if any(
            k[0][0]<=(a+b)/2<=k[-1][0] for k in runs) else 1) for a,b in zip(cuts,cuts[1:])]
        route["sources"].append(dict(title="JR東日本 鶴見線路線図",
            url="https://www.jreast.co.jp/press/2023/yokohama/20231101_y01.pdf"))
        data={key:value for key,value in route.items() if key not in ("projectedOrigin","runningWayIds")}
        dest=osm.OUT/f"{route['id']}-route.json"
        dest.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
        print(route["id"],round(route["length"]),[s["name"] for s in route["stations"]],len(runs))


if __name__=="__main__":
    main()

