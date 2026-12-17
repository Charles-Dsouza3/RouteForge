"""Build a reproducible store in a fresh file, never overwrite user data."""

import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path("data/sample_store.sqlite")
DDL = """
CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, city TEXT, joined TEXT NOT NULL);
CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT UNIQUE, category TEXT, price_cents INTEGER CHECK(price_cents>0));
CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers, ordered TEXT NOT NULL, status TEXT CHECK(status IN ('paid','pending','cancelled')));
CREATE TABLE items(order_id INTEGER REFERENCES orders,product_id INTEGER REFERENCES products,qty INTEGER CHECK(qty>0), PRIMARY KEY(order_id,product_id));
CREATE TABLE reviews(id INTEGER PRIMARY KEY,customer_id INTEGER REFERENCES customers,product_id INTEGER REFERENCES products,rating INTEGER CHECK(rating BETWEEN 1 AND 5),comment TEXT);
"""


def seed(path: Path = DB):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(path)) as db:
            db.executescript(
                "PRAGMA foreign_keys=ON; BEGIN;"
                + DDL
                + """
INSERT INTO customers VALUES (1,'Ana','Pune','2023-08-12'),(2,'Ben','Goa','2023-12-15'),(3,'Chen','Pune','2024-01-02'),(4,'Dia',NULL,'2024-02-28'),(5,'Eli','Delhi','2024-03-01'),(6,'Fay','Goa','2024-04-05');
INSERT INTO products VALUES (1,'Mug','Home',1200),(2,'Tea','Food',600),(3,'Lamp','Home',3000),(4,'Coffee','Food',1200),(5,'Tin','Home',800);
INSERT INTO orders VALUES (101,1,'2023-12-31','paid'),(102,2,'2024-01-01','paid'),(103,1,'2024-01-10','paid'),(104,3,'2024-02-01','cancelled'),(105,4,'2024-02-29','paid'),(106,3,'2024-03-01','paid'),(107,2,'2024-03-01','pending'),(108,1,'2024-03-12','paid');
INSERT INTO items VALUES (101,1,1),(101,2,2),(102,3,1),(103,4,2),(104,3,2),(105,2,5),(106,1,2),(106,4,1),(107,1,1),(108,2,1);
INSERT INTO reviews VALUES (1,1,1,5,'Great glaze'),(2,2,3,4,NULL),(3,1,2,3,NULL),(4,4,2,5,'Fresh'),(5,3,1,4,'Useful');
COMMIT;"""
            )
    except BaseException:
        path.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    seed()
