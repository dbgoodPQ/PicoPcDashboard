/* Reusable browser game loop that behaves like the Pico's main loop
 * (firmware/main.py): measure dt since the last frame, call onFrame(dt_ms),
 * then sleep the rest of the frame budget.
 *
 *   const sim = new LoopSim({ fps: 60, onFrame: (dt) => { ... } });
 *   sim.start();
 *   sim.fps = 30;        // change the frame rate live
 *   sim.spike(400);      // make the next frame arrive 400 ms late (a lag spike)
 *   sim.stop();
 *
 * Uses setTimeout, not requestAnimationFrame, so the frame rate can be set
 * like `fps` on a Pico app. Browsers throttle background tabs: the first
 * frame after you come back has a big dt, just like a lag spike.
 */
(function () {
  class LoopSim {
    constructor({ fps = 60, onFrame }) {
      this.fps = fps;
      this.onFrame = onFrame;
      this.timer = null;
      this.extra = 0;
    }
    start() {
      if (this.timer !== null) return;
      this.last = performance.now();
      this._tick();
    }
    stop() {
      clearTimeout(this.timer);
      this.timer = null;
    }
    spike(ms) {
      this.extra += ms;
    }
    _tick() {
      const now = performance.now();
      const dt = now - this.last;          // dt = ticks_diff(now, last)
      this.last = now;
      this.onFrame(dt);
      const busy = performance.now() - now;
      const spare = 1000 / this.fps - busy + this.extra;   // sleep_ms(spare)
      this.extra = 0;
      this.timer = setTimeout(() => this._tick(), Math.max(0, spare));
    }
  }
  window.LoopSim = LoopSim;
})();
