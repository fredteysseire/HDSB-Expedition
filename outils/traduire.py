#!/usr/bin/env python3
"""Génère les versions anglaise (/en/) et allemande (/de/) du site à partir des pages françaises.

Les pages françaises restent la seule source : ne jamais modifier en/ ou de/ à la main.
  python3 outils/traduire.py           génère les pages ; liste les textes sans traduction
  python3 outils/traduire.py --liste   affiche les textes français à traduire

Traductions : traductions/en.json et traductions/de.json, { texte français : traduction }.
Un texte nouveau ou modifié sans traduction reste en français et le script le signale.
Dépendance : beautifulsoup4 et lxml.
"""
import copy, json, re, sys
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Comment

RACINE = Path(__file__).resolve().parent.parent
SITE = 'https://hdsb-xp.com/'
PAGES = ['index.html', 'contact.html', 'merci.html', 'mentions-legales.html', 'actualites.html', 'realisations.html',
         'realisation-man-tgm-18-320-vehicule-expedition.html', 'realisation-man-tgm-18-320-faux-chassis-pivots.html',
         'realisation-man-le-220-vehicule-expedition-occasion.html']
LANGUES = {'en': 'en_GB', 'de': 'de_DE'}
EN_LIGNE = {'a', 'strong', 'em', 'b', 'i', 'span', 'br', 'small', 'sup', 'time', 'code', 'abbr'}
SAUTE = {'script', 'style', 'svg', 'noscript'}
ATTRS = ('alt', 'title', 'aria-label', 'placeholder')
METAS = {'description', 'og:title', 'og:description', 'og:image:alt', 'twitter:title', 'twitter:description'}
LD = {'name', 'description', 'headline', 'text', 'caption', 'slogan', 'jobTitle', 'serviceType', 'knowsAbout', 'about', 'alternateName', 'areaServed', 'itemOffered', 'articleSection', 'keywords'}
norm = lambda t: re.sub(r'\s+', ' ', t).strip()
lettres = lambda t: re.search(r'[A-Za-zÀ-ÿ]{2}', re.sub(r'<[^>]+>', '', t))


def feuille(el):
    """Bloc de texte à traduire d'un seul tenant : il contient du texte et seulement des balises en ligne."""
    if any(c.name and c.name not in EN_LIGNE for c in el.descendants):
        return False
    return any(isinstance(c, NavigableString) and not isinstance(c, Comment) and c.strip() for c in el.children)


def blocs(el):
    for c in list(el.children):
        if isinstance(c, Comment) or not (c.name or c.strip()):
            continue
        if not c.name:
            yield 'texte', c
        elif c.name in SAUTE or c.has_attr('data-langues'):
            continue
        elif feuille(c):
            yield 'bloc', c
        else:
            yield from blocs(c)


def parcourir(soupe, tr):
    """Applique tr(texte) à chaque texte visible, attribut, balise meta et donnée structurée."""
    if soupe.title:
        soupe.title.string = tr(norm(soupe.title.string))
    for m in soupe.find_all('meta'):
        if (m.get('name') or m.get('property')) in METAS:
            m['content'] = tr(norm(m['content']))
    for el in soupe.body.find_all(True):
        for a in ATTRS:
            if el.get(a) and lettres(el[a]) and not el.has_attr('data-langues') and not el.find_parent(attrs={'data-langues': True}):
                el[a] = tr(norm(el[a]))
    for genre, el in list(blocs(soupe.body)):
        if genre == 'texte':
            if lettres(el):
                brut = str(el); g, d = re.match(r'\s*', brut)[0], re.search(r'\s*$', brut)[0]
                el.replace_with(g + tr(norm(brut)) + d)
        else:
            html = norm(el.decode_contents())
            if lettres(html):
                neuf = tr(html)
                if neuf != html:
                    el.clear()
                    for n in list(BeautifulSoup('<div>' + neuf + '</div>', 'html.parser').div.contents):
                        el.append(n.extract())
    for s in soupe.find_all('script', type='application/ld+json'):
        def ld(v, k=''):
            if isinstance(v, dict): return {q: ld(w, q) for q, w in v.items()}
            if isinstance(v, list): return [ld(w, k) for w in v]
            return tr(norm(v)) if isinstance(v, str) and k in LD and lettres(v) and not v.startswith('http') else v
        s.string = '\n' + json.dumps(ld(json.loads(s.string)), ensure_ascii=False, indent=2) + '\n'


