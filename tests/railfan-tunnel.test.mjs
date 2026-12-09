import test from 'node:test';import assert from 'node:assert/strict';import * as T from '../dist/assets/vendor/three.module.js';
import {RailfanCamera,railfanObstacles,railfanSightBlocked} from '../dist/railfan-camera.js';import {tunnelFilmingPlan,tunnelRanges,filmingChunkIndices,TUNNEL_FLOOR_EYE} from '../dist/railfan-tunnel.js';
function world(double=false){const scene=new T.Scene(),camera=new T.PerspectiveCamera(60,16/9,.15,2000),train=new T.Group();scene.add(train);const w={scene,camera,length:5000,playerTrain:{count:2},route:{length:5000,stations:[{s:0,name:'A'},{s:5000,name:'B'}],structures:[{kind:'tunnel',sStart:100,sEnd:2000}],neighborTracks:double?[{knots:[[0,3.8],[5000,3.8]]}]:[]},frame:(s,x=0)=>({p:new T.Vector3(x,s*.015,-s),right:new T.Vector3(1,0,0),dir:new T.Vector3(0,.015,-1).normalize()}),driveOffset:()=>0,deckHeight:()=>0};return {w,train,frame:s=>w.frame(s)};}
test('double bore places the camera on the walkway beyond the opposite track, within tunnel walls',()=>{const {w}=world(true),p=tunnelFilmingPlan(w,500,40);assert.equal(p.double,true);assert.ok(p.offset>3.8+1.5&&p.offset<3.8+2);assert.equal(p.eye,1.68);assert.ok(p.s>500&&p.s<800);});
test('single bore uses a low floor view clear of both wall and train envelope',()=>{const {w}=world(),p=tunnelFilmingPlan(w,500,40);assert.equal(p.double,false);assert.equal(p.eye,TUNNEL_FLOOR_EYE);assert.ok(Math.abs(p.offset)>1.5&&Math.abs(p.offset)<2);assert.ok(p.eye>.19&&p.eye<.4);});
test('an elevated neighboring line is not mistaken for the other track in the same bore',()=>{const {w}=world(true);w.route.neighborTracks[0].height=6;assert.equal(tunnelFilmingPlan(w,500,40).double,false);});
test('legacy reversed double-track layouts select the opposite side of their own running line',()=>{const {w}=world();w.driveOffset=()=>-4.2;w.trackLayout={activeAt:()=>[{x:-4.2,y:0},{x:0,y:0}]};assert.equal(tunnelFilmingPlan(w,500,40).offset,1.8);});
test('entry, portal and complete-train exit retain a camera inside the tunnel',()=>{const {w}=world();assert.equal(tunnelFilmingPlan(w,99,40),null);let plan=tunnelFilmingPlan(w,100,40);assert.ok(plan.s>=102);plan=tunnelFilmingPlan(w,1999,40,plan);assert.ok(plan.s<=1998);assert.ok(tunnelFilmingPlan(w,2039,40,plan));assert.equal(tunnelFilmingPlan(w,2041,40,plan),null);});
test('adjacent tunnel structure fragments form a single continuous camera region',()=>{const {w}=world();w.route.structures=[{kind:'tunnel',sStart:100,sEnd:500},{kind:'tunnel',sStart:500,sEnd:2000},{kind:'bridge',sStart:2500,sEnd:3000}];assert.deepEqual(tunnelRanges(w),[{sStart:100,sEnd:2000}]);});
test('switching inside a tunnel immediately sets a safe viewpoint and restores lens on exit',()=>{for(const double of[false,true]){const {w,train,frame}=world(double),c=new RailfanCamera(w,train,frame);c.update(1000,20,1/60);assert.equal(c.spot.kind,'tunnel');assert.ok(c.spot.s<1200);assert.ok(w.camera.position.distanceTo(c.position)<1e-8);assert.ok(Math.abs(w.camera.position.y-(c.spot.s*.015+c.spot.eye))<1e-8);assert.ok(w.camera.near<.15);c.update(2100,20,1/60);assert.notEqual(c.spot.kind,'tunnel');assert.equal(w.camera.near,.15);}});
test('seeking or paused activation never keeps a remote portal position',()=>{const {w,train,frame}=world(),c=new RailfanCamera(w,train,frame);c.update(110,20,0);c.update(1700,0,0);assert.ok(Math.abs(c.spot.s-1700)<100);assert.ok(Math.abs(w.camera.position.z+1700)<100);});
test('streamed terrain includes both train and filming location without retaining the entire route',()=>{const chunks=filmingChunkIndices(490,1055,500);assert.ok(chunks.has(0));assert.ok(chunks.has(1));assert.ok(chunks.has(2));assert.ok(chunks.has(3));assert.ok(chunks.size<=7);const normal=filmingChunkIndices(1000,undefined,500);assert.deepEqual([...normal],[1,2,3]);});

test('single-bore floor camera chooses the outside of either curve and keeps that side for the shot',()=>{for(const bend of[-1,1]){const {w}=world();w.frame=(s,x=0)=>{const tangent=new T.Vector3(bend*s*.00012,0,-1).normalize(),right=new T.Vector3(-tangent.z,0,tangent.x);return {p:new T.Vector3(bend*s*s*.00006,0,-s).addScaledVector(right,x),dir:tangent,right};};const plan=tunnelFilmingPlan(w,700,40);assert.equal(Math.sign(plan.offset),-bend);const next=tunnelFilmingPlan(w,730,40,plan);assert.equal(next.offset,plan.offset);assert.ok(plan.s-700<=20);}});

test('a dense station scene checks only the camera segment and skips full instance raycasts',()=>{
 const {w,train}=world(),mesh=new T.InstancedMesh(new T.BoxGeometry(),new T.MeshBasicMaterial(),1000);
 for(let i=0;i<mesh.count;i++)mesh.setMatrixAt(i,new T.Matrix4().makeTranslation(30+i,0,-10));
 mesh.setMatrixAt(0,new T.Matrix4().makeTranslation(0,0,-10));
 mesh.raycast=()=>assert.fail('Full instance raycast blocks the camera switch');
 train.add(new T.Mesh(new T.BoxGeometry(),new T.MeshBasicMaterial()));
 w.scene.add(mesh);
 const {meshes}=railfanObstacles(w.scene,train);
 const view=new T.Raycaster(new T.Vector3(),new T.Vector3(0,0,-1),.15,20);
 assert.equal(meshes.length,1);
 assert.ok(railfanSightBlocked(view,meshes));
 view.far=8;
 assert.equal(railfanSightBlocked(view,meshes),false);
});