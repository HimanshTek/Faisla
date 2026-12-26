// A very small 3D renderer for folded-paper shapes: flat faces, one low sun with real shadows, tube lights for the evening.
// It knows nothing about the meeting. The room and the people are in room.js.

// ---------------------------------------------------------------- vectors and matrices (column first, as WebGL wants them)
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const long = (a) => Math.hypot(a[0], a[1], a[2]);
export const norm = (a) => { const l = long(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
export const mix = (a, b, k) => a + (b - a) * k;
export const mix3 = (a, b, k) => [mix(a[0], b[0], k), mix(a[1], b[1], k), mix(a[2], b[2], k)];
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const ease = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };

export const I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
export function mul(a, b) {
  const o = new Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[r + 4] * b[c * 4 + 1] + a[r + 8] * b[c * 4 + 2] + a[r + 12] * b[c * 4 + 3];
  return o;
}
export const chain = (...m) => m.reduce(mul);
export const move = (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1];
export const size = (x, y = x, z = x) => [x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0, 0, 0, 0, 1];
export const turnX = (a) => { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]; };
export const turnY = (a) => { const c = Math.cos(a), s = Math.sin(a); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]; };
export const turnZ = (a) => { const c = Math.cos(a), s = Math.sin(a); return [c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; };
export const at = (m, p) => [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]];
const way = (m, p) => [m[0] * p[0] + m[4] * p[1] + m[8] * p[2], m[1] * p[0] + m[5] * p[1] + m[9] * p[2], m[2] * p[0] + m[6] * p[1] + m[10] * p[2]];
/** The way back from a frame that only turns and moves. */
export const undo = (m) => { const t = [m[12], m[13], m[14]], x = [m[0], m[1], m[2]], y = [m[4], m[5], m[6]], z = [m[8], m[9], m[10]]; return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, t), -dot(y, t), -dot(z, t), 1]; };
/** A limb standing on `from` with its length along `to`. `front` says which way its face looks. */
export function bone(from, to, front) {
  const y = norm(sub(to, from)), x = norm(cross(y, front)), z = cross(x, y);
  return [...x, 0, ...y, 0, ...z, 0, ...from, 1];
}
const lens = (fov, aspect, near, far) => { const f = 1 / Math.tan(fov / 2); return [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0]; };
const flat = (w, near, far) => [1 / w, 0, 0, 0, 0, 1 / w, 0, 0, 0, 0, -2 / (far - near), 0, 0, 0, -(far + near) / (far - near), 1];
const look = (eye, to) => { const z = norm(sub(eye, to)), x = norm(cross([0, 1, 0], z)), y = cross(z, x); return undo([...x, 0, ...y, 0, ...z, 0, ...eye, 1]); };

