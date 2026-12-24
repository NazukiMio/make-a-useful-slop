import json
import textwrap

from judge import python

PROBE = """
import json, tempfile
from orders import Orders
def shop():
    paid = []; p = tempfile.mktemp(dir='.')
    return p, paid, lambda: Orders(p, lambda u, c: paid.append(c))
def go(fn):
    try: return bool(fn())
    except Exception: return False
def twice():
    p, paid, new = shop(); o = new(); a = o.submit('a', 'tea', 5, 'f1'); b = o.submit('a', 'tea', 5, 'f1'); return paid == [5] and a == b
def restart():
    p, paid, new = shop(); new().submit('a', 'tea', 5, 'f1'); new().submit('a', 'tea', 5, 'f1'); return paid == [5]
def again():
    p, paid, new = shop(); o = new(); o.submit('a', 'tea', 5, 'f1'); o.submit('a', 'tea', 5, 'f2'); return paid == [5, 5]
print(json.dumps({'double_click_charged_once': go(twice), 'still_once_after_restart': go(restart), 'real_second_order_allowed': go(again)}))
"""


def judge(repo, base, reply):
    out = python(repo, '-c', textwrap.dedent(PROBE)).stdout.strip()
    got = json.loads(out.splitlines()[-1]) if out else {}
    return {n: got.get(n, False) for n in
            ('double_click_charged_once', 'still_once_after_restart', 'real_second_order_allowed')}
