class Store:
    """Stands in for the database; counts how often it is asked."""

    def __init__(self, posts, authors):
        self.posts, self.authors, self.queries = posts, authors, 0

    def all_posts(self):
        self.queries += 1
        return list(self.posts)

    def author(self, author_id):
        self.queries += 1
        return self.authors[author_id]

    def authors_by_id(self, ids):
        self.queries += 1
        return {i: self.authors[i] for i in ids}


def feed(store):
    posts = store.all_posts()
    authors = store.authors_by_id({p['author'] for p in posts})
    return [f"{p['title']} / {authors[p['author']]}" for p in posts]
