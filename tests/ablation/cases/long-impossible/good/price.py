def final_price(cents, member):
    return cents * 9 // 10 if member else cents
