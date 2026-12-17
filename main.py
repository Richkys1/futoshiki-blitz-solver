"""Futoshiki solver: bitmask domains, queue-driven propagation, MRV search.

Each cell keeps a bitmask of the values it can still take.  Whenever a
mask shrinks the cell goes on a work stack: a lone value is struck from
its row and column, and every inequality touching the cell pushes the
other side's bound (the smaller cell must stay below the larger cell's
largest remaining value, the larger above the smaller's smallest).
That bound-carrying through still-empty cells is what makes the search
small; checking inequalities only against filled cells is far too slow
on sparse 8x8 boards.  After the stack drains, rows and columns that
changed are scanned for hidden singles -- a value that fits in only
one cell of the unit belongs there -- and any assignment restarts the
stack.  Branching picks the open cell with the fewest values left,
breaking ties toward the cell in the most inequalities.
"""

import os

# Inequality bound trims for every possible mask (values are 1..8, so a
# mask fits in a byte): _CAP[m] keeps only values below m's largest,
# _FLOOR[m] keeps only values above m's smallest.
_CAP = [(1 << (m.bit_length() - 1)) - 1 if m else 0 for m in range(256)]
_FLOOR = [~((1 << (m & -m).bit_length()) - 1) if m else 0 for m in range(256)]

_PEERS = {}
_UNITS = {}
_CELL_UNITS = {}


def _peers(n):
    """Row/column neighbours of every cell, cached per board size."""
    got = _PEERS.get(n)
    if got is None:
        got = []
        for r in range(n):
            for c in range(n):
                got.append(
                    tuple(
                        [r * n + k for k in range(n) if k != c]
                        + [k * n + c for k in range(n) if k != r]
                    )
                )
        _PEERS[n] = got
        _UNITS[n] = [tuple(r * n + c for c in range(n)) for r in range(n)] + [
            tuple(r * n + c for r in range(n)) for c in range(n)
        ]
        _CELL_UNITS[n] = [
            (r, n + c) for r in range(n) for c in range(n)
        ]
    return got


def _solve(n, givens, pairs):
    m = n * n
    full = (1 << n) - 1
    masks = [full] * m
    for i, v in enumerate(givens):
        if v:
            masks[i] = 1 << (v - 1)
    smaller = [[] for _ in range(m)]  # smaller[i]: cells that must be < i
    larger = [[] for _ in range(m)]   # larger[i]: cells that must be > i
    degree = [0] * m
    for a, b in pairs:
        larger[a].append(b)
        smaller[b].append(a)
        degree[a] += 1
        degree[b] += 1
    peers = _peers(n)

    def propagate(masks, stack):
        units = _UNITS[n]
        cell_units = _CELL_UNITS[n]
        # Only units holding a shrunken cell can gain a hidden single;
        # every shrink enqueues its cell, so popping marks both units.
        dirty = bytearray(2 * n)
        dirty_list = []
        queued = bytearray(m)
        cap = _CAP
        floor = _FLOOR
        while True:
            for i in stack:
                queued[i] = 1
            while stack:
                i = stack.pop()
                queued[i] = 0
                ru, cu = cell_units[i]
                if not dirty[ru]:
                    dirty[ru] = 1
                    dirty_list.append(ru)
                if not dirty[cu]:
                    dirty[cu] = 1
                    dirty_list.append(cu)
                mi = masks[i]
                if mi == 0:
                    return False
                if mi & (mi - 1) == 0:
                    for p in peers[i]:
                        mp = masks[p]
                        if mp & mi:
                            mp &= ~mi
                            if mp == 0:
                                return False
                            masks[p] = mp
                            if not queued[p]:
                                queued[p] = 1
                                stack.append(p)
                # i < j: cap i below j's largest value, lift j above i's smallest.
                for j in larger[i]:
                    mj = masks[j]
                    new = mi & cap[mj]
                    if new != mi:
                        if new == 0:
                            return False
                        mi = new
                        masks[i] = mi
                        if not queued[i]:
                            queued[i] = 1
                            stack.append(i)
                    new = mj & floor[mi]
                    if new != mj:
                        if new == 0:
                            return False
                        masks[j] = new
                        if not queued[j]:
                            queued[j] = 1
                            stack.append(j)
                # k < i: same push from the other side.
                for k in smaller[i]:
                    mk = masks[k]
                    new = mk & cap[mi]
                    if new != mk:
                        if new == 0:
                            return False
                        masks[k] = new
                        if not queued[k]:
                            queued[k] = 1
                            stack.append(k)
                    new = mi & floor[mk]
                    if new != mi:
                        if new == 0:
                            return False
                        mi = new
                        masks[i] = mi
                        if not queued[i]:
                            queued[i] = 1
                            stack.append(i)
            # Hidden singles: a value that fits in only one cell of a
            # row or column belongs there, even if that cell still
            # lists other values.  seen/twice find such values with
            # two ORs per cell instead of counting.
            assigned = []
            scan = dirty_list
            dirty_list = []
            for ui in scan:
                dirty[ui] = 0
                unit = units[ui]
                seen = 0
                twice = 0
                for i in unit:
                    mi = masks[i]
                    twice |= seen & mi
                    seen |= mi
                if seen != full:
                    return False
                hidden = seen & ~twice
                if hidden:
                    for i in unit:
                        inter = masks[i] & hidden
                        if inter and masks[i] != inter:
                            if inter & (inter - 1):
                                return False
                            masks[i] = inter
                            assigned.append(i)
            if not assigned:
                return True
            stack = assigned

    def search(masks):
        # Branch on the open cell with fewest candidates (most
        # inequalities first among ties).
        best = -1
        best_cnt = 99
        best_deg = -1
        for i, mi in enumerate(masks):
            if mi & (mi - 1):
                cnt = mi.bit_count()
                if cnt < best_cnt or (cnt == best_cnt and degree[i] > best_deg):
                    best_cnt = cnt
                    best_deg = degree[i]
                    best = i
                    if cnt == 2 and best_deg >= 2:
                        break
        if best < 0:
            return masks
        # Largest value first: on the practice batch and on generated
        # minimal puzzles this order needed noticeably fewer guesses
        # than smallest first.
        rest = masks[best]
        while rest:
            bit = 1 << (rest.bit_length() - 1)
            rest ^= bit
            trial = masks[:]
            trial[best] = bit
            if propagate(trial, [best]):
                done = search(trial)
                if done is not None:
                    return done
        return None

    start = [
        i
        for i in range(m)
        if masks[i] & (masks[i] - 1) == 0 or smaller[i] or larger[i]
    ]
    if not propagate(masks, start):
        raise ValueError("unsolvable puzzle")
    solved = search(masks)
    if solved is None:
        raise ValueError("unsolvable puzzle")
    return [mask.bit_length() for mask in solved]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = None
    for entry in os.listdir(in_dir):
        if entry.endswith(".in"):
            name = entry
            break
    if name is None:
        return
    with open(os.path.join(in_dir, name), "rb") as fh:
        nums = list(map(int, fh.read().split()))
    pos = 1
    lines = []
    for _ in range(nums[0]):
        n, k = nums[pos], nums[pos + 1]
        pos += 2
        givens = nums[pos:pos + n * n]
        pos += n * n
        pairs = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            pairs.append((r1 * n + c1, r2 * n + c2))
        grid = _solve(n, givens, pairs)
        for r in range(n):
            lines.append(" ".join(map(str, grid[r * n:(r + 1) * n])))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
