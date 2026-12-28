// What the page knows of the server, kept fresh by its events.
import { api, toast } from './ui.js'

export const store = { status: null, mac: localStorage.lapin, online: true, radios: [] }
const listeners = new Set(), shows = new Set()
export const onChange = f => (listeners.add(f), () => listeners.delete(f))
export const onShow = f => (shows.add(f), () => shows.delete(f))

export const rabbit = () => store.status?.rabbits.find(r => r.mac === store.mac)
export const settings = () => rabbit()?.settings
export const path = (rest = '') => `rabbits/${store.mac}${rest}`
export const nameOf = mac => store.status.rabbits.find(r => r.mac === mac)?.settings.name ?? mac
export const unread = () => (settings()?.inbox || []).filter(m => !m.read).length

let loading, again
/** Asks for the whole state; calls that come meanwhile share the next one. */
export function load() {
  if (loading) { again = true; return loading }
  return loading = (async () => {
    try {
      const r = await fetch('api/status')
      if (r.status === 401) return location.reload()
      if (!r.ok) throw 0
      store.status = await r.json(); store.online = true
      if (!rabbit()) choose(store.status.rabbits[0]?.mac, true)
    } catch { store.online = false }
    loading = null
    listeners.forEach(f => f())
    if (again) { again = false; load() }
  })()
}
export function choose(mac, quiet) {
  store.mac = mac
  if (mac) localStorage.lapin = mac; else delete localStorage.lapin
  if (!quiet) listeners.forEach(f => f(true))
}

let site
export function follow() {
  const events = new EventSource('api/events')
  let soon
  events.addEventListener('status', () => { clearTimeout(soon); soon = setTimeout(load, 60) })
  events.addEventListener('show', e => { const s = JSON.parse(e.data); shows.forEach(f => f(s)) })
  events.addEventListener('reload', () => location.reload())
  events.addEventListener('hello', e => { // also after the server came back, maybe with another site
    if (site && site !== e.data) return location.reload()
    site = e.data; load()
  })
  events.onerror = () => { store.online = false; listeners.forEach(f => f()); if (events.readyState === 2) setTimeout(follow, 5000) }
  setInterval(load, 60000)
}

/** Changes some of the rabbit's settings; the server takes them whole. */
export async function save(change, done = 'Enregistré') {
  const ok = await api(path(), 'PUT', { ...settings(), ...change }, done)
  if (ok) await load()
  return !!ok
}
export async function act(action, done = 'Envoyé') {
  if (!rabbit()?.online && !['sleep', 'wake', 'toggle', 'webhook'].includes(action.type)) { toast("Le lapin n’est pas connecté.", 'bad'); return false }
  return !!await api(path('/action'), 'POST', action, done)
}
