"""Interactive command shell for the ledger."""

from __future__ import annotations

import argparse
import cmd
import shlex
from datetime import date
from decimal import InvalidOperation

from .ledger import Ledger, LedgerError
from .models import AccountType, JournalEntry, Line, money

DEFAULT_CHART = [
    ("1000", "Cash", "asset"),
    ("1100", "Accounts Receivable", "asset"),
    ("2000", "Accounts Payable", "liability"),
    ("3000", "Owner's Equity", "equity"),
    ("4000", "Sales Revenue", "income"),
    ("5000", "Operating Expenses", "expense"),
]


def parse_date(text: str) -> date:
    return date.today() if text in ("today", "-") else date.fromisoformat(text)


class AccountingShell(cmd.Cmd):
    intro = "Accounting shell. Type 'help' for commands, 'quit' to exit."
    prompt = "ledger> "

    def __init__(self, ledger: Ledger):
        super().__init__()
        self.ledger = ledger

    # Turn ledger and input errors into messages instead of tracebacks.
    def onecmd(self, line):
        try:
            return super().onecmd(line)
        except (LedgerError, ValueError, InvalidOperation) as exc:
            print(f"error: {exc}")
        return False

    def emptyline(self):
        pass

    # --- accounts -------------------------------------------------------

    def do_account(self, arg):
        """account list
account add CODE TYPE NAME...   (TYPE: asset|liability|equity|income|expense)"""
        args = shlex.split(arg)
        if not args or args[0] == "list":
            accounts = self.ledger.accounts()
            if not accounts:
                print("no accounts (try 'seed')")
            for a in accounts:
                print(f"{a.code:<8}{a.type.value:<11}{a.name}")
        elif args[0] == "add" and len(args) >= 4:
            a = self.ledger.add_account(args[1], " ".join(args[3:]), args[2].lower())
            print(f"added {a.code} {a.name} ({a.type.value})")
        else:
            print(self.do_account.__doc__)

    def do_seed(self, arg):
        """seed — create a basic default chart of accounts"""
        for code, name, type_ in DEFAULT_CHART:
            try:
                self.ledger.add_account(code, name, type_)
                print(f"added {code} {name}")
            except LedgerError:
                print(f"skipped {code} (exists)")

    # --- journal --------------------------------------------------------

    def do_post(self, arg):
        """post DATE DEBIT_ACCT CREDIT_ACCT AMOUNT DESCRIPTION...
Simple two-line entry. DATE is YYYY-MM-DD or 'today'.
Example: post today 1000 4000 250.00 "Consulting invoice paid\""""
        args = shlex.split(arg)
        if len(args) < 5:
            print(self.do_post.__doc__)
            return
        entry = self.ledger.transfer(
            parse_date(args[0]), " ".join(args[4:]), args[1], args[2], args[3]
        )
        print(f"posted entry #{entry.id}")

    def do_entry(self, arg):
        """entry DATE DESCRIPTION...
Compound entry: then enter lines as 'dr CODE AMOUNT' or 'cr CODE AMOUNT',
and a blank line to finish."""
        args = shlex.split(arg)
        if len(args) < 2:
            print(self.do_entry.__doc__)
            return
        entry = JournalEntry(parse_date(args[0]), " ".join(args[1:]))
        while True:
            raw = input(f"  [{entry.total_debits} dr / {entry.total_credits} cr] > ").strip()
            if not raw:
                break
            parts = raw.split()
            if len(parts) != 3 or parts[0].lower() not in ("dr", "cr"):
                print("  expected: dr|cr CODE AMOUNT")
                continue
            side, code, amount = parts[0].lower(), parts[1], money(parts[2])
            entry.lines.append(Line(code, debit=amount) if side == "dr" else Line(code, credit=amount))
        self.ledger.post(entry)
        print(f"posted entry #{entry.id}")

    def do_journal(self, arg):
        """journal — list all posted entries"""
        for e in self.ledger.entries():
            print(f"#{e.id}  {e.date}  {e.description}")
            for l in e.lines:
                if l.debit:
                    print(f"      {l.account_code:<8}{l.debit:>12}")
                else:
                    print(f"          {l.account_code:<8}{'':>12}{l.credit:>12}")

    # --- reports --------------------------------------------------------

    def do_balance(self, arg):
        """balance CODE — show an account's balance"""
        code = arg.strip()
        if not code:
            print(self.do_balance.__doc__)
            return
        account = self.ledger.get_account(code)
        print(f"{account.code} {account.name}: {self.ledger.balance(code)}")

    def do_trial(self, arg):
        """trial — trial balance"""
        rows = self.ledger.trial_balance()
        tdr = sum((r[1] for r in rows), money(0))
        tcr = sum((r[2] for r in rows), money(0))
        print(f"{'Account':<32}{'Debit':>12}{'Credit':>12}")
        for a, dr, cr in rows:
            print(f"{a.code + ' ' + a.name:<32}{dr or '':>12}{cr or '':>12}")
        print(f"{'TOTAL':<32}{tdr:>12}{tcr:>12}")

    def do_report(self, arg):
        """report — summary balance sheet and income statement"""
        t = self.ledger.totals_by_type()
        net = t[AccountType.INCOME] - t[AccountType.EXPENSE]
        print("Income statement")
        print(f"  Income       {t[AccountType.INCOME]:>12}")
        print(f"  Expenses     {t[AccountType.EXPENSE]:>12}")
        print(f"  Net income   {net:>12}")
        print("Balance sheet")
        print(f"  Assets       {t[AccountType.ASSET]:>12}")
        print(f"  Liabilities  {t[AccountType.LIABILITY]:>12}")
        print(f"  Equity       {t[AccountType.EQUITY] + net:>12}  (incl. net income)")

    # --- exit -----------------------------------------------------------

    def do_quit(self, arg):
        """quit — exit the shell"""
        return True

    do_exit = do_quit

    def do_EOF(self, arg):
        print()
        return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Accounting shell")
    parser.add_argument("--db", default="ledger.db", help="SQLite file (default: ledger.db)")
    args = parser.parse_args(argv)
    ledger = Ledger(args.db)
    try:
        AccountingShell(ledger).cmdloop()
    finally:
        ledger.close()


if __name__ == "__main__":
    main()
