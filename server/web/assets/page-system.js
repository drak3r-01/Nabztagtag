import { el, icon, button, field, card, api, ask, when, copy, plural, $ } from './ui.js'
import { store, rabbit, settings, path, load, choose } from './store.js'
import { setup } from './page-setup.js'

const version = v => v > 1e9 ? 'du ' + new Date(v * 1000).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }) + ' (' + v + ')' : v // numbered by the date it was built
function ssid(b) { try { /* the rabbit's own padding is wrong */ return new TextDecoder().decode(Uint8Array.from(atob(b.replace(/=+$/, '')), c => c.charCodeAt(0))) } catch { return '' } }
const pick = (accept, then) => { const i = el('input', { type: 'file', accept, onchange: () => i.files[0] && then(i.files[0]) }); i.click() }

export function system(root) {
  const health = el('ul.health'), facts = el('dl'), firmware = el('div'), snippet = el('div')
  const restore = () => pick('.json,application/json', async f => { if (await ask('Restaurer cette sauvegarde ?', 'Elle remplace les réglages des lapins qu’elle contient.', 'Restaurer', true) && await api('backup', 'PUT', f, 'Réglages restaurés')) load() })
  root.append(el('div.columns',
    el('div.stack', card('Santé', 'heart', health), card('Fiche', 'rabbit', facts),
      card('Sauvegarde', 'hard-drive', el('p.soft', 'Tous les réglages, mots de passe compris : gardez ce fichier pour vous. Les sons et la clé du serveur n’y sont pas.'),
        el('div.row', el('a.btn', { href: 'api/backup', download: '' }, icon('download'), 'Télécharger'), button('Restaurer', 'upload', restore)))),
    el('div.stack', card('Firmware', 'cpu', firmware),
      card('Piloter d’ailleurs', 'webhook', el('p.soft', 'Home Assistant, un script, un raccourci de téléphone : tout ce que fait cette page passe par une API.'), snippet),
      card('Autres lapins', 'users', el('div.row', button('Ajouter un lapin', 'plus', () => setup(true)), button('Oublier celui-ci', 'trash-2', async () => {
        if (await ask(`Oublier ${settings().name} ?`, 'Tous ses réglages sont effacés. Débranchez-le d’abord.', 'Oublier', true) && await api('rabbits/' + store.mac, 'DELETE', undefined, 'Oublié')) { choose(undefined, true); location.hash = '#/'; load() }
      }))))))

  let shown = ''
  return () => {
    const r = rabbit(), s = r.settings, st = r.state || {}, status = store.status, key = JSON.stringify([r.online, r.since, st, s.firmware, status.firmware, s.name, s.city, status.locked])
    if (key === shown) return
    shown = key
    const stale = st.bytecode_revision && st.bytecode_revision.trim() !== status.bytecode
    const line = (ok, text, hint) => el('li', { class: ok ? 'ok' : 'warn' }, icon(ok ? 'check' : 'triangle-alert'), el('div', el('b', text), hint && el('small', hint)))
    health.replaceChildren(
      line(r.online, r.online ? 'Connecté depuis ' + when(r.since) : 'Déconnecté', !r.online && 'Vérifiez qu’il est branché, et que son Wi-Fi et l’adresse du serveur sont bons.'),
      line(!stale, stale ? 'Un nouveau programme l’attend' : st.bytecode_revision ? 'Son programme est à jour' : 'Programme fourni par ce serveur', stale && 'Débranchez-le et rebranchez-le : il le télécharge en démarrant.'),
      line(status.locked, status.locked ? 'Ce site demande un mot de passe' : 'Ce site n’a pas de mot de passe', !status.locked && 'Toute personne sur votre réseau peut commander le lapin. Ajoutez PASSWORD dans le fichier .env.'),
      line(true, status.natural ? 'Voix naturelle installée' : 'Voix simple', !status.natural && 'Piper donne une vraie voix (voir le guide).'))
    const wait = r.online ? 'il le dira une fois au repos' : 'pas encore connu'
    facts.replaceChildren(...[['Adresse MAC', store.mac.match(/../g).join(':')], ['Adresse IP', st.net_ip], ['Wi-Fi', st.wifi_ssid && ssid(st.wifi_ssid)], ['Sécurité', ['aucune', 'WEP 64', 'WEP 128', 'WPA'][st.wifi_crypt]], ['Serveur réglé', st.server_url], ['Programme', st.bytecode_revision], ['Firmware', s.firmware ? 'moderne, ' + version(s.firmware) : st.firmware_name || 'd’origine']]
      .flatMap(([k, v]) => [el('dt', k), el('dd', v || wait)]))
    const upload = button(status.firmware ? 'Remplacer le fichier' : 'Déposer un firmware signé', 'upload', () => pick('.bin', async f => { if (await api('firmware', 'PUT', f, 'Firmware reçu')) load() }))
    const newer = s.firmware && status.firmware && +status.firmware > +s.firmware
    firmware.replaceChildren(...(s.firmware ? [
      el('div.versions', el('div', el('small', 'Sur le lapin'), el('b', version(s.firmware))), icon('play'), el('div', el('small', 'Sur le serveur'), el('b', status.firmware ? version(status.firmware) : 'aucun'))),
      el('div.row', upload, el('button.btn', { type: 'button', class: newer ? 'main' : '', disabled: !r.online || !status.firmware, async onclick() {
        if (await ask('Mettre à jour le lapin ?', `Version ${version(status.firmware)}. Laissez-le branché : il redémarre, télécharge, vérifie la signature et revient après quelques minutes.`, 'Mettre à jour') && await api(path('/firmware'), 'POST', undefined, 'Demandé, le lapin redémarre')) load()
      } }, icon('refresh-cw'), 'Mettre à jour'))]
      : st.model === 'luno' ? [el('p', 'Luno se met à jour sur sa propre page :'), el('a.btn', { href: 'http://luno.local', target: '_blank', rel: 'noopener' }, 'luno.local')]
      : [el('p', 'Ce lapin a son firmware d’origine. Tout ce site marche avec lui, et rien ici ne peut le modifier.'), el('p.soft', 'Un firmware moderne (WPA2, WPA3, mises à jour à distance) est en préparation. Il n’a encore tourné sur aucun vrai lapin : ne l’installez pas.')]),
      ...(st.model === 'luno' ? [] : [el('details', el('summary', 'Pour construire le firmware moderne'), el('p.soft', 'Il n’exécute que les programmes signés par ce serveur. Cette clé publique sert à le construire ; gardez une copie de program.key, dans le dossier de données du serveur.'),
        el('div.row', el('a.btn', { href: 'api/program.pub', download: 'program.pub' }, icon('key-round'), 'Clé publique'), !s.firmware && upload))]))
    const code = `curl${status.locked ? ' -u x:MOT_DE_PASSE' : ''} -X POST ${location.origin}/api/${path('/action')} -d '{"type":"say","value":"Le linge est prêt"}'`
    snippet.replaceChildren(el('pre', el('code', code)), button('Copier', 'copy', () => copy(code)))
  }
}
