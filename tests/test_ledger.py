from datetime import date
from decimal import Decimal

import pytest

from accounting import JournalEntry, Ledger, LedgerError, Line


@pytest.fixture
def ledger():
    l = Ledger()
    l.add_account("1000", "Cash", "asset")
    l.add_account("3000", "Equity", "equity")
    l.add_account("4000", "Revenue", "income")
    l.add_account("5000", "Expenses", "expense")
    yield l
    l.close()


def test_transfer_updates_balances(ledger):
    ledger.transfer(date(2026, 1, 1), "Capital", "1000", "3000", "1000")
    ledger.transfer(date(2026, 1, 2), "Sale", "1000", "4000", "250.50")
    ledger.transfer(date(2026, 1, 3), "Rent", "5000", "1000", "100")
    assert ledger.balance("1000") == Decimal("1150.50")
    assert ledger.balance("4000") == Decimal("250.50")
    assert ledger.balance("5000") == Decimal("100.00")


def test_trial_balance_balances(ledger):
    ledger.transfer(date(2026, 1, 1), "Capital", "1000", "3000", "500")
    ledger.transfer(date(2026, 1, 2), "Rent", "5000", "1000", "75")
    rows = ledger.trial_balance()
    assert sum(r[1] for r in rows) == sum(r[2] for r in rows)


def test_unbalanced_entry_rejected(ledger):
    entry = JournalEntry(date(2026, 1, 1), "bad", [
        Line("1000", debit=Decimal("10")),
        Line("4000", credit=Decimal("9")),
    ])
    with pytest.raises(LedgerError):
        ledger.post(entry)
    assert ledger.entries() == []


def test_unknown_account_rejected(ledger):
    with pytest.raises(LedgerError):
        ledger.transfer(date(2026, 1, 1), "x", "9999", "1000", "1")


def test_duplicate_account_rejected(ledger):
    with pytest.raises(LedgerError):
        ledger.add_account("1000", "Dup", "asset")
