import {stationDoorMode} from './door-policy.js?v=177';
import {panoramaAtFront} from './train-formation.js?v=177';
import {prepareCarDoors,applyCarDoors,platformDoorSide} from './train-doors.js?v=177';
import {setRailPose} from './rail-pose.js?v=177';
import {RailfanCamera} from './railfan-camera.js?v=177';
import {OuterCamera} from './outer-camera.js?v=177';
import * as T from './assets/vendor/three.module.js?v=177';
import {ImportedTrafficModels} from './opposing-models.js?v=177';
const COLORS={'207':'#3879ba','681':'#215b9c',e127:'#5dad9e','223-1000':'#b5a176'};
export class PlayerTrain{
 constructor(world,id,count=2){this.world=world;this.id=id;this.count=count;this.carLength=world.route.carLengthM??20;this.models=new ImportedTrafficModels();this.group=new T.Group();this.group.visible=false;world.scene.add(this.group);this.cars=[];this.own=[];this.cameraController=new OuterCamera(world,this.group,s=>this.frame(s));this.railfanController=new RailfanCamera(world,this.group,s=>this.frame(s));this.ready=this.load();}
 async load(){try{await this.models.load(this.id);if(this.disposed)return;for(const [role,body] of Object.entries(this.models.models.get(this.id).variants))prepareCarDoors(body,this.id,this.models,role);for(let i=0;i<this.count;i++){const car=this.models.car(this.id,i,this.count,{panoramaAtFront:panoramaAtFront(this.world.route)});this.group.add(car);this.cars.push(car);}this.imported=true;}catch(error){if(this.disposed)return;this.imported=false;this.error=error;for(let i=0;i<this.count;i++){const car=this.simpleCar();prepareCarDoors(car,this.id,this.models);this.group.add(car);this.cars.push(car);}}this.group.traverse(o=>{if(o.isMesh&&!o.userData.trainGlass)o.userData.shadowCaster=true;});this.world.atmosphere?.prepare(this.group);}
 get carLengths(){
  const lengths=this.models.models.get(this.id)?.carLengths;
  return lengths?.length===this.count?lengths:Array(this.count).fill(this.carLength);
 }
 get lengthM(){return this.carLengths.reduce((total,length)=>total+length,0);}
 async setCount(count){this.count=count;await this.ready;if(this.disposed)return;for(const car of this.cars)this.group.remove(car);this.cars=[];for(let i=0;i<this.count;i++){const car=this.imported?this.models.car(this.id,i,this.count,{panoramaAtFront:panoramaAtFront(this.world.route)}):this.simpleCar();this.group.add(car);this.cars.push(car);}this.world.atmosphere?.prepare(this.group);}
 simpleCar(){
  const group=new T.Group(),shonan=this.id==='e233-3000',tsurumi=this.id==='e131-1000';
  const box=(w,h,d,x,y,z,color)=>{
   const geometry=new T.BoxGeometry(w,h,d),material=new T.MeshStandardMaterial({color,roughness:.6});
   this.own.push(geometry,material);
   const mesh=new T.Mesh(geometry,material);mesh.position.set(x,y,z);group.add(mesh);
  };
  box(2.8,2.9,19.5,0,2,0,'#cbd2d2');
  if(shonan||tsurumi){
   const livery=shonan?['#238249','#ee9a43']:['#ffd13b','#aad7e5'];
   box(2.82,.16,19.6,0,1.46,0,livery[0]);box(2.82,.17,19.6,0,1.24,0,livery[1]);
   box(2.62,.18,18.8,0,3.52,0,'#767d80');
  }else box(2.82,.22,19.6,0,1.3,0,COLORS[this.id]??'#61a4ad');
  box(2.6,.45,17,0,.45,0,'#343c44');
  for(const x of [-1.41,1.41])for(let z=-8;z<=8;z+=2.5)box(.035,.9,1.7,x,2.6,z,'#183445');
  box(2.35,1,.04,0,2.7,9.78,'#183445');
  return group;
 }
 frame(s){if(this.world.driveFrame)return this.world.driveFrame(s);return this.world.frame(s,this.world.driveOffset?.(s)??0);}
 update(s,visible){this.group.visible=Boolean(visible);if(!visible){this.cameraController.reset();this.railfanController.reset();return;}const lengths=this.carLengths;let leadingEnd=s;for(let i=0;i<this.cars.length;i++){const length=lengths[i],center=leadingEnd-length/2,car=this.cars[i],bogie=length*.355;leadingEnd-=length;setRailPose(car,this.frame(center+bogie).p,this.frame(center-bogie).p);applyCarDoors(car,platformDoorSide(this.world,s),this.world.doorVisual??0,{mode:stationDoorMode(this.world.route,this.id,s),carIndex:i,time:this.world.doorState?.doorVisualTime??this.world.doorState?.elapsed??0,seed:this.world.doorState?.doorVisualSeed??0});}}
 camera(s,railfan=false,v=0,dt=1/60){if(railfan){this.cameraController.reset();this.railfanController.update(s,v,dt,this.railfanController.elapsed??0);}else{this.railfanController.reset();this.cameraController.update(s);}}
 dispose(){this.disposed=true;this.world.scene.remove(this.group);this.models.dispose();for(const resource of this.own)resource.dispose();}
}
