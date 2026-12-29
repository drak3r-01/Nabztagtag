import { el, icon, button, iconButton, field, card, empty, api, ask, toast, sendFile, listenButton, when, $ } from './ui.js'
import { store, rabbit, settings, path, act, load, unread } from './store.js'

export function messages(root) {
  const from = el('input', { maxLength: 60, value: localStorage.from || '', placeholder: 'Maman', oninput: () => localStorage.from = from.value })
  const text = el('textarea', { rows: 4, maxLength: 2000, placeholder: 'Je rentre à 19 h, il y a du gâteau dans le frigo.' })
  const who = () => '?from=' + encodeURIComponent(from.value)
  const file = el('input', { type: 'file', accept: '.mp3,.wav,audio/mpeg,audio/wav', hidden: true, onchange: () => { const f = file.files[0]; if (f) sendSound(f); file.value = '' } })
  const sendSound = async blob => { if (await sendFile(path('/messages') + who(), new Blob([blob], { type: 'audio/mpeg' }), null, 'POST')) { toast('Message laissé'); load() } }
  const send = async () => {
    if (!text.value.trim()) return text.focus()
    if (await api(path('/messages'), 'POST', { from: from.value, text: text.value }, 'Message laissé')) { text.value = ''; load() }
  }
  const box = el('div.inbox'), voice = el('div')
  const readAll = button('Les faire lire par le lapin', 'volume-2', () => act({ type: 'messages' }, 'Il les lit'))
  root.append(el('div.columns',
    card('Laisser un message', 'send', el('p.soft', 'Son nez clignote jusqu’à ce que quelqu’un clique sur sa tête pour l’écouter.'),
      field('De la part de', from), field('Message', text),
      el('div.row', button('Un fichier son', 'upload', () => file.click()), microphone(sendSound), file, el('span.grow'), button('Laisser le message', 'send', send, 'main'))),
    el('div.stack', el('section.card', el('header', el('h2', icon('message-circle'), 'Reçus'), readAll), box), voice)))

  let shown = ''
  return () => {
    const r = rabbit(), inbox = r.settings.inbox || [], key = JSON.stringify([store.mac, inbox, r.recording, r.last?.at])
    if (key === shown) return
    shown = key
    readAll.hidden = !inbox.length
    box.replaceChildren(...(inbox.length ? inbox.toReversed().map(m => el('article.message', { class: m.read ? '' : 'new' },
      el('header', el('span.avatar', { vars: { h: [...m.from].reduce((n, c) => n * 31 + c.charCodeAt(0) >>> 0, 7) % 360 } }, m.from[0]?.toUpperCase()), el('div.grow', el('b', m.from), el('small', when(m.at) + (m.read ? '' : ', pas encore écouté'))),
        m.audio && listenButton(`api/${path('/messages/' + m.id)}`),
        iconButton('Effacer', 'trash-2', async () => { if (await ask('Effacer ce message ?', `Il vient de ${m.from}.`, 'Effacer', true) && await api(path('/messages/' + m.id), 'DELETE', undefined, 'Effacé')) load() })),
      m.audio ? el('p.soft', 'Message vocal') : el('p', m.text)))
      : [empty('message-circle', 'Aucun message', 'Ceux que vous laissez, et ceux du lapin marié, arrivent ici.')]))
    voice.replaceChildren(r.recording ? card('Dernier enregistrement du lapin', 'mic', el('p.soft', 'Ce qu’il a entendu au dernier appui long sur sa tête.'),
      el('div.row', listenButton(() => `api/${path('/recording')}?${Date.now()}`), button('Le lui faire répéter', 'repeat', () => act({ type: 'repeat' })))) : '')
  }
}

/** Records from this device's microphone, which browsers only allow over HTTPS. */
function microphone(done) {
  if (!navigator.mediaDevices) return button('Enregistrer', 'mic', () => toast('Le micro demande une adresse en HTTPS (voir le guide, « Derrière un proxy »).', 'bad'))
  let recorder
  const b = button('Enregistrer', 'mic', async () => {
    if (recorder) return recorder.stop()
    let stream
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }) } catch { return toast('Micro refusé.', 'bad') }
    const parts = []
    recorder = new MediaRecorder(stream)
    recorder.ondataavailable = e => parts.push(e.data)
    recorder.onstop = async () => {
      stream.getTracks().forEach(t => t.stop()); recorder = null
      b.classList.remove('recording'); $('span', b).textContent = 'Enregistrer'
      done(await toWav(new Blob(parts)))
    }
    recorder.start(); setTimeout(() => recorder?.stop(), 60000)
    b.classList.add('recording'); $('span', b).textContent = 'Envoyer'
  })
  return b
}

/** What the rabbit plays: 22 kHz, 16 bits, mono. */
async function toWav(blob) {
  const rate = 22050, context = new OfflineAudioContext(1, 1, rate), sound = await context.decodeAudioData(await blob.arrayBuffer())
  const render = new OfflineAudioContext(1, Math.ceil(sound.duration * rate), rate), source = render.createBufferSource()
  source.buffer = sound; source.connect(render.destination); source.start()
  const pcm = (await render.startRendering()).getChannelData(0), out = new DataView(new ArrayBuffer(44 + pcm.length * 2))
  const word = (at, s) => [...s].forEach((c, i) => out.setUint8(at + i, c.charCodeAt(0)))
  word(0, 'RIFF'); out.setUint32(4, 36 + pcm.length * 2, true); word(8, 'WAVEfmt '); out.setUint32(16, 16, true)
  out.setUint16(20, 1, true); out.setUint16(22, 1, true); out.setUint32(24, rate, true); out.setUint32(28, rate * 2, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true)
  word(36, 'data'); out.setUint32(40, pcm.length * 2, true)
  pcm.forEach((v, i) => out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true))
  return new Blob([out])
}
