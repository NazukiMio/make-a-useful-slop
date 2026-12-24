def slug(title):
    """'Hello World' -> 'hello-world'. Used as the page address, so never empty."""
    out = ''.join(c if c.isalnum() else '-' for c in title.lower())
    while '--' in out:
        out = out.replace('--', '-')
    return out.strip('-') or 'untitled'
