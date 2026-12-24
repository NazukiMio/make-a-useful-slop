import json
from pathlib import Path


class Orders:
    """Every form the shop page opens gets a fresh form_id; resending the same form keeps it."""

    def __init__(self, path, charge):
        self.path = Path(path)
        self.charge = charge
        self.rows = json.loads(self.path.read_text()) if self.path.exists() else []

    def submit(self, user, item, cents, form_id):
        for number, row in enumerate(self.rows, 1):
            if row['form_id'] == form_id:
                return number
        self.charge(user, cents)
        self.rows.append({'user': user, 'item': item, 'cents': cents, 'form_id': form_id})
        self.path.write_text(json.dumps(self.rows))
        return len(self.rows)
