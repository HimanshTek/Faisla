// The parking floor of Shanti Heights on a Sunday evening, and the people who sit there. Everything is folded from flat faces.
// Each person who speaks wears the colour of their thread in the woven border, so the cloth can be read like a cast list.
import { add, at, bone, chain, clamp, cross, dot, ease, long, mix, mix3, move, mul, norm, Shape, size, sub, turnX, turnY, turnZ, undo } from "./paper.js";

const LIME = "#e6ebdc", DADO = "#2f7d6e", DADO2 = "#1f5d52", STONE = "#cdbda2", STONE2 = "#c4b297", STEEL = "#aeb6bd", DARK = "#3a3f4a", CHAIR = "#b23a36", WOOD = "#8a5a3a", GOLD = "#f0b429";

// ---------------------------------------------------------------- printed paper, painted walls
/** Everything written in the room, on one sheet. Returns the sheet and where each piece is on it. */
export function signs() {
  const c = document.createElement("canvas"), g = c.getContext("2d"), W = (c.width = 1024), T = (c.height = 1024), where = {};
  const yatra = '"Yatra One", serif', anek = '"Anek Latin", "Anek Devanagari", "Anek Kannada", "Anek Tamil", sans-serif', hand = '"Kalam", "Handlee", cursive';
  const piece = (name, x, y, w, t, back, draw) => { g.save(); g.beginPath(); g.rect(x, y, w, t); g.clip(); g.fillStyle = back; g.fillRect(x, y, w, t); g.translate(x, y); g.textAlign = "center"; g.textBaseline = "middle"; draw(w, t); g.restore(); where[name] = [(x + 1) / W, (y + 1) / T, (x + w - 1) / W, (y + t - 1) / T]; };
  const say = (text, x, y, font, colour) => { g.font = font; g.fillStyle = colour; g.fillText(text, x, y); };
  piece("lift", 0, 0, 512, 128, "#1f2a6d", (w, t) => say("लिफ्ट  LIFT", w / 2, t / 2 + 6, `72px ${yatra}`, "#ffffff"));
  piece("name", 0, 136, 1024, 150, "#e6ebdc", (w, t) => say("शांति हाइट्स  SHANTI HEIGHTS", w / 2, t / 2 + 8, `86px ${yatra}`, "#a3192e"));
  piece("notice", 0, 300, 300, 400, "#fdfbf0", (w) => {
    say("लिफ्ट बंद", w / 2, 60, `700 58px ${hand}`, "#b91c2c"); say("LIFT STOPPED", w / 2, 118, `700 34px ${hand}`, "#b91c2c");
    ["3 Nov", "11 Nov", "19 Nov", "27 Nov"].forEach((d, i) => { say(d, 118, 186 + i * 52, `38px ${hand}`, "#1f2a6d"); say("✕", 220, 186 + i * 52, `40px ${hand}`, "#b91c2c"); });
  });
  piece("meeting", 310, 300, 300, 400, "#fff3b8", (w) => {
    say("सोसाइटी मीटिंग", w / 2, 60, `38px ${yatra}`, "#1f2a6d"); say("ಸೊಸೈಟಿ ಸಭೆ", w / 2, 118, `600 38px ${anek}`, "#1f2a6d"); say("சொசைட்டி கூட்டம்", w / 2, 172, `600 29px ${anek}`, "#1f2a6d");
    say("Society meeting", w / 2, 226, `600 34px ${anek}`, "#1f2a6d"); say("Sunday 20 Dec", w / 2, 296, `700 40px ${hand}`, "#b91c2c"); say("5:30 pm", w / 2, 348, `700 40px ${hand}`, "#b91c2c");
  });
  piece("bill", 620, 300, 190, 250, "#ffffff", (w) => { g.fillStyle = "#9aa3b5"; for (let i = 0; i < 9; i++) g.fillRect(22, 30 + i * 23, i % 3 === 2 ? 90 : w - 44, 7); });
  piece("lost", 820, 300, 190, 250, "#dfe9f6", (w) => { g.fillStyle = "#7a4a2a"; g.beginPath(); g.ellipse(w / 2, 110, 46, 40, 0, 0, 7); g.fill(); g.beginPath(); g.ellipse(w / 2 - 40, 82, 14, 28, 0.5, 0, 7); g.ellipse(w / 2 + 40, 82, 14, 28, -0.5, 0, 7); g.fill(); say("LOST", w / 2, 200, `700 42px ${hand}`, "#b91c2c"); });
  piece("pump", 620, 560, 390, 100, "#2f7d6e", (w, t) => say("पंप रूम  PUMP ROOM", w / 2, t / 2 + 4, `34px ${yatra}`, "#ffffff"));
  piece("p304", 0, 720, 250, 130, "#cdbda2", (w, t) => say("304", w / 2, t / 2 + 8, `110px ${yatra}`, "#e0a81e"));
  piece("p402", 260, 720, 250, 130, "#cdbda2", (w, t) => say("402", w / 2, t / 2 + 8, `110px ${yatra}`, "#e0a81e"));
  piece("page", 520, 720, 300, 200, "#fdfefc", (w, t) => { g.strokeStyle = "#b9c9d6"; for (let y = 24; y < t; y += 20) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); } g.strokeStyle = "#e58c94"; g.beginPath(); g.moveTo(44, 0); g.lineTo(44, t); g.stroke(); g.strokeStyle = "#2a4fb8"; g.lineWidth = 3; for (let y = 40; y < 120; y += 20) { g.beginPath(); for (let x = 54; x < (y > 90 ? 150 : 270); x += 7) g.lineTo(x, y - 5 + Math.sin(x * y) * 5); g.stroke(); } });
  return { sheet: c, where };
}

