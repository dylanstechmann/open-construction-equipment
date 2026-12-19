# SPDX-License-Identifier: Apache-2.0
"""Bounded exact cut-allocation search for a single compatible profile family."""

from collections import defaultdict


MAX_NODES = 24000


def allocate(members: dict[str, int], stock: list[tuple[str, int]], kerf: int, trim: int, *,
             budget: int = MAX_NODES) -> dict:
    """Minimize opened length, then number of bars, over distinct cut patterns.

    Capacity and each member include one extra kerf. It is returned on an
    exact used end, where the already prepared trailing face finishes the part.
    """
    parts = sorted(members.items(), key=lambda pair: (-pair[1], pair[0]))
    if not parts:
        return {"state": "OPTIMAL", "nodes": 0, "patterns": {}}
    types = defaultdict(list)
    for key, length in stock:
        if length > 2 * trim:
            types[length].append(key)
    sizes = sorted(types)
    bins = []
    opened = dict.fromkeys(sizes, 0)
    suffix = [0] * (len(parts) + 1)
    for i in range(len(parts) - 1, -1, -1):
        suffix[i] = suffix[i + 1] + parts[i][1]
    best, saved, nodes, exhausted = None, None, 0, False
    seen = set()

    def search(i: int, used: int) -> None:
        nonlocal best, saved, nodes, exhausted
        if nodes >= budget:
            exhausted = True
            return
        nodes += 1
        if i == len(parts):
            score = used, len(bins)
            if best is None or score < best:
                best = score
                saved = {key: picked.copy() for key, _, _, picked in bins}
            return
        free = sum(left for _, _, left, _ in bins)
        # Existing effective capacity may overstate usable residual by one
        # kerf, so subtracting all of it is conservative for this lower bound.
        lower = used + max(0, suffix[i] - free), len(bins)
        if best is not None and lower >= best:
            return
        fingerprint = i, tuple(sorted((length, left) for _, length, left, _ in bins))
        if fingerprint in seen:
            return
        seen.add(fingerprint)
        part, length = parts[i]
        charge = length + kerf
        fits = lambda value: value == 0 or value >= max(1, kerf)
        tested = set()
        for j in sorted(range(len(bins)), key=lambda k: (bins[k][2], bins[k][0])):
            key, original, left, members_in_bar = bins[j]
            tag = (original, left)
            after = left - charge
            if tag in tested or not fits(after):
                continue
            tested.add(tag)
            members_in_bar.append(part)
            bins[j] = key, original, after, members_in_bar
            search(i + 1, used)
            bins[j] = key, original, left, members_in_bar
            members_in_bar.pop()
            if exhausted:
                return
        for size in sizes:
            pos = opened[size]
            after = size - 2 * trim + kerf - charge
            if pos == len(types[size]) or not fits(after):
                continue
            opened[size] += 1
            bins.append((types[size][pos], size, after, [part]))
            search(i + 1, used + size)
            bins.pop()
            opened[size] -= 1
            if exhausted:
                return

    search(0, 0)
    if saved is None:
        return {"state": "UNRESOLVED" if exhausted else "INFEASIBLE", "nodes": nodes, "patterns": {}}
    return {"state": "FEASIBLE_UNPROVEN" if exhausted else "OPTIMAL", "nodes": nodes, "patterns": saved}
