import {FinalWorld} from '../dist/final-world.js';
import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {gunzipSync} from 'node:zlib';import {loadServiceRoutes} from './service-fixture.mjs';import {makeServiceRoute} from '../dist/train-selection.js';import {CHUO_LOCAL_PASSES} from '../dist/chuo-local-passes.js';import {scoringStations,resolveScoreSchedule} from '../dist/scoring.js';import {mountainArea} from '../dist/geographic-sections.js';import {StationLighting} from '../dist/station-lighting.js';import * as T from '../dist/assets/vendor/three.module.js';import {estimateBuildingHeight} from '../dist/building-estimate.js';
const routes=await loadServiceRoutes();
test('Chuo local-line stations appear in physical order as pass labels without adding stops, scoring points or mountains',()=>{for(const reverse of [false,true]){const r=makeServiceRoute(routes.get('chuo'),'e233','普通',{pattern:'all',reverse});for(const [name,from,to,f]of CHUO_LOCAL_PASSES){const st=r.sceneryStations.find(s=>s.name===name),a=r.sceneryStations.find(s=>s.name===from),b=r.sceneryStations.find(s=>s.name===to);assert.ok(st.displayOnly&&st.passOnly);assert.ok(Math.abs(st.s-(a.s+(b.s-a.s)*f))<.01);assert.equal(r.stations.some(s=>s.name===name),false);assert.equal(scoringStations(r).some(s=>s.name===name),false);assert.equal(mountainArea(r,st.s),false);}assert.ok(r.sceneryStations.every((x,i,a)=>!i||x.s>=a[i-1].s));}});
test('Shinjuku wider source coverage adds actual district footprints and preserves measured heights',()=>{const data=JSON.parse(gunzipSync(fs.readFileSync('dist/assets/buildings/shinjuku-district111.json.gz')));assert.equal(data.radiusM,1100);for(const rows of Object.values(data.routes)){assert.ok(rows.length>5000);assert.ok(rows.every(r=>r.length===8&&r.every(Number.isFinite)));assert.ok(rows.filter(r=>r[6]>=400).length>100);}const r=routes.get('chuo'),s=r.stations.find(s=>s.name==='新宿').s;assert.equal(estimateBuildingHeight(r,s,40,40,150,false),150);assert.ok(estimateBuildingHeight(r,s,40,40,7,true)>8);assert.equal(estimateBuildingHeight(r,s,4,4,3,true),3);});
test('platform lights stay attached to their roof as the train moves and chunks stream',()=>{
 const scene=new T.Scene(),station={name:'駅',s:500},
  platform={keepExtent:true,edges:[[-120,-7,-1.55],[18,-7,-1.55]],roof:[-40,18]};
 const world={
  scene,route:{id:'test'},platformLength:()=>140,deckHeight:s=>4+(s-500)/100,
  frame:(s,x=0)=>({p:new T.Vector3(x,2,-s),angle:.12}),
  platformBounds:()=>[-7,-1.55],ribbon(){},cube(){},sign(){},
  mat:()=>new T.MeshBasicMaterial()
 };
 const lighting=new StationLighting(world);
 world.atmosphere={stationLighting:lighting};
 const chunks=[new T.Group(),new T.Group()];
 for(const [i,[start,end]] of [[0,500],[500,1000]].entries()){
  scene.add(chunks[i]);
  FinalWorld.prototype.addPlatform.call(world,chunks[i],station,platform,[],start,end);
 }
 const lamps=chunks.flatMap(chunk=>chunk.children.filter(child=>child.name==='platform-roof-fixture'));
 assert.deepEqual(lamps.map(lamp=>-lamp.position.z),[468,492,516]);
 for(const lamp of lamps){
  assert.equal(lamp.position.x,-4.275);
  assert.ok(Math.abs(lamp.position.y-(world.deckHeight(-lamp.position.z)+2+4.36))<1e-8);
  assert.equal(lamp.rotation.y,.12);
 }
 const capture=()=>lighting.lights.filter(x=>x.intensity>0).map(x=>x.position.toArray()).sort();
 const view=new T.Vector3(0,8,-488);
 lighting.update(view,1);
 const day=lighting.lights[0].intensity,initial=capture();
 lighting.update(new T.Vector3(0,8,-512),0);
 assert.deepEqual(capture(),initial);
 assert.ok(lighting.lights[0].intensity>day);
 lighting.release(chunks[0]);
 lighting.update(view,0);
 assert.equal(capture().length,1);
 assert.equal(chunks[0].children.filter(child=>child.name==='platform-roof-fixture').length,0);
 lighting.update(new T.Vector3(0,8,-2000),0);
 assert.equal(capture().length,0);
 lighting.dispose();
 assert.ok(!scene.getObjectByName('platform-roof-fixture'));
});
