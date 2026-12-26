/* One set of points, five forms: plant, molecule, network, ranking, capsule.
   959 larger points plus fine dust, morphing with scroll. */
(() => {
  const root = document.documentElement;
  root.classList.add('js');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const all = s => [...document.querySelectorAll(s)];
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
  const mix = (a, b, t) => a + (b - a) * t;
  const TAU = Math.PI * 2;

  // ── Page furniture ─────────────────────────────────────────
  const nav = document.getElementById('nav'), menu = document.querySelector('.menu');
  const setMenu = open => {
    nav.classList.toggle('open', open);
    menu.setAttribute('aria-expanded', String(open));
    menu.textContent = open ? 'Close' : 'Menu';
  };
  menu.addEventListener('click', () => setMenu(!nav.classList.contains('open')));
  all('.links a').forEach(a => a.addEventListener('click', () => setMenu(false)));
  addEventListener('keydown', e => { if (e.key === 'Escape') setMenu(false); });

  if (!still) {
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) e.target.play().catch(() => {}); else e.target.pause();
    }), { rootMargin: '150px' });
    all('video').forEach(v => { io.observe(v); });
  }
  if (fine && !still) all('.panel').forEach(p => p.addEventListener('pointermove', e => {
    const r = p.getBoundingClientRect();
    p.style.setProperty('--mx', e.clientX - r.left + 'px');
    p.style.setProperty('--my', e.clientY - r.top + 'px');
  }));
  const seen = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add('in'); seen.unobserve(e.target); }
  }), { threshold: .08 });
  all('.about > *, .field, .ing-tabs, .ing, .always, .story, .research > *, .pubs, .roles > li, .side, .skillset, .helps li').forEach(e => { e.classList.add('reveal'); seen.observe(e); });

  // A menu click shows its whole section at once, with every image already there.
  const reveal = s => s && s.querySelectorAll('.reveal').forEach(e => e.classList.add('in'));
  all('a[href^="#"]').forEach(a => a.addEventListener('click', () => reveal(document.querySelector(a.hash))));
  if (location.hash.length > 1) reveal(document.getElementById(location.hash.slice(1)));
  addEventListener('load', () => all('img[loading=lazy]').forEach(i => { i.loading = 'eager'; }));

  // Ingredient types: one open at a time; arrow keys move between them.
  const tabs = all('.ing-tabs [role=tab]'), panels = all('.ing');
  const open = (i, focus) => {
    tabs.forEach((t, k) => { t.setAttribute('aria-selected', String(k === i)); t.tabIndex = k === i ? 0 : -1; });
    panels.forEach((p, k) => { p.hidden = k !== i; if (k === i) p.classList.add('in'); });
    if (focus) tabs[i].focus();
  };
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => open(i));
    t.addEventListener('keydown', e => {
      const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (to !== undefined) { e.preventDefault(); open((to + tabs.length) % tabs.length, true); }
    });
  });
  if (tabs.length) open(0);

  // ── Particles ──────────────────────────────────────────────
  const canvas = document.getElementById('organism'), story = document.getElementById('how');
  const acts = all('.act'), contact = document.getElementById('contact'), backdrop = document.querySelector('.backdrop');
  const gl = canvas.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true });
  const small = () => innerWidth <= 960;
  const N = 959, M = small() ? 1500 : 3000, T = N + M;
  let seed = 20261;
  const R = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const G = () => Math.sqrt(-2 * Math.log(R() + 1e-9)) * Math.cos(TAU * R());

  // Per point: size, tone, morph delay and scatter direction.
  const SZ = new Float32Array(T), TONE = new Float32Array(T), DEL = new Float32Array(T), NX = new Float32Array(T), NY = new Float32Array(T), NZ = new Float32Array(T);
  for (let i = 0; i < T; i++) {
    SZ[i] = i < 20 ? 1.9 : i < N ? .55 + .5 * R() : .3; TONE[i] = i < N ? R() : .1;
    DEL[i] = R() * .4; NX[i] = G(); NY[i] = G(); NZ[i] = G();
  }

  const shape = (cells = 1, dust = 1, even = 0) => ({ p: new Float32Array(T * 3), hot: new Float32Array(T), cells, dust, even });
  const put = (s, i, x, y, z, hot = 0) => { s.p[i * 3] = x; s.p[i * 3 + 1] = y; s.p[i * 3 + 2] = z; s.hot[i] = hot; };

  // Botanical: an arching stem of veined leaves with berries at the tip.
  const sprig = shape(.8, .85), still3 = new Float32Array(T * 3);
  const stem = t => [.34 * Math.sin(t * 2.1) - .2, -1.12 + 2.1 * t, .12 * Math.sin(t * 3)];
  const LEAVES = 11, leaves = [...Array(LEAVES)].map((_, i) => {
    const t = .14 + .7 * i / (LEAVES - 1), side = i % 2 ? 1 : -1, lift = .42 + .6 * t, turn = (i * 2.4) % 1.5 - .75;
    const d = [side * Math.cos(lift) * Math.cos(turn), Math.sin(lift), Math.cos(lift) * Math.sin(turn)];
    return { at: stem(t), d, len: .86 * (1 - .55 * t) * (i < 2 ? .8 : 1), side, twist: .35 * Math.sin(i * 1.7) };
  });
  const onLeaf = (l, a, v) => {
    const half = l.len * .215 * Math.pow(Math.sin(Math.PI * Math.pow(clamp(a), .72)), 1.2) * v, n = Math.hypot(l.d[0], l.d[1]);
    const x = -l.d[1] / n, y = l.d[0] / n, k = l.len * a;
    return [l.at[0] + l.d[0] * k + x * half * Math.cos(l.twist), l.at[1] + l.d[1] * k + y * half * Math.cos(l.twist) - .2 * l.len * a * a, l.at[2] + l.d[2] * k + half * Math.sin(l.twist) + .25 * Math.abs(half)];
  };
  // Berries sit on short stalks around the top of the stem.
  const berry = k => { const a = k * 2.4, h = k / 19, c = stem(.86 + .14 * h), w = .15 * (1 - .75 * h); return [c, [c[0] + w * Math.cos(a), c[1] + .07 + .02 * Math.sin(k), c[2] + w * Math.sin(a)]]; };
  const pick = () => leaves[Math.floor(R() * LEAVES)];
  for (let i = 0; i < T; i++) {
    let v, hot = 0; const z = R();
    if (i < 20) { v = berry(i)[1]; hot = 1; }
    else if (i >= N && z > .95) { const [c, b] = berry(Math.floor(R() * 20)), q = R(); v = c.map((x, m) => mix(x, b[m], q)); }
    else if (i < N ? z < .16 : z < .1) { const c = stem(R()); v = [c[0] + .006 * G(), c[1], c[2] + .006 * G()]; }
    else {
      const l = pick(), e = i < N ? .3 : .42, side = R() < .5 ? -1 : 1;
      if (z < .1 + e) v = onLeaf(l, (i * .618034) % 1, side);                                                            // edge
      else if (z < .22 + e) v = onLeaf(l, R(), 0);                                                         // midrib
      else if (z < .46 + e) { const q = R(); v = onLeaf(l, .1 + .62 * Math.floor(R() * 7) / 6 + .14 * q, side * q); } // veins
      else v = onLeaf(l, R(), R() * 2 - 1);                                                                // blade
    }
    still3.set(v, i * 3); put(sprig, i, v[0], v[1], v[2], hot);
  }
  function breeze(t) {
    for (let i = 0; i < T; i++) {
      const o = i * 3, y = still3[o + 1] + 1.12, b = y * y * .012;
      sprig.p[o] = still3[o] + b * Math.sin(t * 1.3 + y * .7) + .006 * Math.sin(t * 1.7 + still3[o] * 7);
      sprig.p[o + 2] = still3[o + 2] + b * Math.cos(t * .6 + y);
    }
  }

  // Network: cells gather into hubs, fine points draw the links between them.
  const net = shape(), hubs = [];
  for (let tries = 0; hubs.length < 46 && tries < 4000; tries++) {
    const h = { x: (R() * 2 - 1) * 1.05, y: (R() * 2 - 1) * .82, z: (R() * 2 - 1) * .5 };
    if (h.x * h.x / 1.1 + h.y * h.y / .68 + h.z * h.z / .26 < 1 && hubs.every(o => Math.hypot(o.x - h.x, o.y - h.y, o.z - h.z) > .23)) hubs.push(h);
  }
  const links = [];
  hubs.forEach((h, i) => hubs.map((o, j) => [Math.hypot(o.x - h.x, o.y - h.y, o.z - h.z), j]).filter(d => d[1] !== i).sort((a, b) => a[0] - b[0]).slice(0, 3).forEach(d => {
    if (!links.some(l => l[0] === d[1] && l[1] === i)) links.push([i, d[1], 0]);
  }));
  // Trace one signal across the network, always stepping rightward.
  let at = hubs.reduce((b, h, i) => h.x < hubs[b].x ? i : b, 0);
  const route = new Set([at]);
  for (let k = 0; k < 14; k++) {
    const next = links.map(l => l[0] === at ? [l, l[1]] : l[1] === at ? [l, l[0]] : null).filter(x => x && !route.has(x[1])).sort((a, b) => hubs[b[1]].x - hubs[a[1]].x)[0];
    if (!next) break;
    next[0][2] = 1; at = next[1]; route.add(at);
  }
  for (let i = 0; i < N; i++) {
    const k = i < hubs.length ? i : Math.floor(Math.pow(R(), 1.5) * hubs.length), h = hubs[k], r = i < hubs.length ? 0 : .02 + .062 * Math.abs(G());
    const a = TAU * R(), b = Math.acos(2 * R() - 1);
    put(net, i, h.x + r * Math.sin(b) * Math.cos(a), h.y + r * Math.sin(b) * Math.sin(a), h.z + r * Math.cos(b), route.has(k) ? 1 : 0);
  }
  const hotLinks = links.filter(l => l[2]);
  for (let i = N; i < T; i++) {
    const l = hotLinks.length && R() < .28 ? hotLinks[Math.floor(R() * hotLinks.length)] : links[Math.floor(R() * links.length)], t = R(), a = hubs[l[0]], b = hubs[l[1]];
    put(net, i, mix(a.x, b.x, t) + .003 * G(), mix(a.y, b.y, t) + .003 * G(), mix(a.z, b.z, t), l[2]);
  }

  // Ranking: candidates side by side, the strongest one lit.
  const rank = shape(1, 1, 1), COLS = 12, W3 = 3, heights = [...Array(COLS)].map((_, i) => 9 + 27 * Math.pow(i / (COLS - 1), 1.7) + (i === COLS - 1 ? 7 : 0));
  const total = heights.reduce((a, b) => a + b, 0), slots = [];
  heights.forEach((h, c) => { const count = Math.round(h / total * N); for (let k = 0; k < count; k++) slots.push([c, k]); });
  while (slots.length < N) slots.push([COLS - 1, slots.filter(s => s[0] === COLS - 1).length]);
  for (let i = N - 1; i > 0; i--) { const j = Math.floor(R() * (i + 1)); [slots[i], slots[j]] = [slots[j], slots[i]]; }
  for (let i = 0; i < N; i++) {
    const [c, k] = slots[i];
    put(rank, i, (c - (COLS - 1) / 2) * .19 + (k % W3 - 1) * .047, -.78 + Math.floor(k / W3) * .0335, (R() - .5) * .05, c === COLS - 1 ? 1 : 0);
  }
  for (let i = N; i < T; i++) put(rank, i, (R() * 2 - 1) * 1.2, -.84 - .012 * R(), (R() - .5) * .5);

  // Capsule: two halves with a seam, filled with beads.
  const cap = shape(), CR = .36, CL = .5;
  const onCapsule = r => {
    const area = CL * 2 / (CL * 2 + 2 * CR), a = TAU * R();
    if (R() < area) return [(R() * 2 - 1) * CL, r * Math.cos(a), r * Math.sin(a)];
    const z = R(), k = Math.sqrt(1 - z * z), side = R() < .5 ? -1 : 1;
    return [side * (CL + r * z), r * k * Math.cos(a), r * k * Math.sin(a)];
  };
  for (let i = 0; i < N; i++) { const q = i % 3 ? CR : CR * .8 * Math.cbrt(R()), v = onCapsule(q); put(cap, i, v[0], v[1], v[2], v[0] > 0 ? 1 : 0); }
  for (let i = N; i < T; i++) {
    if (i % 5 === 0) { const a = TAU * R(); put(cap, i, .004 * G(), CR * 1.03 * Math.cos(a), CR * 1.03 * Math.sin(a), 1); }
    else { const v = onCapsule(CR * 1.01); put(cap, i, v[0], v[1], v[2], v[0] > 0 ? 1 : 0); }
  }

  // Molecule: thymol, from thyme. Balls for atoms, fine points for bonds, oxygens lit.
  const mol = shape(.85, .9), atoms = [], bonds = [];
  const polar = (x, y, d, deg) => [x + d * Math.cos(deg * Math.PI / 180), y + d * Math.sin(deg * Math.PI / 180)];
  const atom = (p, o = 0) => atoms.push([(p[0] + .1) * .4, (p[1] - .2) * .4, o]) - 1;
  const ring = (x, y) => { const v = [0, 60, 120, 180, 240, 300].map(d => atom(polar(x, y, 1, d))); v.forEach((a, k) => bonds.push([a, v[(k + 1) % 6], k % 2 ? 1 : 2])); return v; };
  const hex = ring(0, 0), out = d => polar(0, 0, 2, d), iso = atom(out(120));
  bonds.push([hex[1], atom(out(60), 1), 1], [hex[5], atom(out(300)), 1], [hex[2], iso, 1]);
  [180, 60].forEach(d => bonds.push([iso, atom(polar(...out(120), 1, d)), 1]));
  for (let i = 0; i < T; i++) {
    if (i < N) {
      const a = atoms[i % atoms.length], rad = i < atoms.length ? 0 : (a[2] ? .125 : .1) * Math.cbrt(.25 + .75 * R()), th = TAU * R(), ph = Math.acos(2 * R() - 1);
      put(mol, i, a[0] + rad * Math.sin(ph) * Math.cos(th), a[1] + rad * Math.sin(ph) * Math.sin(th), rad * Math.cos(ph), a[2]);
    } else {
      const [p, q, order] = bonds[i % bonds.length], a = atoms[p], b = atoms[q], t = .2 + .6 * R(), off = order === 2 ? (R() < .5 ? -.02 : .02) : 0, l = Math.hypot(b[0] - a[0], b[1] - a[1]), th = TAU * R();
      put(mol, i, mix(a[0], b[0], t) - (b[1] - a[1]) / l * off + .006 * Math.cos(th), mix(a[1], b[1], t) + (b[0] - a[0]) / l * off, .006 * Math.sin(th), (a[2] || b[2]) && t > .5 ? 1 : 0);
    }
  }

  // Camera for each act: scale, x (share of width), y, turn, tilt, roll.
  const wide = [[.72, .53, -.06, .3, -.06, -.16], [.76, .45, -.02, -.35, .3, .35], [.92, .42, -.04, .3, .1, 0], [.64, -.47, -.02, .12, .05, 0], [1.05, .42, 0, .5, .25, .45]];
  const tall = [[.235, .02, .55, .3, -.06, -.16], [.35, 0, .44, -.3, .3, .5], [.36, 0, .47, .3, .1, 0], [.31, 0, .46, .12, .05, 0], [.46, 0, .48, .5, .25, .45]];
  // Unseen, scattered dots wait below the first screen and gather as the story scrolls in. The plant ends up in About.
  const mist = shape(0, 0), slot = document.querySelector('.dots-slot'), endSlot = document.querySelector('.end-slot');
  for (let i = 0; i < T; i++) put(mist, i, mol.p[i * 3] + NX[i] * .35, mol.p[i * 3 + 1] + NY[i] * .35, NZ[i] * .3);
  const shapes = [mist, mol, net, rank, cap, sprig];
  // Camera that places a shape over an element, wherever it is on screen now.
  const over = (el, k, turn) => { const r = el.getBoundingClientRect(); return [k * r.height / H, (r.left + r.width / 2) / W * 2 - 1, 1 - (r.top + r.height / 2) / H * 2, ...turn]; };

  let prog, buf, loc = {}, H = 0, W = 0, dpr = 1, ready = false;
  const data = new Float32Array(T * 6);
  const VS = 'attribute vec3 p;attribute vec3 k;uniform vec3 rot;uniform vec4 cam;uniform vec4 mouse;uniform float px;varying vec3 vC;varying float vB,vS;' +
    'void main(){vec3 q=p;float c=cos(rot.x),s=sin(rot.x);q.xz=mat2(c,-s,s,c)*q.xz;c=cos(rot.y);s=sin(rot.y);q.yz=mat2(c,s,-s,c)*q.yz;c=cos(rot.z);s=sin(rot.z);q.xy=mat2(c,s,-s,c)*q.xy;' +
    'float z=q.z*cam.x;float w=1./(1.-z*.28);vec2 v=q.xy*cam.x*w+cam.yz;vec2 d=v-mouse.xy;float m=exp(-dot(d,d)*26.)*mouse.z;v+=normalize(d+1e-4)*m*.055;' +
    'vB=clamp(abs(z)*.8-.12,0.,1.);float hot=clamp(k.z+m*.8,0.,1.);' +
    'vC=mix(mix(vec3(.33,.30,.66),vec3(.17,.14,.42),k.y),vec3(.80,.10,.36),hot);' +
    'gl_Position=vec4(v.x/cam.w,v.y,0.,1.);float ps=k.x*px*w*(1.+vB)*(1.+m*.7);vS=min(1.,ps/3.);gl_PointSize=max(ps,3.);}';
  const FS = 'precision highp float;varying vec3 vC;varying float vB,vS;uniform float fade;' +
    'void main(){float d=length(gl_PointCoord-.5)*2.;if(d>1.)discard;float e=mix(mix(.4,.10,vS),.5,vB);float core=1.-smoothstep(.46-e,.46+e,d);float dim=1./(1.+2.2*vB);' +
    'float a=core*dim*mix(.62,.9,smoothstep(.2,.46,d))*vS*fade;gl_FragColor=vec4(vC*a,a);}';
  if (gl) try {
    const sh = (type, src) => { const o = gl.createShader(type); gl.shaderSource(o, src); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    const link = (vs, fs, names) => {
      const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      return [p, Object.fromEntries(names.map(u => [u, gl.getUniformLocation(p, u)]))];
    };
    [prog, loc] = link(VS, FS, ['rot', 'cam', 'mouse', 'px', 'fade']);
    buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data.byteLength, gl.DYNAMIC_DRAW);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.clearColor(0, 0, 0, 0);
    ready = true;
  } catch (e) { console.warn('Animation unavailable:', e.message); }
  if (!ready) root.classList.add('no-gl');

  const use = (p, b, attrs, stride) => {
    gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, b);
    attrs.forEach(([name, n, off]) => { const a = gl.getAttribLocation(p, name); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, n, gl.FLOAT, false, stride, off); });
  };
  function size() {
    W = innerWidth; H = innerHeight; dpr = Math.min(devicePixelRatio || 1, 1.75);
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    if (ready) gl.viewport(0, 0, canvas.width, canvas.height);
    wake();
  }

  const mouse = { x: 9, y: 9, k: 0, to: 0 };
  function pointer(e) {
    mouse.x = (e.clientX / W * 2 - 1) * (W / H); mouse.y = 1 - e.clientY / H * 2; mouse.to = 1;
  }
  addEventListener('pointermove', pointer, { passive: true });
  addEventListener('pointerdown', pointer, { passive: true });
  root.addEventListener('pointerleave', () => { mouse.to = 0; });

  // The menu shows which section is being read; sections without a menu entry count towards the one before.
  const menuLinks = all('.links a[href^="#"]:not(.only-phone)').map(a => [a, document.querySelector(a.hash)]);
  function whereAmI() {
    let on = null;
    nav.classList.toggle('past', scrollY > innerHeight * .5);
    if (contact.getBoundingClientRect().top > 160) menuLinks.forEach(([a, s]) => { const y = s.getBoundingClientRect().top; if (y <= 160 && (!on || y > on[1])) on = [a, y]; });
    menuLinks.forEach(([a]) => on && on[0] === a ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
  }
  addEventListener('scroll', whereAmI, { passive: true }); whereAmI();

  all('.copy').forEach(b => b.addEventListener('click', async () => {
    const said = b.nextElementSibling;
    try { await navigator.clipboard.writeText(b.dataset.copy); b.textContent = 'Copied'; said.textContent = 'Address copied'; }
    catch (e) { getSelection().selectAllChildren(b.previousElementSibling); b.textContent = 'Selected, now copy'; }
    setTimeout(() => { b.textContent = 'Copy address'; said.textContent = ''; }, 2200);
  }));

  // Each step plays at its own pace once reached, however slowly the page is scrolled.
  const STEP = .62, rail = all('.rail a');
  let last = 0, running = false, clock = 0, from = -1, to = 0, t = 1, shown = -1;
  const goTo = step => scrollTo({ top: story.offsetTop + (story.offsetHeight - H) * (step - 1) / 3, behavior: still ? 'auto' : 'smooth' });
  rail.forEach(a => a.addEventListener('click', e => { e.preventDefault(); goTo(a.dataset.step); }));
  // Tabbing to a link in a step that isn't showing brings that step into view.
  acts.forEach((a, k) => a.addEventListener('focusin', () => { if (!a.classList.contains('on')) goTo(k + 1); }));
  function draw(ms) {
    const dt = Math.min(.1, (ms - last) / 1000 || 0); last = ms; clock += still ? 0 : dt;
    const span = story.offsetHeight - H, y = scrollY - story.offsetTop;
    const goal = y > span + H * .3 ? 5 : y < -H * .6 ? 0 : 1 + Math.round(clamp(y / span) * 3), step = Math.max(1, Math.min(goal, 4));
    // Go straight to the step reached; hurry up if the reader has already moved on.
    if (from < 0 || still) { from = to = goal; t = 1; }
    if (t >= 1 && to !== goal) { from = to; to = goal; t = 0; }
    t = Math.min(1, t + dt / STEP * (to === goal ? 1 : 2.5));
    if (goal !== shown) {
      shown = goal;
      acts.forEach((a, k) => a.classList.toggle('on', k === step - 1));
      rail.forEach(a => a.dataset.step == step ? a.setAttribute('aria-current', 'step') : a.removeAttribute('aria-current'));
    }
    const end = contact.getBoundingClientRect(), closing = smooth(H * .9, H * .4, end.top);
    const leaving = 1 - smooth(span + H * .1, span + H * .75, y);
    const atSlot = slot.getBoundingClientRect().bottom > 0, fade = atSlot ? 1 : closing * .9;
    backdrop.style.opacity = clamp(1 - leaving) * (1 - closing * .75);
    if (!still) backdrop.style.setProperty('--pan', (-(scrollY / Math.max(1, root.scrollHeight - H)) * H * .4).toFixed(1) + 'px');
    if (!ready || fade <= 0) { if (ready) gl.clear(gl.COLOR_BUFFER_BIT); return false; }

    const atEnd = !atSlot, set = small() ? tall : wide, away = (Math.min(0, y) + Math.max(0, y - span)) / H * 2;
    const cam = k => k === 5 ? over(slot, .8, [.3, -.06, -.16]) : set[Math.max(1, k)].map((v, m) => m === 2 ? v + away : v);
    if (atEnd || from === 5 || to === 5) breeze(clock);
    const A = atEnd ? sprig : shapes[from], B = atEnd ? sprig : shapes[to];
    const ca = atEnd ? over(endSlot, .8, [.3, -.06, -.16]) : cam(from), cb = atEnd ? ca : cam(to), ease = smooth(0, 1, t), c = ca.map((v, k) => mix(v, cb[k], ease));
    const same = A === B;
    for (let j = 0; j < T; j++) {
      const o = j * 6, q = j * 3; let g = 0, k = 0;
      if (!same) { g = clamp((t * 1.4 - DEL[j]) / 1); g = g * g * (3 - 2 * g); k = Math.sin(Math.PI * g) * .16; }
      data[o] = mix(A.p[q], B.p[q], g) + NX[j] * k;
      data[o + 1] = mix(A.p[q + 1], B.p[q + 1], g) + NY[j] * k;
      data[o + 2] = mix(A.p[q + 2], B.p[q + 2], g) + NZ[j] * k;
      data[o + 3] = mix(SZ[j], j < N ? .85 : SZ[j], mix(A.even, B.even, g)) * (j < N ? mix(A.cells, B.cells, g) : mix(A.dust, B.dust, g)); data[o + 4] = TONE[j];
      data[o + 5] = mix(A.hot[j], B.hot[j], g);
    }
    const asp = W / H, spin = atEnd ? 0 : ((from === 4) * (1 - ease) + (to === 4) * ease) * Math.sin(clock * .7) * .75, sway = Math.sin(clock * .55) * .16;
    const rx = c[3] + sway + spin, ry = c[4] + Math.cos(clock * .23) * .06, rz = c[5];
    mouse.k += (mouse.to - mouse.k) * Math.min(1, dt * 6);
    gl.clear(gl.COLOR_BUFFER_BIT);
    use(prog, buf, [['p', 3, 0], ['k', 3, 12]], 24); gl.bufferSubData(gl.ARRAY_BUFFER, 0, data);
    gl.uniform3f(loc.rot, rx, ry, rz);
    gl.uniform4f(loc.cam, c[0], c[1] * asp, c[2], asp);
    gl.uniform4f(loc.mouse, mouse.x, mouse.y, mouse.k, 0);
    gl.uniform1f(loc.px, H * dpr * (small() ? .0125 : .0175) * Math.pow(c[0] / .82, .55) * (small() ? 1.35 : 1));
    gl.uniform1f(loc.fade, fade);
    gl.drawArrays(gl.POINTS, 0, T);
    return !still;
  }
  function tick(ms) { running = draw(ms) && !document.hidden; if (running) requestAnimationFrame(tick); }
  function wake() { if (!running) { running = true; requestAnimationFrame(tick); } }
  addEventListener('scroll', wake, { passive: true });
  addEventListener('resize', size);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) wake(); });
  size();
})();
