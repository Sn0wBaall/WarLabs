<?php
$db = new SQLite3('/var/lib/atlas/atlas.db');
$db->exec("CREATE TABLE reports (title TEXT, body TEXT)");
$db->exec("CREATE TABLE accounts (username TEXT, password TEXT)");
$db->exec("INSERT INTO reports VALUES
    ('Inventario', 'Se completó el inventario de equipos.'),
    ('Copias', 'La rotación de los registros se ejecuta cada minuto.'),
    ('Turnos', 'El equipo de operaciones mantiene los servicios del portal.')");
$db->exec("INSERT INTO accounts VALUES ('mara', 'bruma2026!')");
// Una comprobación de la build evita publicar un lab sin el dato necesario.
if ($db->querySingle("SELECT COUNT(*) FROM reports") !== 3 ||
    $db->querySingle("SELECT password FROM accounts WHERE username='mara'") !== 'bruma2026!') {
    exit(1);
}