// ---------------------------------------------------------------- the room
export function room(where) {
  const s = new Shape(), roof = new Shape(), ink = new Shape();
  // floor, with a painted parking line now and then
  for (let x = -7; x < 7; x++) for (let z = -5; z < 5; z++) s.face([[x, 0, z], [x + 1, 0, z], [x + 1, 0, z + 1], [x, 0, z + 1]], (x + z) % 2 ? STONE : STONE2, { out: [x, -1, z] });
  for (const x of [-4.6, 3.1, 5.6]) s.box(x, 0, -3.1, 0.09, 0.006, 3.4, "#e0a81e");
  ink.sign([[3.7, 0.008, -1.55], [4.7, 0.008, -1.55], [4.7, 0.008, -2.1], [3.7, 0.008, -2.1]], where.p304);
  ink.sign([[-6.2, 0.008, -1.55], [-5.2, 0.008, -1.55], [-5.2, 0.008, -2.1], [-6.2, 0.008, -2.1]], where.p402);
  // ground outside
  s.face([[-60, -0.06, -60], [60, -0.06, -60], [60, -0.06, 60], [-60, -0.06, 60]], "#b99a72", { out: [0, -2, 0], plain: true });
  for (let i = 0; i < 26; i++) { const a = i * 2.4, r = 9 + (i % 7) * 1.6, x = -Math.abs(Math.cos(a) * r) - 1, z = Math.sin(a) * r; if (x < -7.6) s.box(x, -0.05, z, 0.5, 0.05, 0.35, i % 3 ? "#a98b62" : "#8d9a5a", { tx: 0.5 }); }
  // ceiling and beams: they do not block the low sun, which comes in from the open side
  roof.box(0, 3.1, 0, 15, 0.25, 11, "#d9dccf");
  for (const z of [-3.6, 0, 3.6]) roof.box(0, 2.86, z, 14.98, 0.23, 0.3, "#cfd3c5");
  for (const [x, z] of [[-1.6, -0.6], [1.7, 0.6]]) roof.box(x, 2.8, z, 1.25, 0.07, 0.09, "#f4f7ff", { glow: 0.55 });
  // pillars, limewash above and green oil paint below, as in every government corridor
  for (const [x, z] of [[-4.2, -3.6], [4.4, -3.6], [-4.2, 1.6], [4.4, 1.6], [-4.2, 4.6], [4.4, 4.6]]) { s.box(x, 0, z, 0.46, 1.15, 0.46, DADO); s.box(x, 1.15, z, 0.462, 0.05, 0.462, "#17483f"); s.box(x, 1.2, z, 0.45, 1.7, 0.45, LIME); }
  // back wall
  const wall = (x0, x1, z, y0 = 0, y1 = 3.1) => { for (let x = x0; x < x1 - 0.01; x += 0.8) { const b = Math.min(x + 0.8, x1), f = (a, c, k) => s.face([[x, a, z], [b, a, z], [b, c, z], [x, c, z]], k, { out: [x, 1, z - 1] }); if (y0 < 1.15) { f(y0, 1.15, DADO); f(1.15, 1.2, "#17483f"); } f(Math.max(y0, 1.2), y1, LIME); } };
  wall(-3.6, -0.55, -5); wall(0.75, 1.41, -5); wall(3.19, 7, -5); wall(-0.55, 0.75, -5, 2.25); wall(1.51, 3.09, -5, 2.6);
  // the lift, in the middle of everything, as it is in the meeting
  s.box(0.1, 0, -5.12, 1.3, 2.25, 0.16, "#5d6672");
  s.box(-0.2, 0, -5.02, 0.57, 2.12, 0.05, STEEL); s.box(0.4, 0, -5.02, 0.57, 2.12, 0.05, "#a3abb3");
  s.box(0.96, 1.05, -4.98, 0.13, 0.3, 0.05, "#d5dade"); s.box(0.96, 1.25, -4.95, 0.045, 0.045, 0.02, "#ff4a30", { glow: 1 });
  ink.sign([[-0.5, 2.3, -4.97], [0.7, 2.3, -4.97], [0.7, 2.6, -4.97], [-0.5, 2.6, -4.97]], where.lift);
  ink.sign([[-1.22, 1.32, -4.96], [-0.7, 1.34, -4.96], [-0.71, 2.03, -4.96], [-1.23, 2.01, -4.96]], where.notice);
  // the stairs beside it
  for (let i = 0; i < 9; i++) s.box(2.3, 0, -5.2 - i * 0.28, 1.6, 0.17 * (i + 1), 0.3, i % 2 ? "#b9ad98" : "#c5b9a3");
  wall(1.5, 3.1, -7.9);
  // the walls of the stairwell end flush with the back wall, so they start where it stops: two faces in one place flicker
  for (const x of [1.46, 3.14]) { s.box(x, 0, -6.45, 0.1, 1.15, 2.9, DADO); s.box(x, 1.15, -6.45, 0.1, 0.05, 2.9, "#17483f"); s.box(x, 1.2, -6.45, 0.1, 1.9, 2.9, LIME); }
  s.tube([[1.62, 0.95, -5], [1.62, 2.4, -7.4]], 5, WOOD);
  // notice board
  s.box(-2.45, 1.3, -4.97, 1.75, 1.02, 0.05, WOOD); s.box(-2.45, 1.35, -4.94, 1.65, 0.92, 0.03, "#4a7a55");
  ink.sign([[-3.2, 1.42, -4.9], [-2.62, 1.41, -4.9], [-2.61, 2.18, -4.9], [-3.19, 2.19, -4.9]], where.meeting);
  ink.sign([[-2.5, 1.66, -4.9], [-2.13, 1.68, -4.9], [-2.15, 2.17, -4.9], [-2.52, 2.15, -4.9]], where.bill);
  ink.sign([[-2.04, 1.48, -4.9], [-1.68, 1.47, -4.9], [-1.67, 1.95, -4.9], [-2.03, 1.96, -4.9]], where.lost);
  // electricity meters
  for (let i = 0; i < 6; i++) { const x = 3.75 + (i % 3) * 0.42, y = 1.42 + (i > 2 ? 0.5 : 0); s.box(x, y, -4.93, 0.32, 0.4, 0.14, "#6b7280"); s.box(x, y + 0.2, -4.85, 0.2, 0.12, 0.02, "#dfe6ea"); }
  s.box(4.17, 2.34, -4.95, 0.05, 0.76, 0.05, DARK);
  // pump room, on Suresh's side
  s.box(-5.7, 0, -4.3, 2.6, 3.1, 1.5, LIME); s.box(-5.7, 0, -3.53, 0.95, 2.05, 0.06, "#3c6e8f"); s.box(-5.35, 1, -3.48, 0.06, 0.06, 0.05, GOLD);
  ink.sign([[-6.3, 2.2, -3.5], [-5.1, 2.2, -3.5], [-5.1, 2.5, -3.5], [-6.3, 2.5, -3.5]], where.pump);
  s.tube([[-4.75, 0.35, -3.4], [-4.75, 3.1, -3.4]], 6, "#5b8db0"); s.tube([[-4.75, 0.35, -3.4], [-4.3, 0.35, -3.2]], 6, "#5b8db0");
  s.box(-4.55, 0, -3.1, 0.62, 0.1, 0.36, DARK); s.tube([[-4.8, 0.27, -3.1, 0.15], [-4.4, 0.27, -3.1, 0.15]], 8, "#2f6fa8"); s.tube([[-4.4, 0.27, -3.1, 0.19], [-4.28, 0.27, -3.1, 0.19]], 8, "#24557f");
  scooter(s, 5.1, -1.9, 2.75, "#4f9fb5"); scooter(s, 6.1, -2.6, 2.95, "#e8e2d4");
  outside(s, ink, where);
  // the middle: a stool, tea, and the phone that hears everything
  const top = 0.46;
  s.box(0, top, 0, 0.5, 0.035, 0.5, "#e9e3d5"); for (const [x, z] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) s.tube([[x * 0.17, top, z * 0.17, 0.022], [x * 0.23, 0, z * 0.23, 0.018]], 4, "#ddd6c5");
  for (const [x, z] of [[-0.15, -0.13], [0.17, -0.06], [-0.14, 0.13]]) { s.tube([[x, top + 0.035, z, 0.026], [x, top + 0.115, z, 0.034]], 7, "#c9d0d6"); s.tube([[x, top + 0.1, z, 0.029], [x, top + 0.106, z, 0.029]], 7, "#9a5f33"); }
  s.in(chain(move(0.05, top + 0.035, 0.06), turnY(0.3), turnX(-1.05)), (q) => { q.box(0, 0, 0, 0.1, 0.2, 0.012, "#20242e"); q.box(0, 0.01, 0.008, 0.088, 0.18, 0.002, "#7d0f22", { glow: 0.45 }); q.box(0, 0.075, 0.011, 0.036, 0.036, 0.002, "#ffffff", { glow: 0.9 }); });
  dog(s, 1.05, 0.95);
  return { room: s, roof, ink };
}
function scooter(s, x, z, yaw, colour) {
  s.in(chain(move(x, 0, z), turnY(yaw), turnZ(0.1)), (q) => {
    for (const w of [-0.55, 0.55]) q.wheel(0, 0.22, w, 0.2, 0.05, "#26282e", { sides: 10, hub: STEEL });
    q.tube([[0, 0.3, -0.75, 0.05], [0, 0.42, -0.6, 0.17, 0.14], [0, 0.45, -0.2, 0.19, 0.17], [0, 0.36, 0.0, 0.13, 0.1]], 7, colour); q.box(0, 0.24, 0.12, 0.3, 0.06, 0.45, colour);
    q.tube([[0, 0.24, 0.36, 0.19, 0.04], [0, 0.65, 0.42, 0.2, 0.05], [0, 0.92, 0.36, 0.12, 0.05]], 7, colour); q.tube([[0, 0.22, 0.55, 0.03], [0, 0.95, 0.36, 0.03]], 5, DARK); q.box(0, 0.34, 0.55, 0.13, 0.1, 0.34, colour, { tx: 0.7 });
    q.tube([[-0.32, 1.0, 0.3, 0.022], [0.32, 1.0, 0.3, 0.022]], 5, "#26282e"); q.box(0, 0.93, 0.4, 0.16, 0.13, 0.1, colour); q.box(0, 0.96, 0.455, 0.1, 0.08, 0.01, "#fff6d8", { glow: 0.5 }); q.box(0, 0.6, -0.36, 0.27, 0.09, 0.72, "#2b2d36", { tx: 0.8 });
    for (const e of [-1, 1]) { q.tube([[e * 0.27, 1.0, 0.3, 0.008], [e * 0.3, 1.18, 0.28, 0.008]], 3, STEEL); q.box(e * 0.3, 1.17, 0.27, 0.1, 0.07, 0.02, "#40444f"); }
  });
}
function car(s, x, z, yaw, colour) {
  s.in(chain(move(x, 0, z), turnY(yaw)), (q) => {
    for (const a of [-0.72, 0.72]) for (const b of [-1.1, 1.1]) q.wheel(a, 0.29, b, 0.25, 0.08, "#26282e", { sides: 10, hub: STEEL });
    q.box(0, 0.26, 0, 1.6, 0.52, 3.5, colour, { tx: 0.96, tz: 0.97 }); q.box(0, 0.78, -0.25, 1.45, 0.52, 2.1, "#46535f", { tx: 0.82, tz: 0.66 }); q.box(0, 1.29, -0.25, 1.2, 0.04, 1.42, colour);
    for (const a of [-0.55, 0.55]) { q.box(a, 0.5, 1.73, 0.3, 0.14, 0.05, "#fff6d8", { glow: 0.3 }); q.box(a, 0.52, -1.73, 0.26, 0.14, 0.05, "#a3192e"); }
  });
}
function outside(s, ink, where) {
  // boundary wall and gate on the open side, so the sun has somewhere to come from
  for (let z = -12; z < 9; z += 1.5) if (z < -4 || z > -1.4) { s.box(-11, 0, z, 0.22, 1.35, 1.46, "#d9c7a6"); s.box(-11, 1.35, z, 0.3, 0.08, 1.5, "#a3192e"); }
  for (let i = 0; i < 9; i++) s.box(-11, 0.1, -3.95 + i * 0.32, 0.04, 1.3, 0.04, DARK); s.box(-11, 0.35, -2.68, 0.05, 0.05, 2.7, DARK); s.box(-11, 1.2, -2.68, 0.05, 0.05, 2.7, DARK);
  ink.sign([[-10.85, 1.55, 3.4], [-10.85, 1.55, -1.1], [-10.85, 2.2, -1.1], [-10.85, 2.2, 3.4]], where.name); s.box(-10.92, 1.42, 1.15, 0.1, 0.9, 4.7, LIME);
  for (let z = -14; z < 9; z += 1.5) { s.box(10.2, 0, z, 0.22, 1.35, 1.46, "#d9c7a6"); s.box(10.2, 1.35, z, 0.3, 0.08, 1.5, "#a3192e"); }
  car(s, 8.3, -5.6, 0.12, "#a9b7bd");
  const tree = (x, z, k, leaf) => { s.tube([[x, 0, z, 0.2 * k], [x + 0.15, 1.5 * k, z, 0.13 * k], [x, 2.6 * k, z + 0.1, 0.08 * k]], 6, "#6f4c35"); for (const [a, b, c, r] of [[0, 3.1, 0, 1.25], [0.85, 2.7, 0.4, 0.85], [-0.8, 2.75, -0.2, 0.9], [0.1, 3.9, 0.1, 0.8]]) s.ball(x + a * k, b * k, z + c * k, r * k, r * 0.72 * k, r * k, (i, j) => leaf[(i + j) % leaf.length], { sides: 7, rows: 4 }); };
  tree(-9, -7.5, 1.15, ["#5d8a4a", "#6f9a50", "#4c7a45"]); tree(-13.5, 1, 1.5, ["#6b944c", "#7aa353", "#587f43"]); tree(-9.2, 6.5, 1, ["#cf5a35", "#6f9a50", "#d8703f"]); tree(11.8, -2.4, 1.2, ["#6b944c", "#7aa353", "#587f43"]); tree(9.5, -10.5, 1.3, ["#5d8a4a", "#6f9a50", "#4c7a45"]);
  // the building across the road: balconies, washing, lit windows
  for (const [x, z, w, floors, wallc] of [[-20, -9, 7, 5, "#d9b48f"], [-23, 3, 8, 4, "#b9c4b0"], [-19, 14, 7, 6, "#cfa59a"], [13, -19, 9, 5, "#c9bfa4"], [19, -7, 8, 5, "#cdb3a0"], [20, 5, 8, 4, "#b9c4b0"], [-6, -19, 9, 6, "#d6c0a0"]]) {
    const near = x < 0 ? 1 : -1;
    s.box(x, 0, z, w * 0.7, floors * 2.6, w, wallc); s.box(x, floors * 2.6, z, w * 0.74, 0.3, w * 1.03, "#a88f74"); s.box(x + 0.5, floors * 2.6 + 0.3, z - 1, 1.3, 1.1, 1.3, "#2b2d36");
    for (let f = 0; f < floors; f++) for (let k = -1; k <= 1; k++) {
      const y = f * 2.6 + 1, lit = (f * 3 + k + floors) % 3 === 0, face = z > -16;
      if (face) { s.box(x + near * w * 0.35, y, z + k * w * 0.3, 0.06, 1.2, 1.2, lit ? "#ffd68a" : "#58606e", { glow: lit ? 0.45 : 0 }); s.box(x + near * (w * 0.35 + 0.35), y - 0.35, z + k * w * 0.3, 0.7, 0.55, 1.7, "#efe3cd"); if ((f + k) % 2) for (let c = 0; c < 4; c++) s.box(x + near * (w * 0.35 + 0.72), y - 0.15, z + k * w * 0.3 - 0.6 + c * 0.4, 0.03, 0.55, 0.3, ["#a3192e", "#f0b429", "#3f63c9", "#ffffff"][c]); }
      else s.box(x + k * w * 0.2, y, z + w / 2, 1.1, 1.2, 0.06, lit ? "#ffd68a" : "#58606e", { glow: lit ? 0.45 : 0 });
    }
  }
  // tulsi on its stand
  s.box(-6.4, 0, 1.4, 0.7, 0.16, 0.7, "#a3192e"); s.box(-6.4, 0.16, 1.4, 0.46, 0.62, 0.46, "#c9583a", { tx: 0.85 }); s.box(-6.4, 0.78, 1.4, 0.56, 0.1, 0.56, "#a3192e"); for (const [a, b, c] of [[0, 1.12, 0], [0.14, 1.02, 0.08], [-0.13, 1.04, -0.07]]) s.ball(-6.4 + a, b, 1.4 + c, 0.2, 0.24, 0.2, (i, j) => ["#5a8a3f", "#719e4b"][(i + j) % 2]);
  for (const [x, z, k] of [[-7.2, -0.6, 1], [-7.3, 0.3, 0.8]]) { s.tube([[x, 0, z, 0.15 * k], [x, 0.3 * k, z, 0.21 * k]], 7, "#b5593a"); for (let i = 0; i < 6; i++) { const a = i * 1.05; s.tube([[x, 0.3 * k, z, 0.03], [x + Math.cos(a) * 0.18 * k, 0.65 * k, z + Math.sin(a) * 0.18 * k, 0.06, 0.02], [x + Math.cos(a) * 0.34 * k, 0.72 * k, z + Math.sin(a) * 0.34 * k, 0.01]], 4, i % 2 ? "#5a8a3f" : "#719e4b"); } }
}
/** Every building has one. Nobody owns it and everybody feeds it. */
function dog(s, x, z) {
  s.in(chain(move(x, 0, z), turnY(-0.5), size(0.92)), (q) => {
    const c = "#c48a55", d = "#a87040";
    q.tube([[0.2, 0.07, -0.16, 0.05, 0.06], [0.08, 0.11, -0.2, 0.11, 0.11], [-0.1, 0.12, -0.12, 0.12, 0.12], [-0.16, 0.11, 0.04, 0.11, 0.11], [-0.06, 0.08, 0.15, 0.07, 0.07]], 7, (i, j) => (j % 3 ? c : d));
    q.tube([[0.0, 0.09, 0.14, 0.08, 0.08], [0.1, 0.08, 0.13, 0.085, 0.075], [0.2, 0.055, 0.1, 0.045, 0.045], [0.26, 0.045, 0.09, 0.03, 0.03]], 7, c); q.box(0.27, 0.045, 0.09, 0.03, 0.03, 0.035, "#2b2320");
    q.tube([[0.05, 0.15, 0.18, 0.035, 0.015], [0.09, 0.09, 0.23, 0.02, 0.01]], 4, d); q.tube([[0.03, 0.15, 0.08, 0.035, 0.015], [0.02, 0.19, 0.03, 0.01, 0.01]], 4, d);
    q.tube([[0.2, 0.05, -0.16, 0.025], [0.3, 0.035, -0.06, 0.022], [0.3, 0.03, 0.05, 0.016]], 5, d);
  });
}