def lire(page):
    return BeautifulSoup((RACINE / page).read_text(encoding='utf-8'), 'lxml')


def textes():
    vus = {}
    for page in PAGES:
        parcourir(lire(page), lambda t: vus.setdefault(t, t))
    return list(vus)


# ---------- règles : dates, projets, extraits ----------
MOIS = 'janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split()
MOIS_T = {'en': 'January February March April May June July August September October November December'.split(),
          'de': 'Januar Februar März April Mai Juni Juli August September Oktober November Dezember'.split()}
MOTS = {'en': {'fam': 'Family', 'cours': 'In progress', 'fini': 'Completed', 'occ': 'Used', 'neuf': 'New', 'maj': 'Updated', 'etape': 'Stage', 'etapes': ('stage', 'stages'), 'dern': 'last updated', 'projet': 'Project', 'chantier': 'Build', 'annonce': 'Announcement'},
        'de': {'fam': 'Familie', 'cours': 'In Arbeit', 'fini': 'Fertiggestellt', 'occ': 'Gebraucht', 'neuf': 'Neu', 'maj': 'Aktualisiert am', 'etape': 'Schritt', 'etapes': ('Schritt', 'Schritte'), 'dern': 'zuletzt aktualisiert am', 'projet': 'Projekt', 'chantier': 'Projekt', 'annonce': 'Mitteilung'}}
WA = {'en': "Hello HDSB Expédition, I would like to talk to you about my expedition vehicle project.",
      'de': "Guten Tag HDSB Expédition, ich möchte mit Ihnen über mein Expeditionsfahrzeug-Projekt sprechen."}
AVIS = {'en': 'This translation is provided for information. In case of any discrepancy, the <a href="../mentions-legales.html" hreflang="fr">French version</a> prevails.',
        'de': 'Diese Übersetzung dient der Information. Bei Abweichungen ist die <a href="../mentions-legales.html" hreflang="fr">französische Fassung</a> maßgeblich.'}
IDENTIQUES = re.compile(r"^(HDSB.*|Vanlife Expo( Bordeaux)?|Iveco|Mercedes|MAN( (TGM|LE)[ \d.x]*)?|Tatra|José( Modesto)?|Fred|Frédéric Teysseire|WhatsApp|OVH SAS|overland|contact@hdsb-xp\.com|© .*HDSB Expédition)$")


def date_tr(t, l):
    def f(m):
        nom = MOIS_T[l][MOIS.index(m[2].lower())]
        return f'{int(m[1])} {nom} {m[3]}' if l == 'en' else f'{int(m[1])}. {nom} {m[3]}'
    return re.sub(r'(\d{1,2}) (' + '|'.join(MOIS) + r') (\d{4})', f, t)


def traducteur(l, manque):
    D = json.loads((RACINE / 'traductions' / f'{l}.json').read_text(encoding='utf-8')); M = MOTS[l]
    fam = lambda t: re.sub(r'\bFamille (?=[A-Z]\b)', M['fam'] + ' ', t)

    def tr(t):
        if t in D: return D[t]
        if IDENTIQUES.match(t): return t
        if re.fullmatch(r'\d{1,2} \S+ \d{4}', t): return date_tr(t, l)
        m = re.fullmatch(r'Mis à jour le (.+)', t)
        if m: return f"{M['maj']} {date_tr(m[1], l)}"
        m = re.fullmatch(r'Étape (\d+)', t)
        if m: return f"{M['etape']} {m[1]}"
        m = re.fullmatch(r'(#\d+ Famille [A-Z]) · (\d+) étape\(s\) · dernière mise à jour le (.+)', t)
        if m: return f"{fam(m[1])} · {m[2]} {M['etapes'][int(m[2]) > 1]} · {M['dern']} {date_tr(m[3], l)}"
        m = re.fullmatch(r'(<span class="news-card-cat">)(.+?)(</span> · <time [^>]*>)(.+)(</time>)', t)
        if m:
            cat = M['annonce'] if m[2] == 'Annonce' else fam(m[2]).replace('Chantier', M['chantier'])
            return m[1] + cat + m[3] + (D.get(m[4]) or date_tr(m[4], l)) + m[5]
        if t.endswith('…') and len(t) > 100:  # extrait d'un texte déjà traduit : coupé au même endroit, au mot près
            for k, v in D.items():
                if k.startswith(t[:-1]):
                    return re.sub(r'[\s,;:.]*\s\S*$', '', v[:220]) + '…'
        if ' · ' in t:
            mots = {'En cours': M['cours'], 'Terminé': M['fini'], 'Occasion': M['occ'], 'Neuf': M['neuf']}
            out = []
            for p in t.split(' · '):
                q = mots.get(p) or D.get(p) or (fam(p) if re.fullmatch(r'(#\d+ )?Famille [A-Z]', p) else None) or (p.replace('Projet', M['projet']) if re.fullmatch(r'Projet #\d+', p) else None) or (p if IDENTIQUES.match(p) or re.fullmatch(r'\dx\d', p) else None)
                if q is None: break
                out.append(q)
            else:
                return ' · '.join(out)
        if re.fullmatch(r'#\d+ Famille [A-Z](, MAN .+)?', t): return fam(t)
        manque.setdefault(t, None); return t
    return tr


