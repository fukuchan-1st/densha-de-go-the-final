// Joins the Odakyu route parts written by tools/import-odakyu.py into the
// simulator's route files.  usage: node tools/join-odakyu-routes.mjs <parts dir>
import {readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {joinRoutes,orientRoute} from '../dist/service-routes.js';

const dir=process.argv[2];
const part=async name=>JSON.parse(await readFile(join(dir,name+'.json'),'utf8'));
const out=new URL('../dist/assets/final/',import.meta.url);
const round=value=>typeof value==='number'?Math.round(value*1000)/1000:value;
const compact=value=>Array.isArray(value)?value.map(compact):value&&typeof value==='object'?Object.fromEntries(Object.entries(value).filter(([,v])=>v!==undefined).map(([k,v])=>[k,compact(v)])):round(value);
const notes=['新宿〜向ヶ丘遊園は umikyuT 氏の提供BVEデータ、それ以外は OpenStreetMap の下り線。','接続部の線形・高低差・ホーム位置・配線は運転用の推定。'];

// Turnout and terminal limits that the OSM plan curvature does not show.
function addLimits(route,rows){
 const at=name=>route.stations.find(st=>st.name===name)?.s;
 const extra=rows.map(([name,before,after,kmh])=>({sStart:Math.max(0,at(name)-before),sEnd:Math.min(route.length,at(name)+after),kmh,source:'分岐器・終端の運転用制限(推定)'})).filter(x=>Number.isFinite(x.sStart));
 const cuts=[...new Set([0,route.length,...route.limits.flatMap(x=>[x.sStart,x.sEnd]),...extra.flatMap(x=>[x.sStart,x.sEnd])])].sort((a,b)=>a-b),out=[];
 for(let i=1;i<cuts.length;i++){const a=cuts[i-1],b=cuts[i],m=(a+b)/2,kmh=Math.min(...[...route.limits,...extra].filter(x=>m>=x.sStart&&m<x.sEnd).map(x=>x.kmh));if(!Number.isFinite(kmh))continue;if(out.at(-1)?.kmh===kmh&&Math.abs(out.at(-1).sEnd-a)<.01)out.at(-1).sEnd=b;else out.push({sStart:a,sEnd:b,kmh});}
 return {...route,limits:out};
}
// Real station positions (lat, lon) for the end-to-end bearing.
const LL={新宿:[35.6896,139.7006],小田原:[35.2564,139.1550],相模大野:[35.5326,139.4380],片瀬江ノ島:[35.3105,139.4870],新百合ヶ丘:[35.6036,139.5078],唐木田:[35.6125,139.4128]};
export const bearing=(a,b)=>Math.atan2(LL[b][0]-LL[a][0],(LL[b][1]-LL[a][1])*Math.cos(35.5*Math.PI/180));
function finish(route,{id,name,line,serviceTrack}){
 route=orientRoute(route,bearing(route.stations[0].name,route.stations.at(-1).name));
 const result={...route,serviceSpeedKmh:110,id,name,line,direction:route.stations[0].name+' → '+route.stations.at(-1).name,proceduralBuildings:true,serviceTrack,
  sceneryStations:undefined,importNotes:notes,
  stations:route.stations.map(st=>({...st,doorSide:'left'}))};
 return compact(result);
}

const [local,express,odawara,enoA,enoB,tama]=await Promise.all(['bve-local','bve-express','odawara','enoshima-a','enoshima-b','tama'].map(part));
const odawaraLimits=[['相模大野',150,350,75],['小田原',350,0,45]];
const routes={
 'odakyu':finish(addLimits(joinRoutes([local,odawara],'odakyu','小田急小田原線'),odawaraLimits),{id:'odakyu',name:'小田急小田原線',line:'odakyu',serviceTrack:'outer'}),
 'odakyu-express':finish(addLimits(joinRoutes([express,odawara],'odakyu-express','小田急小田原線'),odawaraLimits),{id:'odakyu-express',name:'小田急小田原線',line:'odakyu'}),
 // 相模大野の分岐、藤沢のスイッチバック、片瀬江ノ島の終端。
 'odakyu-enoshima':finish(addLimits(joinRoutes([enoA,enoB],'odakyu-enoshima','小田急江ノ島線'),[['相模大野',0,450,45],['藤沢',350,350,40],['片瀬江ノ島',300,0,45]]),{id:'odakyu-enoshima',name:'小田急江ノ島線',line:'odakyu'}),
 'odakyu-tama':finish(addLimits(joinRoutes([tama],'odakyu-tama','小田急多摩線'),[['新百合ヶ丘',0,400,45],['唐木田',300,0,45]]),{id:'odakyu-tama',name:'小田急多摩線',line:'odakyu'})
};
for(const [id,route] of Object.entries(routes)){
 await writeFile(new URL(id+'-route.json',out),JSON.stringify(route)+'\n');
 console.log(id,Math.round(route.length),route.stations.length,route.points.length,route.stations.map(st=>st.name).join(' '));
}
