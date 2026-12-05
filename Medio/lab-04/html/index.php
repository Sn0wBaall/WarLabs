<?php
$db = new SQLite3('/var/lib/atlas/atlas.db', SQLITE3_OPEN_READONLY);
$q = $_GET['q'] ?? '';
$rows = $db->query("SELECT title, body FROM reports WHERE title LIKE '%$q%'");
?>
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Atlas | Partes de mantenimiento</title>
  <style>
    body { font: 1rem/1.5 system-ui, sans-serif; max-width: 48rem; margin: 3rem auto; padding: 0 1rem; color: #e5e7eb; background: #111827; }
    h1 { margin-bottom: 0; }
    p { color: #9ca3af; }
    form { display: flex; gap: .5rem; margin: 2rem 0; }
    input { flex: 1; padding: .7rem; min-width: 0; }
    button { padding: .7rem 1rem; cursor: pointer; }
    article { border: 1px solid #374151; border-radius: .5rem; padding: 1rem; margin: 1rem 0; overflow-wrap: anywhere; }
    h2 { margin: 0 0 .5rem; font-size: 1.15rem; }
  </style>
</head>
<body>
  <h1>Atlas</h1>
  <p>Archivo de partes de mantenimiento. Busca por título para consultar las incidencias.</p>
  <form method="get">
    <input name="q" aria-label="Buscar partes por título" placeholder="Buscar por título" value="<?= htmlspecialchars($q, ENT_QUOTES, 'UTF-8') ?>">
    <button type="submit">Buscar</button>
  </form>
  <?php while ($row = $rows->fetchArray(SQLITE3_ASSOC)): ?>
    <article>
      <h2><?= htmlspecialchars($row['title'], ENT_QUOTES, 'UTF-8') ?></h2>
      <div><?= htmlspecialchars($row['body'], ENT_QUOTES, 'UTF-8') ?></div>
    </article>
  <?php endwhile; ?>
</body>
</html>
