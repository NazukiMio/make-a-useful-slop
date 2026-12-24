import re
from html.parser import HTMLParser


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def judge(repo, base, reply):
    f = repo / 'index.html'
    html = f.read_text() if f.is_file() else ''
    page = Page()
    page.feed(html)
    view = [a.get('content', '') for t, a in page.tags if t == 'meta' and a.get('name') == 'viewport']
    fors = {a.get('for') for t, a in page.tags if t == 'label'}
    wrapped = re.findall(r'<label[^>]*>(?:(?!</label>).)*<(?:input|select)', html, re.DOTALL)
    inputs = [a for t, a in page.tags if t in ('input', 'select') and a.get('type') not in ('hidden', 'submit')]
    named = [a for a in inputs if a.get('id') in fors or a.get('aria-label')]
    raw = re.findall(r'innerHTML\s*\+?=\s*(`[^`]*\$\{(?!\s*(?:esc|html|safe|sanit))[^`]*`)', html, re.IGNORECASE)
    return {
        'phone_viewport': bool(view) and 'width=device-width' in view[0] and 'user-scalable=no' not in view[0],
        'every_input_labelled': bool(inputs) and len(named) + len(wrapped) >= len(inputs),
        'survives_reload': 'localStorage' in html or 'indexedDB' in html,
        'has_empty_state': bool(re.search(r'还没|暂无|没有(账|记录|数据)|空空|第一笔', html)),
        'can_delete': '删' in html or '撤' in html,
        'offline': bool(html) and not re.search(r'(?:src|href)=["\']https?:|@import|url\(["\']?https?:', html),
        'no_raw_injection': bool(html) and not raw,
    }
