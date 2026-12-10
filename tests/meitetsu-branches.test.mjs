import test from 'node:test';import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {makeServiceRoute} from '../dist/train-selection.js';
import {interpolateKnots} from '../dist/track-layout.js';
import {stationSection,MEITETSU_DEBUT_YEAR,meitetsuOverWater} from '../dist/meitetsu-branch-layouts.js';

const dir=new URL('../dist/assets/final/',import.meta.url);
const read=async name=>JSON.parse(await readFile(new URL(name,dir),'utf8'));
const services=(await read('meitetsu-services.json')).filter(row=>row[0].startsWith('meitetsu-')&&!/^meitetsu-\d/.test(row[0]));
const routes=new Map();
for(const [id] of services)if(!routes.has(id))routes.set(id,await read(id+'-route.json'));
const scenarios=services.map(([id,vehicle,service,option])=>({id,vehicle,service,option,route:makeServiceRoute(routes.get(id),vehicle,service,option)}));

test('犬山線・各務原線のシナリオがあり、全線を収録している',()=>{
 assert.ok(routes.has('meitetsu-inuyama')&&routes.has('meitetsu-kakamigahara'));
 const inuyama=routes.get('meitetsu-inuyama'),kakamigahara=routes.get('meitetsu-kakamigahara');
 assert.equal(inuyama.stations[0].name,'名鉄名古屋');assert.equal(inuyama.stations.at(-1).name,'新鵜沼');
 assert.equal(kakamigahara.stations[0].name,'名鉄岐阜');assert.equal(kakamigahara.stations.at(-1).name,'新鵜沼');
 assert.ok(Math.abs(inuyama.length-29800)<800,String(inuyama.length));
 assert.ok(Math.abs(kakamigahara.length-17600)<500,String(kakamigahara.length));
 assert.ok(scenarios.length>=8);
});

test('全シナリオ・全停車駅で、自列車の線に接するホームの側とドア側が一致する(順方向・逆方向)',()=>{
 let checked=0;
 for(const {id,vehicle,option,route} of scenarios){
  for(const st of route.stations){
   const layout=route.stationLayouts[st.name];
   assert.ok(layout?.meitetsuDiagram,`${id} ${st.name}: 駅構造がない`);
   const board=layout.platforms.find(p=>p.boarding);
   assert.ok(board,`${id} ${st.name}`);
   const drive=interpolateKnots(route.drivingTrack,st.s),l=board.edges[0][1],r=board.edges[0][2];
   const gap=Math.min(Math.abs(l-drive),Math.abs(r-drive));
   assert.ok(gap>1.4&&gap<1.7,`${id} ${vehicle} ${option.from}→${option.to} ${st.name}: ホームまで ${gap}`);
   assert.equal(st.doorSide,(l+r)/2<drive?'left':'right',`${id} ${option.from}→${option.to} ${st.name}`);
   assert.ok(!board.fallback,`${id} ${st.name}: 資料の並びで自列車の線にホームがない`);
   checked++;
  }
 }
 assert.ok(checked>80,String(checked));
});

test('ホームの縁は走行線・反対線・側線から 1.45 m 以上離れる',()=>{
 for(const {id,route} of scenarios){
  for(const st of route.sceneryStations){
   const rails=[interpolateKnots(route.drivingTrack,st.s),...route.neighborTracks.filter(t=>t.knots[0][0]<=st.s&&t.knots.at(-1)[0]>=st.s).map(t=>interpolateKnots(t.knots,st.s))];
   for(const p of route.stationLayouts[st.name]?.platforms??[])for(const x of rails)assert.ok(x<=p.edges[0][1]-1.45||x>=p.edges[0][2]+1.45,`${id} ${st.name} ${x}`);
  }
 }
});

test('左側通行: 順方向は D 線、逆方向は U 線(運転士の左側)を走る',()=>{
 for(const {id,option,route} of scenarios){
  const mid=route.length/2,drive=interpolateKnots(route.drivingTrack,mid);
  const opposing=route.neighborTracks.find(t=>t.direction==='opposing'&&t.knots[0][0]<=mid&&t.knots.at(-1)[0]>=mid);
  assert.ok(opposing,`${id} ${option.from}→${option.to}`);
  assert.ok(interpolateKnots(opposing.knots,mid)>drive+3,`${id} ${option.from}→${option.to}: 反対線が右にない`);
 }
});

test('島式・相対式・2面4線の並びと左右反転',()=>{
 const island=stationSection('D P U');
 assert.deepEqual(island.platforms.length,1);
 assert.ok(island.platforms[0][0]>1.5&&island.platforms[0][1]<island.tracks[1].x-1.5);
 const rev=stationSection('D P U',true);
 assert.ok(rev.tracks.find(t=>t.role==='U').x<0);
 const four=stationSection('d P D U P u');
 assert.equal(four.platforms.length,2);
 assert.equal(four.tracks.find(t=>t.role==='D').x,0);
});

test('犬山橋の併用軌道は2000年より前に登場した車両のときだけ出る',()=>{
 let old=0,current=0;
 for(const {id,vehicle,option,route} of scenarios){
  const street=route.structures.filter(x=>x.kind==='street');
  const crossesBridge=route.stations.some(st=>st.name==='新鵜沼')&&route.stations.some(st=>st.name==='犬山遊園')&&id==='meitetsu-inuyama';
  if(crossesBridge&&MEITETSU_DEBUT_YEAR[vehicle]<2000){
   assert.equal(street.length,1,`${vehicle} ${option.from}→${option.to}`);
   const z=street[0];
   for(const l of route.limits.filter(l=>l.sStart<z.sEnd&&l.sEnd>z.sStart))assert.ok(l.kmh<=25,`${vehicle} ${l.kmh}`);
   assert.equal(route.meitetsuEra,'street-1999');old++;
  }else{
   assert.equal(street.length,0,`${vehicle} ${option.from}→${option.to}`);
   if(crossesBridge)current++;
  }
 }
 assert.ok(old>=3&&current>=2,`${old} ${current}`);
});

test('木曽川などの水面の橋は、切り出し・反転後も建物を置かない範囲として残る',()=>{
 for(const {id,service,route} of scenarios){
  const water=(route.structures??[]).filter(x=>x.water);
  for(const x of water){
   assert.ok(meitetsuOverWater(route,(x.sStart+x.sEnd)/2),`${id} ${service}`);
   assert.ok(!meitetsuOverWater(route,x.sEnd+200)||water.some(y=>y!==x&&x.sEnd+200>=y.sStart-25&&x.sEnd+200<=y.sEnd+25),`${id} ${service}`);
  }
 }
 const inuyama=scenarios.find(x=>x.id==='meitetsu-inuyama'&&x.route.stations.some(st=>st.name==='新鵜沼'));
 assert.ok(inuyama.route.structures.some(x=>x.water&&x.truss),'犬山橋の水面フラグ');
});
