import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {loadServiceRoutes} from './service-fixture.mjs';
import {serviceChoices,makeServiceRoute} from '../dist/train-selection.js';

const routes=await loadServiceRoutes();
const iida=routes.get('iida');
const recipes=JSON.parse(await readFile(new URL('../dist/assets/final/vehicle-recipes.json',import.meta.url),'utf8'));

test('Iida Line 豊橋〜辰野 has all 94 stations at about the real distance',()=>{
 assert.equal(iida.stations.length,94);
 assert.equal(iida.stations[0].name,'豊橋');assert.equal(iida.stations.at(-1).name,'辰野');
 assert.ok(Math.abs(iida.length/1000-195.7)<1.5,String(iida.length));
 const km={豊川:8.7,本長篠:32.1,中部天竜:62.4,天竜峡:116.2,飯田:129.3,駒ケ根:165.6,伊那市:178.0};
 for(const [name,value] of Object.entries(km)){const st=iida.stations.find(x=>x.name===name);assert.ok(st,name);assert.ok(Math.abs(st.s/1000-value)<1.6,`${name} ${st.s}`);}
 // 標高: 豊橋(約5m)から辰野(約720m)まで上る。
 assert.ok(iida.stations.at(-1).height-iida.stations[0].height>600);
 assert.ok(iida.grades.every(([,g])=>Math.abs(g)<=25));
 assert.deepEqual(iida.trafficSections.map(x=>x.tracks),[2,1]);
});

test('the Iida menu has the requested services and each builds a playable route',()=>{
 const rows=serviceChoices.iida.map(([id,vehicle,service,option])=>[vehicle,service,option.from,option.to].join(' '));
 for(const want of ['313 普通 豊橋 豊川','213 普通 豊橋 豊川','313 普通 豊川 豊橋','213 普通 豊川 豊橋','313 普通 豊橋 辰野','213 普通 豊橋 辰野','313 普通 辰野 豊橋','213 普通 辰野 豊橋',
  '373 特急伊那路 豊橋 飯田','373 特急伊那路 飯田 豊橋','373 普通 駒ケ根 天竜峡','373 普通 天竜峡 飯田','211 快速みすず 飯田 長野','211 快速みすず 松本 飯田'])
  assert.ok(rows.includes(want),want);
 for(const [id,vehicle,service,option] of serviceChoices.iida){
  assert.ok(recipes.trains.some(t=>t.id===vehicle),vehicle);
  const route=makeServiceRoute(routes.get(id),vehicle,service,option);
  assert.equal(route.stations[0].name,option.from,`${service} ${option.from}`);
  assert.equal(route.stations.at(-1).name,option.to,`${service} ${option.to}`);
  const own=new Set(iida.stations.map(x=>x.name));
  for(const st of route.stations.filter(x=>own.has(x.name)))assert.ok(['left','right'].includes(st.doorSide),`${service} ${st.name}`);
 }
});

test('Iida stations open the doors on the side of the boarding platform in both directions',()=>{
 for(const [from,to] of [['豊橋','辰野'],['辰野','豊橋']]){
  const route=makeServiceRoute(iida,'313','普通',{from,to,pattern:'all',carCount:2});
  for(const st of route.stations){
   const board=route.stationLayouts[st.name]?.platforms?.find(p=>p.boarding);
   assert.ok(board,`${from}→${to} ${st.name}`);
   const mid=(board.edges[0][1]+board.edges[0][2])/2;
   const own=route.drivingTrack?interpolate(route.drivingTrack,st.s):0;
   assert.equal(st.doorSide,mid<own?'left':'right',`${from}→${to} ${st.name}`);
  }
 }
});

test('快速みすず stops follow the station list and run through 辰野 to 長野',()=>{
 const [down]=serviceChoices.iida.filter(([id,,,o])=>id==='iida-nagano'&&o.to==='長野');
 const route=makeServiceRoute(routes.get(down[0]),...down.slice(1));
 const names=route.stations.map(x=>x.name);
 for(const name of ['飯田','元善光寺','駒ケ根','伊那市','辰野','川岸','岡谷','塩尻','松本','篠ノ井','長野'])assert.ok(names.includes(name),name);
 for(const name of ['桜町','伊那上郷','下市田','伊那本郷'])assert.ok(!names.includes(name),name);
 const ina=makeServiceRoute(iida,'373','特急伊那路',{from:'豊橋',to:'飯田',pattern:'伊那路',carCount:3});
 assert.deepEqual(ina.stations.map(x=>x.name),['豊橋','豊川','新城','本長篠','湯谷温泉','中部天竜','水窪','平岡','温田','天竜峡','飯田']);
});

test('213系 cab, sounds and performance were imported',()=>{
 const t=recipes.trains.find(x=>x.id==='213');
 assert.ok(t);assert.equal(t.playableSpecs.carCount,2);
 assert.ok(t.panel.elements.length>5);assert.ok(t.sounds.motor&&t.sounds.door);assert.ok(t.performance.power.force.rows.length>5);
});

function interpolate(knots,s){if(s<=knots[0][0])return knots[0][1];for(let i=1;i<knots.length;i++)if(s<=knots[i][0]){const [a,x]=knots[i-1],[b,y]=knots[i];return x+(y-x)*(s-a)/(b-a||1);}return knots.at(-1)[1];}
