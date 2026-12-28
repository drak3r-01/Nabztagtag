// The rabbit on the page: a small ray-marched scene that shows what the real one
// shows. Its belly plays the animations of the real program
// (bytecode/sources/info.mtl), its ears stand where the real ones do.

const PALETTE = [0x000000, 0xff0000, 0x00ff00, 0xffff00, 0x0000ff, 0xff00ff, 0x00ffff, 0xffffff,
  0x808080, 0xff8080, 0x80ff80, 0xffcc00, 0x8080ff, 0xff80ff, 0x80ffff, 0xff8000].map(rgb)
const AIR = ['666666666000', '066660666666666666606006000060066666666666660606066', '060066666600000060066000660666006600060000606060'].map(s => s.split(''))
// service: per value, [hundredths of a second per picture, colours left/middle/right…]
const SHOWS = {
  1: [[25, '333333333333333000000000'], [125, '030404'], [25, '444444444444444000'], [20, '000040404000004400000040004'], [40, '400000004000040000004000040000400000'], [25, '043000000000000430043000000034340']],
  2: [[7, '00b0b0b00000000000'], [14, '00b0b0b00000'], [28, '00b0b0b00000'], [28, '0b0000'], [28, 'b000b000b000'], [14, 'b000b000b000'], [7, 'b000b000b000000000']],
  3: [[100, '101101101000000000'], [100, '010101000000000'], [50, '010101000000000'], [25, '010101000000000'], [12, '010101000000000'], [8, '010101000000000'], [4, '010101010101000000']],
  6: [[70, '500050005050'], [56, '050000'], [56, '505000'], [56, '555000']],
  7: [0, 0, 0, 0, 0, 1, 1, 1, 2, 2, 2].map(i => [i ? 14 : 42, AIR[i]]),
}
const SERVICE_TIME = 15000 // how long the belly stays on one service

function rgb(n) { return [n >> 16 & 255, n >> 8 & 255, n & 255].map(v => v / 255) }
const OFF = [0, 0, 0], VIOLET = [1, 0, 1]
const still = matchMedia('(prefers-reduced-motion: reduce)')
const clamp = (v, a, b) => Math.min(b, Math.max(a, v))

/** What the lights show at time t: base, left, middle, right, nose. */
export function ambientLights(ambient = {}, unread, t) {
  const base = ambient[9] ?? 5
  const breath = .5 + .5 * Math.sin(t / 4096 * 2 * Math.PI)
  const leds = [[base >> 2 & 1, base >> 1 & 1, base & 1].map(v => v * breath), OFF, OFF, OFF, OFF]
  const on = Object.keys(SHOWS).filter(k => ambient[k] >= 0 && SHOWS[k][ambient[k]])
  if (on.length) {
    const svc = on[Math.floor(t / SERVICE_TIME) % on.length], [dur, frames] = SHOWS[svc][ambient[svc]]
    const i = Math.floor(t % SERVICE_TIME / (dur * 10)) * 3 % frames.length
    for (let k = 0; k < 3; k++) leds[1 + k] = PALETTE[parseInt(frames[i + k] ?? 0, 16)]
  }
  const beat = Math.floor(t / 256) & 7
  if (unread && (beat === 1 || unread > 1 && beat === 3)) leds[4] = VIOLET
  return leds
}

/** Reads a dance as the rabbit gets it: [{at (ms), led|ear, …}] */
export function readChor(bytes) {
  const steps = []
  let tempo = 100, at = 0
  for (let i = 4; i < bytes.length - 4;) {
    at += bytes[i++] * tempo
    const op = bytes[i++]
    if (op === 1) tempo = bytes[i++] * 10
    else if (op === 7) { steps.push({ at, led: bytes[i], rgb: [bytes[i + 1], bytes[i + 2], bytes[i + 3]].map(v => v / 255) }); i += 6 }
    else if (op === 8) { steps.push({ at, ear: bytes[i], pos: bytes[i + 1], back: bytes[i + 2] }); i += 3 }
    else if (op === 14) { steps.push({ at, led: bytes[i], rgb: [Math.random(), Math.random(), Math.random()].map(Math.round) }); i += 2 }
    else break
  }
  return steps
}

