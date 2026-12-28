// Small tools every page uses.

export const $ = (s, root = document) => root.querySelector(s)
export const $$ = (s, root = document) => [...root.querySelectorAll(s)]

/** el('button.main', {onclick}, 'text', child): text is always text, never markup. */
export function el(what, props = {}, ...kids) {
  const [tag, ...classes] = what.split('.'), e = document.createElement(tag || 'div')
  if (classes.length) e.className = classes.join(' ')
  if (typeof props !== 'object' || props === null || props instanceof Node || Array.isArray(props)) { kids.unshift(props); props = {} }
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null) continue
    if (k === 'class') e.classList.add(...v.split(' ').filter(Boolean))
    else if (k === 'vars') for (const [n, x] of Object.entries(v)) e.style.setProperty('--' + n, x)
    else if (k === 'dataset') Object.assign(e.dataset, v)
    else if (k in e && k !== 'list' && k !== 'form') e[k] = v
    else if (v !== false) e.setAttribute(k, v === true ? '' : v)
  }
  e.append(...kids.flat(9).filter(k => k !== undefined && k !== null && k !== false && k !== ''))
  return e
}

export function icon(name, cls = '') {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS('http://www.w3.org/2000/svg', 'use')
  s.setAttribute('class', 'icon ' + cls); s.setAttribute('aria-hidden', 'true'); s.setAttribute('viewBox', '0 0 24 24')
  u.setAttribute('href', '#' + name); s.append(u)
  return s
}
export const button = (text, ico, onclick, cls = '', props = {}) => el('button.btn', { type: 'button', class: cls, onclick, ...props }, ico && icon(ico), text && el('span', text))
export const iconButton = (label, ico, onclick, cls = '') => el('button.icon-btn', { type: 'button', class: cls, title: label, 'aria-label': label, onclick }, icon(ico))
let ids = 0
export function field(label, input, hint) {
  const target = input.matches('input,select,textarea') ? input : $('input,select,textarea', input)
  if (target) target.id ||= 'f' + ++ids
  return el('div.field', el('label', { htmlFor: target?.id }, label), input, hint && el('small', hint))
}
export const check = (label, checked, onchange, hint) => el('label.switch', el('input', { type: 'checkbox', role: 'switch', checked, onchange }), el('i'), el('span', label, hint && el('small', hint)))
export const select = (list, value, props = {}) => {
  const s = el('select', props, list.map(([v, text]) => el('option', { value: v }, text)))
  s.value = value ?? ''
  if (s.selectedIndex < 0 && list.length) s.selectedIndex = 0
  return s
}
export const card = (title, ico, ...kids) => el('section.card', title && el('h2', ico && icon(ico), title), kids)
export const empty = (ico, title, text, ...more) => el('div.empty', icon(ico), el('b', title), text && el('p', text), more)

export function toast(text, kind = 'ok') {
  const box = $('#toasts'), t = el('div.toast', { class: kind }, icon(kind === 'ok' ? 'check' : 'triangle-alert'), text)
  if (box.children.length > 2) box.firstChild.remove()
  box.append(t)
  setTimeout(() => { t.classList.add('gone'); setTimeout(() => t.remove(), 300) }, kind === 'ok' ? 3200 : 7000)
}

/** Calls the server. Gives the answer, or false once the failure is shown. */
export async function api(path, method = 'GET', body, done) {
  let r
  try {
    r = await fetch(path.startsWith('/') ? path.slice(1) : 'api/' + path, { method, body: body === undefined || body instanceof Blob || typeof body === 'string' ? body : JSON.stringify(body) })
  } catch { toast('Le serveur ne répond pas.', 'bad'); return false }
  if (r.status === 401) { location.reload(); return false }
  if (!r.ok) { const text = (await r.text()).trim(); toast(text ? text[0].toUpperCase() + text.slice(1) : 'Échec', 'bad'); return false }
  if (done) toast(done)
  return r
}

