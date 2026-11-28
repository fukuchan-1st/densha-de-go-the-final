import {interpolateKnots} from './track-layout.js?v=118';
import {samplePoint} from './service-routes.js?v=129';

export const BRANCH_JOIN_M = 175;
const BRANCH_LENGTH_M = 2600;

export function shimoImaichiBranchData(nikko, kinugawa) {
 const stop = route => route.stations.find(st => st.name === '下今市').s;
 const nikkoStop = stop(nikko);
 const start = samplePoint(nikko.points, nikkoStop - 70);
 const end = samplePoint(nikko.points, nikkoStop);
 const angle = Math.atan2(end[1] - start[1], end[0] - start[0]);
 const fx = Math.cos(angle), fz = Math.sin(angle);

 const path = route => {
  const s = stop(route);
  const [x0, z0, y0] = samplePoint(route.points, s);
  const points = [];
  for (let d = 0; d <= Math.min(route.length - s, BRANCH_LENGTH_M); d += 5) {
   const [x, z, y] = samplePoint(route.points, s + d);
   points.push([d, (x - x0) * fx + (z - z0) * fz, (x - x0) * fz - (z - z0) * fx, y-y0]);
  }
  return points;
 };
 return {nikko: path(nikko), kinugawa: path(kinugawa)};
}

export function shimoImaichiSceneryPaths(world, station) {
 const route = world.route;
 const source = route.shimoImaichiBranch;
 if (!source?.length) return [];
 const reverse = route.reverseDirection ? -1 : 1;
 const basis = world.frame(station.s, 0);
 const stop = basis.p;
 const sample = (d, col) => interpolateKnots(source, d, col);
 const end = source.at(-1)[0];
 const traces = route.neighborTracks.filter(rail => rail.station === station.name && rail.branchScenery);
 return traces.map(rail => {
  const joinS = station.s + reverse * BRANCH_JOIN_M;
  const offset = interpolateKnots(rail.knots, joinS);
  const seam = world.frame(joinS, offset);
  const shift = rail.role === 'U' ? 4.2 : 0;
  const local = d => stop.clone()
   .addScaledVector(basis.dir, reverse * sample(d, 1))
   .addScaledVector(basis.right, reverse * (sample(d, 2) + shift))
   .setY(stop.y + sample(d, 3));
  const initial = d => seam.p.clone().addScaledVector(seam.dir, (d - BRANCH_JOIN_M) * reverse);
  const point = d => {
   const t = Math.min(1, Math.max(0, (d - BRANCH_JOIN_M) / 170));
   return initial(d).lerp(local(d), t*t*(3-2*t));
  };
  return {point,end,role:rail.role};
 });
}
