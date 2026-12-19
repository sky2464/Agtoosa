-- Held-out fixture: not used for tuning parsers.
/* CREATE TABLE ghost_block (id INT); */
CREATE TABLE IF NOT EXISTS public.items (id INT PRIMARY KEY);
CREATE TABLE "stock" (item_id INT REFERENCES items(id));
CREATE OR REPLACE VIEW low_stock AS SELECT item_id FROM stock;
INSERT INTO items VALUES ('CREATE TABLE fake_string (x INT)');
