window.BABEL_PATCH = {
  title: "Pentatonic Glass Chimes",
  description: "A shimmering D-major pentatonic FM chime arpeggio layered over a warm low fifth drone.",
  bpm: 108,
  schedule(ctx, destination, durationSeconds) {
    const start = ctx.currentTime;
    const scale = [293.66, 329.63, 369.99, 440.0, 493.88, 587.33, 659.25, 739.99];
    const step = 60 / this.bpm / 2;

    // Warm drone bed
    const drone = ctx.createOscillator();
    const droneFilter = ctx.createBiquadFilter();
    const droneGain = ctx.createGain();
    drone.type = "triangle";
    drone.frequency.setValueAtTime(146.83, start);
    droneFilter.type = "lowpass";
    droneFilter.frequency.setValueAtTime(420, start);
    droneGain.gain.setValueAtTime(0.001, start);
    droneGain.gain.exponentialRampToValueAtTime(0.11, start + 0.4);
    droneGain.gain.setValueAtTime(0.11, Math.max(start + 0.5, start + durationSeconds - 0.5));
    droneGain.gain.exponentialRampToValueAtTime(0.0001, start + durationSeconds);
    drone.connect(droneFilter).connect(droneGain).connect(destination);
    drone.start(start);
    drone.stop(start + durationSeconds + 0.05);

    // Chime notes
    const pattern = [0, 2, 4, 5, 3, 6, 4, 7, 5, 2, 1, 4];
    let idx = 0;
    for (let t = 0; t < durationSeconds - 0.1; t += step) {
      const freq = scale[pattern[idx % pattern.length]];
      const when = start + t;
      const osc = ctx.createOscillator();
      const mod = ctx.createOscillator();
      const modGain = ctx.createGain();
      const env = ctx.createGain();

      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, when);
      mod.type = "sine";
      mod.frequency.setValueAtTime(freq * 2.0, when);
      modGain.gain.setValueAtTime(freq * 0.35, when);
      modGain.gain.exponentialRampToValueAtTime(1.0, when + 0.45);

      env.gain.setValueAtTime(0.0001, when);
      env.gain.linearRampToValueAtTime(0.16, when + 0.015);
      env.gain.exponentialRampToValueAtTime(0.0001, when + 0.55);

      mod.connect(modGain).connect(osc.frequency);
      osc.connect(env).connect(destination);
      osc.start(when);
      mod.start(when);
      osc.stop(when + 0.6);
      mod.stop(when + 0.6);
      idx += 1;
    }
  }
};
