<?php
// Mesure d'audience minimale, sans cookie et sans donnée personnelle.
// Reçoit un signal envoyé par js/main.js à chaque page vue et incrémente des compteurs
// agrégés par jour : page vue, source (site d'origine ou paramètre utm_source).
// Rien n'est stocké sur le terminal du visiteur, aucune adresse IP ni identifiant n'est conservé.

date_default_timezone_set('Europe/Paris');
header('Content-Type: text/plain; charset=utf-8');
header('X-Robots-Tag: noindex');

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    http_response_code(405);
    exit;
}

// Robots et outils automatiques : ignorés.
$ua = $_SERVER['HTTP_USER_AGENT'] ?? '';
if ($ua === '' || preg_match('/bot|crawl|spider|slurp|headless|lighthouse|preview|python|curl|wget|facebookexternalhit/i', $ua)) {
    http_response_code(204);
    exit;
}

$brut = file_get_contents('php://input', false, null, 0, 1024);
$d = json_decode($brut ?: '', true);
if (!is_array($d)) {
    http_response_code(400);
    exit;
}

// Page : uniquement un chemin du site (/, /page.html, /en/page.html).
$page = (string)($d['p'] ?? '');
if (!preg_match('#^/((en|de)/)?([a-z0-9-]{1,90}\.html)?$#', $page)) {
    http_response_code(400);
    exit;
}

// Source : utm_source si présent, sinon domaine du site d'origine, sinon « direct ».
$source = 'direct';
$utm = strtolower((string)($d['s'] ?? ''));
$ref = strtolower((string)($d['r'] ?? ''));
if (preg_match('/^[a-z0-9_.-]{1,40}$/', $utm)) {
    $source = $utm;
} elseif (preg_match('/^[a-z0-9.-]{1,80}$/', $ref) && $ref !== 'hdsb-xp.com' && $ref !== 'www.hdsb-xp.com') {
    $source = preg_replace('/^(www|m|l|lm)\./', '', $ref);
}

$jour = date('Y-m-d');
$fichier = __DIR__ . '/data/stats-' . date('Y-m') . '.json';

$fp = @fopen($fichier, 'c+');
if (!$fp) {
    http_response_code(500);
    exit;
}
flock($fp, LOCK_EX);
$stats = json_decode(stream_get_contents($fp) ?: '', true);
if (!is_array($stats)) {
    $stats = [];
}
$stats[$jour]['total'] = ($stats[$jour]['total'] ?? 0) + 1;
$stats[$jour]['pages'][$page] = ($stats[$jour]['pages'][$page] ?? 0) + 1;
// Les sources ne sont comptées qu'à l'arrivée sur le site (pas à chaque page vue).
if (!empty($d['e'])) {
    $stats[$jour]['entrees'] = ($stats[$jour]['entrees'] ?? 0) + 1;
    $stats[$jour]['sources'][$source] = ($stats[$jour]['sources'][$source] ?? 0) + 1;
}
// Garde-fou : un jour ne garde pas plus de 300 sources différentes.
if (count($stats[$jour]['sources'] ?? []) > 300) {
    array_pop($stats[$jour]['sources']);
}
ftruncate($fp, 0);
rewind($fp);
fwrite($fp, json_encode($stats, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE));
fflush($fp);
flock($fp, LOCK_UN);
fclose($fp);

http_response_code(204);
