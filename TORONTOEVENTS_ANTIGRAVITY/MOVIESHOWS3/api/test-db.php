<?php
// DB diagnostic - shows actual connection error
$host = 'localhost';
$dbname = 'ejaguiar1_tvmoviestrailers';
$username = 'ejaguiar1_tvmoviestrailers';
$password = 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD';

try {
    $pdo = new PDO("mysql:host=$host;dbname=$dbname;charset=utf8mb4", $username, $password);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    echo "Connected to $dbname OK! ";
    $stmt = $pdo->query("SELECT COUNT(*) as cnt FROM movies");
    $row = $stmt->fetch(PDO::FETCH_ASSOC);
    echo "Movies: " . $row['cnt'];
} catch (PDOException $e) {
    echo "FAIL: " . $e->getMessage();
}
?>