const VERTEX = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}'
const FRAGMENT = `
precision highp float;
uniform vec2 size; uniform vec3 eye, right, up, fwd, sky, ground;
uniform vec3 led[5]; uniform vec3 earL, earR; uniform float press, shut, night;
const vec3 BL=vec3(.40,.62,.80), BM=vec3(0.,.60,.90), BR=vec3(-.40,.62,.80), NOSE=vec3(0.,1.20,.62);

float cone(vec3 p,float r1,float r2,float h){
  vec2 q=vec2(length(p.xz),p.y); float b=(r1-r2)/h, a=sqrt(1.-b*b), k=dot(q,vec2(-b,a));
  if(k<0.) return length(q)-r1; if(k>a*h) return length(q-vec2(0.,h))-r2; return dot(q,vec2(a,b))-r1;
}
float smin(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float body(vec3 p){
  p.y/=1.-press*.035;
  float d=cone(p-vec3(0.,.70,0.),.88,.50,.92);
  float cut=.05-p.y;                       // flat under
  vec2 w=vec2(d,cut)+.07; return min(max(w.x,w.y),0.)+length(max(w,0.))-.07;
}
float ear(vec3 p,vec3 base,vec3 dir){
  vec3 q=p-base; float h=clamp(dot(q,dir)/1.42,0.,1.);
  float r=.085+.115*sin(3.0*pow(h,.75)+.12);
  return (length(q-dir*h*1.42)-r)*.9;
}
float ears(vec3 p){return min(ear(p,vec3(.36,1.86,0.),earL),ear(p,vec3(-.36,1.86,0.),earR));}
float map(vec3 p){return smin(body(p),ears(p),.05);}
vec3 normal(vec3 p){vec2 e=vec2(.0015,-.0015);
  return normalize(e.xyy*map(p+e.xyy)+e.yyx*map(p+e.yyx)+e.yxy*map(p+e.yxy)+e.xxx*map(p+e.xxx));}
float glow(vec3 p,vec3 c,float k){vec3 d=p-c;return exp(-dot(d,d)*k);}
vec3 lacquer(vec3 p,vec3 n,vec3 rd){
  vec3 key=normalize(vec3(-.55,.9,.75));
  float dif=clamp(dot(n,key)*.6+.4,0.,1.), top=.5+.5*n.y, rim=pow(1.-max(dot(n,-rd),0.),3.);
  float sh=1., s=.08; for(int i=0;i<7;i++){sh=min(sh,clamp(.5+7.*map(p+key*s)/s,0.,1.));s*=1.6;}
  float ao=clamp(.55+1.6*map(p+n*.28),0.,1.);
  vec3 light=mix(ground*.75,mix(vec3(1.),sky,.35),top)*.68*ao+vec3(1.,.97,.93)*dif*mix(.75,1.,sh)*.56;
  light*=mix(vec3(1.),vec3(.50,.47,.62),night);
  vec3 col=vec3(.965,.96,.97)*light;
  vec3 h=normalize(key-rd); float sp=pow(max(dot(n,h),0.),90.);
  vec3 r=reflect(rd,n); float win=smoothstep(.80,.93,dot(r,normalize(vec3(-.6,.62,.62))));   // a window's gleam
  col+=(sp*.35+win*.13)*mix(1.,.45,night)*sh+rim*mix(sky,vec3(1.),.5)*mix(.32,.16,night);
  float front=smoothstep(-.1,.35,n.z)*smoothstep(1.9,1.45,p.y);
  col=mix(col,col*.72,clamp(dot(led[1]+led[2]+led[3],vec3(.1)),0.,.5)*front);
  col+=(led[1]*glow(p,BL,9.)+led[2]*glow(p,BM,9.)+led[3]*glow(p,BR,9.))*1.15*front;
  col+=(led[1]*glow(p,BL,60.)+led[2]*glow(p,BM,60.)+led[3]*glow(p,BR,60.))*.7*front;
  col+=led[4]*(glow(p,NOSE,16.)*.95+glow(p,NOSE,130.)*.9)*front;
  col+=led[0]*exp(-p.y*3.6)*.95;
  // the painted face
  if(n.z>0.){
    vec2 f=vec2(abs(p.x)-.205,p.y-1.375);
    float open=length(f*vec2(1.,.8))-.048, closed=max(abs(length(f-vec2(0.,.05))-.075)-.013,f.y-.01);
    float d=mix(open,closed,shut);
    float mouth=max(abs(length(vec2(abs(p.x)-.055,p.y-1.11))-.055)-.010,p.y-1.11);
    float ink=smoothstep(.006,-.006,min(d,mouth));
    col=mix(col,vec3(.07,.06,.09),ink*.94);
    col+=smoothstep(.016,.008,length(f-vec2(-.012,.02)))*(1.-shut)*.75;
    float nose=smoothstep(.052,.040,length((p.xy-NOSE.xy)*vec2(.85,1.)));
    col=mix(col,mix(vec3(.93,.70,.74)*light*1.05,led[4],clamp(dot(led[4],vec3(1.)),0.,1.)),nose*.85);
  }
  return col;
}
void main(){
  vec2 uv=(gl_FragCoord.xy-.5*size)/size.y;
  vec3 rd=normalize(fwd*2.6+right*uv.x+up*uv.y), p; float t=8.2,d,near=1e3,tn=0.; bool hit=false;
  for(int i=0;i<72;i++){ p=eye+rd*t; d=map(p); float a=d/t; if(a<near){near=a;tn=t;}
    if(d<.0012*t*.35){hit=true;break;} t+=d; if(t>15.5) break; }
  float px=1./(size.y*2.6), cover=hit?1.:clamp(1.-near/px,0.,1.);
  vec4 outc=vec4(0.);
  float g=-eye.y/rd.y;
  if(g>0.&&(!hit||g<t)){ vec3 q=eye+rd*g; float r=length(q.xz);
    float s=.42*exp(-max(r-.72,0.)*3.6)*(1.-smoothstep(1.6,2.6,r)); s=max(s,.22*exp(-dot(q.xz-vec2(.7,-.35),q.xz-vec2(.7,-.35))*.9));
    vec3 l=led[0]*.75*exp(-max(r-.8,0.)*2.2)+(led[1]*exp(-length(q-vec3(.6,0.,1.5))*2.4)+led[2]*exp(-length(q-vec3(0.,0.,1.6))*2.4)+led[3]*exp(-length(q-vec3(-.6,0.,1.5))*2.4))*.55;
    l*=mix(.5,.9,night)*(1.-smoothstep(1.8,2.9,r)); outc=vec4(l,clamp(s+max(l.r,max(l.g,l.b))*.25,0.,1.)); }
  if(cover>0.){ p=eye+rd*(hit?t:tn); vec3 c=lacquer(p,normal(p),rd); c=c/(1.+max(max(c.r,max(c.g,c.b))-1.,0.)*.6); outc=mix(outc,vec4(clamp(c,0.,1.),1.),cover); }
  gl_FragColor=outc;
}`

