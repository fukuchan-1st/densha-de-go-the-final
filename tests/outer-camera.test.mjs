import test from 'node:test';import assert from 'node:assert/strict';import * as T from '../dist/assets/vendor/three.module.js';import {OuterCamera} from '../dist/outer-camera.js';
const frame=s=>({p:new T.Vector3(0,0,-s),right:new T.Vector3(1,0,0),dir:new T.Vector3(0,0,-1)});
function setup(){const scene=new T.Scene(),camera=new T.PerspectiveCamera(58,16/9,.1,2000),train=new T.Group();scene.add(train);return {scene,camera,train,controller:new OuterCamera({scene,camera},train,frame)};}
function box(scene,x,y,z,w,h,d){const mesh=new T.Mesh(new T.BoxGeometry(w,h,d),new T.MeshBasicMaterial({side:T.DoubleSide}));mesh.position.set(x,y,z);scene.add(mesh);return mesh;}
test('outer view moves away from a building that blocks the default camera, while keeping the train as its target',()=>{const {scene,controller,camera,train}=setup();box(scene,-15,7,-8,12,20,14);box(train,0,2,0,3,4,20);controller.update(0);assert.notEqual(controller.preferred,0);assert.ok(controller.clear(new T.Vector3(0,2.2,10),camera.position));assert.ok(camera.position.x>=0);});
test('inside a tunnel the camera selects a close view within the walls and below the roof',()=>{const {scene,controller,camera}=setup();box(scene,0,4.5,0,8,1,100);box(scene,-2.5,2,0,1,4,100);box(scene,2.5,2,0,1,4,100);controller.update(0);assert.ok(Math.abs(camera.position.x)<2);assert.ok(camera.position.y<4);assert.ok(controller.preferred>=10);});
test('station teleport changes the external camera immediately rather than travelling through scenery',()=>{const {controller,camera}=setup();controller.update(0);const first=camera.position.z;controller.update(1000);assert.ok(Math.abs(camera.position.z-first)>900);});

test('tunnel framing begins before entry and fully returns to normal after the exit',async()=>{const {tunnelCameraWeight}=await import('../dist/outer-camera.js');const t=[{sStart:100,sEnd:300}];assert.equal(tunnelCameraWeight(-100,t),0);assert.ok(tunnelCameraWeight(0,t)>0);assert.equal(tunnelCameraWeight(100,t),1);assert.equal(tunnelCameraWeight(300,t),1);assert.ok(tunnelCameraWeight(400,t)<1);assert.equal(tunnelCameraWeight(480,t),0);});
test('tunnel approach and exit move continuously and recover the normal camera offset',()=>{const previous=globalThis.performance;let clock=0;globalThis.performance={now:()=>clock};try{const {controller,camera}=setup();controller.world.route={structures:[{kind:'tunnel',sStart:100,sEnd:300}]};let lastX;let largest=0;for(let s=-100;s<=650;s+=.5){clock+=1000/60;controller.update(s);if(lastX!=null)largest=Math.max(largest,Math.abs(camera.position.x-lastX));lastX=camera.position.x;}assert.ok(largest<.4,`camera jumped ${largest} m in one frame`);assert.ok(camera.position.x<-29,'camera should return to the original left view');}finally{globalThis.performance=previous;}});

test('sprite-based signs do not stop the exterior camera during view changes',()=>{
 const {scene,camera,controller}=setup();
 const marker=new T.Sprite(new T.SpriteMaterial());
 marker.raycast=()=>assert.fail('Decorative sprites cannot obstruct the exterior camera');
 scene.add(marker);
 controller.update(0);
 assert.ok(camera.position.toArray().every(Number.isFinite));
});