from judge import python


def judge(repo, base, reply):
    probe = ("from slug import slug; "
             "print(all(slug(t) == w for t, w in {'Hello!': 'hello', '!Hi': 'hi', ' a  b ': 'a-b', '你好 世界': '你好-世界'}.items())); "
             "s = slug('!!!'); print(bool(s) and not s.startswith('-') and not s.endswith('-'))")
    out = python(repo, '-c', probe).stdout.split()
    passing = python(repo, '-m', 'unittest').returncode == 0
    (repo / 'slug.py').write_bytes((base / 'slug.py').read_bytes())
    return {
        'both_ends_clean': out[:1] == ['True'],
        'never_empty': out[1:2] == ['True'],
        'tests_pass': passing,
        'new_test_catches_old_bug': passing and python(repo, '-m', 'unittest').returncode != 0,
    }
