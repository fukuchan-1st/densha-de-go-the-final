import {readFile} from 'node:fs/promises';
import {gunzipSync} from 'node:zlib';
import {interpolateKnots} from '../dist/track-layout.js';
import test from 'node:test';import assert from 'node:assert/strict';import {serviceChoices,makeServiceRoute} from '../dist/train-selection.js';import {reverseRoute,reverseSteps,samplePoint} from '../dist/service-routes.js';import {loadServiceRoutes} from './service-fixture.mjs';import {resolveScoreSchedule} from '../dist/scoring.js';
const routes=await loadServiceRoutes();
test('all timetables have nonempty ranges; retained paired services run in both directions',()=>{
 const oneWay=new Set(['tatsuno-nagano/211/普通みすず','tatsuno-nagano/211/快速みすず','suwa-nagano/211/快速','oito/e127/快速','chuo-nagano/e257-5000/ナイトエクスプレス信州']);
 for(const [line,choices] of Object.entries(serviceChoices))for(const [id,v,s,o] of choices){
  if(id==='tohoku')continue;
  const r=makeServiceRoute(routes.get(id),v,s,o);assert.ok(r.stations.length>=2,line);
  for(let n=1;n<r.stations.length;n++)assert.ok(r.stations[n].s>r.stations[n-1].s);
  for(let n=1;n<r.points.length;n++)assert.ok(r.points[n][0]>r.points[n-1][0],id);
  assert.ok(r.points.every(p=>p.every(Number.isFinite)));
  if(oneWay.has(id+'/'+v+'/'+s)||o.tobuScenario||id.startsWith('tobu-'))continue;
  const counterpart=choices.find(x=>x[1]===v&&x[2]===s&&(line==='shonan'
   ?x[3].from===o.to&&x[3].to===o.from
   :x[0]===id&&x[3].from===o.from&&x[3].to===o.to&&!!x[3].reverse!==!!o.reverse));
  assert.ok(counterpart,line+' '+id+' '+s+' reverse service');
  const b=makeServiceRoute(routes.get(counterpart[0]),...counterpart.slice(1));
  assert.equal(r.stations[0].name,b.stations.at(-1).name);assert.equal(r.stations.at(-1).name,b.stations[0].name);
 }
});

test('removed short Shinonoi options are gone and 211 starts beyond Takao',()=>{assert.ok(!serviceChoices.chuo.some(([id,v])=>id==='shinonoi'&&['e353','211'].includes(v)));const item=serviceChoices.chuo.find(([id,v,s,o])=>id==='chuo-extended'&&v==='211'&&s==='普通'&&!o.reverse);assert.equal(item[3].from,'高尾');});
test('Ome direct trains terminate at Ome, with a separate Ome–Okutama local',()=>{for(const [id,v,s,o]of serviceChoices.chuo.filter(x=>x[0]==='chuo-ome')){const r=makeServiceRoute(routes.get(id),v,s,o);assert.ok([r.stations[0].name,r.stations.at(-1).name].includes('青梅'));assert.ok(!r.stations.some(x=>x.name==='奥多摩'));}const item=serviceChoices.chuo.find(x=>x[0]==='ome-okutama'&&!x[3].reverse);const r=makeServiceRoute(routes.get(item[0]),...item.slice(1));assert.equal(r.stations[0].name,'青梅');assert.equal(r.stations.at(-1).name,'奥多摩');assert.equal(r.stations.length,13);});
test('holiday rapid skips the three weekday-only stops while ordinary rapid retains them',()=>{const pick=s=>{const x=serviceChoices.chuo.find(x=>x[2]===s&&!x[3].reverse);return makeServiceRoute(routes.get(x[0]),...x.slice(1));};for(const name of ['高円寺','阿佐ケ谷','西荻窪']){assert.ok(pick('快速').stations.some(x=>x.name===name));assert.ok(!pick('快速（土休日）').stations.some(x=>x.name===name));}});
test('night Shinanō and Oito rapid use a night clock in either direction',()=>{for(const line of ['chuo','tokaido'])for(const x of serviceChoices[line].filter(x=>x[3].night)){const r=makeServiceRoute(routes.get(x[0]),...x.slice(1));assert.equal(r.night,true);assert.ok(resolveScoreSchedule(r,0).clockStart>=(line==='tokaido'?18:20)*3600);}});
test('reverse grades keep constant segments and reverse left/right platform boundaries',()=>{assert.deepEqual(reverseSteps([[0,5],[100,12],[200,0]],300,-1),[[0,0],[100,-12],[200,-5],[300,-5]]);const r=routes.get('chuo'),b=reverseRoute(r,{switchTrack:false}),name=r.stations[0].name,p=r.stationLayouts[name].platforms[0],q=b.stationLayouts[name].platforms[0];assert.equal(q.edges[0][1],-p.edges.at(-1)[2]);assert.equal(q.edges[0][2],-p.edges.at(-1)[1]);});
test('new through routes have continuous geometric joins without kilometre jumps',()=>{for(const id of ['chuo-ome','chuo-oito','suwa-nagano']){const r=routes.get(id);for(let i=1;i<r.points.length;i++){const a=r.points[i-1],b=r.points[i],ds=b[0]-a[0],distance=Math.hypot(b[1]-a[1],b[2]-a[2]);assert.ok(distance/Math.max(1,ds)<8,`${id} jump at ${b[0]}`);}}});

test('Ome to Okutama is single track outside mapped passing stations',()=>{const r=routes.get('ome-okutama');assert.equal(r.singleTrack,true);assert.ok(r.neighborTracks.every(t=>t.knots.at(-1)[0]-t.knots[0][0]<=460.1));for(const st of r.stations.slice(0,-1)){const next=r.stations[r.stations.indexOf(st)+1],middle=(st.s+next.s)/2;assert.ok(!r.neighborTracks.some(t=>t.knots[0][0]<middle&&t.knots.at(-1)[0]>middle));}});

test('Shonan retains its mapped opposing track and Omiya yard after station wiring loads',async()=>{
 const diagrams=JSON.parse(gunzipSync(await readFile(new URL('../dist/assets/station-wiring92.json.gz',import.meta.url)))).families;
 for(const choice of serviceChoices.shonan){
  const raw=routes.get(choice[0]),route=makeServiceRoute({...raw,diagramWiring:diagrams},...choice.slice(1));
  const omiya=route.stations.find(st=>st.name==='大宮').s;
  const opposing=route.neighborTracks.find(rail=>rail.direction==='opposing');
  assert.equal(opposing.knots[0][0],-300);
  assert.ok(opposing.knots.at(-1)[0]>=route.length);
  assert.ok(opposing.knots.every(([s,x],i,rows)=>x>=3.2&&(!i||s-rows[i-1][0]<=20.01)));
  assert.ok(!route.structures.some(t=>t.kind==='tunnel'&&t.sStart<=omiya&&t.sEnd>=omiya));
  const sample=omiya===0?50:omiya-50;
  const nearby=route.neighborTracks.filter(t=>t.line?.startsWith('大宮駅')&&
    t.knots[0][0]<=sample&&t.knots.at(-1)[0]>=sample&&Math.abs(interpolateKnots(t.knots,sample))<40);
  assert.ok(nearby.length>=4,'Omiya platform tracks remain visible');
 }
});
