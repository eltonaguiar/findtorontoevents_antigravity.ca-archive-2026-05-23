<?php
require_once 'db-config.php';

try {
    $pdo = getDbConnection();
    echo "Connected successfully!";
    $stmt = $pdo->query("SELECT COUNT(*) as count FROM movies");
    $result = $stmt->fetch();
    echo " Movies count: " . $result['count'];
} catch (Exception $e) {
    echo "Error: " . $e->getMessage();
}
?>