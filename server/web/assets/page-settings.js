import { el, icon, button, field, select, check, card, api, listen, toast, $ } from './ui.js'
import { store, settings, save, path } from './store.js'
import { jingleName } from './actions.js'

const PALETTES = ['Au hasard', 'Acidulées', 'Violettes', 'Blanches', 'Chaudes', 'Orientales', 'Pastel', 'Nature']
const VOICES = [['fr', 'Homme'], ['fr+f2', 'Femme'], ['fr+f5', 'Femme, plus claire'], ['fr+m3', 'Homme, plus grave'], ['fr+croak', 'Enrouée'], ['fr+whisper', 'Chuchotée'], ['fr-be', 'Belgique'], ['fr-ch', 'Suisse']]

export function settingsPage(root) {
  const s = settings(), form = el('form.columns', { noValidate: true })
  const input = (name, value, props) => el('input', { name, value, ...props })
  const slider = (name, value, min, max, text) => { const out = el('output', text(value)); return el('div.slider', el('input', { type: 'range', name, min, max, value, oninput: e => out.value = text(e.target.value) }), out) }
  const voices = VOICES.some(v => v[0] === s.voice) ? VOICES : [[s.voice, s.voice], ...VOICES]
  const hear = button('Écouter ici', 'headphones', async () => {
    const f = form.elements, r = await api(path('/preview'), 'POST', { text: `Bonjour, je suis ${f.name.value || 'votre lapin'}. Mes oreilles sont formelles.`, voice: f.voice.value, speed: +f.speed.value, pitch: +f.pitch.value })
    if (r) listen(URL.createObjectURL(await r.blob()))
  })
  form.append(
    el('div.stack',
      card('Le lapin', 'rabbit', field('Son nom', input('name', s.name, { required: true, maxLength: 60 })),
        store.status.rabbits.length > 1 && field('Marié avec', select([['', 'Personne'], ...store.status.rabbits.filter(r => r.mac !== store.mac).map(r => [r.mac, r.settings.name])], s.partner, { name: 'partner' }), 'À régler aussi chez l’autre : leurs oreilles se recopient.'),
        field('Ses couleurs quand il joue', select(PALETTES.map((n, i) => [i, n]), s.palette, { name: 'palette' }))),
      card('Sa voix', 'mic', el('p.soft', store.status.natural ? 'La voix naturelle est installée : ces réglages ne servent que si elle ne répond pas.' : 'La voix simple. Le guide explique comment installer une voix naturelle.'),
        field('Voix', select(voices, s.voice, { name: 'voice' })),
        el('div.pair', field('Vitesse', slider('speed', s.speed, 80, 300, v => v)), field('Hauteur', slider('pitch', s.pitch, 0, 99, v => v))), hear,
        field('Jingle avant de parler', select([['', 'Aucun'], ...store.status.jingles.map(j => [j, jingleName(j)])], s.signature, { name: 'signature' }))),
      card('Ses surprises', 'sparkles', field('Vos phrases à vous, une par ligne', el('textarea', { name: 'sayings', rows: 5, value: (s.sayings || []).join('\n'), placeholder: 'Qui a mangé le dernier biscuit ?' }), 'Il les mélange aux siennes.'))),
    el('div.stack',
      card('Le ciel', 'cloud', field('Ville', input('city', s.city, { placeholder: 'Paris' }), 'Pour la météo et l’air, par Open-Meteo. Rien n’est demandé sans ville.'),
        check('Montrer la météo sur son ventre', s.showWeather, null), check('Montrer la qualité de l’air', s.showAir, null)),
      card('L’heure', 'clock', check('Annoncer chaque heure', s.clock, null, 'Pas quand il dort.')),
      card('La bourse', 'trending-up', field('Valeur suivie', input('stock', s.stock, { placeholder: '^FCHI' }), 'Un code de Yahoo Finance : ^FCHI pour le CAC 40.')),
      card('Le courrier', 'mail', el('p.soft', 'Son ventre montre combien de mails ne sont pas lus. Utilisez un mot de passe d’application.'),
        field('Serveur IMAP', input('host', s.mail.host, { placeholder: 'imap.exemple.fr' })), el('div.pair', field('Identifiant', input('user', s.mail.user, { autocomplete: 'off' })), field('Mot de passe', input('password', '', { type: 'password', autocomplete: 'new-password', placeholder: s.mail.host ? 'inchangé si vide' : '' }))),
        check('Annoncer les nouveaux mails', s.sayMail, null))),
    el('div.savebar', { hidden: true }, el('span.grow', 'Des réglages ont changé.'), button('Annuler', null, () => { root.leaveFreely = true; dispatchEvent(new Event('hashchange')) }), el('button.btn.main', icon('check'), 'Enregistrer')))
  for (const [i, n] of ['showWeather', 'showAir', 'clock', 'sayMail'].entries()) form.querySelectorAll('.switch input')[i].name = n
  const bar = $('.savebar', form), touched = () => { bar.hidden = false }
  form.addEventListener('input', touched); form.addEventListener('change', touched)
  form.onsubmit = async e => {
    e.preventDefault()
    const f = form.elements, bad = $(':invalid:not(form)', form)
    if (bad) return bad.reportValidity()
    if (await save({
      name: f.name.value, partner: f.partner ? f.partner.value : settings().partner, palette: +f.palette.value, voice: f.voice.value, speed: +f.speed.value, pitch: +f.pitch.value, signature: f.signature.value,
      sayings: f.sayings.value.split('\n'), city: f.city.value.trim(), stock: f.stock.value.trim(), showWeather: f.showWeather.checked, showAir: f.showAir.checked, clock: f.clock.checked, sayMail: f.sayMail.checked,
      mail: { host: f.host.value.trim(), user: f.user.value, password: f.password.value },
    }, 'Réglages enregistrés')) { bar.hidden = true; f.password.value = '' }
  }
  root.append(form)
  const update = () => {}
  update.dirty = () => !bar.hidden && !root.leaveFreely
  return update
}
