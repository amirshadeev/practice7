# Batch Prediction Pipeline

A production-style ML batch prediction pipeline that:
- Reads input data from **PostgreSQL**
- Runs a trained **Iris classifier** (Random Forest via scikit-learn)
- Writes predictions back to the database
- Executes automatically every **5 minutes** via the `schedule` library

---

## Project Structure

```
batch-prediction-pipeline/
├── db/
│   └── init_db.py          # Creates tables & seeds input data
├── model/
│   ├── train_model.py       # Trains & saves the ML model
│   └── model.pkl            # Saved model (generated, not committed)
├── scripts/
│   └── predict_batch.py     # Core batch prediction logic
├── scheduler.py             # Runs predict_batch on a schedule
├── requirements.txt
├── .env.example             # Copy → .env and fill in credentials
└── .gitignore
```

---

## Database Schema

### `input_data`
| Column           | Type    | Description           |
|------------------|---------|-----------------------|
| `id`             | SERIAL  | Primary key           |
| `sepal_length_cm`| FLOAT   | Feature 1             |
| `sepal_width_cm` | FLOAT   | Feature 2             |
| `petal_length_cm`| FLOAT   | Feature 3             |
| `petal_width_cm` | FLOAT   | Feature 4             |

### `predictions`
| Column                 | Type        | Description                        |
|------------------------|-------------|------------------------------------|
| `id`                   | SERIAL      | Primary key                        |
| `input_id`             | INT         | FK → `input_data.id`               |
| `prediction`           | INT         | Numeric class (0/1/2)              |
| `prediction_label`     | VARCHAR(20) | Human label (setosa/versicolor/…)  |
| `prediction_timestamp` | TIMESTAMPTZ | When the prediction was made       |

---

## Setup & Run

### 1. Prerequisites

- Python 3.9+
- PostgreSQL running locally (or remote)
- A database named `batch_pipeline` (or whichever you set in `.env`)

```sql
-- In psql:
CREATE DATABASE batch_pipeline;
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your PostgreSQL credentials
```

### 4. Initialize the database

```bash
python db/init_db.py
```

This creates both tables and seeds 150 Iris rows into `input_data`.

### 5. Train the model

```bash
python model/train_model.py
```

This saves `model/model.pkl` (accuracy ≈ 97%).

### 6. Run a single batch manually

```bash
python scripts/predict_batch.py
```

### 7. Start the scheduler (runs every 5 minutes)

```bash
python scheduler.py
```

Override the interval:

```bash
INTERVAL_MINUTES=10 python scheduler.py
```

---

## How It Works

```
scheduler.py
    └─► every N minutes ─► scripts/predict_batch.py
                                ├── Connect to PostgreSQL
                                ├── SELECT unpredicted rows
                                │   (LEFT JOIN to skip already predicted)
                                ├── Load model/model.pkl
                                ├── model.predict(features)
                                └── INSERT into predictions
```

The pipeline is **idempotent**: rows already in the `predictions` table are never re-predicted — only new/unprocessed `input_data` rows are processed each run.

---

## Checking Results

```sql
-- See all predictions
SELECT i.id,
       i.sepal_length_cm, i.sepal_width_cm,
       i.petal_length_cm, i.petal_width_cm,
       p.prediction_label,
       p.prediction_timestamp
FROM   input_data i
JOIN   predictions p ON p.input_id = i.id
ORDER  BY i.id;

-- Count by class
SELECT prediction_label, COUNT(*) 
FROM predictions 
GROUP BY prediction_label;
```

---

## Adding New Data

Simply insert new rows into `input_data` and the scheduler will predict them on its next run:

```sql
INSERT INTO input_data (sepal_length_cm, sepal_width_cm, petal_length_cm, petal_width_cm)
VALUES (5.1, 3.5, 1.4, 0.2);
```

---

## Logs

All activity is logged to both stdout and `pipeline.log`:

```
2025-05-02 10:00:00 [INFO] ═══ Batch prediction job started ═══
2025-05-02 10:00:00 [INFO] ✅ Connected to PostgreSQL
2025-05-02 10:00:00 [INFO] 📥 Fetched 150 unpredicted rows
2025-05-02 10:00:00 [INFO] ✅ Model loaded from model/model.pkl
2025-05-02 10:00:00 [INFO] 🤖 Generated 150 predictions
2025-05-02 10:00:00 [INFO] ✅ Saved 150 predictions to DB
2025-05-02 10:00:00 [INFO] 📊 Breakdown: {'setosa': 50, 'versicolor': 47, 'virginica': 53}
2025-05-02 10:00:00 [INFO] ═══ Batch job finished ═══
```