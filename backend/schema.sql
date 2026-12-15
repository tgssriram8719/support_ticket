CREATE DATABASE IF NOT EXISTS support_api
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE support_api;

CREATE TABLE IF NOT EXISTS customers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(80) NOT NULL,
  email VARCHAR(120) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tickets (
  id INT AUTO_INCREMENT PRIMARY KEY,
  customer_id INT NOT NULL,
  subject VARCHAR(120) NOT NULL,
  priority ENUM('low', 'medium', 'high') NOT NULL DEFAULT 'medium',
  status ENUM('open', 'in_progress', 'resolved') NOT NULL DEFAULT 'open',
  CONSTRAINT fk_tickets_customer
    FOREIGN KEY (customer_id) REFERENCES customers(id)
    ON DELETE RESTRICT
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Starter records (seeded once; explicit IDs keep starter outputs reproducible)
INSERT IGNORE INTO customers (id, name, email) VALUES
  (1, 'Ananya Rao', 'ananya@example.com'),
  (2, 'Ravi Kumar', 'ravi@example.com'),
  (3, 'Meera Shah', 'meera@example.com');

INSERT IGNORE INTO tickets (id, customer_id, subject, priority, status) VALUES
  (1, 1, 'Unable to log in', 'high', 'open'),
  (2, 2, 'Invoice download fails', 'medium', 'in_progress'),
  (3, 3, 'Update contact details', 'low', 'resolved');
