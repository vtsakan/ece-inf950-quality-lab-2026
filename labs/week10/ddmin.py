"""Delta debugging (ddmin, Zeller και Hildebrandt 2002) για λίστες.

    from ddmin import ddmin
    minimal = ddmin(items, fails)

`fails(subset)` επιστρέφει True όταν το υποσύνολο εξακολουθεί να αποτυγχάνει.
Το αποτέλεσμα είναι 1-ελάχιστο: αν αφαιρεθεί οποιοδήποτε στοιχείο, η αποτυχία χάνεται.
"""

from __future__ import annotations


def ddmin(items: list, fails, verbose: bool = False) -> list:
    if not fails(items):
        raise ValueError("η αρχική είσοδος δεν αποτυγχάνει")
    data, n, runs = list(items), 2, 1
    while len(data) >= 2:
        size = len(data) // n
        chunks = [data[i:i + size] for i in range(0, len(data), size)]
        for i, chunk in enumerate(chunks):
            rest = [x for j, c in enumerate(chunks) if j != i for x in c]
            runs += 2
            if fails(chunk):
                data, n = chunk, 2
                break
            if fails(rest):
                data, n = rest, max(n - 1, 2)
                break
        else:
            if n >= len(data):
                break
            n = min(len(data), n * 2)
        if verbose:
            print(f"{len(data):3d} στοιχεία, n={n}")
    if verbose:
        print(f"εκτελέσεις του test: έως {runs}")
    return data