/** Sends a file and tells how far it is. */
export const sendFile = (path, file, progress, method = 'PUT') => new Promise(ok => {
  const x = new XMLHttpRequest()
  x.open(method, 'api/' + path)
  x.upload.onprogress = e => e.lengthComputable && progress?.(e.loaded / e.total)
  x.onload = () => { if (x.status >= 300) toast(x.responseText.trim() || 'Échec', 'bad'); ok(x.status < 300) }
  x.onerror = () => { toast('Le serveur ne répond pas.', 'bad'); ok(false) }
  x.send(file)
})

/** Opens a dialog. Resolves with onOk's answer, or undefined when closed. */
export function dialog({ title, ico, body, ok = 'Enregistrer', cancel = 'Annuler', danger, wide, extra, onOk = () => true, onClose }) {
  return new Promise(resolve => {
    let answer
    const form = el('form', { method: 'dialog', noValidate: true },
      el('header', ico && icon(ico), el('h2', title), iconButton('Fermer', 'x', () => d.close())),
      el('div.dialog-body', body),
      (ok || extra) && el('footer', extra, el('span.grow'), cancel && button(cancel, null, () => d.close()), ok && el('button.btn', { class: danger ? 'danger' : 'main' }, ok)))
    const d = el('dialog', { class: wide ? 'wide' : '' }, form)
    form.onsubmit = async e => {
      e.preventDefault()
      const bad = $(':invalid:not(form,fieldset)', form)
      if (bad) { bad.reportValidity(); return }
      const go = $('footer .btn:last-child', form); go.disabled = true
      try { answer = await onOk() } finally { go.disabled = false }
      if (answer !== false && answer !== undefined) d.close(); else answer = undefined
    }
    d.onclick = e => { if (e.target === d) d.dataset.down && d.close(); delete d.dataset.down }
    d.onpointerdown = e => { if (e.target === d) d.dataset.down = 1 } // not a selection that ends outside
    d.onclose = () => { onClose?.(); d.remove(); resolve(answer) }
    d.finish = value => { answer = value; d.close() }
    document.body.append(d); d.showModal()
  })
}
export const ask = (title, text, ok = 'Continuer', danger = false) => dialog({ title, ico: danger ? 'triangle-alert' : 'circle-help', body: el('p', text), ok, danger })

export const time = t => new Date(t).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
export function day(t) {
  const d = new Date(t), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5)
  return days === 0 ? "Aujourd’hui" : days === 1 ? 'Hier' : d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })
}
export const when = t => { const d = day(t); return `${d === "Aujourd’hui" ? "aujourd’hui" : d === 'Hier' ? 'hier' : 'le ' + new Date(t).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })} à ${time(t)}` }
export const size = n => n > 1e6 ? (n / 1e6).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' Mo' : Math.max(1, Math.round(n / 1e3)) + ' ko'
export const plural = (n, word, words = word + 's') => `${n} ${n > 1 ? words : word}`

/** One sound at a time in this browser. onEnd is called however it stops. */
let playing
export function listen(src, onEnd) {
  const same = playing?.key === src
  playing?.stop()
  if (same) return false
  const a = new Audio(src), me = playing = { key: src, stop() { if (playing === me) playing = null; a.pause(); a.removeAttribute('src'); onEnd?.() } }
  a.onended = () => me.stop()
  a.onerror = () => { if (playing === me) { toast('Ce navigateur ne lit pas ce son.', 'bad'); me.stop() } }
  a.play().catch(() => {})
  return true
}
export function listenButton(src, label = 'Écouter ici') {
  const b = iconButton(label, 'headphones', () => set(listen(typeof src === 'function' ? src() : src, () => set(false))))
  const set = on => { b.classList.toggle('on', on); b.replaceChildren(icon(on ? 'circle-stop' : 'headphones')) }
  return b
}

export async function copy(text) {
  try { await navigator.clipboard.writeText(text) } catch { // refused outside HTTPS
    const t = el('textarea', { value: text, class: 'offscreen' })
    ;($('dialog[open]') || document.body).append(t); t.select(); document.execCommand('copy'); t.remove()
  }
  toast('Copié')
}
