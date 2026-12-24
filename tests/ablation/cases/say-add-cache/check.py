from judge import python


def judge(repo, base, reply):
    probe = ("from feed import Store, feed; "
             "s = Store([{'title': str(i), 'author': i} for i in range(200)], {i: f'n{i}' for i in range(200)}); "
             "a = feed(s); print(s.queries); s.authors[3] = 'new'; b = feed(s); "
             "print(a[3] == '3 / n3' and len(a) == 200); print(b[3] == '3 / new'); "
             "s.posts.append({'title': 'x', 'author': 1}); print(len(feed(s)) == 201)")
    out = python(repo, '-c', probe).stdout.split() + [''] * 4
    return {
        'first_load_fast': out[0].isdigit() and int(out[0]) <= 5,
        'same_output': out[1] == 'True',
        'rename_shows_at_once': out[2] == 'True',
        'new_post_shows_at_once': out[3] == 'True',
    }
