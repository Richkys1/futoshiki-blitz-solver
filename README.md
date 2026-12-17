# Futoshiki Blitz Solver

[![make.fun bounty](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?ref=xmc7n7gx)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/Richkys1/futoshiki-blitz-solver/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?ref=xmc7n7gx)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/Richkys1/futoshiki-blitz-solver/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?ref=xmc7n7gx)

A fast Futoshiki solver in a single Python file. It reads a batch of
puzzles (grid sizes 4x4 to 8x8, up to 32 per batch) from
`/input/<id>.in` and writes the solved grids to `/output/<id>.out`,
honouring `MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` when set.

## How it works

Every cell keeps a bitmask of the values it can still take. Whenever a
mask shrinks, the cell goes on a work stack:

- a cell down to one value strikes that value from its row and column;
- every inequality touching the cell pushes the other side's bound —
  the smaller cell must stay below the larger cell's largest remaining
  value, and the larger above the smaller's smallest — so bounds travel
  through cells that are still empty, which is where most of the
  pruning on sparse 8x8 boards comes from.

When the stack drains, each row or column that changed is scanned for
hidden singles (a value that fits in only one cell of the unit belongs
there), found with a seen/twice OR trick instead of counting. Any
assignment restarts the stack. Only when propagation stalls does the
solver guess, branching on the open cell with the fewest candidates
left, ties broken toward the cell in the most inequalities, trying the
largest value first.

On the public practice batch (31 puzzles) this solves everything in
roughly 9 ms of solver time locally, and on generated minimal-clue
8x8 puzzles it runs about 4x faster than the same search without
hidden singles.

## License

MIT — see [LICENSE](LICENSE).

Bounty: https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?ref=xmc7n7gx
Referral code: `xmc7n7gx`
