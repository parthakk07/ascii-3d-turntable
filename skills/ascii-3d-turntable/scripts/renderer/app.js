(() => {
  'use strict';
  // Generalized 3D ASCII / Glyph Point-Cloud Turntable Renderer (WebGL point sprites + glyph atlas)
  const RAMP = '.:-=+*#%@';
  const NOISE = '01<>/\\|[]{}*+=';
  const GLYPHS = RAMP + NOISE;
  const INTRO = 1.5;
  const CAM = 20.0;

  const params = new URLSearchParams(location.search);
  const CAPTURE = params.has('capture');
  const CLEAN = params.has('clean');
  const CLOUD_URL = params.get('cloud') || 'cloud.json';

  const main = document.getElementById('main');
  const captionEl = document.getElementById('caption');
  const gl = main.getContext('webgl', {
    alpha: true,
    antialias: false,
    premultipliedAlpha: false,
    preserveDrawingBuffer: true
  });

  function norm(v) {
    const l = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / l, v[1] / l, v[2] / l];
  }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function smooth(e0, e1, x) {
    const t = clamp((x - e0) / (e1 - e0), 0, 1);
    return t * t * (3 - 2 * t);
  }

  const KEY = norm([-0.52, -0.46, 0.72]);   // key light front-left, slightly above
  const RIM = norm([0.74, -0.24, -0.63]);   // rim light behind-right

  const VS = `
  precision highp float;
  attribute vec3 aPos;
  attribute vec3 aNor;
  attribute vec3 aCol;
  attribute vec4 aExtra;   // x: lum (or burst phase), y: part, z: delay, w: seed
  attribute float aTrail;

  uniform float uYaw, uPitch, uBob, uTime, uLoopT, uFrame, uScale, uCam, uPt, uPeriod, uLoopMode;
  uniform vec2 uView;
  uniform vec3 uKey, uRim;

  // Up to 3 spinning parts (part ids 1, 2, 3)
  uniform vec3 uHub1, uAxis1; uniform float uTurns1, uLag1;
  uniform vec3 uHub2, uAxis2; uniform float uTurns2, uLag2;
  uniform vec3 uHub3, uAxis3; uniform float uTurns3, uLag3;

  // Burst part (part id 4)
  uniform float uBurstCycle, uBurstGrav, uBurstDrag;

  varying vec3 vCol;
  varying float vA;
  varying float vGlyph;

  float h(float s, float f) { return fract(sin(s * 91.345 + f * 47.853) * 43758.5453); }

  vec3 rotAxis(vec3 v, vec3 k, float a) {
    float c = cos(a), s = sin(a);
    return v * c + cross(k, v) * s + k * dot(k, v) * (1.0 - c);
  }

  void main() {
    vec3 pos = aPos;
    vec3 nor = aNor;
    float part = aExtra.y;
    float isBurst = 0.0;
    float burstAlpha = 1.0;
    float burstLum = aExtra.x;

    // Spin time: in loop mode use uLoopT directly so t=0 and t=PERIOD match exactly
    float spinT = mix(uTime, uLoopT, uLoopMode);
    float tau = 6.28318530718;

    if (part > 0.5 && part < 1.5) {
      float a = tau * uTurns1 * (spinT / uPeriod) - aTrail * uLag1;
      pos = uHub1 + rotAxis(pos - uHub1, uAxis1, a);
      nor = rotAxis(nor, uAxis1, a);
    } else if (part > 1.5 && part < 2.5) {
      float a = tau * uTurns2 * (spinT / uPeriod) - aTrail * uLag2;
      pos = uHub2 + rotAxis(pos - uHub2, uAxis2, a);
      nor = rotAxis(nor, uAxis2, a);
    } else if (part > 2.5 && part < 3.5) {
      float a = tau * uTurns3 * (spinT / uPeriod) - aTrail * uLag3;
      pos = uHub3 + rotAxis(pos - uHub3, uAxis3, a);
      nor = rotAxis(nor, uAxis3, a);
    } else if (part > 3.5 && part < 4.5) {
      isBurst = 1.0;
      float phase = aExtra.x;
      float u = fract(spinT / uBurstCycle + phase);
      float ageB = u - aTrail * 0.048;
      if (ageB <= 0.005 || ageB >= 0.72) {
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        gl_PointSize = 0.0;
        vA = 0.0;
        return;
      }
      float tPhys = ageB * uBurstCycle;
      float dragTerm = (1.0 - exp(-uBurstDrag * tPhys)) / max(uBurstDrag, 0.001);
      vec3 vel = aNor; // unnormalized initial velocity stored in aNor
      vec3 disp = vel * dragTerm;
      disp.y += 0.5 * uBurstGrav * tPhys * tPhys; // +y is down
      pos = aPos + disp;
      nor = vec3(0.0, 0.0, 1.0);

      float fadeIn = smoothstep(0.005, 0.05, ageB);
      float fadeOut = 1.0 - smoothstep(0.28, 0.72, ageB);
      float trailFade = 1.0 - 0.78 * aTrail;
      burstAlpha = fadeIn * fadeOut * trailFade;
      burstLum = clamp((1.0 - ageB * 1.15) * (1.0 - 0.55 * aTrail), 0.12, 1.0);
    }

    // Turntable yaw + camera pitch
    float cy = cos(uYaw), sy = sin(uYaw), cp = cos(uPitch), sp = sin(uPitch);
    vec3 n1 = vec3(nor.x * cy + nor.z * sy, nor.y, -nor.x * sy + nor.z * cy);
    vec3 n  = vec3(n1.x, n1.y * cp - n1.z * sp, n1.y * sp + n1.z * cp);
    vec3 p1 = vec3(pos.x * cy + pos.z * sy, pos.y, -pos.x * sy + pos.z * cy);
    vec3 p  = vec3(p1.x, p1.y * cp - p1.z * sp, p1.y * sp + p1.z * cp);

    vec3 v = normalize(vec3(-p.x, -p.y, uCam - p.z));
    float facing = dot(n, v);
    if (part > 0.5 && facing < 0.0) { n = -n; facing = -facing; } // animated sub-parts are two-sided
    if (isBurst > 0.5) { facing = 1.0; }

    float age = mix(uTime - aExtra.z, 10.0, uLoopMode);
    if (facing < 0.02 || age <= 0.0) {
      gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
      gl_PointSize = 0.0;
      vA = 0.0;
      return;
    }

    float k = uCam / (uCam - p.z);
    vec2 s = vec2(p.x * k * uScale, (p.y * k + uBob) * uScale);
    gl_Position = vec4(s.x / (uView.x * 0.5), -s.y / (uView.y * 0.5), 1.0 - (p.z + 6.0) / 12.0, 1.0);
    gl_PointSize = uPt * (isBurst > 0.5 ? (0.85 + 0.35 * (1.0 - aTrail)) : 1.0);

    float appear = clamp(age / 0.35, 0.0, 1.0);
    float hf = h(aExtra.w, uFrame);

    if (isBurst > 0.5) {
      float twinkle = (hf < 0.08 ? 0.55 : 1.0);
      vCol = clamp(aCol * (0.65 + 0.55 * burstLum), 0.0, 1.0);
      vA = appear * burstAlpha * twinkle;
      // Crisp spark characters: @ # * + = - : .
      vGlyph = floor(clamp(burstLum, 0.0, 1.0) * 8.0 + 0.5);
    } else {
      float key = max(0.0, dot(n, uKey));
      float rim = max(0.0, dot(n, uRim)) * pow(1.0 - facing, 2.0);
      vec3 hv = normalize(uKey + vec3(0.0, 0.0, 1.0));
      float spec = pow(max(0.0, dot(n, hv)), 28.0) * 0.38;
      float shade = 0.46 + 0.88 * key + 1.25 * rim;
      float fade = 1.0 - 0.72 * aTrail;
      vec3 c = (aCol * shade + spec) * fade;
      float a = appear * (hf < 0.010 ? 0.38 : 1.0) * (aTrail > 0.0 ? (1.0 - 0.55 * aTrail) : 1.0);
      float cl = clamp((aExtra.x * shade + spec) * 1.18 * fade, 0.0, 1.0);
      float gi = floor(pow(cl, 0.78) * 8.0 + 0.5);
      if (appear < 1.0) gi = 9.0 + floor(h(aExtra.w, floor(uFrame / 2.0)) * 13.99);
      else if (hf > 0.996) gi = 9.0 + floor(fract(aExtra.w * 7.0) * 13.99);
      vCol = clamp(c, 0.0, 1.0);
      vA = a;
      vGlyph = gi;
    }
  }`;

  const FS = `
  precision mediump float;
  uniform sampler2D uAtlas;
  uniform float uGlyphs, uAspect;
  varying vec3 vCol;
  varying float vA;
  varying float vGlyph;
  void main() {
    vec2 pc = gl_PointCoord;
    float u = (pc.x - 0.5) / uAspect + 0.5;
    if (u < 0.0 || u > 1.0) discard;
    float t = texture2D(uAtlas, vec2((vGlyph + u) / uGlyphs, pc.y)).a;
    t = clamp(t * 1.42, 0.0, 1.0);
    float a = t * vA;
    if (a < 0.08) discard;
    gl_FragColor = vec4(vCol, a);
  }`;

  function compileShader(type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }

  const prog = gl.createProgram();
  gl.attachShader(prog, compileShader(gl.VERTEX_SHADER, VS));
  gl.attachShader(prog, compileShader(gl.FRAGMENT_SHADER, FS));
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  gl.useProgram(prog);

  const U = {};
  for (const name of [
    'uYaw', 'uPitch', 'uBob', 'uTime', 'uLoopT', 'uFrame', 'uScale', 'uCam', 'uPt', 'uPeriod', 'uLoopMode',
    'uView', 'uKey', 'uRim', 'uAtlas', 'uGlyphs', 'uAspect',
    'uHub1', 'uAxis1', 'uTurns1', 'uLag1',
    'uHub2', 'uAxis2', 'uTurns2', 'uLag2',
    'uHub3', 'uAxis3', 'uTurns3', 'uLag3',
    'uBurstCycle', 'uBurstGrav', 'uBurstDrag'
  ]) U[name] = gl.getUniformLocation(prog, name);

  const tex = gl.createTexture();
  const maxPt = gl.getParameter(gl.ALIASED_POINT_SIZE_RANGE)[1];

  let meta = null, N = 0;
  let PERIOD = 9.0;
  let PITCH = -0.14;
  let W = 0, H = 0, DPR = 1, scale = 1, cellH = 8, ptSize = 10, aspect = 0.62;
  let partCfg = {};

  function buildAtlas(fsPx) {
    const cw = Math.ceil(fsPx * 0.62), chh = Math.ceil(fsPx * 1.0);
    const c = document.createElement('canvas');
    c.width = cw * GLYPHS.length;
    c.height = chh;
    const ctx = c.getContext('2d');
    ctx.font = `700 ${fsPx}px "Geist Mono", "DejaVu Sans Mono", "Menlo", "Consolas", ui-monospace, monospace`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#fff';
    for (let i = 0; i < GLYPHS.length; i++) {
      ctx.fillText(GLYPHS[i], i * cw + cw / 2, chh / 2 + fsPx * 0.04);
    }
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    aspect = cw / chh;
    ptSize = Math.min(chh, maxPt);
  }

  function resize() {
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth;
    H = window.innerHeight;
    main.width = Math.round(W * DPR);
    main.height = Math.round(H * DPR);
    gl.viewport(0, 0, main.width, main.height);
    if (!meta) return;
    const bw = (meta.bounds && meta.bounds.w) || 8.4;
    const bh = (meta.bounds && meta.bounds.h) || 4.4;
    scale = Math.min((W * 0.86) / bw, (H * 0.80) / bh);
    cellH = meta.cell * scale;
    buildAtlas(Math.max(5, cellH * 1.18) * DPR);
  }

  function load(data) {
    meta = data.meta;
    PERIOD = clamp(parseFloat(params.get('speed')) || meta.period || 9.0, 2, 60);
    PITCH = typeof meta.pitch === 'number' ? meta.pitch : -0.14;
    if (meta.bg) {
      document.documentElement.style.background = meta.bg;
      document.body.style.background = meta.bg;
    }
    if (meta.title) document.title = meta.title;
    if (captionEl) {
      captionEl.textContent = (!CLEAN && meta.caption) ? meta.caption : '';
    }

    partCfg = {};
    for (const p of (meta.parts || [])) partCfg[p.id] = p;

    const P = data.p;
    N = P.length;
    const lift = (c) => Math.min(1.1, Math.pow(c / 255, 0.78) * 1.24);
    const STR = 14;
    const buf = new Float32Array(N * STR);
    let maxd = 0.001;
    for (const p of P) maxd = Math.max(maxd, Math.hypot(p[0], p[1]));
    const hash = (i) => {
      let n = (i * 2654435761) >>> 0;
      n ^= n >>> 15;
      n = Math.imul(n, 0x2c1b3c6d) >>> 0;
      n ^= n >>> 12;
      return (n >>> 0) / 4294967296;
    };
    for (let i = 0; i < N; i++) {
      const p = P[i], o = i * STR;
      buf[o] = p[0]; buf[o + 1] = p[1]; buf[o + 2] = p[2];
      buf[o + 3] = p[6]; buf[o + 4] = p[7]; buf[o + 5] = p[8];
      buf[o + 6] = lift(p[3]); buf[o + 7] = lift(p[4]); buf[o + 8] = lift(p[5]);
      buf[o + 9] = p[11];
      buf[o + 10] = p[9];
      buf[o + 11] = (Math.hypot(p[0], p[1]) / maxd) * (INTRO - 0.4) + hash(i) * 0.14;
      buf[o + 12] = hash(i + 7777);
      buf[o + 13] = p[10];
    }
    const vb = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, vb);
    gl.bufferData(gl.ARRAY_BUFFER, buf, gl.STATIC_DRAW);
    const at = (name, size, off) => {
      const l = gl.getAttribLocation(prog, name);
      gl.enableVertexAttribArray(l);
      gl.vertexAttribPointer(l, size, gl.FLOAT, false, STR * 4, off * 4);
    };
    at('aPos', 3, 0); at('aNor', 3, 3); at('aCol', 3, 6); at('aExtra', 4, 9); at('aTrail', 1, 13);
    resize();
  }

  let angBase = 0, sBase = 0;
  function spinEff(s) { return s < 0.8 ? (s * s) / 1.6 : s - 0.4; }
  function yawAtS(se) { return -(angBase + (2 * Math.PI) * (se - sBase) / PERIOD); }

  function poseInteractive(t) {
    const s = Math.max(0, t - INTRO);
    const ramp = smooth(INTRO - 0.4, INTRO + 0.6, t);
    return {
      yaw: yawAtS(spinEff(s)),
      pitch: PITCH,
      bob: 0.014 * Math.sin(2 * Math.PI * s / (PERIOD / 3.0)) * ramp
    };
  }

  function bindPartUniforms() {
    const setSpin = (id, hubU, axisU, turnsU, lagU) => {
      const c = partCfg[id] || {};
      gl.uniform3fv(hubU, c.hub || [0, 0, 0]);
      gl.uniform3fv(axisU, c.axis || [0, 1, 0]);
      gl.uniform1f(turnsU, c.turns || 0);
      gl.uniform1f(lagU, c.trailLag || 0.3);
    };
    setSpin(1, U.uHub1, U.uAxis1, U.uTurns1, U.uLag1);
    setSpin(2, U.uHub2, U.uAxis2, U.uTurns2, U.uLag2);
    setSpin(3, U.uHub3, U.uAxis3, U.uTurns3, U.uLag3);

    const b = partCfg[4] || {};
    gl.uniform1f(U.uBurstCycle, b.cycle || 4.5);
    gl.uniform1f(U.uBurstGrav, b.gravity || 0.48);
    gl.uniform1f(U.uBurstDrag, b.drag || 1.45);
  }

  function drawFrame(t, loopMode) {
    if (!meta) return;
    let yaw, pitch, bob, frame, loopT;
    if (loopMode) {
      loopT = ((t % PERIOD) + PERIOD) % PERIOD;
      yaw = -2 * Math.PI * (loopT / PERIOD);
      pitch = PITCH;
      bob = 0.014 * Math.sin(2 * Math.PI * 3.0 * (loopT / PERIOD));
      frame = Math.floor(loopT * 30.0) % Math.max(1, Math.round(PERIOD * 30.0));
    } else {
      const p = poseInteractive(t);
      yaw = p.yaw; pitch = p.pitch; bob = p.bob;
      loopT = t;
      frame = Math.floor(t * 30.0);
    }

    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

    gl.uniform1f(U.uYaw, yaw);
    gl.uniform1f(U.uPitch, pitch);
    gl.uniform1f(U.uBob, bob);
    gl.uniform1f(U.uTime, t);
    gl.uniform1f(U.uLoopT, loopT);
    gl.uniform1f(U.uFrame, frame);
    gl.uniform1f(U.uScale, scale * DPR);
    gl.uniform1f(U.uCam, CAM);
    gl.uniform1f(U.uPt, ptSize);
    gl.uniform1f(U.uPeriod, PERIOD);
    gl.uniform1f(U.uLoopMode, loopMode ? 1.0 : 0.0);
    gl.uniform2f(U.uView, main.width, main.height);
    gl.uniform3fv(U.uKey, KEY);
    gl.uniform3fv(U.uRim, RIM);
    gl.uniform1i(U.uAtlas, 0);
    gl.uniform1f(U.uGlyphs, GLYPHS.length);
    gl.uniform1f(U.uAspect, aspect);
    bindPartUniforms();

    gl.drawArrays(gl.POINTS, 0, N);
  }

  let start = performance.now(), paused = false, pausedAt = 0;
  const now = () => (paused ? pausedAt : (performance.now() - start) / 1000);
  function loop() { drawFrame(now(), false); requestAnimationFrame(loop); }

  window.addEventListener('keydown', (e) => {
    if (e.code === 'KeyR') { start = performance.now(); angBase = 0; sBase = 0; if (paused) pausedAt = 0; }
    else if (e.code === 'Space') {
      e.preventDefault();
      if (paused) { start = performance.now() - pausedAt * 1000; paused = false; }
      else { pausedAt = now(); paused = true; }
    } else if (e.code === 'ArrowUp' || e.code === 'ArrowDown') {
      e.preventDefault();
      const se = spinEff(Math.max(0, now() - INTRO));
      angBase += (2 * Math.PI) * (se - sBase) / PERIOD;
      sBase = se;
      PERIOD = clamp(PERIOD * (e.code === 'ArrowUp' ? 0.8 : 1.25), 2, 60);
    }
  });
  window.addEventListener('resize', resize);

  window.renderAt = (t) => drawFrame(t, false);
  window.renderLoopAt = (t) => drawFrame(t, true);
  window.INTRO = INTRO;
  window.getPeriod = () => PERIOD;

  resize();
  Promise.all([
    fetch(CLOUD_URL).then((r) => r.json()),
    (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve()
  ]).then(([d]) => {
    load(d);
    window.__ready = true;
    if (!CAPTURE) { start = performance.now(); loop(); }
  });
})();
