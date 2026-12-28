// A live talk with a Sarvam Voice Agent over one WebSocket: microphone in, the agent's voice out.
// The messages are the ones Sarvam's own web kit (@sarvam/voice-agents-sdk 0.0.42, MIT) sends and expects.
const RATE = 16000;
const VOICE = 900, PAUSE = 0.7; // the agent sends a quiet room noise all the time (about 400 on this scale). Its voice is far louder, and may pause this many seconds. One loud piece alone is only a knock in the room.
const message = (type, more = {}) => JSON.stringify({ type, origin: "client", timestamp: Date.now() / 1000, ...more });
const to64 = (buffer) => { let s = ""; for (const b of new Uint8Array(buffer)) s += String.fromCharCode(b); return btoa(s); };
const from64 = (s) => { const b = Uint8Array.from(atob(s), (c) => c.charCodeAt(0)); return new Int16Array(b.buffer, 0, b.length >> 1); };

/** `open` asks our server for a single-use address, and runs only once the microphone is allowed. Abort `signal` to hang up.
    `state` hears "listening" and "speaking", `line` hears each sentence, and `ended` runs once if the talk stops by itself. Throws if it never started. */
export async function converse(open, { signal, state, line, ended }) {
  const ctx = new AudioContext(), playing = new Set(); // made inside the tap, or iPhones keep it silent
  let mic, ws, limit, free = 0, voiced = 0, loud = 0, talking = false, over = false, met = false;
  const hush = () => { for (const s of playing) { s.onended = null; s.stop(); } playing.clear(); free = voiced = loud = 0; talking = false; };
  const end = (why) => {
    if (over) return;
    over = true;
    clearTimeout(limit);
    hush();
    mic?.getTracks().forEach((x) => x.stop());
    ws?.close();
    ctx.close();
    if (why) ended(why);
  };
  const play = (samples, rate) => {
    if (!samples.length) return;
    const b = ctx.createBuffer(1, samples.length, rate), to = b.getChannelData(0), s = ctx.createBufferSource();
    let sum = 0;
    for (let i = 0; i < to.length; i++) { to[i] = samples[i] / 32768; sum += samples[i] ** 2; }
    s.buffer = b;
    s.connect(ctx.destination);
    if (free < ctx.currentTime) free = ctx.currentTime + 0.25; // a short wait first, so a slow network does not chop up the voice
    s.start(free);
    free += b.duration;
    playing.add(s);
    loud = Math.sqrt(sum / to.length) > VOICE ? loud + 1 : 0;
    if (loud > 1) {
      voiced = free;
      if (!talking) { talking = true; state("speaking"); }
    }
    s.onended = () => {
      playing.delete(s);
      if (talking && !over && (!playing.size || ctx.currentTime > voiced + PAUSE)) { talking = false; state("listening"); }
    };
  };
  const finish = () => setTimeout(() => end(met ? "done" : "broken"), Math.max(0, free - ctx.currentTime) * 1000); // let the goodbye be heard
  signal.addEventListener("abort", () => end());
  try {
    mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    await ctx.audioWorklet.addModule("/static/mic.js");
    if (signal.aborted) return mic.getTracks().forEach((x) => x.stop());
    const { url, seconds, language, variables } = await open();
    if (signal.aborted) return;
    limit = setTimeout(() => end("time"), seconds * 1000);
    ws = new WebSocket(url);
    ws.onopen = () => {
      ws.send(message("client.action.interaction_start", { agent_variables: variables, initial_language_name: language }));
      const ear = new AudioWorkletNode(ctx, "mic", { numberOfOutputs: 0 });
      ear.port.onmessage = (e) => ws.readyState === 1 && ws.send(message("client.media.audio_chunk", { audio_base64: to64(e.data), format: "audio/wav", sample_rate: RATE }));
      ctx.createMediaStreamSource(mic).connect(ear);
      ctx.resume();
    };
    ws.onmessage = (e) => {
      if (over) return;
      const m = JSON.parse(e.data);
      if (m.type === "server.system.ping") ws.send(message("client.system.pong", { event_id: m.event_id }));
      else if (m.type === "server.action.interaction_connected") { met = true; state("listening"); }
      else if (m.type === "server.media.audio_chunk") { if (m.audio_base64) play(from64(m.audio_base64), +m.sample_rate || RATE); }
      else if (m.type === "server.event.user_interrupt") { hush(); state("listening"); }
      else if (m.type === "server.event.transcription") { if (m.content) line(m.role, m.content); }
      else if (m.type === "server.action.interaction_end") finish();
    };
    ws.onclose = finish;
  } catch (e) { end(); throw e; }
}
