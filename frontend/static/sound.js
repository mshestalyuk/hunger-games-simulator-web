// Arena sounds, synthesized live with the Web Audio API: no audio files, nothing borrowed.
// Browsers only allow audio after a user gesture; every sound here follows a click.

const Sound = (() => {
  let ctx = null;
  let master = null;
  let muted = false;
  try { muted = localStorage.getItem("hg-muted") === "1"; } catch {}

  function audio() {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = 0.8;
      master.connect(ctx.destination);
    }
    if (ctx.state === "suspended") ctx.resume();
    return ctx;
  }

  function noiseBuffer(c, seconds) {
    const buf = c.createBuffer(1, c.sampleRate * seconds, c.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
    return buf;
  }

  function env(c, node, t, attack, peak, decay) {
    node.gain.setValueAtTime(0.0001, t);
    node.gain.exponentialRampToValueAtTime(peak, t + attack);
    node.gain.exponentialRampToValueAtTime(0.0001, t + attack + decay);
  }

  function tone(c, out, { type = "sine", freq, t, attack = 0.005, peak = 0.3, decay = 1, glideTo = null }) {
    const o = c.createOscillator();
    const g = c.createGain();
    o.type = type;
    o.frequency.setValueAtTime(freq, t);
    if (glideTo) o.frequency.exponentialRampToValueAtTime(glideTo, t + attack + decay);
    env(c, g, t, attack, peak, decay);
    o.connect(g).connect(out);
    o.start(t);
    o.stop(t + attack + decay + 0.05);
  }

  const sounds = {
    // A distant cannon: a sub thump that drops in pitch, a filtered blast, and a faint echo off the arena walls.
    cannon(c, out, t) {
      tone(c, out, { freq: 90, glideTo: 32, t, attack: 0.004, peak: 0.7, decay: 1.6 });
      const n = c.createBufferSource();
      n.buffer = noiseBuffer(c, 2);
      const lp = c.createBiquadFilter();
      lp.type = "lowpass";
      lp.frequency.setValueAtTime(900, t);
      lp.frequency.exponentialRampToValueAtTime(80, t + 1.2);
      const g = c.createGain();
      env(c, g, t, 0.003, 0.55, 1.4);
      n.connect(lp).connect(g).connect(out);
      n.start(t);
      n.stop(t + 1.6);
      const echo = c.createDelay();
      echo.delayTime.value = 0.42;
      const eg = c.createGain();
      eg.gain.value = 0.25;
      g.connect(echo).connect(eg).connect(out);
    },

    // Dawn: a struck bronze gong (inharmonic partials, long ring).
    gong(c, out, t) {
      [[110, 0.35], [181, 0.22], [287, 0.16], [403, 0.1], [596, 0.06]].forEach(([f, p], i) =>
        tone(c, out, { freq: f, t: t + i * 0.004, attack: 0.01, peak: p, decay: 3.5 - i * 0.4 }));
    },

    // Nightfall: wind rising through the trees, and a low muted gong.
    night(c, out, t) {
      const n = c.createBufferSource();
      n.buffer = noiseBuffer(c, 3);
      const bp = c.createBiquadFilter();
      bp.type = "bandpass";
      bp.Q.value = 0.8;
      bp.frequency.setValueAtTime(300, t);
      bp.frequency.linearRampToValueAtTime(700, t + 1.5);
      bp.frequency.linearRampToValueAtTime(250, t + 3);
      const g = c.createGain();
      g.gain.setValueAtTime(0.0001, t);
      g.gain.linearRampToValueAtTime(0.25, t + 1.2);
      g.gain.linearRampToValueAtTime(0.0001, t + 3);
      n.connect(bp).connect(g).connect(out);
      n.start(t);
      n.stop(t + 3);
      tone(c, out, { freq: 73, t: t + 0.2, attack: 0.02, peak: 0.3, decay: 2.5 });
    },

    // A fate card appears: two detuned low strings swelling into a dissonance.
    fate(c, out, t) {
      const lp = c.createBiquadFilter();
      lp.type = "lowpass";
      lp.frequency.setValueAtTime(300, t);
      lp.frequency.exponentialRampToValueAtTime(1400, t + 1.3);
      lp.connect(out);
      [110, 116.5, 164.8].forEach((f) => {
        const o = c.createOscillator();
        const g = c.createGain();
        o.type = "sawtooth";
        o.frequency.value = f;
        g.gain.setValueAtTime(0.0001, t);
        g.gain.exponentialRampToValueAtTime(0.12, t + 1.2);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 2);
        o.connect(g).connect(lp);
        o.start(t);
        o.stop(t + 2.05);
      });
    },

    // Someone cheats fate: a quick rising three-note chime.
    escape(c, out, t) {
      [523.25, 659.25, 987.77].forEach((f, i) =>
        tone(c, out, { type: "triangle", freq: f, t: t + i * 0.09, peak: 0.22, decay: 0.7 }));
    },

    // Drinks: two glasses touching.
    drink(c, out, t) {
      [0, 0.07].forEach((dt) => {
        [2350, 3720, 5100].forEach((f, i) =>
          tone(c, out, { freq: f * (1 + dt), t: t + dt, attack: 0.001, peak: 0.12 / (i + 1), decay: 0.5 }));
      });
    },

    // A victor: a short brass-like fanfare (filtered sawtooth), original motif.
    victory(c, out, t) {
      const lp = c.createBiquadFilter();
      lp.type = "lowpass";
      lp.frequency.value = 2200;
      lp.connect(out);
      const notes = [[392, 0, 0.18], [392, 0.2, 0.18], [523.25, 0.4, 0.35], [659.25, 0.8, 0.25], [783.99, 1.1, 1.2]];
      notes.forEach(([f, start, len]) => {
        tone(c, lp, { type: "sawtooth", freq: f, t: t + start, attack: 0.03, peak: 0.16, decay: len });
        tone(c, lp, { type: "sawtooth", freq: f / 2, t: t + start, attack: 0.03, peak: 0.08, decay: len });
      });
    },
  };

  return {
    play(name, delay = 0) {
      if (muted || !sounds[name]) return;
      const c = audio();
      if (!c) return;
      sounds[name](c, master, c.currentTime + 0.02 + delay);
    },
    // Renders a sound offline (used by tests to check it isn't silent).
    async render(name, seconds = 3) {
      const c = new OfflineAudioContext(1, 44100 * seconds, 44100);
      sounds[name](c, c.destination, 0);
      return c.startRendering();
    },
    names: Object.keys(sounds),
    get muted() { return muted; },
    toggle() {
      muted = !muted;
      try { localStorage.setItem("hg-muted", muted ? "1" : "0"); } catch {}
      return muted;
    },
  };
})();
