import { el, icon, button, iconButton, card, empty, api, ask, toast, sendFile, listenButton, size, $, $$ } from './ui.js'
import { store, act, load, settings } from './store.js'
import { sounds, bare, jingleName } from './actions.js'
import { jingle } from './midi.js'

const url = f => 'api/library/' + encodeURIComponent(f)

export function soundsPage(root) {
  const input = el('input', { type: 'file', multiple: true, accept: '.mp3,.wav,audio/mpeg,audio/wav', hidden: true, onchange: () => { add([...input.files]); input.value = '' } })
  const progress = el('div.uploads'), list = el('div.sounds'), filter = el('input', { type: 'search', placeholder: 'Chercher un son', 'aria-label': 'Chercher un son', oninput: () => { shown = ''; update() } })
  const drop = el('button.drop', { type: 'button', onclick: () => input.click() }, icon('upload'), el('b', 'Déposez vos MP3 et WAV ici'), el('span', 'ou touchez pour choisir. 200 Mo au plus par fichier.'))
  for (const t of ['dragenter', 'dragover']) drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('over') })
  for (const t of ['dragleave', 'drop']) drop.addEventListener(t, () => drop.classList.remove('over'))
  drop.addEventListener('drop', e => { e.preventDefault(); add([...e.dataTransfer.files]) })

  async function add(files) {
    for (const f of files) {
      const name = f.name.normalize('NFC').replace(/\.(mp3|wav)$/i, x => x.toLowerCase()).replace(/[^\p{L}\p{M}\p{N} _.,'()&+-]/gu, ' ').replace(/^[^\p{L}\p{N}]+/u, '')
      if (!/\.(mp3|wav)$/.test(name)) { toast(`${f.name} n’est ni un MP3 ni un WAV.`, 'bad'); continue }
      const bar = el('i'), line = el('div.upload', el('span', name), el('div.bar', bar))
      progress.append(line)
      if (await sendFile('library/' + encodeURIComponent(name), f, p => bar.style.width = p * 100 + '%')) toast(bare(name) + ' ajouté')
      line.remove()
    }
    load()
  }

  const board = el('div.board', store.status.jingles.map(j => el('div.jingle', el('button', { type: 'button', title: 'Jouer sur le lapin', onclick: () => act({ type: 'jingle', value: j }, jingleName(j)) }, icon('bell'), el('span', jingleName(j))), iconButton('Écouter ici', 'headphones', () => jingle(j)))))
  root.append(drop, input, progress,
    el('section.card', el('header', el('h2', icon('music'), 'Mes sons'), filter), list),
    card('Jingles d’origine', 'bell', el('p.soft', 'Les petites musiques de Violet. Touchez-en une pour la jouer sur le lapin, ou le casque pour l’entendre ici.'), board))

  let shown = ''
  function update() {
    const all = sounds(), key = JSON.stringify([all, store.status.sizes])
    if (key === shown) return
    shown = key
    filter.hidden = all.length < 8
    const some = all.filter(f => f.toLowerCase().includes(filter.value.toLowerCase()))
    list.replaceChildren(...(some.length ? some.map(f => el('div.sound', el('span.cover', { vars: { h: [...f].reduce((n, c) => n * 31 + c.charCodeAt(0) >>> 0, 3) % 360 } }, icon('music')),
      el('div.grow', el('b', bare(f)), el('small', `${f.slice(-3).toUpperCase()}, ${size(store.status.sizes[f] || 0)}`)), listenButton(url(f)),
      button('Jouer', 'play', () => act({ type: 'sound', value: f }, bare(f))),
      iconButton('Effacer', 'trash-2', async () => { if (await ask(`Effacer « ${bare(f)} » ?`, used(f) ? 'Un Ztamp, un raccourci ou le programme s’en sert encore.' : 'Le fichier sera supprimé du serveur.', 'Effacer', true) && await api('library/' + encodeURIComponent(f), 'DELETE', undefined, 'Effacé')) load() })))
      : [empty('music', all.length ? 'Rien à ce nom' : 'Pas encore de son', all.length ? '' : 'Musiques, livres audio, berceuses : un Ztamp, un raccourci ou le programme pourront les jouer.')]))
  }
  return update
}
export const used = f => JSON.stringify([settings().tags, settings().schedule, settings().shortcuts, settings().click, settings().doubleClick]).includes(JSON.stringify(f).slice(1, -1))