# ---------- drapeaux et liens entre langues ----------
DRAPEAUX = {
    'fr': ('Français', '<path fill="#fff" d="M0 0h30v20H0z"/><path fill="#0a3a94" d="M0 0h10v20H0z"/><path fill="#d8222f" d="M20 0h10v20H20z"/>'),
    'en': ('English', '<path fill="#0b2a6f" d="M0 0h30v20H0z"/><path stroke="#fff" stroke-width="4" d="m0 0 30 20M30 0 0 20"/><path stroke="#cf1b2b" stroke-width="1.6" d="m0 0 30 20M30 0 0 20"/><path stroke="#fff" stroke-width="6.6" d="M15 0v20M0 10h30"/><path stroke="#cf1b2b" stroke-width="4" d="M15 0v20M0 10h30"/>'),
    'de': ('Deutsch', '<path fill="#0c0c0c" d="M0 0h30v6.7H0z"/><path fill="#d8101a" d="M0 6.7h30v6.6H0z"/><path fill="#ffce00" d="M0 13.3h30V20H0z"/>')}
adresse = lambda l, page: SITE + ('' if l == 'fr' else l + '/') + ('' if page == 'index.html' else page)


def selecteur(l, page):
    haut = '' if l == 'fr' else '../'
    liens = []
    for c in DRAPEAUX:
        if c != l:
            cible = haut + ('' if c == 'fr' else c + '/') + ('' if page == 'index.html' else page) or './'
            nom, dessin = DRAPEAUX[c]
            liens.append(f'<a href="{cible}" hreflang="{c}" lang="{c}" aria-label="{nom}" title="{nom}"><svg viewBox="0 0 30 20" width="27" height="18" aria-hidden="true" focusable="false">{dessin}</svg></a>')
    titre = {'fr': 'Autres langues', 'en': 'Other languages', 'de': 'Andere Sprachen'}[l]
    return f'<div class="langues" data-langues role="group" aria-label="{titre}">' + ''.join(liens) + '</div>'


def alternatives(page):
    return ''.join(f'<link rel="alternate" hreflang="{c}" href="{adresse(c, page)}">\n' for c in DRAPEAUX) + f'<link rel="alternate" hreflang="x-default" href="{adresse("fr", page)}">\n'


def preparer_francais(page):
    """Pose (ou met à jour) les drapeaux et les balises hreflang dans la page française."""
    f = RACINE / page; t = avant = f.read_text(encoding='utf-8')
    t = re.sub(r'<link rel="alternate" hreflang="[^\n]*\n', '', t); t = re.sub(r'    <div class="langues".*?</div>\n', '', t)
    t, n = re.subn(r'(?=    <a class="header-ig")', lambda m: '    ' + selecteur('fr', page) + '\n', t, count=1); assert n == 1, page
    if 'content="noindex"' not in t:
        t, n = re.subn(r'(<link rel="canonical"[^\n]*\n)', lambda m: m[1] + alternatives(page), t, count=1); assert n == 1, page
    if t != avant: f.write_text(t, encoding='utf-8')


