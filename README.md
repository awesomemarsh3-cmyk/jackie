# Accounting

A minimal double-entry accounting system with an interactive shell.
Pure Python standard library (3.10+). Data is stored in SQLite, and money
uses `Decimal`.

## Run

```bash
python -m accounting            # uses ./ledger.db
python -m accounting --db books.db
```

```
ledger> seed
ledger> post today 1000 3000 5000 "Owner investment"
ledger> post today 5000 1000 120.50 "Office supplies"
ledger> entry today "Split sale"
  [0.00 dr / 0.00 cr] > dr 1000 300
  [300.00 dr / 0.00 cr] > dr 1100 200
  [500.00 dr / 0.00 cr] > cr 4000 500
  [500.00 dr / 500.00 cr] >
ledger> trial
ledger> report
```

Commands: `account list|add`, `seed`, `post`, `entry`, `journal`,
`balance`, `trial`, `report`, `help`, `quit`.

## Layout

- `accounting/models.py`: account types, journal entries, lines
- `accounting/ledger.py`: SQLite ledger, posting rules, balances, reports
- `accounting/shell.py`: the interactive command shell (`cmd.Cmd`)
- `tests/`: pytest tests

## Test

```bash
pip install pytest && pytest
```