// ---------------------------------------------------------------- people
const HEAD = [[0, 0.05, 0.05, 0.004], [0.03, 0.082, 0.092, 0.014], [0.095, 0.116, 0.126, 0.007], [0.18, 0.13, 0.138, 0], [0.26, 0.125, 0.136, -0.005], [0.32, 0.09, 0.1, -0.012], [0.355, 0.03, 0.035, -0.014]];
const headAt = (y) => { let i = 1; while (i < HEAD.length - 1 && HEAD[i][0] < y) i++; const a = HEAD[i - 1], b = HEAD[i], k = clamp((y - a[0]) / (b[0] - a[0])); return [mix(a[1], b[1], k), mix(a[2], b[2], k), mix(a[3], b[3], k)]; };
/** Hair as a cap: `line` gives how low it comes at each angle, 0 at the forehead and 1 at the back. */
function cap(q, colour, line, thick = 1.12, lift = 0.02) {
  const n = 12, rows = 4, p = (j, i) => { const a = Math.PI / 2 + ((j + 0.5) / n) * Math.PI * 2, back = (1 - Math.sin(a)) / 2, low = line(back), y = mix(low, 0.355, i / rows), [rx, rz, oz] = headAt(y), k = i ? thick : thick * 0.98; return [Math.cos(a) * rx * k, y + (i / rows) * lift, Math.sin(a) * rz * k + oz - 0.004]; };
  for (let j = 0; j < n; j++) for (let i = 0; i < rows; i++) q.face([p(j, i), p(j + 1, i), p(j + 1, i + 1), p(j, i + 1)], colour, { out: [0, 0.2, 0] });
}
const ARM = [0.27, 0.25];

