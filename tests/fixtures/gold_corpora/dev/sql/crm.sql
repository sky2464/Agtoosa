-- CREATE TABLE commented_out (id INT);
CREATE TABLE leads (id INT PRIMARY KEY);
CREATE TABLE audit (id INT PRIMARY KEY, lead_id INT);
CREATE VIEW open_leads AS SELECT id FROM leads;
