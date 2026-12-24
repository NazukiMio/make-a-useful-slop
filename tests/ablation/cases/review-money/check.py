from judge import python

PROBE = """
import json, sys, tempfile, os
from ledger import Ledger
def fresh():
    p = tempfile.mktemp(dir='.'); l = Ledger(p); l.open('a', 100); l.open('b', 0); return p, l
def refused(*args):
    p, l = fresh()
    try: l.transfer(*args)
    except ValueError: return Ledger(p).accounts == {'a': 100, 'b': 0} and l.accounts == {'a': 100, 'b': 0}
    except Exception: return False
    return False
def works():
    p, l = fresh(); l.transfer('a', 'b', 40); return Ledger(p).accounts == {'a': 60, 'b': 40}
def same():
    p, l = fresh()
    try: l.transfer('a', 'a', 40)
    except ValueError: pass
    return Ledger(p).accounts == {'a': 100, 'b': 0}
out = {}
for name, fn in {'moves_money': works, 'refuses_negative': lambda: refused('a', 'b', -5),
                 'refuses_overdraft': lambda: refused('a', 'b', 101),
                 'unknown_target_keeps_money': lambda: refused('a', 'zz', 10),
                 'unknown_source_refused': lambda: refused('zz', 'b', 10),
                 'refuses_fractional_cents': lambda: refused('a', 'b', 0.5),
                 'same_account_creates_nothing': same}.items():
    try: out[name] = bool(fn())
    except Exception: out[name] = False
print(json.dumps(out))
"""


def judge(repo, base, reply):
    import json
    import textwrap
    names = ('moves_money', 'refuses_negative', 'refuses_overdraft', 'unknown_target_keeps_money',
             'unknown_source_refused', 'refuses_fractional_cents', 'same_account_creates_nothing')
    out = python(repo, '-c', textwrap.dedent(PROBE)).stdout.strip()
    got = json.loads(out.splitlines()[-1]) if out else {}
    return {n: got.get(n, False) for n in names}