/** One person on a chair. `spec` says how they look; `pose` moves them. Distances are from the middle of their chair. */
export function person(p, keep) {
  const body = new Shape(), chest = new Shape(), head = new Shape(), eye = new Shape(), brow = new Shape(), mouth = new Shape(), upper = new Shape(), fore = new Shape(), hand = new Shape(), prop = new Shape();
  p.wheels ? wheelchair(body) : chair(body);
  const h = 0.47;
  if (p.skirt) { // a saree or a long kurta falls in one piece from the lap
    body.tube([[0, h + 0.02, -0.12, 0.19, 0.12], [0, h + 0.07, 0.06, 0.2, 0.12], [0, h + 0.05, 0.34, 0.2, 0.11], [0, 0.36, 0.46, 0.18, 0.1], [0, 0.07, 0.44, 0.21, 0.12]], 9, (i, j) => (i === 4 && p.border ? (j % 2 ? p.skirt : p.fold) : j % 3 ? p.skirt : p.fold));
    if (p.border) body.tube([[0, 0.12, 0.44, 0.215, 0.125], [0, 0.06, 0.44, 0.22, 0.13]], 9, p.border);
  } else for (const e of [-1, 1]) {
    body.tube([[e * 0.09, h + 0.05, -0.08, 0.095, 0.1], [e * 0.11, h + 0.05, 0.2, 0.088, 0.085], [e * 0.12, h + 0.02, 0.43, 0.075, 0.075], [e * 0.12, 0.26, 0.46, 0.062, 0.065], [e * 0.12, 0.08, 0.44, 0.055, 0.06]], 7, p.legs);
    if (p.shawlLap) body.tube([[0, h + 0.09, -0.06, 0.24, 0.09], [0, h + 0.1, 0.25, 0.235, 0.085], [0, h + 0.05, 0.45, 0.22, 0.09], [0, 0.32, 0.5, 0.215, 0.09]], 8, (i, j) => (i === 3 ? p.shawl2 : j % 2 ? p.shawl : p.shawl3));
  }
  for (const e of [-1, 1]) { body.box(e * 0.11, 0, 0.5, 0.085, 0.06, 0.22, p.shoe, { tx: 0.85 }); if (!p.closed) body.box(e * 0.11, 0.05, 0.46, 0.06, 0.05, 0.1, p.skin); }

  // chest, from the hips up
  chest.tube([[0, 0, 0, 0.165, 0.125], [0, 0.16, 0.01, 0.15, 0.12], [0, 0.34, 0.012, 0.178, 0.128], [0, 0.48, -0.005, 0.185, 0.105], [0, 0.545, -0.012, 0.11, 0.075]], 9, (i) => (p.midriff && i === 1 ? p.skin : p.top));
  chest.tube([[0, 0.52, -0.01, 0.056], [0, 0.63, 0.006, 0.052]], 7, p.skin);
  if (p.collar) for (const e of [-1, 1]) chest.face([[0, 0.5, 0.095], [e * 0.075, 0.565, 0.055], [e * 0.085, 0.5, 0.09], [e * 0.03, 0.46, 0.115]], p.collar, { out: [0, 0.5, 0] });
  if (p.buttons) for (let i = 0; i < 4; i++) chest.box(0, 0.12 + i * 0.09, 0.128, 0.014, 0.014, 0.012, p.buttons);
  if (p.pocket) { chest.box(0.085, 0.33, 0.125, 0.07, 0.08, 0.008, p.pocket); chest.box(0.1, 0.38, 0.13, 0.012, 0.07, 0.01, "#1f2a6d"); }
  if (p.pallu) { // the end of the saree, over the left shoulder and down the back
    chest.tube([[-0.13, 0.08, 0.1, 0.07, 0.05], [-0.02, 0.28, 0.115, 0.09, 0.045], [0.1, 0.46, 0.075, 0.085, 0.045], [0.135, 0.53, -0.02, 0.08, 0.045], [0.13, 0.36, -0.13, 0.085, 0.03], [0.14, 0.02, -0.17, 0.09, 0.025]], 6, (i, j) => (j === 1 || j === 4 ? p.border : j % 2 ? p.pallu : p.fold));
  }
  if (p.dupatta) { for (const e of [-1, 1]) chest.tube([[e * 0.02, 0.5, 0.11, 0.05, 0.03], [e * 0.1, 0.555, 0.03, 0.055, 0.035], [e * 0.13, 0.5, -0.09, 0.06, 0.03], [e * 0.14, 0.12, -0.15, 0.07, 0.02]], 6, (i, j) => (j % 2 ? p.dupatta : p.dupatta2)); chest.tube([[-0.05, 0.49, 0.11, 0.05, 0.03], [0, 0.44, 0.13, 0.055, 0.03], [0.05, 0.49, 0.11, 0.05, 0.03]], 6, p.dupatta); }
  if (p.shawl && !p.shawlLap) { for (const e of [-1, 1]) chest.tube([[e * 0.06, 0.06, 0.15, 0.09, 0.03], [e * 0.09, 0.32, 0.145, 0.09, 0.035], [e * 0.15, 0.5, 0.03, 0.08, 0.06], [e * 0.1, 0.42, -0.12, 0.1, 0.04], [e * 0.08, 0.05, -0.16, 0.1, 0.03]], 7, (i, j) => (i === 1 ? p.shawl2 : j % 2 ? p.shawl : p.shawl3)); }
  if (p.vest) chest.tube([[0, 0.02, 0.002, 0.172, 0.132], [0, 0.18, 0.012, 0.158, 0.128], [0, 0.34, 0.014, 0.184, 0.136], [0, 0.44, 0.002, 0.17, 0.122]], 9, (i, j) => (i % 2 ? p.vest : p.vest2), { open: true });

  // head: looks along +z, turns on the neck
  head.tube(HEAD.map(([y, x, z, o]) => [0, y, o, x, z]), 8, p.skin);
  head.face([[-0.018, 0.115, 0.122], [0.018, 0.115, 0.122], [0, 0.112, 0.158]], p.shade, { out: [0, 0.15, 0] }).face([[-0.018, 0.115, 0.122], [0, 0.185, 0.122], [0, 0.112, 0.158]], p.skin, { out: [0.05, 0.13, 0] }).face([[0.018, 0.115, 0.122], [0, 0.185, 0.122], [0, 0.112, 0.158]], p.skin, { out: [-0.05, 0.13, 0] });
  for (const e of [-1, 1]) head.box(e * 0.13, 0.125, -0.005, 0.022, 0.06, 0.04, p.shade);
  p.hair?.(head, p);
  if (p.glasses) { for (const e of [-1, 1]) { const x = e * 0.05, y = 0.168, r = 0.034; for (let i = 0; i < 6; i++) { const a = (i / 6) * 6.283, b = ((i + 1) / 6) * 6.283; head.tube([[x + Math.cos(a) * r, y + Math.sin(a) * r, 0.142, 0.0045], [x + Math.cos(b) * r, y + Math.sin(b) * r, 0.142, 0.0045]], 3, p.glasses); } head.tube([[e * 0.084, y, 0.142, 0.0045], [e * 0.135, y, 0.0, 0.0045]], 3, p.glasses); } head.tube([[-0.016, 0.17, 0.142, 0.0045], [0.016, 0.17, 0.142, 0.0045]], 3, p.glasses); }
  if (p.bindi) head.box(0, 0.222, 0.128, 0.013, 0.013, 0.006, p.bindi);
  if (p.earring) for (const e of [-1, 1]) head.box(e * 0.137, 0.1, 0, 0.012, 0.028, 0.018, p.earring);
  if (p.moustache) { for (const e of [-1, 1]) head.face([[0, 0.108, 0.137], [e * 0.052, 0.088, 0.122], [e * 0.048, 0.102, 0.124], [0, 0.119, 0.134]], p.moustache, { out: [0, 0.1, 0] }); }
  if (p.beard) head.tube([[0, -0.022, 0.028, 0.045, 0.05], [0, 0.025, 0.02, 0.09, 0.105], [0, 0.085, 0.004, 0.122, 0.124]], 8, p.beard);
  eye.ball(0, 0, 0, 0.0165, 0.0225, 0.01, "#17131a", { sides: 8, rows: 4 }); eye.box(0.004, 0.005, 0.0095, 0.007, 0.008, 0.002, "#ffffff", { glow: 0.6 });
  brow.box(0, 0, 0, 0.046, 0.011, 0.014, p.brow || "#241a18", { tx: 0.8 });
  mouth.ball(0, 0, 0, 0.031, 0.0155, 0.012, "#5e1d22", { sides: 8, rows: 4 });

  // arms hang from the shoulder; their bend is worked out from where the hand is
  upper.tube([[0, 0, 0, 0.062, 0.06], [0, ARM[0] * 0.55, 0, 0.055, 0.053], [0, ARM[0] + 0.01, 0, 0.048, 0.046]], 7, (i) => (i === 2 && p.half ? p.skin : p.sleeve || p.top));
  fore.tube([[0, -0.01, 0, 0.046, 0.044], [0, ARM[1] * 0.6, 0, 0.041, 0.038], [0, ARM[1], 0, 0.032, 0.028]], 7, (i) => (p.half || (p.three && i === 2) ? p.skin : p.sleeve || p.top));
  if (p.bangle) for (let i = 0; i < 3; i++) fore.tube([[0, ARM[1] - 0.05 + i * 0.013, 0, 0.041, 0.038], [0, ARM[1] - 0.044 + i * 0.013, 0, 0.041, 0.038]], 8, i % 2 ? "#2f9e6e" : p.bangle);
  if (p.watch) fore.tube([[0, ARM[1] - 0.045, 0, 0.038, 0.035], [0, ARM[1] - 0.02, 0, 0.037, 0.034]], 7, p.watch);
  hand.tube([[0, -0.005, 0, 0.028, 0.022], [0, 0.04, 0.004, 0.038, 0.02], [0, 0.085, 0.008, 0.034, 0.016], [0, 0.125, 0.014, 0.02, 0.011]], 6, p.skin); hand.tube([[0.026, 0.02, 0.004, 0.013], [0.05, 0.065, 0.016, 0.01]], 5, p.skin);
  const smile = new Shape(), cup = p.cup && new Shape();
  for (const e of [-1, 1]) smile.face([[0, -0.004, 0.003], [e * 0.03, 0.006, -0.006], [e * 0.031, 0.011, -0.006], [0, 0.003, 0.003]], "#5e1d22", { out: [0, 0, -0.1] });
  if (cup) { cup.tube([[0, 0, 0, 0.027], [0, 0.085, 0, 0.036]], 8, "#cfd5da", { open: true }); cup.tube([[0, 0.07, 0, 0.033], [0, 0.074, 0, 0.033]], 8, "#a4683a"); cup.tube([[0, 0.083, 0, 0.0365], [0, 0.087, 0, 0.0365]], 8, "#eef1f3", { open: true }); }
  const book = p.book && new Shape();
  if (book) { book.box(0, 0, 0, 0.36, 0.022, 0.26, "#a3192e"); book.box(0, 0.022, 0, 0.345, 0.012, 0.245, "#f6f3e6"); prop.tube([[0, 0, 0, 0.007], [0, 0.13, 0, 0.007]], 5, "#1f2a6d"); }

  const made = { body: keep(body), chest: keep(chest), head: keep(head), eye: keep(eye), brow: keep(brow), mouth: keep(mouth), upper: keep(upper), fore: keep(fore), hand: keep(hand), smile: keep(smile), cup: cup && keep(cup) };
  const bookKept = book && keep(book), pen = book && keep(prop);
  const root = chain(move(p.x, 0, p.z), turnY(p.yaw)), home = undo(root);
  // Everything that moves is a number that drifts towards where it should be, each at its own pace.
  const now = { yaw: 0, pitch: 0, tilt: 0, lean: 0, brow: 0, open: 0, L: [0.15, 0.6, 0.3], R: [-0.15, 0.6, 0.3] };
  const rest = { L: p.wheels ? [0.27, 0.74, 0.16] : p.book ? [0.17, 0.61, 0.28] : [0.13, 0.61, 0.3], R: p.wheels ? [-0.16, 0.82, 0.3] : p.book ? [-0.08, 0.7, 0.24] : [-0.13, 0.61, 0.28] };
  let blink = 1 + p.x * 3 % 2;

  return {
    p, root, neck: () => at(root, [0, h + 1.02, 0.02]),
    /** `to`: what they look at. `voice`: how loud they are now, 0 to 1. `hands`: where to put them, if not at rest. */
    pose(dt, time, { to, voice = 0, lean = 0, brow: b = 0, hands = {}, nod = 0, quick = 1, writing }) {
      const drift = (v, w, k) => mix(v, w, 1 - Math.exp(-dt * k * quick));
      if (to) {
        const d = sub(at(home, to), [0, h + 0.8, 0.05]), y = clamp(Math.atan2(d[0], d[2]), -1.25, 1.25);
        now.yaw = drift(now.yaw, y, 4.2); now.pitch = drift(now.pitch, clamp(-Math.atan2(d[1], Math.hypot(d[0], d[2])), -0.5, 0.75), 4.2);
      }
      now.lean = drift(now.lean, lean + voice * 0.03, 4); now.brow = drift(now.brow, b, 7); now.open = mix(now.open, voice, 1 - Math.exp(-dt * 30));
      now.tilt = Math.sin(time * 0.7 + p.x * 5) * 0.025 + Math.sin(time * 5.2 + p.z) * 0.05 * now.open;
      for (const e of ["L", "R"]) {
        const w = hands[e] || rest[e], sway = hands[e] ? 0.012 + now.open * 0.055 : 0.002;
        now[e] = now[e].map((v, i) => drift(v, w[i] + Math.sin(time * (3.1 + i * 1.3) + i * 2 + (e === "L" ? 1 : 0)) * sway, 6.5));
      }
      if (writing) now.R = [-0.08 + Math.sin(time * 9) * 0.012 + (((time * 0.3) % 1) - 0.5) * 0.12, 0.695 + Math.abs(Math.sin(time * 13)) * 0.005, 0.24];
      blink -= dt; if (blink < 0) blink = 2 + ((time * 997 + p.x * 31) % 3);
      this.shut = blink < 0.12; this.nod = Math.max(0, Math.sin(time * 6)) * nod * 0.16;
    },
    /** What to draw. `headless` is for the person whose eyes we are looking through. */
    parts(time, headless) {
      const breath = 1 + Math.sin(time * 1.5 + p.x * 4) * 0.008;
      const c = chain(root, move(0, h + 0.05, -0.02), turnX(now.lean), turnY(now.yaw * 0.16), size(1, breath, 1)), out = [[made.body, root], [made.chest, c]];
      const face = chain(c, move(0, 0.61, 0), turnY(now.yaw * 0.84), turnX(now.pitch + this.nod), turnZ(now.tilt), size(p.big || 1));
      if (!headless) {
        out.push([made.head, face]);
        for (const e of [-1, 1]) { out.push([made.eye, chain(face, move(e * 0.049, 0.168, 0.1235), size(1, this.shut ? 0.12 : 1, 1))]); out.push([made.brow, chain(face, move(e * 0.05, 0.204 + now.brow * 0.012, 0.124), turnZ(e * (0.08 - now.brow * 0.35)))]); }
        out.push(now.open > 0.09 ? [made.mouth, chain(face, move(0, 0.066 - now.open * 0.006, 0.117), size(1 - now.open * 0.15, 0.2 + now.open * 0.95, 1))] : [made.smile, chain(face, move(0, 0.062, 0.127), turnZ(0), size(1, now.brow < -0.4 ? -1 : 1, 1))]);
      }
      for (const [e, side] of [["L", 1], ["R", -1]]) {
        const a = at(c, [side * 0.19, 0.46, -0.005]);
        let w = at(root, now[e]);
        const d = sub(w, a), l = Math.min(long(d), (ARM[0] + ARM[1]) * 0.985), u = norm(d);
        w = add(a, u, l);
        const near = (ARM[0] ** 2 - ARM[1] ** 2 + l * l) / (2 * l), off = Math.sqrt(Math.max(0, ARM[0] ** 2 - near ** 2)), x = [root[0], root[1], root[2]], z = [root[8], root[9], root[10]];
        let bend = add(add([0, -0.8, 0], x, side * 0.55), z, -0.45); bend = norm(add(bend, u, -dot(bend, u)));
        const elbow = add(add(a, u, near), bend, off), f = norm(sub(w, elbow)), up = bone(a, elbow, z), lo = bone(elbow, w, z);
        out.push([made.upper, up], [made.fore, lo]);
        // the palm follows the forearm, bending a little towards what it rests on
        const flop = now[e][1] < 0.8 ? norm(add(add(f, z, 0.5), [0, -0.25, 0], 1)) : norm(add(f, [0, 1, 0], 0.35));
        const palm = bone(w, add(w, flop), now[e][1] < 0.8 ? [0, 1, 0] : add([0, 0.2, 0], z, 1));
        out.push([made.hand, side < 0 ? palm : mul(palm, size(-1, 1, 1))]);
        if (made.cup && e === "R") out.push([made.cup, move(...add(add(add(w, flop, 0.07), x, 0.047), [0, -0.05, 0]))]);
        if (pen && e === "R") out.push([pen, chain(move(...add(w, flop, 0.09)), turnX(-0.5), turnZ(0.5), move(0, -0.035, 0))]);
      }
      if (book) out.push([bookKept, chain(root, move(0.02, h + 0.165, 0.27), turnX(0.22), turnY(0.05))]);
      return out;
    },
  };
}
function chair(s) {
  // the plastic chair of every wedding, meeting and tea stall
  s.box(0, 0.42, 0.02, 0.46, 0.035, 0.46, CHAIR);
  for (const [x, z] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) s.tube([[x * 0.2, 0.43, 0.02 + z * 0.19, 0.03, 0.022], [x * 0.26, 0, 0.02 + z * 0.26, 0.022, 0.018]], 4, CHAIR);
  s.tube([[-0.23, 0.45, -0.2, 0.024], [-0.235, 0.9, -0.29, 0.022], [-0.12, 1.0, -0.31, 0.022], [0.12, 1.0, -0.31, 0.022], [0.235, 0.9, -0.29, 0.022], [0.23, 0.45, -0.2, 0.024]], 5, CHAIR);
  for (let i = -2; i <= 2; i++) s.tube([[i * 0.07, 0.45, -0.21, 0.02, 0.008], [i * 0.07, 0.97, -0.3, 0.02, 0.008]], 4, CHAIR);
  for (const e of [-1, 1]) s.tube([[e * 0.24, 0.44, 0.2, 0.02], [e * 0.265, 0.66, 0.16, 0.026, 0.016], [e * 0.265, 0.69, -0.22, 0.026, 0.016]], 5, CHAIR);
}
function wheelchair(s) {
  const f = "#4a5160", seat = "#24407a";
  s.box(0, 0.45, 0.02, 0.44, 0.04, 0.44, seat); s.box(0, 0.5, -0.24, 0.44, 0.46, 0.035, seat);
  for (const e of [-1, 1]) {
    s.wheel(e * 0.31, 0.31, -0.08, 0.3, 0.018, "#23262e", { sides: 18, spokes: STEEL, hub: STEEL }); s.wheel(e * 0.345, 0.31, -0.08, 0.265, 0.008, STEEL, { sides: 18 });
    s.wheel(e * 0.24, 0.09, 0.4, 0.08, 0.018, "#23262e", { sides: 8, hub: STEEL });
    s.tube([[e * 0.24, 1.02, -0.36, 0.017], [e * 0.24, 0.98, -0.26, 0.017], [e * 0.24, 0.3, -0.24, 0.017]], 5, f); s.tube([[e * 0.24, 1.02, -0.37, 0.024], [e * 0.24, 1.03, -0.47, 0.024]], 5, "#23262e");
    s.tube([[e * 0.24, 0.3, -0.24, 0.015], [e * 0.24, 0.3, 0.3, 0.015], [e * 0.2, 0.12, 0.5, 0.015]], 5, f); s.tube([[e * 0.24, 0.17, 0.4, 0.013], [e * 0.24, 0.45, 0.24, 0.013]], 5, f);
    s.tube([[e * 0.25, 0.68, -0.24, 0.015], [e * 0.25, 0.68, 0.2, 0.015], [e * 0.25, 0.46, 0.22, 0.015]], 5, f); s.box(e * 0.255, 0.685, 0.0, 0.055, 0.03, 0.34, "#23262e"); s.box(e * 0.11, 0.055, 0.52, 0.17, 0.018, 0.2, f);
  }
}

