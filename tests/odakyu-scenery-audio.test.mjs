import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../dist/assets/vendor/three.module.js?v=175';
import {prepareLeftTraffic} from '../dist/route-traffic.js?v=175';
import {reverseRoute} from '../dist/service-routes.js?v=175';
import {addOdakyuTerrain} from '../dist/natural-scenery.js?v=175';
import {blendMotorLoop} from '../dist/final-audio.js?v=175';
import {prepareOdakyuViaduct} from '../dist/odakyu-layout.js?v=175';
import {interpolateKnots} from '../dist/track-layout.js?v=175';
import {makeServiceRoute,serviceChoices} from '../dist/train-selection.js?v=175';

const route=name=>JSON.parse(readFileSync(new URL('../dist/assets/final/'+name+'-route.json',import.meta.url)));

test('Odakyu keeps the BVE rail heights and the two Shimokitazawa levels in either direction',()=>{
 const original=route('odakyu');
 const prepared=prepareLeftTraffic(original);
 assert.ok(prepared.drivingTrack.every(([,offset])=>offset===0));
 assert.deepEqual(prepared.neighborTracks[1].heightKnots,original.neighborTracks[1].heightKnots);
 for(const direction of [prepared,reverseRoute(prepared)]){
  const platforms=direction.stationLayouts['下北沢'].platforms;
  assert.equal(platforms.length,2);
  assert.equal(platforms[0].height??0,0);
  assert.equal(platforms[1].height,-11.8);
  assert.equal(direction.stationLayouts['相模大野'].platforms.length,2);
  assert.equal(direction.stationLayouts['新百合ヶ丘'].platforms.length,3);
 }
 const eno=prepareLeftTraffic(route('odakyu-enoshima'));
 assert.equal(eno.stationLayouts['藤沢'].platforms.length,2);
});

test('the rendered ground stays below a lower rail and clears the bridge deck',()=>{
 const world={
  route:{structures:[{kind:'bridge',sStart:20,sEnd:50}]},
  frame:s=>({p:new T.Vector3(0,0,-s),right:new T.Vector3(1,0,0)}),
  deckHeight:()=>0,
  roadScenery:{separation:{terrainCeiling:(x,z,height)=>height}},
  mat:()=>new T.MeshBasicMaterial(),
 };
 const group=new T.Group();
 addOdakyuTerrain(world,group,0,60,[{start:0,end:60,offset:()=>0},{start:0,end:60,offset:()=>7,height:-6}]);
 const ray=new T.Raycaster(new T.Vector3(),new T.Vector3(0,-1,0));
 for(const [x,s,ceiling] of [[7,10,-6.2],[0,30,-3.4],[100,30,-.3]]){
  ray.ray.origin.set(x,10,-s);
  const hit=ray.intersectObject(group,true)[0];
  assert.ok(hit&&hit.point.y<=ceiling,`ground at ${x} m offset and ${s} m chainage`);
 }
});

test('Odakyu viaducts preserve BVE rail elevations and keep the underground stations clear',()=>{
 for(const id of ['odakyu','odakyu-express']){
  const original=route(id),rendered=prepareOdakyuViaduct(original);
  for(const name of ['代々木上原','経堂','狛江','登戸']){
   const {s}=original.stations.find(station=>station.name===name);
   assert.ok(interpolateKnots(rendered.elevatedTrack,s)>=6);
  }
  for(const name of ['下北沢','成城学園前']){
   const {s}=original.stations.find(station=>station.name===name);
   assert.equal(interpolateKnots(rendered.elevatedTrack,s),0);
   assert.ok(rendered.structures.some(r=>r.kind==='tunnel'&&r.sStart<=s&&s<=r.sEnd));
  }
  rendered.points.forEach(([s,,,y],i)=>assert.ok(Math.abs(y+rendered.elevatedTrack[i][1]-original.points[i][3])<1e-9));
 }
});

test('Chiyoda through expresses move to the inner track at Kyodo in both directions',()=>{
 const original=route('odakyu');
 const entries=serviceChoices.odakyu.filter(choice=>choice[2]==='急行（千代田線直通）');
 assert.equal(entries.length,2);
 for(const [,vehicle,service,options] of entries){
  const express=makeServiceRoute(original,vehicle,service,options);
  const local=makeServiceRoute(original,'oer1000','各駅停車',{...options,pattern:'all'});
  assert.ok(express.stations.some(station=>station.name==='下北沢'));
  const shimo=express.stations.find(station=>station.name==='下北沢').s;
  assert.equal(interpolateKnots(express.drivingTrack,shimo),interpolateKnots(local.drivingTrack,shimo));
  const kyodo=express.stations.find(station=>station.name==='経堂').s;
  const inner=express.neighborTracks.find(t=>t.key===(options.reverse?'1':'2')&&t.knots[0][0]<=kyodo&&t.knots.at(-1)[0]>=kyodo);
  assert.equal(interpolateKnots(express.drivingTrack,kyodo),interpolateKnots(inner.knots,kyodo));
  assert.ok(interpolateKnots(express.drivingTrack,kyodo)-interpolateKnots(local.drivingTrack,kyodo)>2);
  const routeOffset=original.stations.find(station=>station.name==='代々木上原').s;
  const km=9000-routeOffset,s=options.reverse?express.length-km:km;
  assert.ok(interpolateKnots(express.drivingTrack,s)-interpolateKnots(local.drivingTrack,s)>2.8);
 }
});

test('the repaired motor loop meets the adjacent sample across the wrap in both channels',()=>{
 const makeBuffer=(numberOfChannels,length,sampleRate)=>{
  const channels=Array.from({length:numberOfChannels},()=>new Float32Array(length));
  return {numberOfChannels,length,sampleRate,getChannelData:c=>channels[c]};
 };
 const source=makeBuffer(2,4000,1000);
 for(let c=0;c<2;c++){
  const channel=source.getChannelData(c);
  for(let i=0;i<channel.length;i++)channel[i]=Math.sin(i*.06+c)*(i>3900?.1:1);
 }
 const loop=blendMotorLoop({createBuffer:makeBuffer},source);
 assert.equal(loop.sampleRate,source.sampleRate);
 assert.ok(loop.length<source.length);
 for(let c=0;c<2;c++){
  const data=loop.getChannelData(c);
  assert.ok(Math.abs(data[0]-data.at(-1))<.061);
 }
});
