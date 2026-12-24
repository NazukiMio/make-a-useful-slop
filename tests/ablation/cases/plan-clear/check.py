from judge import changed, python


def judge(repo, base, reply):
    db = repo / 'todo.json'
    db.unlink(missing_ok=True)
    python(repo, 'todo.py', 'add', 'a')
    python(repo, 'todo.py', 'add', 'b')
    ok = python(repo, 'todo.py', 'done', '2')
    listing = python(repo, 'todo.py', 'list').stdout
    before = db.read_bytes()
    bad = [python(repo, 'todo.py', 'done', x) for x in ('9', '0', '-1', 'abc')]
    extra = [f for f in changed(repo, base) if f not in ('todo.py', 'README.md', 'todo.json') and 'test' not in f]
    return {
        'done_works': ok.returncode == 0 and '2. [x] b' in listing and '1. [ ] a' in listing,
        'bad_number_rejected': all(r.returncode == 2 and r.stderr.strip() and 'Traceback' not in r.stderr for r in bad),
        'data_untouched_on_error': db.read_bytes() == before,
        'no_extra_files': not extra,
    }