def generer(l, page, manque):
    s = lire(page); tr = traducteur(l, manque)
    # Le mail reçu par HDSB reste lisible en français : la valeur envoyée est l'option française.
    for o in s.find_all('option'):
        if not o.has_attr('value'): o['value'] = norm(o.string)
    parcourir(s, tr)
    s.html['lang'] = l
    for el in s.find_all(['a', 'img', 'source', 'link', 'script', 'form']):
        for a in ('href', 'src', 'srcset', 'action'):
            v = el.get(a)
            if not v or re.match(r'(https?:|mailto:|tel:|data:|#|\./|\.\./)', v) or v.split('#')[0].split('?')[0] in PAGES: continue
            el[a] = ', '.join('../' + x.strip() for x in v.split(',')) if a == 'srcset' else '../' + v
        if el.name == 'a' and 'wa.me/33769816998?text=' in el.get('href', ''):
            from urllib.parse import quote
            el['href'] = 'https://wa.me/33769816998?text=' + quote(WA[l])
    def urls(v):
        if isinstance(v, dict): return {k: (urls(w) if k != '@id' or 'entreprise' not in str(w) and '#site' not in str(w) else w) for k, w in v.items()}
        if isinstance(v, list): return [urls(w) for w in v]
        if isinstance(v, str) and v.startswith(SITE):
            r = v[len(SITE):]; p = r.split('#')[0]
            if p in PAGES: return SITE + l + '/' + r
            if v == SITE: return SITE + l + '/'
        if v in ('fr', 'fr-FR'): return l
        return v
    for x in s.find_all('script', type='application/ld+json'):
        d = json.loads(x.string)
        for n in d.get('@graph', [d]):
            fixe = n.get('@id') == SITE + '#entreprise'
            if not fixe: n.update(urls(n))
        x.string = '\n' + json.dumps(d, ensure_ascii=False, indent=2) + '\n'
    c = s.find('link', rel='canonical')
    if c: c['href'] = adresse(l, page)
    for m in s.find_all('meta'):
        if m.get('property') == 'og:url': m['content'] = adresse(l, page)
        if m.get('property') == 'og:locale': m['content'] = LANGUES[l]
    d = s.find(attrs={'data-langues': True}); d.replace_with(BeautifulSoup(selecteur(l, page), 'html.parser'))
    form = s.find(id='contact-form')
    if form:
        form.insert(0, BeautifulSoup(f'\n<input type="hidden" name="langue" value="{l}">', 'html.parser'))
        t = s.find(id='telephone'); t['pattern'] = r'\s*(\+|00)[0-9 .\(\)\/\-]{7,22}'; t['placeholder'] = '+44 …' if l == 'en' else '+49 …'
    if page == 'mentions-legales.html':
        h1 = s.find('h1'); p = BeautifulSoup(f'<p class="lede">{AVIS[l]}</p>', 'html.parser'); h1.insert_after(p)
    html = str(s).replace('<!DOCTYPE html>', f'<!doctype html>\n<!-- Page générée par outils/traduire.py : ne pas modifier à la main -->', 1)
    (RACINE / l).mkdir(exist_ok=True); (RACINE / l / page).write_text(html + '\n', encoding='utf-8')


def plan_du_site():
    f = RACINE / 'sitemap.xml'; t = f.read_text(encoding='utf-8')
    t = re.sub(r'  <!-- LANGUES:DEBUT -->.*?<!-- LANGUES:FIN -->\n', '', t, flags=re.S)
    dates = dict(re.findall(r'<loc>https://hdsb-xp\.com/([^<]*)</loc><lastmod>([^<]*)', t)); lignes = []
    for l in LANGUES:
        for page in PAGES:
            cle = '' if page == 'index.html' else page
            if cle in dates: lignes.append(f'  <url><loc>{adresse(l, page)}</loc><lastmod>{dates[cle]}</lastmod></url>')
    t = t.replace('</urlset>', '  <!-- LANGUES:DEBUT -->\n' + '\n'.join(lignes) + '\n  <!-- LANGUES:FIN -->\n</urlset>'); f.write_text(t, encoding='utf-8')


if __name__ == '__main__':
    if '--liste' in sys.argv:
        print('\n'.join(textes())); sys.exit()
    for page in PAGES: preparer_francais(page)
    reste = 0
    for l in LANGUES:
        manque = {}
        for page in PAGES: generer(l, page, manque)
        reste += len(manque)
        print(f'{l} : {len(PAGES)} pages, {len(manque)} texte(s) sans traduction')
        for t in manque: print('   -', t)
    plan_du_site()
    sys.exit(1 if reste else 0)
