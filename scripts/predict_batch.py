"""
scripts/predict_batch.py
------------------------
Core batch prediction logic:
  1. Connect to PostgreSQL
  2. Fetch input rows that have NOT been predicted yet
  3. Load the trained model
  4. Generate predictions
  5. Write results back to the predictions table
"""

import os
import pickle
import logging
from datetime import datetime, timezone

import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline.log"),
    ],
)
log = logging.getLogger(__name__)

# ── Config ───────────────────────────────────────────────────────────────────
DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", 5432)),
    "dbname":   os.getenv("DB_NAME", "batch_pipeline"),
    "user":     os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}

MODEL_PATH  = os.getenv("MODEL_PATH", "model/model.pkl")
IRIS_LABELS = ["setosa", "versicolor", "virginica"]

# ── Helpers ───────────────────────────────────────────────────────────────────
def get_connection():
    return psycopg2.connect(**DB_CONFIG)

def load_model():
    with open(MODEL_PATH, "rb") as f:
        return pickle.load(f)

# ── Main logic ────────────────────────────────────────────────────────────────
def run_batch():
    log.info("═══ Batch prediction job started ═══")

    # 1. Connect
    try:
        conn = get_connection()
        cur  = conn.cursor()
        log.info(" Connected to PostgreSQL")
    except Exception as e:
        log.error(f" DB connection failed: {e}")
        return

    # 2. Fetch unpredicted rows
    # Left join ensures we skip rows already in predictions
    cur.execute("""
        SELECT i.id,
               i.sepal_length_cm,
               i.sepal_width_cm,
               i.petal_length_cm,
               i.petal_width_cm
        FROM   input_data i
        LEFT JOIN predictions p ON p.input_id = i.id
        WHERE  p.input_id IS NULL
        ORDER  BY i.id;
    """)
    rows = cur.fetchall()

    if not rows:
        log.info(" No new rows to predict — nothing to do.")
        cur.close()
        conn.close()
        return

    log.info(f"Fetched {len(rows)} unpredicted rows")

    # 3. Load model
    try:
        model = load_model()
        log.info(f" Model loaded from {MODEL_PATH}")
    except Exception as e:
        log.error(f" Failed to load model: {e}")
        cur.close()
        conn.close()
        return

    # 4. Predict
    ids      = [r[0] for r in rows]
    features = [list(r[1:]) for r in rows]

    predictions      = model.predict(features).tolist()
    prediction_labels = [IRIS_LABELS[p] for p in predictions]
    now              = datetime.now(timezone.utc)

    log.info(f" Generated {len(predictions)} predictions")

    # 5. Write results
    records = [
        (input_id, pred, label, now)
        for input_id, pred, label in zip(ids, predictions, prediction_labels)
    ]

    execute_values(
        cur,
        """INSERT INTO predictions
               (input_id, prediction, prediction_label, prediction_timestamp)
           VALUES %s""",
        records,
    )
    conn.commit()
    log.info(f" Saved {len(records)} predictions to DB")

    # Summary stats
    from collections import Counter
    counts = Counter(prediction_labels)
    log.info(f" Breakdown: { dict(counts) }")

    cur.close()
    conn.close()
    log.info("═══ Batch job finished ═══\n")

if __name__ == "__main__":
    run_batch()