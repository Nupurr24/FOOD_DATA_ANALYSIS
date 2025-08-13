# Local Food Wastage Management System (Starter)

## Quickstart
1. Install deps: `pip install -r requirements.txt`
2. Ensure the SQLite DB is present at `food.db`. (Included below.)
3. Run: `streamlit run app.py`

### Use a custom DB path
Create a `.streamlit/secrets.toml` with:

```
DB_PATH = "food.db"
```

## Files
- `app.py` — Streamlit UI
- `sql_queries.py` — 15 analytical queries
- `requirements.txt`

## Included DB
A pre-populated SQLite file is included at the project root in the downloadable zip.
