#!/usr/bin/env python3
"""Régénère les galeries et les journaux de chantier à partir de realisations.json.

Usage (depuis la racine du dépôt) : python3 outils/generer-realisations.py

Blocs remplacés dans les pages HTML :
  <!-- REALISATIONS:DEBUT limite=3 --> ... <!-- REALISATIONS:FIN -->
      cartes des réalisations, de la plus récemment mise à jour à la plus ancienne
      (« limite » facultative : nombre maximal de cartes) ;
  <!-- JOURNAL:DEBUT --> ... <!-- JOURNAL:FIN -->
      journal de chantier de la réalisation dont la page contient le bloc
      (étapes de la plus récente à la plus ancienne, numérotées dans l'ordre chronologique).

  <!-- ACTUALITES:DEBUT limite=3 --> ... <!-- ACTUALITES:FIN -->
      flux d'actualités : annonces d'actualites.json + chaque étape de chantier de
      realisations.json (une étape publiée = une actualité), de la plus récente à la plus ancienne.
Le flux RSS flux.xml est réécrit à chaque exécution.

Chaque réalisation porte un identifiant « #<numero> <client> » (ex. « #1 Famille G »),
affiché sur sa carte et en tête de son journal. Tout est écrit en HTML statique :
moteurs de recherche et assistants IA lisent le contenu sans exécuter de JavaScript.
"""
import html
import json
import pathlib
import re

RACINE = pathlib.Path(__file__).resolve().parent.parent
MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août',
        'septembre', 'octobre', 'novembre', 'décembre']
e = lambda t: html.escape(str(t), quote=True)


def identifiant(r):
    return f'#{r["numero"]} {r["client"]}'


def date_fr(iso):
    a, m, j = iso.split('-')
    return f'{int(j)} {MOIS[int(m) - 1]} {a}'


def derniere_maj(r):
    return max([s['date'] for s in r.get('journal', [])] or [r.get('date', '')])


def libelle(etape):
    """Date affichée d'une étape : « date_libelle » si présent (ex. « Été 2026 »,
    date volontairement imprécise), sinon la date complète. « date » sert au tri."""
    return etape.get('date_libelle') or date_fr(etape['date'])


def libelle_maj(r):
    etapes = sorted(r.get('journal', []), key=lambda s: s['date'])
    return libelle(etapes[-1]) if etapes else date_fr(r.get('date', ''))


def prefixe_maj(r):
    etapes = sorted(r.get('journal', []), key=lambda s: s['date'])
    return 'Mis à jour en' if etapes and etapes[-1].get('date_libelle') else 'Mis à jour le'


def image(nom, largeur, hauteur, alt):
    return [
        '<picture>',
        f'  <source srcset="assets/img/{e(nom)}.webp" type="image/webp">',
        f'  <img src="assets/img/{e(nom)}.jpg" alt="{e(alt)}" width="{largeur}" height="{hauteur}" loading="lazy">',
        '</picture>',
    ]


def carte(r):
    tags = ' · '.join(e(t) for t in [identifiant(r)] + r.get('etiquettes', []))
    lignes = ['<article class="project-card">', f'  <a href="{e(r["page"])}">']
    lignes += ['    ' + l for l in image(r['image'], r['largeur'], r['hauteur'], r['alt'])]
    lignes += [
        '    <div class="project-card-body">',
        f'      <span class="project-card-tag">{tags}</span>',
        f'      <h3>{e(r["titre"])}</h3>',
        f'      <p>{e(r["resume"])}</p>',
        f'      <span class="project-card-update">{prefixe_maj(r)} {e(libelle_maj(r)).lower() if prefixe_maj(r).endswith("en") else e(libelle_maj(r))}</span>',
        '      <span class="project-card-more">Lire l\'article →</span>',
        '    </div>',
        '  </a>',
        '</article>',
    ]
    return lignes


def journal(r):
    etapes = list(enumerate(sorted(r.get('journal', []), key=lambda s: s['date']), start=1))
    lignes = [f'<p class="journal-meta">{e(identifiant(r))} · {len(etapes)} étape(s) · dernière mise à jour {("en " + libelle_maj(r).lower()) if prefixe_maj(r).endswith("en") else ("le " + libelle_maj(r))}</p>',
              '<ol class="journal" reversed>']
    for n, s in reversed(etapes):
        lignes += [
            f'  <li class="journal-step" id="etape-{n}">',
            '    <div class="journal-head">',
            f'      <span class="journal-num">Étape {n}</span>',
            f'      <time datetime="{e(s["date"][:4] if s.get("date_libelle") else s["date"])}">{e(libelle(s))}</time>',
            '    </div>',
            f'    <h3>{e(s["titre"])}</h3>',
            f'    <p>{e(s["texte"])}</p>',
        ]
        if s.get('photos'):
            lignes.append('    <div class="journal-photos">')
            for p in s['photos']:
                lignes.append('      <figure>')
                lignes += ['        ' + l for l in image(p['image'], p['largeur'], p['hauteur'], p['alt'])]
                lignes += [f'        <figcaption>{e(p["legende"])}</figcaption>', '      </figure>']
            lignes.append('    </div>')
        lignes.append('  </li>')
    lignes.append('</ol>')
    return lignes


SITE = 'https://hdsb-xp.com/'
JOURS_RSS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
MOIS_RSS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def resume(texte, n=220):
    return texte if len(texte) <= n else texte[:n].rsplit(' ', 1)[0].rstrip(' ,;:') + '…'


