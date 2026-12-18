<?php
// Tableau de bord de la mesure d'audience (données de api/mesure.php).
// Accès par mot de passe envoyé en POST, aucun cookie, page non indexée.

date_default_timezone_set('Europe/Paris');
header('X-Robots-Tag: noindex, nofollow');
header('Cache-Control: no-store');

$empreinte = require __DIR__ . '/stats-acces.php';
$mdp = (string)($_POST['mdp'] ?? '');
$ok = $mdp !== '' && password_verify($mdp, $empreinte);
if ($mdp !== '' && !$ok) {
    sleep(2); // freine les essais répétés
}

$mois = (string)($_POST['mois'] ?? date('Y-m'));
if (!preg_match('/^\d{4}-\d{2}$/', $mois)) {
    $mois = date('Y-m');
}

function e($s) { return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8'); }

// Format JSON pour un relevé automatisé (même mot de passe).
if ($ok && ($_POST['format'] ?? '') === 'json') {
    header('Content-Type: application/json; charset=utf-8');
    $f = __DIR__ . '/data/stats-' . $mois . '.json';
    echo is_file($f) ? file_get_contents($f) : '{}';
    exit;
}

header('Content-Type: text/html; charset=utf-8');
?><!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Statistiques | HDSB Expédition</title>
<style>
  body { font-family: system-ui, sans-serif; background: #050b10; color: #e8edf2; margin: 0; padding: 24px 16px; }
  main { max-width: 900px; margin: 0 auto; }
  h1 { font-size: 1.4rem; } h2 { font-size: 1.05rem; margin-top: 2rem; color: #3d82ff; }
  table { width: 100%; border-collapse: collapse; font-size: .9rem; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #1c2733; }
  td.n { text-align: right; font-variant-numeric: tabular-nums; }
  .chiffres { display: flex; gap: 16px; flex-wrap: wrap; }
  .chiffres div { background: #0d1620; padding: 14px 18px; border-radius: 8px; }
  .chiffres strong { display: block; font-size: 1.6rem; }
  input, button { font: inherit; padding: 8px 10px; border-radius: 6px; border: 1px solid #2a3a4a; background: #0d1620; color: inherit; }
  button { background: #0057d1; border-color: #0057d1; cursor: pointer; }
  p.note { color: #8a99a8; font-size: .85rem; }
</style>
</head>
<body>
<main>
<h1>Statistiques du site</h1>
<?php if (!$ok): ?>
  <form method="post">
    <?php if ($mdp !== ''): ?><p>Mot de passe incorrect.</p><?php endif; ?>
    <input type="password" name="mdp" placeholder="Mot de passe" autocomplete="current-password" required>
    <button type="submit">Afficher</button>
  </form>
<?php else:
    $f = __DIR__ . '/data/stats-' . $mois . '.json';
    $stats = is_file($f) ? (json_decode(file_get_contents($f), true) ?: []) : [];
    ksort($stats);
    $total = 0; $entrees = 0; $pages = []; $sources = [];
    foreach ($stats as $j) {
        $total += $j['total'] ?? 0;
        $entrees += $j['entrees'] ?? 0;
        foreach ($j['pages'] ?? [] as $p => $n) { $pages[$p] = ($pages[$p] ?? 0) + $n; }
        foreach ($j['sources'] ?? [] as $s => $n) { $sources[$s] = ($sources[$s] ?? 0) + $n; }
    }
    arsort($pages); arsort($sources);
?>
  <form method="post">
    <input type="hidden" name="mdp" value="<?= e($mdp) ?>">
    <input type="month" name="mois" value="<?= e($mois) ?>">
    <button type="submit">Changer de mois</button>
  </form>
  <div class="chiffres" style="margin-top:20px">
    <div><strong><?= $entrees ?></strong>visites</div>
    <div><strong><?= $total ?></strong>pages vues</div>
  </div>
  <h2>D'où viennent les visiteurs</h2>
  <table><tr><th>Source</th><th class="n">Visites</th></tr>
  <?php foreach ($sources as $s => $n): ?><tr><td><?= e($s) ?></td><td class="n"><?= $n ?></td></tr><?php endforeach; ?>
  </table>
  <h2>Pages les plus vues</h2>
  <table><tr><th>Page</th><th class="n">Vues</th></tr>
  <?php foreach ($pages as $p => $n): ?><tr><td><?= e($p) ?></td><td class="n"><?= $n ?></td></tr><?php endforeach; ?>
  </table>
  <h2>Jour par jour</h2>
  <table><tr><th>Jour</th><th class="n">Visites</th><th class="n">Pages vues</th></tr>
  <?php foreach (array_reverse($stats, true) as $jour => $j): ?><tr><td><?= e($jour) ?></td><td class="n"><?= (int)($j['entrees'] ?? 0) ?></td><td class="n"><?= (int)($j['total'] ?? 0) ?></td></tr><?php endforeach; ?>
  </table>
  <p class="note">Mesure sans cookie : une « visite » est une arrivée sur le site depuis l'extérieur (ou un accès direct). Les robots et les navigateurs sans JavaScript ne sont pas comptés. Source « direct » : lien tapé, favori, application sans adresse d'origine.</p>
<?php endif; ?>
</main>
</body>
</html>
