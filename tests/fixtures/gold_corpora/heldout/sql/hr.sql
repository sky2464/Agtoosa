/* CREATE TABLE block_ghost (id INT); */
CREATE TABLE staff (id INT PRIMARY KEY);
CREATE TABLE history (id INT PRIMARY KEY, staff_id INT);
CREATE VIEW current_staff AS SELECT id FROM staff;
