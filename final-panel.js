import {fadeCabLight,mixCabColor} from './cab-light.js?v=175';
import {beginCabDashboard} from './cab-dashboard.js?v=175';
import {drawCabSheen} from './cab-sheen.js?v=175';
import {loadPanelImage} from './panel-image.js?v=175';
const cabComposition={
 // 名鉄1200系: 窓枠・天井まで描いた一枚絵(4096×2048)。BVE の Left/Right は画像全体、Bottom 2048 なので、
 // 16:9 で入る最大の範囲(高さ全部)を一枚絵として表示する。消失点は [This] Origin(1530,950) から求める。
 mei1200:{crop:{x:0,y:0,width:3640,height:2047.5},fullImage:true},
 // 315系・211系5000番台: 窓まわりも含めた一枚絵の運転台。消失点はBVEの[This] Originから求める(手で動かすと景色と窓がずれる)。
 '315':{crop:{x:0,y:484,width:2048,height:1152},fullImage:true},
 '211-5000':{crop:{x:186,y:500,width:2700,height:1518.75},fullImage:true},
 // 313系(313-8506): 窓柱まで描いた一枚絵。横幅 2048 を収め、下端は計器下のスイッチ列(y≈1710)まで入れる。
 '313':{crop:{x:0,y:580,width:2048,height:1152},fullImage:true},
 // 名鉄2000系: 一枚絵。BVE の Center(1024,1124)・Resolution 3000 の見え方に合わせ、左端だけ画像内に収める。
 mei2000:{crop:{x:0,y:281,width:3000,height:1687.5},fullImage:true},
 // 383系: 一枚絵。BVE の Left/Right(125〜3900)と Bottom 2605 に合わせ、窓と卓上の計器を切らない。
 '383':{crop:{x:125,y:481.5625,width:3775,height:2123.4375},fullImage:true}
};
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
// 個別の指定がない車両も、運転台は一枚絵として全体を描く(下半分だけを切り出さない)。
// BVE の Left〜Right(パネルの横幅いっぱい)を画面幅に合わせ、16:9 の高さで Bottom(計器の下端)に下端をそろえる。
// 縦に長いパネルで切れるのは天井側だけになる。ただし消失点([This] Origin)が画面の上 1/10 より上に
// 出てしまう場合は、消失点が上から 1/10 にくるまで下げる(景色と窓の位置を合わせるため)。
export function wholeCabComposition(view){
 const left=view?.left??0,right=view?.right,top=view?.top??0,bottom=view?.bottom;
 if(!(right>left)||!(bottom>top))return null;
 const width=right-left,height=width*9/16,originY=view.origin?.[1];
 const y=Number.isFinite(originY)?Math.min(bottom-height,originY-height/10):bottom-height;
 return {crop:{x:left,y,width,height},fullImage:true};
}
// PNG alpha/tRNS already carries transparency. Black is also real dashboard ink.
export function panelTransparentColor(element,panel){return element.transparentcolor??panel.this.transparentcolor??null;}
export const PANEL_CROPS={e235:{x:100,y:0,width:3600,height:2025},e233:{x:0,y:256,width:4096,height:2304},'323':{x:0,y:500,width:4096,height:2304},'207':{x:200,y:600,width:3600,height:2025}};
export function localNeedleAngle(e,value){const min=e.minimum??0,max=e.maximum??1,t=clamp((value-min)/(max-min||1),0,1);return (e.initialangle??0)+((e.lastangle??360)-(e.initialangle??0))*t;}
export function localNeedlePoint(e,x,y,angle){const scale=e.radius/e.origin[1],dx=(x-e.origin[0])*scale,dy=(y-e.origin[1])*scale,r=angle*Math.PI/180;return [e.location[0]+dx*Math.cos(r)-dy*Math.sin(r),e.location[1]+dx*Math.sin(r)+dy*Math.cos(r)];}
export function calibratedSpeedAngle(knots,speed){if(speed<=knots[0][0])return knots[0][1];for(let i=1;i<knots.length;i++)if(speed<=knots[i][0]){const a=knots[i-1],b=knots[i];return a[1]+(b[1]-a[1])*(speed-a[0])/(b[0]-a[0]);}return knots.at(-1)[1];}
const speedDigits={e235:['ats231','ats232','ats233'],e233:['ats45','ats46','ats47']};
export function panelSpeedDigit(vehicle,subject,speed){
 const position=speedDigits[vehicle]?.indexOf(subject);
 if(position==null||position<0)return null;
 const whole=clamp(Math.round(speed),0,199),place=10**(2-position);
 return position<2&&whole<place?null:Math.floor(whole/place)%10;
}
export function recipeSpeedDigit(digit,speed){const whole=Math.max(0,Math.round(speed));return digit.blankLeading&&whole<digit.place?null:Math.floor(whole/digit.place)%10;}
export function pressureSpriteFrame(banks,subject,value){
 const bank=banks?.[subject];if(!bank||!Number.isFinite(value))return null;
 const peers=Object.entries(banks).filter(([,b])=>b.semantic===bank.semantic);
 value=Math.round(value/bank.stepKpa)*bank.stepKpa;
 const distance=b=>Math.max(b.minKpa-value,value-b.maxKpa,0);
 peers.sort((a,b)=>distance(a[1])-distance(b[1]));
 if(peers[0][0]!==subject)return null;
 return clamp(Math.round((value-bank.minKpa)/bank.stepKpa),0,Math.round((bank.maxKpa-bank.minKpa)/bank.stepKpa));
}
export class LocalCabPanel {
 constructor(canvas,recipe,pack){this.canvas=canvas;this.ctx=canvas.getContext('2d');this.recipe=recipe;this.pack=pack;this.images=new Map();this.bc=0;this.sap=0;this.bp=recipe.playableSpecs.brakeSystem?.brakePipeInitialKpa??490;this.visible=true;const composition=cabComposition[recipe.id]??wholeCabComposition(recipe.panel.this);this.crop=composition?.crop??recipe.panel.crop??PANEL_CROPS[recipe.id];
  const o=recipe.panel.this.origin;this.viewOrigin=composition?.viewOrigin??{x:(o[0]-this.crop.x)*1600/this.crop.width,y:(o[1]-this.crop.y)*900/this.crop.height};
  const scale=900/this.crop.height;
  const instruments=recipe.panel.elements.filter(e=>['needle','digitalgauge'].includes(e.type)&&e.location&&this.supported(e)&&e.radius*scale<160&&e.location[1]>this.crop.y+this.crop.height*.3);
  const upperDial=Math.min(...instruments.map(e=>(e.location[1]-e.radius-this.crop.y)*scale-18));
  this.dashboardTop=composition?.dashboardY!=null?Math.max(0,(composition.dashboardY-this.crop.y)*scale):clamp(upperDial,260,460);
  this.fullImage=Boolean(composition?.fullImage);
  canvas.width=1600;canvas.height=900;}
 static async load(canvas,recipe,pack){
  const panel=new LocalCabPanel(canvas,recipe,pack);
  const scale=Math.min(1,1600/panel.crop.width);
  for(const element of recipe.panel.elements){
   if(!panel.supported(element))continue;
   for(const ref of [element.image,element.nightImage]){
    if(!ref)continue;
    const key=panel.key(ref);
    if(panel.images.has(key))continue;
    const image=await loadPanelImage(await pack.objectURL(ref),recipe.name+' / '+ref.entryName);
    const dimensions=pack.dimensions?.(ref);
    const width=dimensions?.width??image.naturalWidth;
    const height=dimensions?.height??image.naturalHeight;
    const surface=document.createElement('canvas');
    surface.width=Math.max(1,Math.round(width*scale));
    surface.height=Math.max(1,Math.round(height*scale));
    const context=surface.getContext('2d',{willReadFrequently:true});
    context.drawImage(image,0,0,surface.width,surface.height);
    const color=panelTransparentColor(element,recipe.panel)?.replace('#','');
    if(color?.length===6){
     const [red,green,blue]=[0,2,4].map(offset=>parseInt(color.slice(offset,offset+2),16));
     const pixels=context.getImageData(0,0,surface.width,surface.height);
     for(let i=0;i<pixels.data.length;i+=4){
      if(pixels.data[i]===red&&pixels.data[i+1]===green&&pixels.data[i+2]===blue)pixels.data[i+3]=0;
     }
     context.putImageData(pixels,0,0);
    }
    panel.images.set(key,{surface,width,height,scaleX:surface.width/width,scaleY:surface.height/height});
   }
  }
  return panel;
 }
 key(ref){return `${ref.entryIndex}|${ref.transparentColor??''}`;}
 semantic(e){return this.recipe.panel.pressureSprites?.[e.subject]?.semantic??this.recipe.subjectMappings.vehicle[e.subject]??this.recipe.subjectMappings.common[e.subject];}
 isSpeedDigit(e){return e.type==='digitalnumber'&&(!!this.recipe.panel.speedDigits?.[e.subject]||speedDigits[this.recipe.id]?.includes(e.subject));}
 supported(e){return !!this.recipe.panel.pressureSprites?.[e.subject]||['mrHundreds','mrTens','bcHundreds','bcTens','speedHundreds','speedTens','speedOnes','speedGaugeAngleEncodedShadow'].includes(this.semantic(e))||!!this.recipe.panel.calibratedNeedles?.[e.subject]||this.isSpeedDigit(e)||e.type==='background'||e.subject==='true'||['always','doorClosed','speedKmh','mainReservoirKpa','brakeCylinderKpa','brakeStraightAirPipeKpa','brakePipeKpa','absoluteMotorCurrent','motorCurrent','speedGaugeAngleEncoded','brakeIndex','powerIndex','hour','minute','second','controlVoltage','lineVoltage'].includes(this.semantic(e));}
 setVisible(visible){this.visible=visible;this.canvas.hidden=!visible;}
 render(state,dt=1/60,inTunnel=false){this.night=fadeCabLight(this.night,inTunnel,dt);const ctx=this.ctx;ctx.clearRect(0,0,1600,900);if(!this.visible)return;const r=this.recipe.playableSpecs,bIndex=state.notch<0?Math.min(r.brakeNotches+1,-state.notch):0;
  const brake=r.brakeSystem;
  const response=Math.min(1,dt*4);
  const pressureRate=brake?.pressureRates?.[Math.min(bIndex,(brake.pressureRates?.length??1)-1)]??bIndex/(r.brakeNotches+1);
  const sapTarget=pressureRate*(brake?.maxServiceKpa??380);
  const btarget=brake?Math.max(0,(sapTarget-(brake.straightPipeOffsetKpa??0))*(brake.straightPipeToCylinderRatio??1)):bIndex/(r.brakeNotches+1)*380;
  this.bc+=(btarget-this.bc)*response;
  this.sap+=(sapTarget-this.sap)*response;
  if(brake)this.bp+=((bIndex>r.brakeNotches?0:(brake.brakePipeInitialKpa??490))-this.bp)*response;
  const reservoir=brake?((brake.reservoirLowerKpa??780)+(brake.reservoirUpperKpa??880))/2:820;
  const seconds=(state.clockStart??8*3600)+(state.elapsed??0),speed=state.speedKmh??(state.v??0)*3.6,values={always:1,doorClosed:!state.doors,speedKmh:speed,mainReservoirKpa:reservoir-this.bc*.08,brakeCylinderKpa:this.bc,brakeStraightAirPipeKpa:this.sap,brakePipeKpa:this.bp,absoluteMotorCurrent:state.notch>0?state.notch*40:0,motorCurrent:state.notch*35,brakeIndex:bIndex,powerIndex:Math.max(0,state.notch),hour:seconds/3600%12,minute:seconds/60%60,second:seconds%60,controlVoltage:100,lineVoltage:1500};if(this.fullImage)ctx.save();else beginCabDashboard(ctx,this.dashboardTop);ctx.scale(1600/this.crop.width,900/this.crop.height);ctx.translate(-this.crop.x,-this.crop.y);
  const sideFill=this.recipe.panel.sideFill;if(sideFill){ctx.fillStyle=sideFill.color;ctx.fillRect(this.crop.x,sideFill.top,this.crop.width,Math.max(0,this.crop.y+this.crop.height-sideFill.top));}
  for(const e of this.recipe.panel.elements){if(!this.supported(e))continue;const ref=e.image??e.nightImage,image=ref&&this.images.get(this.key(ref));const nightImage=e.nightImage&&this.images.get(this.key(e.nightImage)),draw=(...args)=>{ctx.drawImage(image.surface,...args);if(nightImage&&e.image&&this.night>0){ctx.save();ctx.globalAlpha=this.night;ctx.drawImage(nightImage.surface,...args);ctx.restore();}};const semantic=this.semantic(e),value=values[semantic],loc=e.location??[0,0];if(e.type==='digitalgauge'){if(!Number.isFinite(value))continue;const a=(e.initialangle-90)*Math.PI/180,b=(localNeedleAngle(e,value)-90)*Math.PI/180;ctx.beginPath();ctx.strokeStyle='#'+(e.color??'dce8db').replace('#','');ctx.lineWidth=6;ctx.arc(loc[0],loc[1],e.radius,a,b);ctx.stroke();continue;}if(!image)continue;if(e.type==='needle'){
    let angle;const calibration=this.recipe.panel.calibratedNeedles?.[e.subject];if(calibration)angle=calibratedSpeedAngle(calibration.angleKnots,speed);else if(['speedGaugeAngleEncoded','speedGaugeAngleEncodedShadow'].includes(semantic))angle=calibratedSpeedAngle(this.recipe.panel.speedGaugeCalibration.angleKnots,speed);else if(Number.isFinite(value))angle=localNeedleAngle(e,value);else continue;
    ctx.save();ctx.translate(...loc);ctx.rotate(angle*Math.PI/180);const factor=e.radius/(e.origin?.[1]||1);ctx.scale(factor,factor);draw(-e.origin[0],-e.origin[1],image.width,image.height);ctx.restore();
   }else if(e.type==='digitalnumber'){const digit=this.recipe.panel.pressureSprites?.[e.subject]?pressureSpriteFrame(this.recipe.panel.pressureSprites,e.subject,values[semantic]):this.isSpeedDigit(e)?(this.recipe.panel.speedDigits?.[e.subject]?recipeSpeedDigit(this.recipe.panel.speedDigits[e.subject],speed):panelSpeedDigit(this.recipe.id,e.subject,speed)):({mrHundreds:Math.floor(values.mainReservoirKpa/100)%10,mrTens:Math.floor(values.mainReservoirKpa/10)%10,bcHundreds:Math.floor(this.bc/100)%10,bcTens:Math.floor(this.bc/10)%10}[semantic]??value);if(digit===null||!Number.isFinite(digit)||!e.interval)continue;const frame=clamp(Math.floor(digit),0,Math.floor(image.height/e.interval)-1);draw(0,frame*e.interval*image.scaleY,image.surface.width,e.interval*image.scaleY,...loc,image.width,e.interval);
   }else if(e.type==='background'||value||e.subject==='true')draw(...loc,image.width,image.height);
  }
  if(this.recipe.id==='323'){
   ctx.textAlign='right';
   ctx.textBaseline='alphabetic';
   ctx.font='500 29px Arial, sans-serif';
   ctx.fillStyle=mixCabColor('#d5dce6','#a1b4c8',this.night);
   ctx.fillText(String(Math.round(speed)),2429,2326);
  }
  ctx.restore();drawCabSheen(ctx,this.night);
 }
 dispose(){this.images.clear();this.ctx.clearRect(0,0,1600,900);}
}
