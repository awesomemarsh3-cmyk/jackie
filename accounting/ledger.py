"""SQLite-backed general ledger."""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

from .models import Account, AccountType, JournalEntry, Line, money

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    description TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id INTEGER NOT NULL REFERENCES entries(id),
    account_code TEXT NOT NULL REFERENCES accounts(code),
    debit TEXT NOT NULL,   -- stored as text to keep exact Decimal values
    credit TEXT NOT NULL
);
"""


class LedgerError(Exception):
    pass


class Ledger:
    def __init__(self, path: str = ":memory:"):
        self.conn = sqlite3.connect(path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # --- accounts -------------------------------------------------------

    def add_account(self, code: str, name: str, type: AccountType | str) -> Account:
        account = Account(code, name, AccountType(type))
        try:
            with self.conn:
                self.conn.execute(
                    "INSERT INTO accounts (code, name, type) VALUES (?, ?, ?)",
                    (account.code, account.name, account.type.value),
                )
        except sqlite3.IntegrityError:
            raise LedgerError(f"account {code!r} already exists") from None
        return account

    def get_account(self, code: str) -> Account:
        row = self.conn.execute(
            "SELECT code, name, type FROM accounts WHERE code = ?", (code,)
        ).fetchone()
        if row is None:
            raise LedgerError(f"no such account: {code!r}")
        return Account(row[0], row[1], AccountType(row[2]))

    def accounts(self) -> list[Account]:
        rows = self.conn.execute("SELECT code, name, type FROM accounts ORDER BY code")
        return [Account(c, n, AccountType(t)) for c, n, t in rows]

    # --- journal --------------------------------------------------------

    def post(self, entry: JournalEntry) -> JournalEntry:
        if len(entry.lines) < 2:
            raise LedgerError("an entry needs at least two lines")
        for line in entry.lines:
            self.get_account(line.account_code)  # validates existence
            if line.debit < 0 or line.credit < 0:
                raise LedgerError("amounts must be non-negative")
            if (line.debit > 0) == (line.credit > 0):
                raise LedgerError("each line must have exactly one of debit or credit")
        if not entry.is_balanced:
            raise LedgerError(
                f"entry does not balance: debits {entry.total_debits} "
                f"!= credits {entry.total_credits}"
            )
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO entries (date, description) VALUES (?, ?)",
                (entry.date.isoformat(), entry.description),
            )
            entry.id = cur.lastrowid
            self.conn.executemany(
                "INSERT INTO lines (entry_id, account_code, debit, credit) VALUES (?, ?, ?, ?)",
                [(entry.id, l.account_code, str(l.debit), str(l.credit)) for l in entry.lines],
            )
        return entry

    def transfer(self, when: date, description: str, debit_code: str,
                 credit_code: str, amount) -> JournalEntry:
        """Post a simple two-line entry."""
        amt = money(amount)
        return self.post(JournalEntry(when, description, [
            Line(debit_code, debit=amt),
            Line(credit_code, credit=amt),
        ]))

    def entries(self) -> list[JournalEntry]:
        result = []
        for eid, d, desc in self.conn.execute(
            "SELECT id, date, description FROM entries ORDER BY date, id"
        ).fetchall():
            lines = [
                Line(code, Decimal(dr), Decimal(cr))
                for code, dr, cr in self.conn.execute(
                    "SELECT account_code, debit, credit FROM lines WHERE entry_id = ? ORDER BY id",
                    (eid,),
                )
            ]
            result.append(JournalEntry(date.fromisoformat(d), desc, lines, eid))
        return result

    # --- reporting ------------------------------------------------------

    def balance(self, code: str) -> Decimal:
        """Balance in the account's normal direction (positive = normal)."""
        account = self.get_account(code)
        debits = credits = Decimal("0.00")
        for dr, cr in self.conn.execute(
            "SELECT debit, credit FROM lines WHERE account_code = ?", (code,)
        ):
            debits += Decimal(dr)
            credits += Decimal(cr)
        return debits - credits if account.type.debit_normal else credits - debits

    def trial_balance(self) -> list[tuple[Account, Decimal, Decimal]]:
        """Rows of (account, debit balance, credit balance)."""
        rows = []
        for account in self.accounts():
            bal = self.balance(account.code)
            if account.type.debit_normal:
                dr, cr = (bal, Decimal("0.00")) if bal >= 0 else (Decimal("0.00"), -bal)
            else:
                dr, cr = (Decimal("0.00"), bal) if bal >= 0 else (-bal, Decimal("0.00"))
            rows.append((account, dr, cr))
        return rows

    def totals_by_type(self) -> dict[AccountType, Decimal]:
        totals = {t: Decimal("0.00") for t in AccountType}
        for account in self.accounts():
            totals[account.type] += self.balance(account.code)
        return totals