// ---------------------------------------------------------------- folding shapes
const inks = new Map();
const light = (hex) => { if (!inks.has(hex)) inks.set(hex, [1, 3, 5].map((i) => (parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2)); return inks.get(hex); };
let grain = 1;
const chance = () => ((grain = (grain * 16807) % 2147483647) / 2147483647);

export class Shape {
  constructor() { this.data = []; this.m = null; }
  in(m, fn) { const was = this.m; this.m = was ? mul(was, m) : m; fn(this); this.m = was; return this; }
  /** Any flat face, corners in order. `out` is a point inside the body, so the face can tell which way is outside. */
  face(points, colour, { out, glow = 0, plain, uv } = {}) {
    let p = points, n = cross(sub(p[1], p[0]), sub(p[2], p[0]));
    if (long(n) < 1e-9 && p[3]) n = cross(sub(p[2], p[0]), sub(p[3], p[0]));
    if (long(n) < 1e-9) return this;
    if (out && dot(n, sub(p[0], out)) < 0) n = n.map((x) => -x);
    n = norm(n);
    if (this.m) { p = p.map((x) => at(this.m, x)); n = norm(way(this.m, n)); }
    const c = colour && light(colour), k = plain ? 1 : 0.94 + chance() * 0.12;
    const put = (i) => this.data.push(...p[i], ...n, ...(uv ? [uv[i][0], uv[i][1], 0] : [c[0] * k, c[1] * k, c[2] * k]), glow);
    for (let i = 2; i < p.length; i++) { put(0); put(i - 1); put(i); }
    return this;
  }
  /** A box standing at (x, y, z), narrower at the top if asked. */
  box(x, y, z, w, tall, d, colour, { tx = 1, tz = tx, glow } = {}) {
    const c = (sx, up, sz) => [x + (sx * w * (up ? tx : 1)) / 2, y + (up ? tall : 0), z + (sz * d * (up ? tz : 1)) / 2], out = [x, y + tall / 2, z], o = { out, glow };
    const [a, b, e, f] = [c(-1, 0, -1), c(1, 0, -1), c(1, 0, 1), c(-1, 0, 1)], [g, i, j, k] = [c(-1, 1, -1), c(1, 1, -1), c(1, 1, 1), c(-1, 1, 1)];
    return this.face([a, b, e, f], colour, o).face([g, i, j, k], colour, o).face([a, b, i, g], colour, o).face([b, e, j, i], colour, o).face([e, f, k, j], colour, o).face([f, a, g, k], colour, o);
  }
  /** A tube through rings [x, y, z, half width, half depth]. Limbs, heads, pots and trees are all this. */
  tube(rings, sides, colour, { turn = 0.5, open, glow } = {}) {
    const loops = rings.map((r, i) => {
      const a = rings[Math.max(0, i - 1)], b = rings[Math.min(rings.length - 1, i + 1)], t = norm(sub(b, a)), ref = Math.abs(t[0]) > 0.85 ? [0, 0, 1] : [1, 0, 0];
      const x = norm(add(ref, t, -dot(ref, t))), y = cross(x, t);
      return Array.from({ length: sides }, (_, j) => { const q = ((j + turn) / sides) * Math.PI * 2; return add(add(r, x, Math.cos(q) * r[3]), y, Math.sin(q) * (r[4] ?? r[3])); });
    });
    const pick = (i, j) => (typeof colour === "function" ? colour(i, j) : colour);
    for (let i = 1; i < loops.length; i++) for (let j = 0; j < sides; j++) {
      const k = (j + 1) % sides, out = mix3(rings[i - 1], rings[i], 0.5);
      this.face([loops[i - 1][j], loops[i - 1][k], loops[i][k], loops[i][j]], pick(i, j), { out, glow });
    }
    if (!open) { this.face(loops[0], pick(1, 0), { out: rings[1], glow }); this.face(loops.at(-1), pick(rings.length - 1, 0), { out: rings.at(-2), glow }); }
    return this;
  }
  ball(x, y, z, rx, ry, rz, colour, { sides = 6, rows = 4, glow } = {}) {
    return this.tube(Array.from({ length: rows + 1 }, (_, i) => { const a = (i / rows) * Math.PI, r = Math.max(0.02, Math.sin(a)); return [x, y - Math.cos(a) * ry, z, rx * r, rz * r]; }), sides, colour, { glow });
  }
  /** A ring standing upright, facing sideways: wheels. */
  wheel(x, y, z, r, thick, colour, { sides = 14, spokes, hub } = {}) {
    const p = (i, q = r) => { const a = (i / sides) * Math.PI * 2; return [x, y + Math.cos(a) * q, z + Math.sin(a) * q]; };
    for (let i = 0; i < sides; i++) this.tube([[...p(i), thick], [...p(i + 1), thick]], 4, colour, { open: true });
    if (spokes) for (let i = 0; i < sides; i += 2) this.tube([[x, y, z, 0.004], [...p(i), 0.004]], 3, spokes, { open: true });
    if (hub) this.tube([[x - thick * 1.6, y, z, r * 0.16], [x + thick * 1.6, y, z, r * 0.16]], 6, hub);
    return this;
  }
  /** A flat piece of printed paper: `area` is its place on the sheet of signs, 0 to 1. */
  sign(corners, [u0, v0, u1, v1], glow = 0) { return this.face(corners, null, { uv: [[u0, v1], [u1, v1], [u1, v0], [u0, v0]], glow }); }
}

// ---------------------------------------------------------------- drawing
const VERT = `#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec4 c;
uniform mat4 M, VP, SP; out vec3 vN, vW; out vec4 vC, vS;
void main(){ vec4 w = M*vec4(p,1.); vW = w.xyz; vN = mat3(M)*n; vC = c; vS = SP*vec4(w.xyz + normalize(vN)*.025, 1.); gl_Position = VP*w; }`;
const FRAG = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 vN, vW; in vec4 vC, vS; out vec4 o;
uniform vec3 sunWay, sunCol, sky, ground, fog, eye, tubeCol; uniform float dusk, printed, dim; uniform vec3 keep;
uniform sampler2DShadow shade; uniform sampler2D sheet;
float lit(){ vec3 q = vS.xyz/vS.w*.5+.5; if (q.x<0.||q.x>1.||q.y<0.||q.y>1.||q.z>1.) return 1.;
  float s = 0., e = 1./2048.; for (int x=-1;x<=1;x++) for (int y=-1;y<=1;y++) s += texture(shade, vec3(q.xy + vec2(x,y)*e*1.4, q.z-.0012)); return s/9.; }
vec3 lamp(vec3 at, vec3 n){ vec3 d = at-vW; float l = length(d); return tubeCol*(max(dot(n,d/l),0.)*.75+.25)/(1.+.16*l*l); }
void main(){
  vec3 n = normalize(vN), base = printed>.5 ? pow(texture(sheet, vC.xy).rgb, vec3(2.2)) : vC.rgb;
  float direct = max(dot(n,sunWay),0.)*lit();
  vec3 l = sunCol*direct + mix(ground, sky, n.y*.5+.5);
  l += lamp(vec3(-1.6,2.85,-.6),n) + lamp(vec3(1.7,2.85,.6),n);
  l *= mix(.72,1.,smoothstep(-.05,.55,vW.y));
  vec3 c = mix(base*l, base*1.35, vC.a);
  float far = length(vW-eye); c = mix(c, fog, smoothstep(9.,46.,far)*.85);
  float near = smoothstep(.95,.55,length(vW.xz-keep.xy)); c *= mix(1., mix(.3,1.,near), dim);
  c = max(mix(vec3(dot(c, vec3(.3,.59,.11))), c, 1.22), 0.); c = c*(1.+c*.12)/(1.+c*.4); o = vec4(pow(c, vec3(1./2.2)), 1.);
}`;
const SKY_V = `#version 300 es
void main(){ vec2 p = vec2(gl_VertexID==1?3.:-1., gl_VertexID==2?3.:-1.); gl_Position = vec4(p,.9999,1.); }`;
const SKY_F = `#version 300 es
precision highp float; uniform vec2 px; uniform vec3 X, Y, Z, sunWay; uniform float dusk; out vec4 o;
void main(){ vec2 p = gl_FragCoord.xy/px*2.-1.; vec3 d = normalize(X*p.x+Y*p.y+Z); float h = clamp(d.y*1.7+.06,0.,1.);
  vec3 day = mix(vec3(1.,.83,.6), vec3(.52,.74,.86), pow(h,.7)), eve = mix(vec3(.93,.52,.42), vec3(.17,.2,.42), pow(h,.5));
  float s = max(dot(d,sunWay),0.); vec3 c = mix(day, eve, dusk) + vec3(1.,.72,.35)*(pow(s,60.)*.5+pow(s,6.)*.18)*(1.-dusk*.8); o = vec4(c,1.); }`;
const DARK_V = `#version 300 es
layout(location=0) in vec3 p; uniform mat4 M, SP; void main(){ gl_Position = SP*M*vec4(p,1.); }`;

/** Opens the canvas, or returns null on a phone that cannot draw this. */
export function paper(canvas) {
  const gl = canvas.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" });
  if (!gl) return null;
  const build = (v, f) => {
    const p = gl.createProgram();
    for (const [kind, code] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) {
      const s = gl.createShader(kind);
      gl.shaderSource(s, code); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    const u = {};
    for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
    return { p, u };
  };
  const main = build(VERT, FRAG), sky = build(SKY_V, SKY_F), dark = build(DARK_V, `#version 300 es\nprecision lowp float; void main(){}`), empty = gl.createVertexArray();
  const map = gl.createTexture(), frame = gl.createFramebuffer(), S = 2048;
  gl.bindTexture(gl.TEXTURE_2D, map);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, S, S);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, map, 0);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  const sheet = gl.createTexture();
  gl.enable(gl.DEPTH_TEST);

  let view = I, shot = I, sharp = 1, slow = 0, seen = 0, was = 0, before = 0, settled = false;
  return {
    /** Sends a shape to the graphics card. Shadowless things (the ceiling) do not block the sun. */
    keep(shape, { shadow = true, printed = false } = {}) {
      const vao = gl.createVertexArray(), buf = gl.createBuffer();
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(shape.data), gl.STATIC_DRAW);
      [[0, 3, 0], [1, 3, 12], [2, 4, 24]].forEach(([i, n, off]) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 40, off); });
      gl.bindVertexArray(null);
      return { vao, n: shape.data.length / 10, shadow, printed };
    },
    print(picture) {
      gl.bindTexture(gl.TEXTURE_2D, sheet);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, picture);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    },
    /** `things` is [[kept shape, where it stands], …]. `cam` is { eye, x, y, z, fov } with z pointing forward. */
    draw(things, cam, { dusk = 0, dim = 0, keep = [0, 0] } = {}) {
      // A phone that cannot keep up gets a slightly softer picture instead of a jerky one.
      const t0 = performance.now(), took = t0 - was; was = t0;
      if (took < 400) { seen++; slow += took; }
      if (seen === 30 && !settled) {
        const each = slow / seen;
        if (before && each > before * 0.9) { sharp /= 0.8; settled = true; } // it was not the drawing that was slow
        else if (each > 24 && sharp > 0.45) { before = each; sharp *= 0.8; } else settled = each <= 24 && !!before;
      }
      if (seen === 30) seen = slow = 0;
      const area = canvas.clientWidth * canvas.clientHeight, dpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt(2.3e6 / Math.max(1, area))) * sharp, w = Math.round(canvas.clientWidth * dpr), t = Math.round(canvas.clientHeight * dpr);
      if (!w || !t) return;
      if (canvas.width !== w || canvas.height !== t) { canvas.width = w; canvas.height = t; }
      const sun = norm([-0.78, mix(0.62, 0.3, dusk), 0.55]), aim = [0, 0.6, -0.6];
      shot = mul(flat(6.2, 0.5, 26), look(add(aim, sun, 12), aim));
      view = mul(lens(cam.fov, w / t, 0.06, 120), undo([...cam.x, 0, ...cam.y, 0, ...cam.z.map((v) => -v), 0, ...cam.eye, 1]));

      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      gl.viewport(0, 0, S, S);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.useProgram(dark.p);
      gl.uniformMatrix4fv(dark.u.SP, false, shot);
      for (const [k, m] of things) if (k.shadow) { gl.uniformMatrix4fv(dark.u.M, false, m); gl.bindVertexArray(k.vao); gl.drawArrays(gl.TRIANGLES, 0, k.n); }

      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, w, t);
      gl.clear(gl.DEPTH_BUFFER_BIT | gl.COLOR_BUFFER_BIT);
      const up = Math.tan(cam.fov / 2), over = (up * w) / t;
      gl.useProgram(sky.p);
      gl.uniform2f(sky.u.px, w, t);
      gl.uniform3fv(sky.u.X, cam.x.map((v) => v * over)); gl.uniform3fv(sky.u.Y, cam.y.map((v) => v * up)); gl.uniform3fv(sky.u.Z, cam.z);
      gl.uniform3fv(sky.u.sunWay, sun); gl.uniform1f(sky.u.dusk, dusk);
      gl.depthMask(false); gl.bindVertexArray(empty); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.depthMask(true);

      gl.useProgram(main.p);
      const u = main.u, v3 = (n, v) => gl.uniform3fv(u[n], v);
      gl.uniformMatrix4fv(u.VP, false, view); gl.uniformMatrix4fv(u.SP, false, shot);
      v3("sunWay", sun); v3("eye", cam.eye); v3("keep", [...keep, 0]);
      v3("sunCol", mix3([2.05, 1.5, 0.88], [0.34, 0.15, 0.12], dusk));
      v3("sky", mix3([0.6, 0.68, 0.82], [0.15, 0.16, 0.35], dusk)); v3("ground", mix3([0.62, 0.48, 0.37], [0.12, 0.09, 0.15], dusk));
      v3("fog", mix3([0.95, 0.76, 0.58], [0.24, 0.18, 0.31], dusk)); v3("tubeCol", mix3([0.1, 0.1, 0.1], [1.0, 1.02, 0.94], clamp(dusk * 1.6 - 0.55)));
      gl.uniform1f(u.dim, dim); gl.uniform1i(u.shade, 0); gl.uniform1i(u.sheet, 1);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, sheet);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, map);
      for (const [k, m] of things) { gl.uniform1f(u.printed, +k.printed); gl.uniformMatrix4fv(u.M, false, m); gl.bindVertexArray(k.vao); gl.drawArrays(gl.TRIANGLES, 0, k.n); }
      gl.bindVertexArray(null);
    },
    /** Milliseconds one frame really takes, waiting for the graphics card to finish. Only for checking. */
    cost(again) { const px = new Uint8Array(4), t0 = performance.now(); for (let i = 0; i < 20; i++) { again(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); } return (performance.now() - t0) / 20; },
    /** Where a point in the room is on the canvas: 0 to 1 across and down, and whether it is in front of the eye. */
    spot(p) {
      const w = view[3] * p[0] + view[7] * p[1] + view[11] * p[2] + view[15], q = at(view, p);
      return { x: (q[0] / w) * 0.5 + 0.5, y: 0.5 - (q[1] / w) * 0.5, front: w > 0 };
    },
    close() { gl.getExtension("WEBGL_lose_context")?.loseContext(); },
  };
}
