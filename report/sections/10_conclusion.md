## 10. Conclusion

Smart Racing Championship uses each of the twelve algorithms for a real gameplay decision. Cars plan and replan routes with Dijkstra and A*, the track is checked with BFS and DFS, a generated circuit grows from Prim's MST with backtracking placement, refuelling and pickups come from dynamic programming beside a greedy baseline, race events run through a min-heap, and the championship is ranked by three sorts that must agree.

Three design rules held the project together:

1. **One implementation per algorithm.** The game, the Algorithm Lab, the tests and the experiments call the same function. The Lab replays the trace that function emits, so what a student sees is what the game ran.
2. **A headless core.** The graph, algorithms and engine never import pygame. Races can be tested, timed and replayed without a window.
3. **Determinism.** Every random choice goes through a seeded generator, and ties are broken by id, so a seed always reproduces the same race.

### References

1. T. H. Cormen, C. E. Leiserson, R. L. Rivest and C. Stein, *Introduction to Algorithms*, 4th ed., MIT Press, 2022.
2. P. E. Hart, N. J. Nilsson and B. Raphael, "A Formal Basis for the Heuristic Determination of Minimum Cost Paths", *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 1968.
3. R. Sedgewick and J. Bentley, "Quicksort is Optimal", Knuthfest, Stanford University, 2002 (3-way partitioning).
4. pygame-ce documentation, https://pyga.me/docs/

### Acknowledgements

Third-party libraries: pygame-ce, numpy, matplotlib, pytest, hypothesis and ruff. Fonts: Barlow Condensed and Inter, under the SIL Open Font License. Sound effects are synthesised by `tools/gen_sfx.py`; any CC0 assets are listed in `assets/CREDITS.md`.
