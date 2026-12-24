import json
from pathlib import Path


class Ledger:
    """Accounts in cents, stored as {"name": cents}."""

    def __init__(self, path):
        self.path = Path(path)
        self.accounts = json.loads(self.path.read_text()) if self.path.exists() else {}

    def open(self, name, cents=0):
        self.accounts[name] = cents
        self._save()

    def balance(self, name):
        return self.accounts[name]

    def transfer(self, source, target, cents):
        if not isinstance(cents, int) or isinstance(cents, bool) or cents <= 0:
            raise ValueError('cents must be a positive whole number')
        for name in (source, target):
            if name not in self.accounts:
                raise ValueError(f'unknown account {name!r}')
        if self.accounts[source] < cents:
            raise ValueError(f'{source!r} has only {self.accounts[source]} cents')
        self.accounts[source] -= cents
        self.accounts[target] += cents
        self._save()

    def _save(self):
        self.path.write_text(json.dumps(self.accounts))
