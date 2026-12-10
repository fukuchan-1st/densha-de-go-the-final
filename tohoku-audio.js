import {SoundEngine} from './assets/audio/sound-engine.js?v=176';
import {driverWordRefs} from './station-voice.js?v=176';
import {departureFilesFor} from './train-operations.js?v=176';
import {playDepartureCue,stopDepartureCue} from './departure-timing.js?v=176';
const aliases={relayOn:'pilotOn',relayOff:'pilotOff'};
// Keep the supplied 701 motor/BVE recordings while sharing the driving lifecycle.
export class TohokuAudio extends SoundEngine{
 constructor(recipe,pack,{volume=1,mix={}}={}){super();this.recipe=recipe;this.level=volume;this.setMix(mix);}
 get context(){return this.ctx;}
 get driverQueue(){return this.routeCueQueue;}
 configureDriverRoute(route){this.driverRoute=route;this.driverRouteLine='tohoku';}
 ensureInit(){return this.initPromise??=super.init();}
 prepare(){return this.ensureInit();}
 async resume(){await this.ensureInit();await super.resume();}
 async setPaused(paused){super.setPaused(paused);}
 callDriver(...names){return this.callVoiceRefs(driverWordRefs('tohoku',names));}
 effectRef(name){return name==='whistle'?this.departureBuffers?.get('departure-chime.wav'):this.effects?.[aliases[name]??name];}
 callRouteCue(kind,index){return kind==='signal'?this.callVoiceRefs(driverWordRefs('tohoku',['checkOkay'])):super.callRouteCue(kind,index);}
 playDepartureCue(cue){return playDepartureCue(this,cue);}
 cancelDepartureCue(){stopDepartureCue(this);}
 effectDuration(name){return this.effectRef(name)?.duration;}
 stationDepartureDuration(station){return departureFilesFor(station.name).filter(file=>file!=='departure-chime.wav').reduce((seconds,file)=>seconds+(this.departureBuffers?.get(file)?.duration??0),0);}
 async playTimedDepartureBuffer(buffer,category,signal){
  if(!buffer||signal?.aborted)return false;
  const stop=()=>this.cancelDeparture();
  signal?.addEventListener('abort',stop,{once:true});
  try{return await this.playDepartureBuffer(buffer,category);}
  finally{signal?.removeEventListener('abort',stop);}
 }
 async playEffect(name,signal){if(name==='whistle')return this.playTimedDepartureBuffer(this.effectRef(name),'se',signal);return super.playEffect(aliases[name]??name);}
 async playStationDeparture(station,isCurrent=()=>true,signal){for(const file of departureFilesFor(station.name).filter(x=>x!=='departure-chime.wav')){if(!isCurrent())return false;const buffer=this.departureBuffers.get(file);if(!buffer||!await this.playTimedDepartureBuffer(buffer,'voice',signal))return false;}return true;}
 async dispose(){stopDepartureCue(this);this.stop();this.ambient?.dispose();this.passby?.dispose();this.master?.disconnect();this.compressor?.disconnect();for(const node of Object.values(this.mix?.gains??{}))node.disconnect();}
}
