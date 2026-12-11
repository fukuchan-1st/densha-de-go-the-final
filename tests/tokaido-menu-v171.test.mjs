import test from 'node:test';
import assert from 'node:assert/strict';
import {loadServiceRoutes} from './service-fixture.mjs';
import {serviceChoices,makeServiceRoute} from '../dist/train-selection.js';

const routes=await loadServiceRoutes();
const added=['tokaido-east','tokaido-east-up','tokaido-central','tokaido-central-up','tokaido-biwako','tokaido-biwako-up'];

test('Tokaido menus are split by company and every service builds a playable route',()=>{
 for(const line of ['tokaido-east','tokaido-central','tokaido','tokaido-through']){
  assert.ok(serviceChoices[line]?.length>0,line);
  for(const [id,vehicle,service,option] of serviceChoices[line]){
   const route=makeServiceRoute(routes.get(id),vehicle,service,option);
   assert.ok(route.stations.length>=2,`${line} ${id} ${service}`);
   assert.equal(route.stations[0].name,option?.reverse?option.to??route.stations[0].name:option.from??route.stations[0].name);
  }
 }
 assert.ok(serviceChoices.iida.length>0,'飯田線のシナリオ(v177)');
 assert.ok(serviceChoices.tokaido.some(([id])=>id==='tokaido-biwako'),'JR West menu includes 米原〜京都');
});

test('Tokaido Tokyo–Atami–Maibara–Kyoto follows the real line lengths',()=>{
 const km=id=>routes.get(id).length/1000;
 assert.ok(Math.abs(km('tokaido-east')-104.6)<1.5);
 assert.ok(Math.abs(km('tokaido-central')-341.3)<2);
 assert.ok(Math.abs(km('tokaido-biwako')-67.7)<1);
 assert.equal(routes.get('tokaido-east').stations.length,21);
 assert.equal(routes.get('tokaido-central').stations.length,84);
 assert.equal(routes.get('tokaido-biwako').stations.length,20);
});

test('each added station opens the doors on the side of its boarding platform',()=>{
 for(const id of added){
  const route=routes.get(id);
  for(const st of route.stations){
   const board=route.stationLayouts[st.name]?.platforms?.find(p=>p.boarding);
   assert.ok(board,`${id} ${st.name}: boarding platform`);
   const near=board.edges.reduce((a,b)=>Math.abs(b[0])<Math.abs(a[0])?b:a);
   const side=near[1]>0?'right':'left';
   assert.equal(st.doorSide,side,`${id} ${st.name}`);
   assert.ok(Math.min(Math.abs(near[1]),Math.abs(near[2]))<1.7,`${id} ${st.name}: platform edge beside the track`);
  }
 }
});
