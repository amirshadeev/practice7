"""
db/init_db.py
-------------
Creates the required tables and seeds input_data with sample Iris rows.
Run this ONCE to set up the database.
"""

import os
import psycopg2
from psycopg2.extras import execute_values
from sklearn.datasets import load_iris
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", 5432)),
    "dbname":   os.getenv("DB_NAME", "batch_pipeline"),
    "user":     os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "12345"),
}

CREATE_INPUT_TABLE = """
CREATE TABLE IF NOT EXISTS input_data (
    id               SERIAL PRIMARY KEY,
    sepal_length_cm  FLOAT NOT NULL,
    sepal_width_cm   FLOAT NOT NULL,
    petal_length_cm  FLOAT NOT NULL,
    petal_width_cm   FLOAT NOT NULL
);
"""

CREATE_PREDICTIONS_TABLE = """
CREATE TABLE IF NOT EXISTS predictions (
    id                   SERIAL PRIMARY KEY,
    input_id             INT REFERENCES input_data(id),
    prediction           INT         NOT NULL,  -- 0=setosa,1=versicolor,2=virginica
    prediction_label     VARCHAR(20) NOT NULL,
    prediction_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

IRIS_LABELS = ["setosa", "versicolor", "virginica"]

def init():
    conn = psycopg2.connect(**DB_CONFIG)
    cur  = conn.cursor()

    # Create tables
    cur.execute(CREATE_INPUT_TABLE)
    cur.execute(CREATE_PREDICTIONS_TABLE)
    conn.commit()
    print("✅ Tables created (or already exist)")

    # Seed input_data only if empty
    cur.execute("SELECT COUNT(*) FROM input_data;")
    count = cur.fetchone()[0]

    if count == 0:
        iris = load_iris()
        rows = [tuple(row) for row in iris.data]
        execute_values(
            cur,
            """INSERT INTO input_data
               (sepal_length_cm, sepal_width_cm, petal_length_cm, petal_width_cm)
               VALUES %s""",
            rows,
        )
        conn.commit()
        print(f"✅ Seeded {len(rows)} rows into input_data")
    else:
        print(f"ℹ️  input_data already has {count} rows — skipping seed")

    cur.close()
    conn.close()

if __name__ == "__main__":
    init()