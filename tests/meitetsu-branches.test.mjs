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

// 公式の営業キロ: 名鉄名古屋〜神宮前 5.8 + 常滑線 29.3 + 空港線 4.2、名鉄名古屋〜須ヶ口 5.4 + 津島線 11.8。
const OFFICIAL={
 'meitetsu-tokoname':{first:'名鉄名古屋',last:'中部国際空港',km:39.3,stations:{神宮前:5.8,太田川:5.8+12.4,常滑:5.8+29.3}},
 'meitetsu-tsushima':{first:'名鉄名古屋',last:'津島',km:17.2,stations:{須ヶ口:5.4}},
};
test('第2弾の路線(常滑線・空港線・津島線)は全線を収録し、駅の位置が営業キロと合う',()=>{
 for(const [id,want] of Object.entries(OFFICIAL)){
  const route=routes.get(id);assert.ok(route,id);
  assert.equal(route.stations[0].name,want.first);assert.equal(route.stations.at(-1).name,want.last);
  assert.ok(Math.abs(route.length/1000-want.km)<.6,`${id} ${route.length}`);
  for(const [name,km] of Object.entries(want.stations)){
   const st=route.stations.find(x=>x.name===name);
   assert.ok(st&&Math.abs(st.s/1000-km)<.5,`${id} ${name} ${st?.s}`);
  }
  assert.ok(scenarios.some(x=>x.id===id&&x.route.reverseDirection),`${id}: 逆向きのシナリオ`);
 }
});

test('中部国際空港連絡橋は海の上だけが水面の橋で、常滑の高架は陸の上に残る',()=>{
 const route=routes.get('meitetsu-tokoname');
 const water=route.structures.filter(x=>x.water);
 assert.equal(water.length,1);
 const [sea]=water,tokoname=route.stations.find(x=>x.name==='常滑').s;
 assert.ok(sea.sStart>tokoname+1000&&sea.sEnd-sea.sStart>800&&sea.sEnd-sea.sStart<1500,JSON.stringify(sea));
 assert.ok(!meitetsuOverWater(route,tokoname),'常滑駅のまわりに建物を置ける');
});

test('名鉄支線の勾配は ±35‰ 以内で、30‰ を超える区間は全体の 4% 以下',()=>{
 for(const [id,route] of routes){
  const g=route.grades.map(x=>Math.abs(x[1]));
  assert.ok(Math.max(...g)<=35,id);
  assert.ok(g.filter(x=>x>30).length<=g.length*.04,`${id} ${g.filter(x=>x>30).length}/${g.length}`);
 }
});
