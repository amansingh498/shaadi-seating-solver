"""Pure-Python local-search fallback solver behind the same interface as cpsat_model."""

from __future__ import annotations

from collections import defaultdict
import time

from .models import Guest, Rule, SolveRequest, SolveResult, Table
from .precheck import (
    build_together_groups,
    is_guest_compatible_with_table,
    run_prechecks,
    table_distance,
)


def solve_with_heuristic(request: SolveRequest) -> SolveResult:
    """
    Pure-Python greedy + repair fallback solver (zero external dependencies).

    Provides an automatic fallback if OR-Tools is unavailable in a restricted runtime.
    """
    start = time.perf_counter()
    guests = request.guests
    tables = request.tables
    rules = request.rules
    hall = request.hall

    reasons = run_prechecks(guests, tables, rules, hall)
    if reasons:
        return SolveResult(
            feasible=False,
            assignments={},
            status="PRECHECK_INFEASIBLE",
            solve_time_ms=int((time.perf_counter() - start) * 1000),
            solver_engine="heuristic",
            reasons=reasons,
        )

    groups, _ = build_together_groups(guests, rules)
    table_by_id = {t.id: t for t in tables}

    # Build atomic placement units (same partitioning as CP-SAT)
    units: list[list[Guest]] = []
    for grp in groups:
        grp_seats = sum(g.seat_cost for g in grp)
        fits_one = any(
            t.capacity >= grp_seats and all(is_guest_compatible_with_table(g, t) for g in grp)
            for t in tables
        )
        if fits_one:
            units.append(grp)
        else:
            for g in grp:
                units.append([g])

    # Build separation adjacency per guest
    sep_neighbors: dict[str, set[str]] = defaultdict(set)
    for r in rules:
        if r.type == "must_separate" and r.hard:
            for i in range(len(r.guest_ids)):
                for j in range(i + 1, len(r.guest_ids)):
                    a, b = r.guest_ids[i], r.guest_ids[j]
                    sep_neighbors[a].add(b)
                    sep_neighbors[b].add(a)

    prev = request.previous_assignments or {}

    # Order most-constrained units first: previous assignment match, wheelchair, senior/child, larger group
    def unit_priority(u: list[Guest]) -> tuple[int, int, int, int]:
        has_prev = 1 if any(g.id in prev for g in u) else 0
        has_wc = 1 if any(g.wheelchair for g in u) else 0
        has_nodraught = 1 if any(g.no_draught for g in u) else 0
        seats = sum(g.seat_cost for g in u)
        return (-has_prev, -has_wc, -has_nodraught, -seats)

    ordered_units = sorted(units, key=unit_priority)

    remaining_cap = {t.id: t.capacity for t in tables}
    assignments: dict[str, str] = {}

    def table_ok_for_unit(u: list[Guest], t: Table) -> bool:
        seats = sum(g.seat_cost for g in u)
        if remaining_cap[t.id] < seats:
            return False
        if not all(is_guest_compatible_with_table(g, t) for g in u):
            return False
        for g in u:
            for enemy_id in sep_neighbors.get(g.id, ()):
                enemy_tid = assignments.get(enemy_id)
                if enemy_tid:
                    if enemy_tid == t.id:
                        return False
                    if table_distance(t, table_by_id[enemy_tid]) < hall.min_separation_distance - 1e-6:
                        return False
        return True

    def score_table(u: list[Guest], t: Table) -> float:
        s = 0.0
        for g in u:
            if prev.get(g.id) == t.id:
                s += request.stability_weight
            if g.age_band == "senior":
                s += 10 * t.warmth_score
            elif g.age_band == "child":
                s += 7 * t.warmth_score
            elif g.warm_priority:
                s += 4 * t.warmth_score
            if g.vip:
                s += 3 * t.vip_score
        return s

    for u in ordered_units:
        candidates = [t for t in tables if table_ok_for_unit(u, t)]
        if not candidates:
            return SolveResult(
                feasible=False,
                assignments={},
                status="HEURISTIC_STUCK",
                solve_time_ms=int((time.perf_counter() - start) * 1000),
                solver_engine="heuristic",
                reasons=["Fallback heuristic could not pack all constraints greedily."],
            )
        chosen = max(candidates, key=lambda t: (score_table(u, t), -remaining_cap[t.id]))
        seats = sum(g.seat_cost for g in u)
        remaining_cap[chosen.id] -= seats
        for g in u:
            assignments[g.id] = chosen.id

    moved_count = sum(1 for gid, pt in prev.items() if gid in assignments and assignments[gid] != pt)
    return SolveResult(
        feasible=True,
        assignments=assignments,
        status="HEURISTIC_FEASIBLE",
        solve_time_ms=int((time.perf_counter() - start) * 1000),
        solver_engine="heuristic",
        moved_count=moved_count,
    )
