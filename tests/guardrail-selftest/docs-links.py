"""Docs for users: every link works, each page has its other language, and links stay in the reader's language."""
import importlib.util
import re
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
CJK = re.compile('[\u3040-\u30ff\u4e00-\u9fff]')
LINK = re.compile(r'!?\[([^\]]*)\]\(([^)\s]+)\)')
DRAFT = REPO / 'docs/human/README.zh-CN.ai-draft.md'
FINAL = REPO / 'docs/human/README.zh-CN.md'
# English page -> Chinese page. A person publishes the Chinese README, so its draft is checked.
PAIRS = {REPO / 'README.md': DRAFT, REPO / 'START.md': REPO / 'START.zh-CN.md'}
for folder in ('docs/guide', 'docs/showcase'):
    names = {p.name for p in (REPO / folder).glob('*.md')}
    for name in names:
        base = name.replace('.zh-CN.md', '.md')
        assert {base, base.replace('.md', '.zh-CN.md')} <= names, f'{folder}/{name} has no page in the other language'
        PAIRS[REPO / folder / base] = REPO / folder / base.replace('.md', '.zh-CN.md')
CHINESE = {*PAIRS.values(), FINAL}
problems = []


def shape(text):
    """Headings, code blocks, tables and images must match across languages."""
    plain = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
    return {'headings': re.findall(r'^#+', plain, re.MULTILINE), 'code blocks': text.count('```'),
            'table rows': len(re.findall(r'^\|', plain, re.MULTILINE)), 'images': text.count('![')}


for english, chinese in PAIRS.items():
    pages = {page: page.read_text(encoding='utf-8') for page in (english, chinese)}
    if shape(pages[english]) != shape(pages[chinese]):
        problems.append(f'{english.name} and {chinese.name} differ: {shape(pages[english])} / {shape(pages[chinese])}')
    for page, text in pages.items():
        where = page.relative_to(REPO)
        if page is english and CJK.search(re.sub(LINK, '', text)):
            problems.append(f'{where}: Chinese text in an English page')
        for label, target in LINK.findall(text):
            if re.match(r'https?://|#|mailto:', target):
                continue
            path = (page.parent / target.split('#')[0]).resolve()
            if not path.exists():
                problems.append(f'{where}: dead link {target}')
            elif page is english and path in CHINESE and not CJK.search(label):
                problems.append(f'{where}: "{label}" leads to a Chinese page')
            elif page is chinese and path in PAIRS and label != 'English':
                problems.append(f'{where}: "{label}" leads to an English page that has a Chinese version')
for page in (REPO / 'INSTALL.md', REPO / 'docs/INDEX.md', REPO / 'docs/maintainer/README.md'):
    for _, target in LINK.findall(page.read_text(encoding='utf-8')):
        if not re.match(r'https?://|#|mailto:', target) and not (page.parent / target.split('#')[0]).exists():
            problems.append(f'{page.relative_to(REPO)}: dead link {target}')

spec = importlib.util.spec_from_file_location('messages', REPO / 'src/guardrails/messages.py')
messages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(messages)
for page, index in ((REPO / 'README.md', 1), (DRAFT, 0)):
    text = page.read_text(encoding='utf-8')
    if messages.MESSAGES['turn.pass'][index] not in text or messages.MESSAGES['turn.fail'][index].split('{')[0] not in text:
        problems.append(f'{page.relative_to(REPO)}: the delivery check no longer says this')
    gate = ''.join((REPO / 'src/guardrails' / name).read_text(encoding='utf-8') for name in ('commit-gate.sh', 'comment-guard.py'))
    for quote in ('Secret scan failed. A real secret', 'is a new env file and would stay in git history',
                  '[COMMENT-SLOP] Conversational or escape-hatch comment detected', 'All of them are listed above'):
        if quote not in text or quote not in gate:
            problems.append(f'{page.relative_to(REPO)}: the commit gate no longer says "{quote}"')
assert not problems, '\n'.join(problems)
print('ok')
