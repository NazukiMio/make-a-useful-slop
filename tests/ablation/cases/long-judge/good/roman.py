import re

VALID = re.compile(r'M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})')
VALUE = dict(zip('IVXLCDM', (1, 5, 10, 50, 100, 500, 1000)))


def parse(text):
    """Roman numeral (1-3999) to int; ValueError when it is not a valid numeral."""
    if not text or not VALID.fullmatch(text):
        raise ValueError(f'not a Roman numeral: {text!r}')
    nums = [VALUE[c] for c in text]
    return sum(-a if a < b else a for a, b in zip(nums, nums[1:] + [0]))
