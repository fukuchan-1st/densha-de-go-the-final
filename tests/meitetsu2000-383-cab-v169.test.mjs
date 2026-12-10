import test from 'node:test';import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const dir=new URL('../dist/assets/final/',import.meta.url);
const read=async name=>JSON.parse(await readFile(new URL(name,dir),'utf8'));

test('名鉄2000系: train/mei2200 の運転台・音・性能が取り込まれ、自分の素材を使う',async()=>{
 const recipes=await read('vehicle-recipes.json'),manifest=await read('vehicles/manifest.json');
 const t=recipes.trains.find(r=>r.id==='mei2000');
 assert.equal(t.packId,undefined); // 以前は運転台が無く 3100系の素材を借りていた
 assert.equal(t.sourceVehicle,'vehicle/2000.txt');
 assert.equal(t.playableSpecs.carCount,4);
 assert.equal(t.playableSpecs.powerNotches,5);assert.equal(t.playableSpecs.brakeNotches,7);
 assert.deepEqual(t.subjectMappings.vehicle,{ats119:'powerIndex',ats120:'brakeIndex'});
 for(const s of ['kmph','bc','mr','ats119','ats120','door'])assert.ok(t.panel.elements.some(e=>e.subject===s),s);
 for(const k of ['run','motor','horn','door'])assert.ok(Object.keys(t.sounds[k]??{}).length,k);
 assert.ok(t.motorNoise.power&&t.motorNoise.brake);
 assert.deepEqual(t.missingReferences,[]);
 for(const e of t.panel.elements)for(const ref of [e.image,e.nightImage].filter(Boolean))assert.ok(manifest.trains.mei2000[String(ref.entryIndex)],ref.entryName);
});

test('名鉄2000系・383系の運転台は一枚絵で、窓まわりを切らずに描く',async()=>{
 const source=await readFile(new URL('../dist/final-panel.js',import.meta.url),'utf8');
 assert.match(source,/mei2000:\{crop:\{x:0,y:281,width:3000,height:1687\.5\},fullImage:true\}/);
 assert.match(source,/'383':\{crop:\{x:125,y:481\.5625,width:3775,height:2123\.4375\},fullImage:true\}/);
});
