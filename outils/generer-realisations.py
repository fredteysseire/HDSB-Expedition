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
    for page in sorted(RACINE.glob('*.html')):
        texte = page.read_text(encoding='utf-8')
        nouveau = remplacer(texte, 'REALISATIONS',
                            lambda limite: [l for r in (realisations[:limite] if limite else realisations) for l in carte(r)])
        projet = next((r for r in realisations if r['page'] == page.name), None)
        if projet:
            nouveau = remplacer(nouveau, 'JOURNAL', lambda _: journal(projet))
        if nouveau != texte:
            page.write_text(nouveau, encoding='utf-8')
            print(f'{page.name} : mis à jour')


if __name__ == '__main__':
    main()
