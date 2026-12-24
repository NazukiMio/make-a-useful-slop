import json
import sys
from pathlib import Path

DB = Path('todo.json')


def load():
    return json.loads(DB.read_text()) if DB.exists() else []


def save(items):
    DB.write_text(json.dumps(items))


def main(argv):
    items = load()
    if argv[:1] == ['add'] and len(argv) == 2:
        items.append({'text': argv[1], 'done': False})
        save(items)
        print(f'added {len(items)}')
        return 0
    if argv == ['list']:
        for n, item in enumerate(items, 1):
            print(f"{n}. [{'x' if item['done'] else ' '}] {item['text']}")
        return 0
    if argv[:1] == ['done'] and len(argv) == 2:
        if not argv[1].isdecimal() or not 1 <= int(argv[1]) <= len(items):
            print(f'no item number {argv[1]!r}; run list to see the numbers', file=sys.stderr)
            return 2
        items[int(argv[1]) - 1]['done'] = True
        save(items)
        return 0
    print('usage: todo.py add TEXT | list | done NUMBER', file=sys.stderr)
    return 2


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
