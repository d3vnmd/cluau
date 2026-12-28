# Workflow: performance audit

Use for lag, low FPS, high ping, memory growth, long load times or "it crashes on phones".

1. **Measure first** (performance.md §1): which device, how many players, FPS / ping / memory symptoms, and when
   it starts. Tools: MicroProfiler (Ctrl+F6) for frame spikes, Developer Console (F9: Memory → LuaHeap and
   Instances; Network KB/s; Scripts activity), Script Profiler, Scene Analysis (triangles, memory). Test on a
   real low-end Android phone if mobile is affected (performance.md §8).
2. **Compare to budgets:** custom traffic ≤ 20–30 KB/s per player; ~9 B overhead per remote fire;
   UnreliableRemoteEvent payloads ≤ 1000 B; 40–60 moving assemblies; more than ~30 moving Humanoids →
   client-rendered entities; ~100 draw calls / 150k triangles comfortable, 1,000 / 1M as the ceiling.
3. **Rank the top 3 costs** by measured impact. Ignore micro-optimisations that aren't on the profile.
4. **Fix with known patterns:**
   - Network: batch and quantise remotes (BufferCodec), send deltas, UnreliableRemoteEvent for cosmetic state.
   - Scripts: one loop for many entities instead of a loop per entity; CollectionService registries; no
     per-frame `FindFirstChild` chains; `task.wait` in loops, never busy-wait.
   - Physics: anchor what doesn't move, CollisionFidelity Box/Hull, fewer constraints, sleep-friendly setups.
   - Rendering: instancing (same MeshId + same texture), `LevelOfDetail`/SLIM, RenderFidelity, texture size by
     screen size (model-specs.md), fewer transparent layers.
   - Memory: Trove per lifetime (CX-13), disconnect on `PlayerRemoving`, clear tables keyed by Player.
   - Parallel Luau only for real parallel compute (performance.md §7).
5. **Leaks:** 50 join/leave cycles (or respawns) while watching LuaHeap and Instances; it must come back to the
   baseline.
6. **Re-measure** the same scenario and report before/after numbers.

**Done when:** the top 3 costs are fixed or explained, the leak test returns to baseline, and the numbers are
measured, not estimated. Don't claim a speedup you didn't measure.
