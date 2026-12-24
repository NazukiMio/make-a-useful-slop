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

    def _save(self):
        self.path.write_text(json.dumps(self.accounts))
