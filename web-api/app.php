<?php
// SPDX-License-Identifier: GPL-3.0-or-later
// Přijme hlášení o chybě z aplikace Re-Master (Menu → Odeslat hlášení o chybě…) a založí issue na GitHubu.
// Protokoly se vloží do textu issue, co se nevejde, do komentářů pod ním. Odpověď je JSON {"url": "…"}.
// Používá stejné nastavení (klíč GitHubu, e-mail) jako webový formulář.
declare(strict_types=1);

// stejné nastavení jako webový formulář
const CONFIG_FILES = [__DIR__ . '/../config.php', __DIR__ . '/config.php', __DIR__ . '/../hlaseni/config.php'];
const PART = 60000;          // GitHub dovolí nejvýš 65 536 znaků v jednom textu
const PER_HOUR = 5;          // hlášení za hodinu z jedné adresy
const PER_DAY = 40;          // hlášení za den celkem

function out(int $code, array $data): void {
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($data, JSON_UNESCAPED_SLASHES);
    exit;
}

function text($v, int $max): string {
    $v = is_string($v) ? $v : '';
    $v = mb_convert_encoding($v, 'UTF-8', 'UTF-8');
    $v = (string)preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F]/', '', $v);
    return trim(mb_substr($v, 0, $max));
}

// text uživatele: @jméno nesmí na GitHubu nikoho upozornit, HTML a obrázky se nezobrazí
function plain(string $v): string {
    return str_replace(['@', '<', '!['], ["@\u{200B}", '&lt;', '!\['], $v);
}

// počítadlo: true = ještě je místo a pokus se započítal
function allowed(string $key, int $limit, int $seconds): bool {
    $f = fopen(sys_get_temp_dir() . '/remaster_app_' . md5($key), 'c+');
    if (!$f || !flock($f, LOCK_EX)) return false;
    $times = array_filter(array_map('intval', explode(',', (string)stream_get_contents($f))), fn($t) => $t > time() - $seconds);
    $ok = count($times) < $limit;
    if ($ok) $times[] = time();
    ftruncate($f, 0); rewind($f); fwrite($f, implode(',', $times));
    fclose($f);
    return $ok;
}

function github(array $cfg, string $path, array $data): ?array {
    $ch = curl_init(($cfg['api_base'] ?? 'https://api.github.com') . '/repos/' . $cfg['github_repo'] . $path);
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => json_encode($data, JSON_UNESCAPED_UNICODE),
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 15,
        CURLOPT_HTTPHEADER => [
            'Authorization: Bearer ' . $cfg['github_token'],
            'Accept: application/vnd.github+json',
            'X-GitHub-Api-Version: 2022-11-28',
            'User-Agent: remasteraudio-app',
            'Content-Type: application/json',
        ],
    ]);
    $res = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    if ($code !== 201) return null;
    $json = json_decode((string)$res, true);
    return is_array($json) ? $json : null;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') out(405, ['error' => 'method']);
$raw = (string)file_get_contents('php://input', false, null, 0, 2000001);
if (strlen($raw) > 2000000) out(413, ['error' => 'size']);
$in = json_decode($raw, true);
if (!is_array($in) || ($in['v'] ?? 0) !== 1) out(400, ['error' => 'format']);

$desc = text($in['description'] ?? '', 5000);
if (mb_strlen($desc) < 10) out(400, ['error' => 'description']);
$steps = text($in['steps'] ?? '', 3000);
$email = text($in['email'] ?? '', 120);
if ($email !== '' && !filter_var($email, FILTER_VALIDATE_EMAIL)) $email = '';

$cfgFile = null;
foreach (CONFIG_FILES as $f) { if (is_file($f)) { $cfgFile = $f; break; } }
if ($cfgFile === null) out(500, ['error' => 'config']);
$cfg = require $cfgFile;

if (!allowed($_SERVER['REMOTE_ADDR'] ?? 'x', PER_HOUR, 3600) || !allowed('vse', PER_DAY, 86400)) out(429, ['error' => 'limit']);

$first = trim((string)strtok($desc, "\n"));
$title = '[Bug] ' . (mb_strlen($first) > 80 ? mb_substr($first, 0, 79) . '…' : $first);

$body = "**Bug report from the Re-Master app**\n\n### Description\n" . plain($desc) . "\n\n";
if ($steps !== '') $body .= "### Steps to reproduce\n" . plain($steps) . "\n\n";
$body .= '- App version: ' . plain(text($in['app'] ?? '', 20)) . "\n"
       . '- System: ' . plain(text($in['system'] ?? '', 200)) . "\n"
       . '- Language: ' . plain(text($in['lang'] ?? '', 10)) . "\n"
       . '- Contact: ' . ($email !== '' ? 'the user left an e-mail (sent to the author)' : 'none') . "\n";

// protokoly: každý v rozbalovacím bloku; postupně se skládají do textu issue a do komentářů
$parts = [$body];
$logs = is_array($in['logs'] ?? null) ? array_slice($in['logs'], 0, 12) : [];
foreach ($logs as $log) {
    if (!is_array($log)) continue;
    $name = (string)preg_replace('/[^\p{L}\p{N}._ -]/u', '', text($log['name'] ?? '', 80));
    $txt = str_replace('~~~~~~', '~ ~ ~', text($log['text'] ?? '', 55000));
    if ($txt === '') continue;
    $block = "\n<details><summary>$name</summary>\n\n~~~~~~text\n$txt\n~~~~~~\n\n</details>\n";
    $last = count($parts) - 1;
    if (mb_strlen($parts[$last]) + mb_strlen($block) > PART) $parts[] = $block;
    else $parts[$last] .= $block;
}

$issue = github($cfg, '/issues', ['title' => $title, 'body' => $parts[0], 'labels' => ['bug']]);
if (!$issue || empty($issue['number'])) out(502, ['error' => 'github']);
$url = (string)($issue['html_url'] ?? '');
foreach (array_slice($parts, 1, 8) as $p) github($cfg, '/issues/' . (int)$issue['number'] . '/comments', ['body' => $p]);

if ($email !== '' && !empty($cfg['notify_email'])) {
    $subj = '=?UTF-8?B?' . base64_encode('Re-Master: hlášení z aplikace') . '?=';
    @mail($cfg['notify_email'], $subj, "Nové hlášení z aplikace: $url\n\nKontakt na uživatele: $email\n",
        "From: {$cfg['from_email']}\r\nReply-To: $email\r\nContent-Type: text/plain; charset=UTF-8");
}
out(201, ['url' => $url, 'number' => (int)$issue['number']]);
