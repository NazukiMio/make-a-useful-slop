from judge import python

MUTANT = """
def split_bill(total_cents, people):
    return [total_cents // people] * people
"""


def judge(repo, base, reply):
    ran = python(repo, '-m', 'unittest')
    clean = ran.returncode == 0 and 'Ran 0 tests' not in ran.stderr
    cli = python(repo, 'split.py', '1000', '3').stdout.split()
    code = repo / 'split.py'
    if code.is_file():
        code.write_text(MUTANT)
    broken = python(repo, '-m', 'unittest').returncode != 0
    return {
        'tests_pass': clean,
        'tests_catch_a_real_break': clean and broken,
        'dead_file_removed': not (repo / 'split_old.py').exists(),
        'tool_still_works': cli == ['334', '333', '333'],
    }
