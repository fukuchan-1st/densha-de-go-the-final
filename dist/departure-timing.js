import {hasLibertyDepartureCue} from './onboard-broadcast.js?v=124';
import {scheduledBoardingDelay} from './published-schedules.js?v=135';
import {stationDepartureCue} from './station-broadcast.js?v=126';
import {yaganBoardingDelay} from './yagan-timetable.js?v=132';

export function doorClosingDelay(run, route) {
 return Math.max(0, 15 - run.dwell, yaganBoardingDelay(run, route),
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
  lead: departureKey || liberty || stationCue || vehicle === '20400' ? 15 : 2,
 };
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
