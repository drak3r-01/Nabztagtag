import { el, icon, button, dialog, copy, $ } from './ui.js'
import { store } from './store.js'
import { stage } from './stage.js'

const address = () => location.host + '/vl'
const steps = () => [
  ['Vérifiez son Wi-Fi', el('span', 'Avec son firmware d’origine, il ne connaît que le 2,4 GHz ', el('b', 'ouvert, en WEP ou en WPA (TKIP)'), '. En WPA2 ou WPA3, il lui faut un petit point d’accès à part.')],
  ['Mettez-le en mode réglage', 'Débranchez-le, appuyez sur sa tête et rebranchez-le sans lâcher, jusqu’à ce que ses lumières passent au bleu.'],
  ['Rejoignez son réseau', el('span', 'Sur votre téléphone, choisissez le Wi-Fi ', el('b', 'NabaztagXX'), ', puis ouvrez ', el('code', 'http://192.168.0.1'), '.')],
  ['Donnez-lui votre Wi-Fi et cette adresse', el('div', 'Dans les réglages avancés, champ « Violet Platform » :', el('div.address', el('code', address()), button('Copier', 'copy', () => copy(address()), 'small')),
    /^(localhost|127\.)/.test(location.host) && el('p.warn-text', 'Attention : « localhost » n’a de sens que sur cette machine. Ouvrez ce site par son adresse IP pour lire la bonne adresse ici.'))],
  ['Enregistrez et attendez', 'Il redémarre, télécharge son programme et apparaît ici tout seul.'],
]
const guide = () => el('ol.setup-steps', steps().map(([t, d]) => el('li', el('b', t), el('div', d))))

/** The page of a server that has not met its rabbit yet; or the same in a dialog. */
export function setup(more) {
  if (more === true) return dialog({ title: 'Ajouter un lapin', ico: 'rabbit', body: guide(), ok: null, wide: true })
  const root = more, scene = stage()
  scene.className = 'stage hero'
  scene.querySelector('.stage-top').replaceChildren(el('div', el('h1', 'Bienvenue au terrier'), el('p.state.asleep', el('i'), 'En attente de votre lapin')))
  scene.querySelector('.stage-bottom').replaceChildren()
  root.append(el('div.welcome', scene, el('section.card', el('h2', 'Réveillez votre lapin'), guide())))
  return () => {}
}
