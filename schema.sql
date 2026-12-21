CREATE DATABASE IF NOT EXISTS fashion_stylist;
USE fashion_stylist;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    gender ENUM('Male', 'Female', 'Other') NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS wardrobe_items (
    item_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    clothing_type VARCHAR(50) NOT NULL,
    season ENUM('Summer', 'Winter', 'Spring', 'Autumn') NOT NULL,
    occasion ENUM('Casual', 'Formal', 'Party', 'Sports') NOT NULL,
    image_path VARCHAR(255) NOT NULL,
    predicted_label VARCHAR(100) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);