const CENTER = 1.42, DISTANCE = 11.8, FOCAL = 2.6, EAR_Y = 1.86, EAR_X = .36, EAR_LENGTH = 1.42
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

/** Where an ear points, given its position: 0 is up, 5 forward, 10 down, 15 back. */
function earDirection(position, side) {
  const a = position * Math.PI / 10, c = Math.cos(a), s = Math.sin(a)
  const v = [side * (.13 + .62 * Math.max(0, -c) + .1 * Math.abs(s)), c, s], n = Math.hypot(...v)
  return v.map(x => x / n)
}

export class Rabbit {
  ambient = {}; unread = 0; online = true; asleep = false; night = 0
  leds = Array.from({ length: 5 }, () => [0, 0, 0])
  ear = [0, 0]; target = [0, 0] // right and left, as the dances number them
  yaw = -.28; pitch = .1; lean = [0, 0]
  shut = 0; press = 0; blink = 0; nextBlink = 3000
  sky = [.6, .8, 1]; ground = [.5, .45, .5]
  #dance; #talk; #hold; #last = 0; #scale = 1; #slow = 0; #seen = true

  constructor(canvas, { onEars, onHead } = {}) {
    this.canvas = canvas; this.onEars = onEars; this.onHead = onHead
    const gl = this.gl = canvas.getContext('webgl', { premultipliedAlpha: true, alpha: true, antialias: false })
    if (!gl || !this.#build()) { this.gl = null; canvas.classList.add('flat') }
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.gl = null })
    canvas.addEventListener('webglcontextrestored', () => { this.gl = gl; this.#build() })
    this.#listen()
    new IntersectionObserver(e => { this.#seen = e.at(-1).isIntersecting }).observe(canvas)
    this.#raf = requestAnimationFrame(this.#frame)
  }
  #raf
  destroy() { cancelAnimationFrame(this.#raf); this.dead = true; this.gl?.getExtension('WEBGL_lose_context')?.loseContext() }

  #build() {
    const { gl } = this, program = gl.createProgram()
    for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
      const s = gl.createShader(type)
      gl.shaderSource(s, source); gl.compileShader(s); gl.attachShader(program, s)
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.error(gl.getShaderInfoLog(s)); return false }
    }
    gl.linkProgram(program); gl.useProgram(program)
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer())
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
    gl.enableVertexAttribArray(0); gl.bindAttribLocation(program, 0, 'p')
    gl.vertexAttribPointer(gl.getAttribLocation(program, 'p'), 2, gl.FLOAT, false, 0, 0)
    this.at = Object.fromEntries(['size', 'eye', 'right', 'up', 'fwd', 'sky', 'ground', 'led', 'earL', 'earR', 'press', 'shut', 'night'].map(n => [n, gl.getUniformLocation(program, n)]))
    return true
  }

  // --- what it is told to do ---
  set(state) { Object.assign(this, state) }
  setEars(left, right) { if (!this.#hold) this.target = [right, left] }
  dance(steps, onStep) { this.#dance = steps.length ? { steps, start: performance.now(), next: 0, leds: Array(5).fill(OFF), end: steps.at(-1).at + 600, onStep, back: [...this.target] } : null; this.#talk = null }
  talk(ms) { this.#talk = { until: performance.now() + ms }; this.#dance = null }
  stop() { if (this.#dance) this.target = this.#dance.back; this.#dance = this.#talk = null }
  pressHead() { this.press = 1 }
  get dancing() { return !!this.#dance }

  // --- the hand on it ---
  #camera() {
    const y = this.yaw + this.lean[0], p = clamp(this.pitch + this.lean[1], -.02, .7)
    const fwd = [-Math.sin(y) * Math.cos(p), -Math.sin(p), -Math.cos(y) * Math.cos(p)]
    const right = [Math.cos(y), 0, -Math.sin(y)]
    const up = [right[1] * fwd[2] - right[2] * fwd[1], right[2] * fwd[0] - right[0] * fwd[2], right[0] * fwd[1] - right[1] * fwd[0]]
    return { fwd, right, up, eye: [-fwd[0] * DISTANCE, CENTER - fwd[1] * DISTANCE, -fwd[2] * DISTANCE] }
  }
  #project(v) { // to fractions of the canvas height, from its middle
    const { eye, right, up, fwd } = this.#camera(), d = v.map((x, i) => x - eye[i]), z = dot(d, fwd)
    return [FOCAL * dot(d, right) / z, FOCAL * dot(d, up) / z]
  }
  #under(x, y) {
    for (const [ear, side] of [[1, 1], [0, -1]]) {
      const base = [side * EAR_X, EAR_Y, 0], dir = earDirection(this.ear[ear], side)
      for (let h = .25; h <= 1.05; h += .1) {
        const [px, py] = this.#project(base.map((b, i) => b + dir[i] * EAR_LENGTH * h))
        if (Math.hypot(px - x, py - y) < .062) return ear ? 'left' : 'right'
      }
    }
    const [hx, hy] = this.#project([0, 1.75, 0])
    if (Math.abs(x - hx) < .11 && Math.abs(y - hy) < .085) return 'head'
  }
  #listen() {
    const c = this.canvas
    const point = e => { const b = c.getBoundingClientRect(); return [(e.clientX - b.left - b.width / 2) / b.height, -(e.clientY - b.top - b.height / 2) / b.height] }
    c.addEventListener('pointermove', e => {
      const [x, y] = point(e)
      if (!this.#hold) {
        const part = this.#under(x, y)
        c.style.cursor = part === 'head' ? 'pointer' : part ? 'ns-resize' : 'grab'
        if (!still.matches && e.pointerType === 'mouse') this.leaning = [-x * .22, -y * .07]
        return
      }
      const h = this.#hold, dx = x - h.x, dy = y - h.y
      if (Math.hypot(dx, dy) > .012) h.moved = true
      if (h.part === 'left' || h.part === 'right') {
        // pulling down brings it forward, on and round
        this.target[h.part === 'left' ? 1 : 0] = clamp(h.from - dy * 26, 0, 16)
      } else { this.yaw = h.yaw - dx * 3.2; this.pitch = clamp(h.pitch - dy * 1.4, 0, .65) }
    })
    c.addEventListener('pointerdown', e => {
      const [x, y] = point(e), part = this.#under(x, y)
      this.stop()
      this.#hold = { x, y, part, yaw: this.yaw, pitch: this.pitch, from: this.target[part === 'left' ? 1 : 0] }
      if (part || e.pointerType === 'mouse') c.setPointerCapture(e.pointerId)
      if (part === 'head') this.pressHead()
    })
    const release = e => {
      const h = this.#hold; this.#hold = null
      if (!h || e.type === 'pointercancel') return
      if (h.part === 'head') { if (!h.moved) this.onHead?.() }
      else if (h.part) { this.target = this.target.map(Math.round); this.onEars?.(this.target[1], this.target[0]) }
    }
    c.addEventListener('pointerup', release); c.addEventListener('pointercancel', release)
    c.addEventListener('pointerleave', () => { this.leaning = [0, 0] })
  }
  leaning = [0, 0]

  // --- one picture ---
  #frame = now => {
    if (this.dead) return
    this.#raf = requestAnimationFrame(this.#frame)
    if (!this.#seen || document.hidden) return
    const gap = now - this.#last
    if (gap < 15) return
    this.#last = now
    const dt = Math.min(gap, 60) / 1000, ease = r => 1 - Math.exp(-dt * r)
    const wanted = this.#wanted(now)
    this.leds.forEach((l, i) => l.forEach((v, k) => { l[k] = v + (wanted[i][k] - v) * ease(18) }))
    for (const i of [0, 1]) { // a motor's steady pace, softened at the end
      const d = this.target[i] - this.ear[i]
      this.ear[i] += still.matches ? d : Math.sign(d) * Math.min(Math.abs(d), Math.max(Math.abs(d) * ease(9), Math.min(Math.abs(d), dt * 3)))
    }
    this.lean = this.lean.map((v, i) => v + (this.leaning[i] - v) * ease(5))
    this.press *= Math.exp(-dt * 7)
    if (now > this.nextBlink) { this.blink = 1; this.nextBlink = now + 2500 + Math.random() * 4500 }
    this.blink = Math.max(0, this.blink - dt * 9)
    this.shut += ((this.asleep ? 1 : 0) - this.shut) * ease(8)
    if (this.gl) this.#draw(gap); else this.#drawFlat()
  }

  #wanted(now) {
    const d = this.#dance
    if (d) {
      const t = now - d.start
      while (d.next < d.steps.length && d.steps[d.next].at <= t) {
        const s = d.steps[d.next++]
        if (s.led !== undefined) d.leds[s.led] = s.rgb
        else this.target[s.ear] = Math.min(s.pos, 19)
      }
      d.onStep?.(Math.min(t, d.end))
      if (t < d.end) return still.matches ? d.leds.map(l => l.map(v => v * .5)) : d.leds
      this.target = d.back; this.#dance = null; d.onStep?.(null)
    }
    if (!this.online) return Array(5).fill(OFF)
    if (this.#talk) {
      if (now < this.#talk.until) {
        const wave = k => still.matches ? .6 : .35 + .65 * Math.abs(Math.sin(now / 130 + k) * Math.sin(now / 310 + k * 2))
        return [[.4, 0, .6], ...[0, 1, 2].map(k => [.85, .35, 1].map(v => v * wave(k))), [wave(3), .2, wave(3)]]
      }
      this.#talk = null
    }
    if (this.asleep) return Array(5).fill(OFF)
    return ambientLights(this.ambient, this.unread, still.matches ? 700 : now)
  }

  #draw(gap) {
    const { gl, at, canvas: c } = this
    // Lower the definition where the graphics chip cannot keep up.
    this.#slow = this.#slow * .9 + gap * .1
    if (this.#slow > 34 && this.#scale > .4) { this.#scale *= .85; this.#slow = 20 }
    const ratio = Math.min(devicePixelRatio, 2) * this.#scale
    const w = Math.round(c.clientWidth * ratio), h = Math.round(c.clientHeight * ratio)
    if (!w || !h) return
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; gl.viewport(0, 0, w, h) }
    const cam = this.#camera(), breath = still.matches ? 0 : .012 * Math.sin(performance.now() / 1400)
    for (const k of ['eye', 'right', 'up', 'fwd']) gl.uniform3fv(at[k], cam[k])
    gl.uniform2f(at.size, w, h)
    gl.uniform3fv(at.sky, this.sky); gl.uniform3fv(at.ground, this.ground)
    gl.uniform3fv(at.led, this.leds.flat())
    gl.uniform3fv(at.earL, earDirection(this.ear[1] + breath * 6, 1)); gl.uniform3fv(at.earR, earDirection(this.ear[0] - breath * 6, -1))
    gl.uniform1f(at.press, this.press); gl.uniform1f(at.night, this.night)
    gl.uniform1f(at.shut, Math.max(this.shut, this.blink > .35 ? 1 : 0))
    gl.drawArrays(gl.TRIANGLES, 0, 3)
  }

  // Without WebGL: the same rabbit, drawn simply.
  #drawFlat() {
    const c = this.canvas, h = c.clientHeight * 2, w = c.clientWidth * 2
    this.flat ??= c.getContext('2d')
    if (!this.flat) return
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h }
    const g = this.flat, css = (l, a = 1) => `rgb(${l.map(v => Math.round(v * 255)).join(' ')} / ${a})`
    g.clearRect(0, 0, w, h); g.save(); g.translate(w / 2, h * .92); g.scale(h / 4, h / 4)
    g.fillStyle = '#f4f2f7'; g.lineWidth = .32; g.lineCap = 'round'; g.strokeStyle = '#f4f2f7'
    for (const [i, side] of [[1, 1], [0, -1]]) {
      const d = earDirection(this.ear[i], side)
      g.beginPath(); g.moveTo(side * .36, -1.8); g.lineTo(side * .36 + d[0] * 1.3, -1.8 - d[1] * 1.3 + d[2] * .3); g.stroke()
    }
    g.beginPath(); g.moveTo(-.85, 0); g.bezierCurveTo(-1.15, -.9, -.6, -2.15, 0, -2.15); g.bezierCurveTo(.6, -2.15, 1.15, -.9, .85, 0); g.closePath(); g.fill()
    g.fillStyle = '#1c1824'
    for (const x of [-.2, .2]) { g.beginPath(); g.ellipse(x, -1.4, .05, this.shut > .5 ? .012 : .06, 0, 0, 7); g.fill() }
    for (const [i, x, y] of [[1, .38, -.65], [2, 0, -.62], [3, -.38, -.65], [4, 0, -1.2]]) { g.fillStyle = css(this.leds[i], Math.max(...this.leds[i]) || .08); g.beginPath(); g.arc(x, y, i === 4 ? .06 : .14, 0, 7); g.fill() }
    g.restore()
  }
}
