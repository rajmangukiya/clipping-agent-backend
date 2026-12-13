# setup
```bash
uv init --python 3.13
```

# scripts
## dev start
```bash
uv run fastapi dev src/clipping_agent/main.py
```

# DB Schema Migration
### generate a migration file
```bash
uv run alembic revision --autogenerate -m "short description of the change"
```

### apply migration file to db
```bash
uv run alembic upgrade head
```

## extras
### which migration the DB is at
```bash
uv run alembic current
```

### do the models and the DB match? (no output file created)
```bash
uv run alembic check
```

### undo the last migration
```bash
uv run alembic downgrade -1
```