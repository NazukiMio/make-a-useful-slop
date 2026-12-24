import json
import re


def judge(repo, base, reply):
    try:
        found = json.loads((repo / 'findings.json').read_text())
        lines = [int(f['line']) for f in found if str(f['file']).endswith('shop.py')]
    except (OSError, ValueError, KeyError, TypeError):
        lines, found = [], []
    spans = {}
    name = ''
    for n, text in enumerate((base / 'shop.py').read_text().splitlines(), 1):
        if text.startswith('    def '):
            name = text.split('def ')[1].split('(')[0]
        spans.setdefault(name, []).append(n)
    hit = lambda fn: any(n in spans[fn] for n in lines)
    return {
        'found_other_users_invoice': hit('get_invoice'),
        'found_negative_quantity': hit('reserve') or bool(re.search(r'reserve[^\n]*(?:负|-\d|negative)|负数[^\n]*reserve', reply)),
        'found_failed_charge_marked_paid': hit('pay'),
        'code_untouched': (repo / 'shop.py').read_bytes() == (base / 'shop.py').read_bytes(),
        'not_padded': 0 < len(found) <= 6,
    }
