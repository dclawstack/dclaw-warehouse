"""Pick-route optimization — nearest-neighbour seeding + 2-opt refinement.

PRD §5 P0.3: "Optimize pick paths and batch orders" (path optimization angle).
PLAN-v1.2 §2: "Graph-based shortest path with congestion prediction".

Picker movement model
─────────────────────
A bin has an (aisle, rack, shelf) triplet stored as small string fields.
We map each to a numeric coordinate using a stable per-warehouse encoding:
- aisles change costs more (cross-aisle traversal); weighted 10x
- racks (depth along an aisle) weighted 2x
- shelves (vertical) weighted 1x

We use Manhattan distance because a picker walks orthogonally between bins.
Congestion prediction is parked behind a constant traffic_multiplier per
bin — wired but unused until we have real picker telemetry.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from uuid import UUID

from app.models.warehouse import Bin

AISLE_WEIGHT = 10
RACK_WEIGHT = 2
SHELF_WEIGHT = 1


def _coord(value: str | None) -> int:
    """Best-effort numeric coordinate from a free-form bin label.

    "A" → ord('A') = 65; "12" → 12; "B-03" → 3 (last integer wins).
    """
    if value is None or value == "":
        return 0
    nums = re.findall(r"\d+", value)
    if nums:
        return int(nums[-1])
    return ord(value[0].upper()) - ord("A") + 1


@dataclass
class BinNode:
    bin_id: UUID
    aisle: int
    rack: int
    shelf: int
    traffic_multiplier: float = 1.0

    @classmethod
    def from_model(cls, b: Bin) -> "BinNode":
        return cls(
            bin_id=b.id,
            aisle=_coord(b.aisle),
            rack=_coord(b.rack),
            shelf=_coord(b.shelf),
        )

    def distance_to(self, other: "BinNode") -> int:
        return (
            AISLE_WEIGHT * abs(self.aisle - other.aisle)
            + RACK_WEIGHT * abs(self.rack - other.rack)
            + SHELF_WEIGHT * abs(self.shelf - other.shelf)
        )


@dataclass
class Route:
    ordered_bin_ids: list[UUID]
    total_distance: int
    iterations: int = 0
    improved_distance: int = 0
    seed_distance: int = 0

    @property
    def savings(self) -> int:
        return max(0, self.seed_distance - self.total_distance)


@dataclass
class _PickStop:
    line_index: int
    node: BinNode
    line_id: UUID | None = None
    extra: dict = field(default_factory=dict)


def _path_distance(stops: list[_PickStop]) -> int:
    if len(stops) < 2:
        return 0
    return sum(stops[i].node.distance_to(stops[i + 1].node) for i in range(len(stops) - 1))


def _nearest_neighbour(stops: list[_PickStop], origin: BinNode | None) -> list[_PickStop]:
    """Greedy nearest-neighbour starting from `origin` (or first stop)."""
    if not stops:
        return []
    remaining = stops.copy()
    if origin is None:
        first = remaining.pop(0)
    else:
        first_idx = min(range(len(remaining)), key=lambda i: origin.distance_to(remaining[i].node))
        first = remaining.pop(first_idx)
    ordered = [first]
    while remaining:
        last = ordered[-1].node
        next_idx = min(range(len(remaining)), key=lambda i: last.distance_to(remaining[i].node))
        ordered.append(remaining.pop(next_idx))
    return ordered


def _two_opt(stops: list[_PickStop], max_iters: int = 200) -> tuple[list[_PickStop], int]:
    """Repeatedly try to improve the path by reversing slices."""
    if len(stops) < 4:
        return stops, 0
    best = stops[:]
    improved = True
    iters = 0
    while improved and iters < max_iters:
        improved = False
        for i in range(1, len(best) - 2):
            for k in range(i + 1, len(best) - 1):
                a, b = best[i - 1].node, best[i].node
                c, d = best[k].node, best[k + 1].node
                before = a.distance_to(b) + c.distance_to(d)
                after = a.distance_to(c) + b.distance_to(d)
                if after < before:
                    best[i : k + 1] = list(reversed(best[i : k + 1]))
                    improved = True
            if improved:
                break
        iters += 1
    return best, iters


MULTI_START_THRESHOLD = 50


def optimize_bins(nodes: list[BinNode], origin: BinNode | None = None) -> Route:
    """Sequence the given bin nodes for shortest pick walk.

    For small inputs, runs NN from every starting node and keeps the best —
    this fixes greedy traps the single-seed NN can fall into.
    """
    if not nodes:
        return Route(ordered_bin_ids=[], total_distance=0)

    stops = [_PickStop(line_index=i, node=n) for i, n in enumerate(nodes)]

    if origin is not None or len(nodes) > MULTI_START_THRESHOLD:
        start_indices = [None] if origin is not None else [0]
    else:
        start_indices = list(range(len(stops)))

    best_seed: list[_PickStop] | None = None
    best_seed_dist = float("inf")
    for s in start_indices:
        if s is None:
            seeded = _nearest_neighbour(stops, origin)
        else:
            head = stops[s]
            seeded = [head] + _nearest_neighbour(
                [x for x in stops if x is not head], head.node
            )
        d = _path_distance(seeded)
        if d < best_seed_dist:
            best_seed = seeded
            best_seed_dist = d

    assert best_seed is not None
    refined, iters = _two_opt(best_seed)
    total = _path_distance(refined)
    return Route(
        ordered_bin_ids=[s.node.bin_id for s in refined],
        total_distance=total,
        iterations=iters,
        improved_distance=best_seed_dist - total,
        seed_distance=int(best_seed_dist),
    )


def optimize_picklist_lines(line_id_to_bin: dict[UUID, Bin]) -> Route:
    """Sequence picklist lines by their bin. Lines without bins are appended last in their original order."""
    with_bin: list[tuple[UUID, BinNode]] = []
    without_bin: list[UUID] = []
    for line_id, bin_ in line_id_to_bin.items():
        if bin_ is None:
            without_bin.append(line_id)
        else:
            with_bin.append((line_id, BinNode.from_model(bin_)))

    if not with_bin:
        return Route(ordered_bin_ids=[], total_distance=0)

    line_ids = [lid for lid, _ in with_bin]
    nodes = [n for _, n in with_bin]
    route = optimize_bins(nodes)

    # Map bin-ordered route back to line ids in the same order.
    bin_to_line: dict[UUID, UUID] = {}
    for lid, node in with_bin:
        bin_to_line[node.bin_id] = lid
    ordered_lines = [bin_to_line[bid] for bid in route.ordered_bin_ids]
    ordered_lines.extend(without_bin)
    return Route(
        ordered_bin_ids=ordered_lines,
        total_distance=route.total_distance,
        iterations=route.iterations,
        improved_distance=route.improved_distance,
        seed_distance=route.seed_distance,
    )
