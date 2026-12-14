// All sound is synthesized locally, and only after the sound button is pressed.
function createSoundscape(button) {
  const Context = window.AudioContext || window.webkitAudioContext;
  if (!button || !Context) {
    if (button) button.hidden = true;
    return { chapter() {}, sweep() {} };
  }
  const label = button.querySelector("span");
  const melody = [293.66, 440, 493.88, 369.99, 587.33, 659.26, 440, 329.63, 493.88, 369.99, 587.33];
  let ctx, master, noise, suspendTimer;
  let enabled = false, index = 0, lastNote = -1, lastSweep = -1;

  function connect(node, position) {
    if (!ctx.createStereoPanner) return node.connect(master);
    const pan = ctx.createStereoPanner();
    pan.pan.value = position;
    node.connect(pan).connect(master);
  }

  function build() {
    ctx = new Context();
    master = ctx.createGain();
    master.gain.value = 0;
    master.connect(ctx.destination);

    // The open fifth breathes slowly without scheduling a JavaScript loop.
    for (const [pitch, level, rate, pan] of [
      [110, .057, .039, -.2], [146.83, .052, .053, .25], [220.34, .028, .077, -.48]
    ]) {
      const note = ctx.createOscillator(), gain = ctx.createGain();
      const lfo = ctx.createOscillator(), depth = ctx.createGain();
      note.frequency.value = pitch;
      gain.gain.value = level;
      lfo.frequency.value = rate;
      depth.gain.value = level * .63;
      lfo.connect(depth).connect(gain.gain);
      note.connect(gain);
      connect(gain, pan);
      lfo.start();
      note.start();
    }

    noise = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * .86), ctx.sampleRate);
    const data = noise.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random()*2-1;
  }

  function chime() {
    const now = ctx.currentTime;
    if (now-lastNote < .45) return;
    lastNote = now;
    const pitch = melody[index % melody.length];
    for (const [ratio, volume, offset, length, pan] of [
      [1, .128, 0, 2.7, -.23], [2.003, .025, .018, 1.45, .3], [1.5, .045, .26, 2.5, .54]
    ]) {
      const tone = ctx.createOscillator(), env = ctx.createGain();
      const start = now + offset;
      tone.frequency.value = pitch * ratio;
      env.gain.setValueAtTime(0, start);
      env.gain.linearRampToValueAtTime(volume, start+.054);
      env.gain.exponentialRampToValueAtTime(.0001, start+length);
      tone.connect(env);
      connect(env, pan);
      tone.start(start);
      tone.stop(start+length);
    }
  }

  function chapter(next) {
    if (next === index) return;
    index = next;
    if (enabled && !document.hidden) chime();
  }

  function sweep(force) {
    if (!enabled || document.hidden || !Number.isFinite(force) || Math.abs(force)<.05) return;
    const now = ctx.currentTime;
    if (now-lastSweep < .65) return;
    lastSweep = now;
    const wind = ctx.createBufferSource(), band = ctx.createBiquadFilter(), env = ctx.createGain();
    wind.buffer = noise;
    band.type = "bandpass";
    band.Q.value = .85;
    band.frequency.setValueAtTime(force > 0 ? 210 : 850, now);
    band.frequency.exponentialRampToValueAtTime(force > 0 ? 850 : 210, now+.57);
    env.gain.setValueAtTime(0, now);
    env.gain.linearRampToValueAtTime(.12 + .18*Math.min(1,Math.abs(force)), now+.15);
    env.gain.exponentialRampToValueAtTime(.0001, now+.83);
    wind.connect(band).connect(env);
    connect(env, Math.sign(force)*.28);
    wind.start();
  }

  function update() {
    button.setAttribute("aria-pressed", String(enabled));
    if (label) label.textContent = enabled ? "Sound on" : "Sound off";
    if (!ctx) return;
    clearTimeout(suspendTimer);
    const active = enabled && !document.hidden;
    if (active) {
      ctx.resume().catch(unavailable);
      master.gain.setTargetAtTime(.26, ctx.currentTime, .065);
    } else {
      master.gain.setTargetAtTime(0, ctx.currentTime, .02);
      suspendTimer = setTimeout(() => ctx?.suspend().catch(unavailable), 160);
    }
  }

  function unavailable() {
    clearTimeout(suspendTimer);
    enabled = false;
    ctx?.close().catch(() => {});
    ctx = master = noise = null;
    button.setAttribute("aria-pressed", "false");
    button.disabled = true;
    if (label) label.textContent = "Sound unavailable";
  }

  button.addEventListener("click", () => {
    try {
      if (!ctx) build();
      enabled = !enabled;
      update();
      if (enabled) chime();
    } catch { unavailable(); }
  });
  document.addEventListener("visibilitychange", () => { if (ctx) update(); });
  update();
  return { chapter, sweep };
}
