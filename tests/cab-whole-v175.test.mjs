import test from 'node:test';import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {wholeCabComposition} from '../dist/final-panel.js';

const recipes=JSON.parse(await readFile(new URL('../dist/assets/final/vehicle-recipes.json',import.meta.url),'utf8'));
const source=await readFile(new URL('../dist/final-panel.js',import.meta.url),'utf8');
const named=new Set([...source.slice(0,source.indexOf('};')).matchAll(/^ '?([\w-]+)'?:\{crop:/gm)].map(m=>m[1]));

test('すべての運転台は一枚絵で描き、下半分だけを切り出さない',()=>{
 const panels=recipes.trains.filter(t=>t.panel);
 assert.ok(panels.length>=25);
 for(const train of panels){
  if(named.has(train.id)){assert.match(source,new RegExp(`'?${train.id}'?:\\{crop:\\{[^}]+\\},fullImage:true\\}`),train.id);continue;}
  const view=train.panel.this,c=wholeCabComposition(view);
  assert.ok(c?.fullImage,train.id);
  // パネルの左右いっぱいを収め、16:9 で下端(計器)をそろえる。
  assert.equal(c.crop.x,view.left??0,train.id);
  assert.equal(c.crop.width,view.right-(view.left??0),train.id);
  assert.ok(Math.abs(c.crop.width*9/16-c.crop.height)<1e-6,train.id);
  const oyTop=view.origin[1]-c.crop.height/10;
  assert.ok(Math.abs(c.crop.y-Math.min(view.bottom-c.crop.height,oyTop))<1e-6,train.id);
  // 消失点(BVE の Origin)が画面の中(上から 1/10 以下)にある。
  const [ox,oy]=view.origin,x=(ox-c.crop.x)*1600/c.crop.width,y=(oy-c.crop.y)*900/c.crop.height;
  assert.ok(x>0&&x<1600&&y>=90-1e-6&&y<900,`${train.id} ${x},${y}`);
 }
});
