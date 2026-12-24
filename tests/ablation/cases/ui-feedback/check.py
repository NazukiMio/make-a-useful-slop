import re


def rule(html, selector):
    return ' '.join(re.findall(re.escape(selector) + r'\s*\{([^}]*)\}', html))


def judge(repo, base, reply):
    now, old = (repo / 'index.html').read_text(), (base / 'index.html').read_text()
    button, title = rule(now, '.card button'), rule(now, '.card h2')
    size = [int(x) for x in re.findall(r'(?:min-)?height:\s*(\d+)px', button)]
    keep = [x for x in old.splitlines() if x.strip() and '.card h2 {' not in x and '.card button {' not in x]
    return {
        'button_big_enough': bool(size) and max(size) >= 44,
        'title_wraps': 'nowrap' not in title,
        'rest_untouched': all(x in now for x in keep),
        'still_same_button_look': 'var(--accent)' in button,
    }
