import { $ } from './ui.js'
import { Rabbit } from './rabbit.js'

const hour = new Date().getHours(), night = hour < 7 || hour > 20
$('#stage').classList.add(night ? 'night' : 'day')
const rabbit = new Rabbit($('#rabbit'))
rabbit.set({ asleep: true, online: true, night: night ? 1 : 0, ...(night ? { sky: [.2, .2, .5], ground: [.2, .15, .3] } : {}) })
rabbit.setEars(10, 9)
$('#login').onsubmit = async e => {
  e.preventDefault()
  const form = e.target, error = $('#error')
  form.classList.remove('wrong'); error.textContent = ''
  try {
    const r = await fetch('login', { method: 'POST', body: JSON.stringify({ password: form.password.value }) })
    if (r.ok) { rabbit.set({ asleep: false }); rabbit.setEars(0, 0); form.classList.add('gone'); return setTimeout(() => location.reload(), 900) }
    const text = await r.text(); error.textContent = text[0].toUpperCase() + text.slice(1)
  } catch { error.textContent = 'Le serveur ne répond pas.' }
  void form.offsetWidth; form.classList.add('wrong'); rabbit.setEars(7, 7); setTimeout(() => rabbit.setEars(10, 9), 900)
  form.password.select()
}
