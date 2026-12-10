import {hasLibertyDepartureCue} from './onboard-broadcast.js?v=169';
import {scheduledBoardingDelay} from './published-schedules.js?v=169';
import {stationDepartureCue} from './station-broadcast.js?v=169';
import {yaganBoardingDelay} from './yagan-timetable.js?v=169';

export function doorClosingDelay(run, route, remainingBoarding=15-run.dwell) {
 return Math.max(0, remainingBoarding, yaganBoardingDelay(run, route),
  scheduledBoardingDelay(run, route, run.doorClosingSeconds));
}

export function departureCueFor(route, vehicle, service, stationIndex, starting) {
 const station = route.stations[stationIndex];
 const departureKey = starting ? station.departureSound : null;
 const liberty = hasLibertyDepartureCue(route, vehicle, service, stationIndex);
 const stationCue = !liberty && vehicle !== '20400' && stationDepartureCue(route, station);
 return {
  stationIndex, departureKey, liberty, stationCue: Boolean(stationCue),
  whistle: !liberty && !stationCue?.suppressWhistle,
 };
}

export async function departureCueDuration(audio, cue) {
 const route=audio.driverRoute, station=route.stations[cue.stationIndex], durations=[];
 if(cue.departureKey)durations.push(audio.routeAnnouncementDuration?.(station.announcementRouteId??route.id,cue.departureKey));
 if(cue.liberty)durations.push(audio.effectDuration('libertyDeparture'));
 if(cue.stationCue)durations.push(audio.stationDepartureDuration(station));
 if(cue.whistle)durations.push(audio.effectDuration('whistle'));
 const measured=await Promise.allSettled(durations);
 return measured.reduce((total,item)=>total+(item.status==='fulfilled'&&Number.isFinite(item.value)?item.value:0),0);
}

export const DEPARTURE_CUE_MARGIN=.2;

export function departureCueReady(cueState,closingDelay) {
 return !cueState.started&&Number.isFinite(cueState.seconds)&&closingDelay<=cueState.seconds+DEPARTURE_CUE_MARGIN;
}

export function stopDepartureCue(audio) {
 audio.departureCueController?.abort();
 audio.departureCueController = null;
}

export async function playDepartureCue(audio, cue) {
 stopDepartureCue(audio);
 const controller = new AbortController();
 audio.departureCueController = controller;
 const signal = controller.signal;
 const current = () => !signal.aborted && audio.departureCueController === controller;
 const route = audio.driverRoute, station = route.stations[cue.stationIndex];
 try {
  if (cue.departureKey) await audio.playRouteAnnouncement?.(station.announcementRouteId ?? route.id, cue.departureKey, signal);
  if (current() && cue.liberty) await audio.playEffect('libertyDeparture', signal);
  if (current() && cue.stationCue) await audio.playStationDeparture(station, current, signal);
  if (current() && cue.whistle) await audio.playEffect('whistle', signal);
 } finally {
  if (current()) audio.departureCueController = null;
 }
}
