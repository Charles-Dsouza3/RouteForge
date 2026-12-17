CREATE DATABASE routeforge;
CREATE TABLE routeforge.orders (
  order_date DATE, region VARCHAR(16), channel VARCHAR(16), units INT, sales DECIMAL(10,2)
);
INSERT INTO routeforge.orders
SELECT DATE_ADD('2025-01-01',INTERVAL n DAY),ELT(1+MOD(n,4),'North','East','South','West'),
  ELT(1+MOD(n,3),'Web','Retail','Partner'),1+MOD(n*7,19),(1+MOD(n*7,19))*(20+MOD(n,9))
FROM (WITH RECURSIVE dates AS (SELECT 0 AS n UNION ALL SELECT n+1 FROM dates WHERE n<364) SELECT n FROM dates) AS calendar;
CREATE USER 'reporter'@'localhost' IDENTIFIED BY 'READER_PASSWORD';
GRANT SELECT ON routeforge.orders TO 'reporter'@'localhost';
