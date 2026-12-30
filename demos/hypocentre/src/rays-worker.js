// The wave paths for one earthquake are worked out here, off the page's own thread, so the page stays free to move
// while they are made and they are ready by the time the replay is asked for.
import { trace } from './rays.js';
self.onmessage = e => {
  const f = trace(e.data);
  self.postMessage({ key: e.data, depthKm: f.depthKm, rs: f.rs, T: [f.T[0], f.T[1]], graze: f.graze, rays: f.rays, coreAt: f.coreAt, end: f.end }, [f.T[0].buffer, f.T[1].buffer]);
};
