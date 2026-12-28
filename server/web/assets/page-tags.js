import { el, icon, button, iconButton, field, card, empty, dialog, toast, when, $ } from './ui.js'
import { store, rabbit, settings, save, onShow } from './store.js'
import { actionForm, describe, iconOf, RECORD } from './actions.js'

const GESTURES = [['click', 'Un clic', 'hand', 'Quand aucun message n’attend.'], ['doubleClick', 'Double clic', 'zap', 'Le réveille toujours s’il dort.'], ['record', 'Appui long', 'mic', 'Il enregistre tant que vous appuyez.']]

export function tags(root) {
  const list = el('div.tags'), gestures = el('div.gestures')
  const all = () => settings().tags || {}

  async function edit(id, tag = { name: '', action: {} }) {
    const name = el('input', { value: tag.name, required: true, maxLength: 60, placeholder: 'Le Petit Prince' }), form = actionForm(tag.action)
    const number = el('input', { value: id || '', required: true, pattern: '[0-9a-fA-F]{2,32}', maxLength: 32, placeholder: 'd0021a0353184691' })
    await dialog({
      title: id && all()[id] ? 'Modifier la puce' : 'Nouvelle puce', ico: 'nfc', wide: true, body: [el('div.pair', field('Nom', name), field('Numéro', number)), el('h3', 'Quand on la pose sur son nez'), form],
      extra: id && all()[id] && button('Oublier', 'trash-2', async e => { const l = { ...all() }; delete l[id]; if (await save({ tags: l }, 'Oubliée')) e.target.closest('dialog').finish(true) }, 'quiet'),
      onOk() {
        const missing = form.missing(); if (missing) { toast(missing, 'bad'); return false }
        const l = { ...all() }; if (id) delete l[id]
        l[number.value.toLowerCase()] = { name: name.value.trim(), action: form.read() }
        return save({ tags: l })
      },
    })
  }

  /** Waits for a tag on the rabbit's nose, then opens its form. */
  function wait() {
    let stop
    const found = dialog({
      title: 'Posez la puce sur son nez', ico: 'nfc', ok: null, body: el('div.waiting', el('div.radar', el('i'), el('i'), el('i'), icon('nfc')), el('p', rabbit().online ? 'Un Ztamp, une étiquette RFID 13,56 MHz… Le lapin bipe quand il la lit.' : 'Le lapin n’est pas connecté : il ne pourra pas la lire.'),
        button('Saisir le numéro à la main', 'pencil', e => e.target.closest('dialog').finish('')))
    })
    stop = onShow(s => { if (s.kind === 'tag' && s.mac === store.mac) $('dialog[open]:last-of-type')?.finish(s.text) })
    found.then(id => { stop(); if (id !== undefined) edit(id, all()[id]) })
  }

  root.append(el('section.card', el('header', el('h2', icon('nfc'), 'Ztamps et puces'), button('Associer une puce', 'plus', wait, 'main')), list),
    card('Le bouton de sa tête', 'hand', gestures))

  let shown = ''
  return () => {
    const s = settings(), r = rabbit(), key = JSON.stringify([s.tags, s.click, s.doubleClick, s.record, r.lastTag])
    if (key === shown) return
    shown = key
    const entries = Object.entries(all()).sort((a, b) => a[1].name.localeCompare(b[1].name)), stranger = r.lastTag && !all()[r.lastTag]
    list.replaceChildren(...[stranger && el('button.tag.stranger', { type: 'button', onclick: () => edit(r.lastTag) }, el('span.gem', icon('nfc')), el('b', 'Puce inconnue'), el('small', `Lue ${when(r.lastTagAt)}. Lui donner un rôle ?`)),
      ...entries.map(([id, t]) => el('button.tag', { type: 'button', vars: { h: [...id].reduce((n, c) => n * 31 + c.charCodeAt(0) >>> 0, 5) % 360 }, onclick: () => edit(id, t) }, el('span.gem', icon(iconOf(t.action))), el('b', t.name || id), el('small', describe(t.action)))),
      !entries.length && !stranger && empty('nfc', 'Aucune puce', 'Collez un Ztamp sur un livre, un doudou, vos clés, et choisissez ce que le lapin fait quand il le voit.')].filter(Boolean))
    gestures.replaceChildren(...GESTURES.map(([k, name, ico, hint]) => el('button.gesture', { type: 'button', onclick: () => { const form = actionForm(s[k], { none: true, extra: k === 'record' ? RECORD : {} }); dialog({ title: name, ico, wide: true, body: form, onOk() { const m = form.missing(); if (m) { toast(m, 'bad'); return false } return save({ [k]: form.read() }) } }) } }, icon(ico), el('div.grow', el('small', name), el('b', describe(s[k])), el('small', hint)), icon('pencil'))))
  }
}
