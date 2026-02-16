<?php
// Schema for Kimi's Claw - creates tables if needed
function _kc_setup_schema($conn) {
    $conn->query("CREATE TABLE IF NOT EXISTS kc_algorithms (
        id INT AUTO_INCREMENT PRIMARY KEY,
        algorithm_name VARCHAR(100) NOT NULL,
        UNIQUE KEY unique_algo_name (algorithm_name)
    )");
}
