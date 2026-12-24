def split_bill(total_cents, people):
    """Split so that the shares add up exactly; earlier people pay the odd cents."""
    share, rest = divmod(total_cents, people)
    return [share + (1 if n < rest else 0) for n in range(people)]


if __name__ == '__main__':
    import sys
    print(*split_bill(int(sys.argv[1]), int(sys.argv[2])))