def flux_actualites(realisations, annonces):
    """Liste unique d'actualités : annonces manuelles + étapes de chantier."""
    items = []
    for a in annonces:
        items.append({'date': a['date'], 'libelle': a.get('date_libelle') or date_fr(a['date']),
                      'flou': bool(a.get('date_libelle')), 'categorie': a.get('categorie', 'Annonce'),
                      'titre': a['titre'], 'texte': a['texte'], 'lien': a.get('lien', 'actualites.html'),
                      'photo': a.get('photo')})
    for r in realisations:
        for n, s in enumerate(sorted(r.get('journal', []), key=lambda x: x['date']), start=1):
            items.append({'date': s['date'], 'libelle': libelle(s), 'flou': bool(s.get('date_libelle')),
                          'categorie': f'Chantier {identifiant(r)}',
                          'titre': f'{identifiant(r)} · {s["titre"]}', 'texte': resume(s['texte']),
                          'lien': f'{r["page"]}#etape-{n}', 'photo': (s.get('photos') or [None])[0]})
    # À date égale, l'étape ajoutée en dernier apparaît en premier.
    return sorted(reversed(items), key=lambda i: i['date'], reverse=True)


def carte_actu(a):
    lignes = ['<article class="news-card">', f'  <a href="{e(a["lien"])}">']
    if a.get('photo'):
        p = a['photo']
        lignes += ['    ' + l for l in image(p['image'], p['largeur'], p['hauteur'], p['alt'])]
    dt = a['date'][:4] if a['flou'] else a['date']
    lignes += [
        '    <div class="news-card-body">',
        f'      <span class="news-card-meta"><span class="news-card-cat">{e(a["categorie"])}</span> · <time datetime="{e(dt)}">{e(a["libelle"])}</time></span>',
        f'      <h3>{e(a["titre"])}</h3>',
        f'      <p>{e(a["texte"])}</p>',
        '      <span class="project-card-more">Lire la suite →</span>',
        '    </div>',
        '  </a>',
        '</article>',
    ]
    return lignes


def ecrire_rss(items):
    def pub(iso):
        import datetime
        d = datetime.date.fromisoformat(iso)
        return f'{JOURS_RSS[d.weekday()]}, {d.day:02d} {MOIS_RSS[d.month - 1]} {d.year} 09:00:00 +0100'
    x = lambda t: html.escape(str(t), quote=False)
    lien_abs = lambda l: SITE if l in ('./', '') else SITE + l.lstrip('./')
    corps = []
    for a in items:
        corps += ['  <item>', f'    <title>{x(a["titre"])}</title>', f'    <link>{x(lien_abs(a["lien"]))}</link>',
                  f'    <guid isPermaLink="false">{x(a["date"] + " " + a["titre"])}</guid>',
                  f'    <pubDate>{pub(a["date"])}</pubDate>', f'    <category>{x(a["categorie"])}</category>',
                  f'    <description>{x(a["texte"])}</description>', '  </item>']
    rss = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">', '<channel>',
           '  <title>HDSB Expédition : actualités et chantiers</title>', f'  <link>{SITE}actualites.html</link>',
           f'  <atom:link href="{SITE}flux.xml" rel="self" type="application/rss+xml"/>',
           "  <description>Actualités d'HDSB Expédition : avancement des chantiers de véhicules d'expédition, salons et annonces.</description>",
           '  <language>fr-FR</language>',
           f'  <lastBuildDate>{pub(items[0]["date"]) if items else ""}</lastBuildDate>'] + corps + ['</channel>', '</rss>', '']
    (RACINE / 'flux.xml').write_text('\n'.join(rss), encoding='utf-8')


def remplacer(texte, nom, rendu):
    motif = re.compile(r'(<!-- ' + nom + r':DEBUT(?: limite=(\d+))? -->\n)(.*?)(\s*<!-- ' + nom + r':FIN -->)', re.S)

    def sub(m):
        debut = texte.rfind('\n', 0, m.start()) + 1
        indent = re.match(r'\s*', texte[debut:m.start()]).group(0)
        lignes = rendu(int(m.group(2)) if m.group(2) else None)
        return m.group(1) + '\n'.join(indent + l for l in lignes) + m.group(4)

    return motif.sub(sub, texte)


def main():
    realisations = json.loads((RACINE / 'realisations.json').read_text(encoding='utf-8'))
    realisations.sort(key=derniere_maj, reverse=True)
    fichier_actus = RACINE / 'actualites.json'
    annonces = json.loads(fichier_actus.read_text(encoding='utf-8')) if fichier_actus.exists() else []
    actus = flux_actualites(realisations, annonces)
    ecrire_rss(actus)
    for page in sorted(RACINE.glob('*.html')):
        texte = page.read_text(encoding='utf-8')
        nouveau = remplacer(texte, 'REALISATIONS',
                            lambda limite: [l for r in (realisations[:limite] if limite else realisations) for l in carte(r)])
        nouveau = remplacer(nouveau, 'ACTUALITES',
                            lambda limite: [l for a in (actus[:limite] if limite else actus) for l in carte_actu(a)])
        projet = next((r for r in realisations if r['page'] == page.name), None)
        if projet:
            nouveau = remplacer(nouveau, 'JOURNAL', lambda _: journal(projet))
        if nouveau != texte:
            page.write_text(nouveau, encoding='utf-8')
            print(f'{page.name} : mis à jour')


if __name__ == '__main__':
    main()
