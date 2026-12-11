import * as T from './assets/vendor/three.module.js?v=177';

const LIGHT_RANGE=85;
const LIGHT_FADE=12;

export class StationLighting{
 constructor(world){
  this.world=world;
  this.group=new T.Group();
  this.group.name='station-lighting';
  world.scene.add(this.group);
  this.geometry=new T.BoxGeometry(.24,.06,1.3);
  this.material=new T.MeshBasicMaterial({color:'#fff2cf',toneMapped:false});
  this.mounts=new Map();
  // Keep the number of WebGL lights constant as scenery streams in and out.
  this.lights=Array.from({length:8},()=>{
   const light=new T.PointLight('#fff1d4',0,LIGHT_RANGE,2);
   this.group.add(light);
   return light;
  });
 }

 mount(owner,underside,angle){
  const lamp=new T.Mesh(this.geometry,this.material);
  lamp.name='platform-roof-fixture';
  lamp.userData.sharedDistrictResource=true;
  lamp.position.copy(underside);
  lamp.position.y-=.04;
  lamp.rotation.y=angle;
  owner.add(lamp);

  const position=lamp.position.clone();
  position.y-=.18;
  if(!this.mounts.has(owner))this.mounts.set(owner,[]);
  this.mounts.get(owner).push({lamp,position});
 }

 release(owner){
  for(const {lamp} of this.mounts.get(owner)??[])lamp.removeFromParent();
  this.mounts.delete(owner);
 }

 update(view,daylight){
  const nearby=[];
  for(const mounts of this.mounts.values()){
   for(const {position} of mounts){
    const distance=position.distanceTo(view);
    if(distance<LIGHT_RANGE)nearby.push({position,distance});
   }
  }
  nearby.sort((a,b)=>a.distance-b.distance);
  const cutoff=nearby[this.lights.length]?.distance??LIGHT_RANGE;
  const brightness=T.MathUtils.lerp(480,100,daylight);
  for(const [index,light] of this.lights.entries()){
   const mount=nearby[index];
   if(mount)light.position.copy(mount.position);
   light.intensity=mount?brightness*T.MathUtils.smoothstep(cutoff-mount.distance,0,LIGHT_FADE):0;
  }
 }

 dispose(){
  for(const owner of this.mounts.keys())this.release(owner);
  this.group.removeFromParent();
  this.geometry.dispose();
  this.material.dispose();
  for(const light of this.lights)light.dispose();
 }
}