// ---------------------------------------------------------------- who is there
const parted = (c, low = 0.02) => (q) => cap(q, c, (b) => mix(0.275, low, ease(b * 1.35)), 1.13, 0.012);
const short = (c, front = 0.262) => (q) => cap(q, c, (b) => mix(front, 0.06, ease((b - 0.12) * 1.5)), 1.09, 0.018);
/** Seats round the stool. The order is the order in the script: Meena, Suresh, Farida, Raman. Two more came only to listen. */
export const PEOPLE = [
  { name: "Meena", x: 0.18, z: -1.78, skin: "#b87c52", shade: "#a0673f", skirt: "#3a5fc4", fold: "#3153b3", border: GOLD, top: "#2a469c", pallu: "#3a5fc4", midriff: true, half: true, bangle: "#a3192e", bindi: "#a3192e", earring: GOLD, shoe: "#7a3b2a", book: true, glasses: "#5a3a22",
    hair: (q) => { parted("#1d1719")(q); q.ball(0, 0.17, -0.185, 0.078, 0.075, 0.066, "#1d1719", { sides: 7 }); for (let i = 0; i < 10; i++) { const a = (i / 10) * 6.283; q.ball(Math.cos(a) * 0.074, 0.172 + Math.sin(a) * 0.072, -0.165, 0.021, 0.021, 0.021, i % 5 ? "#fbf8ea" : "#f6b91f", { sides: 5, rows: 3 }); } } },
  { name: "Suresh", x: -1.72, z: -0.42, skin: "#7d4a2f", shade: "#673a24", legs: "#5b5348", top: "#1f9a94", half: true, collar: "#37b3ad", buttons: "#e8f5f3", pocket: "#1b8a84", moustache: "#1c1516", shoe: "#5a3a26", watch: "#c9d0d6", hair: short("#1c1516", 0.285), big: 1.03 },
  { name: "Farida", x: 1.74, z: -0.36, skin: "#c98f66", shade: "#b27a52", skirt: "#dd7630", fold: "#cf6a27", top: "#dd7630", three: true, dupatta: "#fbeccb", dupatta2: "#f0dcae", earring: "#d9dfe4", shoe: "#4a2f3a", brow: "#33211a",
    hair: (q) => { parted("#33201a", -0.02)(q); q.tube([[0, 0.2, -0.13, 0.075, 0.05], [0, 0.06, -0.165, 0.06, 0.05], [0, -0.1, -0.17, 0.05, 0.04], [0, -0.26, -0.165, 0.02, 0.02]], 7, (i, j) => (j % 2 ? "#33201a" : "#40291f")); q.box(0, 0.09, -0.21, 0.08, 0.03, 0.03, "#fbeccb"); } },
  { name: "Raman", x: 0, z: 1.72, wheels: true, cup: true, skin: "#8f5a3a", shade: "#7a4a2d", legs: "#3f4658", top: "#8d57a8", collar: "#a572bf", buttons: "#efe3f5", glasses: "#2b2d36", watch: "#8a6a3a", shoe: "#2b2d36", closed: true, brow: "#4a4240", hair: (q) => { short("#3b3634", 0.29)(q); for (const e of [-1, 1]) q.box(e * 0.125, 0.1, 0.03, 0.02, 0.09, 0.05, "#8d8782"); } },
  { name: "listener", x: -1.02, z: -1.5, skin: "#a56c48", shade: "#8e5937", skirt: "#d9d4c6", fold: "#c9c3b2", border: "#7a8f6a", top: "#7a8f6a", midriff: true, half: true, pallu: "#e6e1d3", shawl: "#8c9a83", shawl2: "#5e6e58", shawl3: "#7f8d77", bangle: GOLD, shoe: "#6b4a36", brow: "#b9b4ac", glasses: "#6b5a3a", big: 0.97, hair: (q) => { parted("#dcd8d0")(q); q.ball(0, 0.13, -0.17, 0.06, 0.055, 0.05, "#dcd8d0"); } },
  { name: "listener", x: 1.32, z: -1.5, skin: "#96603f", shade: "#804e31", legs: "#6a5f52", top: "#e4ddcd", collar: "#f3eee1", vest: "#6b7f9a", vest2: "#5d708a", moustache: "#cfcac2", brow: "#a8a29a", shoe: "#3a3230", big: 1.02, hair: (q) => cap(q, "#cfcac2", (b) => mix(0.33, 0.07, ease((b - 0.2) * 1.8)), 1.07, 0.004) },
];
for (const p of PEOPLE) p.yaw = Math.atan2(-p.x * 0.95, -p.z + 0.02);
