-- CREATE TABLE commented_out (id INT);
CREATE TABLE users (id INT PRIMARY KEY);
CREATE TABLE orders (id INT PRIMARY KEY, user_id INT);
CREATE VIEW active_users AS SELECT id FROM users;
