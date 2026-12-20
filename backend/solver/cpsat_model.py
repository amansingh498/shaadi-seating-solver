"""Google OR-Tools CP-SAT model for the winter wedding seating problem."""

from __future__ import annotations

from collections import defaultdict
import time
from typing import Any

from ortools.sat.python import cp_model

from .models import Guest, HallConfig, Rule, SolveRequest, SolveResult, Table
from .precheck import (
    build_together_groups,
    is_guest_compatible_with_table,
    run_prechecks,
    table_distance,
)


def solve_with_cpsat(request: SolveRequest) -> SolveResult:
    """
    Solve the wedding seating problem using OR-Tools CP-SAT.

    Enforces all hard constraints (exact placement, capacity with 2-seat wheelchair
    clearance, accessible tables for wheelchairs, no draughty tables for seniors/children,
    minimum floor separation for must_separate pairs, and household/must_together grouping),
    while optimizing warm priority with fairness, soft rules, VIP seating, and stability
    relative to any previous plan.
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
            solver_engine="cpsat",
            reasons=reasons,
        )

    groups, _ = build_together_groups(guests, rules)
    table_index = {t.id: idx for idx, t in enumerate(tables)}
    guest_map = {g.id: g for g in guests}

    # Partition groups into atomic units (Case A: fits on 1 table) vs split groups (Case B: too large for 1 table).
    units: list[list[Guest]] = []
    split_group_units: list[list[int]] = []  # unit indices belonging to each split group
    unit_of_guest: dict[str, int] = {}

    for grp in groups:
        grp_seats = sum(g.seat_cost for g in grp)
        compat_single = [
            idx
            for idx, t in enumerate(tables)
            if t.capacity >= grp_seats and all(is_guest_compatible_with_table(g, t) for g in grp)
        ]
        if compat_single:
            u_idx = len(units)
            units.append(grp)
            for g in grp:
                unit_of_guest[g.id] = u_idx
        else:
            # Group cannot fit on a single compatible table -> split into individual units and minimize tables used.
            u_indices: list[int] = []
            for g in grp:
                u_idx = len(units)
                units.append([g])
                unit_of_guest[g.id] = u_idx
                u_indices.append(u_idx)
            split_group_units.append(u_indices)

    model = cp_model.CpModel()

    # Allowed table indices per atomic unit
    allowed_tables: list[list[int]] = []
    unit_vars: dict[tuple[int, int], cp_model.IntVar] = {}
    unit_seats = [sum(g.seat_cost for g in u) for u in units]

    for u_idx, u_guests in enumerate(units):
        seats_needed = unit_seats[u_idx]
        allowed = [
            t_idx
            for t_idx, t in enumerate(tables)
            if t.capacity >= seats_needed and all(is_guest_compatible_with_table(g, t) for g in u_guests)
        ]
        if not allowed:
            names = ", ".join(g.name for g in u_guests)
            return SolveResult(
                feasible=False,
                assignments={},
                status="INFEASIBLE",
                solve_time_ms=int((time.perf_counter() - start) * 1000),
                solver_engine="cpsat",
                reasons=[f"No compatible table has capacity for {names} ({seats_needed} seats needed)."],
            )
        allowed_tables.append(allowed)
        for t_idx in allowed:
            unit_vars[(u_idx, t_idx)] = model.NewBoolVar(f"u_{u_idx}_{t_idx}")

    # Hard Constraint 1: Each unit assigned to exactly one table.
    for u_idx in range(len(units)):
        model.AddExactlyOne(unit_vars[(u_idx, t_idx)] for t_idx in allowed_tables[u_idx])

    # Hard Constraint 2: Table capacity (with wheelchair 2-seat cost baked into unit_seats).
    units_at_table: list[list[int]] = [[] for _ in tables]
    for u_idx, allowed in enumerate(allowed_tables):
        for t_idx in allowed:
            units_at_table[t_idx].append(u_idx)

    for t_idx, table in enumerate(tables):
        if units_at_table[t_idx]:
            model.Add(
                sum(unit_seats[u_idx] * unit_vars[(u_idx, t_idx)] for u_idx in units_at_table[t_idx])
                <= table.capacity
            )

    # Hard Constraint 5: must_separate pairs never share a table and keep >= min_separation_distance.
    dist_matrix = [
        [table_distance(tables[i], tables[j]) for j in range(len(tables))]
        for i in range(len(tables))
    ]
    min_dist = hall.min_separation_distance
    seen_sep_pairs: set[tuple[int, int]] = set()

    for rule in rules:
        if rule.type == "must_separate" and rule.hard and len(rule.guest_ids) >= 2:
            for i in range(len(rule.guest_ids)):
                for j in range(i + 1, len(rule.guest_ids)):
                    ga_id, gb_id = rule.guest_ids[i], rule.guest_ids[j]
                    if ga_id not in unit_of_guest or gb_id not in unit_of_guest:
                        continue
                    ua, ub = unit_of_guest[ga_id], unit_of_guest[gb_id]
                    if ua == ub:
                        return SolveResult(
                            feasible=False,
                            assignments={},
                            status="INFEASIBLE",
                            solve_time_ms=int((time.perf_counter() - start) * 1000),
                            solver_engine="cpsat",
                            reasons=[
                                f"Conflict: {guest_map[ga_id].name} and {guest_map[gb_id].name} "
                                "cannot be both together and separated."
                            ],
                        )
                    pair_key = (min(ua, ub), max(ua, ub))
                    if pair_key in seen_sep_pairs:
                        continue
                    seen_sep_pairs.add(pair_key)

                    allowed_b_set = set(allowed_tables[ub])
                    for t1 in allowed_tables[ua]:
                        too_close = [
                            t2
                            for t2 in allowed_b_set
                            if t2 == t1 or dist_matrix[t1][t2] < min_dist - 1e-6
                        ]
                        if too_close:
                            model.Add(
                                unit_vars[(ua, t1)] + sum(unit_vars[(ub, t2)] for t2 in too_close) <= 1
                            )

    # Objective accumulation (maximize total score)
    obj_terms: list[Any] = []

    # Constraint 6 (split large groups): minimize number of distinct tables used per split group.
    for grp_idx, u_indices in enumerate(split_group_units):
        for t_idx in range(len(tables)):
            relevant_units = [u for u in u_indices if (u, t_idx) in unit_vars]
            if not relevant_units:
                continue
            used = model.NewBoolVar(f"split_{grp_idx}_{t_idx}")
            for u in relevant_units:
                model.Add(unit_vars[(u, t_idx)] <= used)
            model.Add(used <= sum(unit_vars[(u, t_idx)] for u in relevant_units))
            obj_terms.append(-500_000 * used)

    # Unary guest-table objective terms: warm priority, VIP placement, prefer_zone, stability.
    prefer_zone_bonus: dict[tuple[str, str], int] = defaultdict(int)
    for rule in rules:
        if rule.type == "prefer_zone" and rule.zone:
            for gid in rule.guest_ids:
                prefer_zone_bonus[(gid, rule.zone)] += rule.weight * 3

    prev_assignments = request.previous_assignments or {}
    stability_weight = request.stability_weight

    # Track AddHint counts per unit for warm-start on re-solve
    for u_idx, u_guests in enumerate(units):
        prev_votes: dict[int, int] = defaultdict(int)
        for t_idx in allowed_tables[u_idx]:
            table = tables[t_idx]
            coeff = 0
            for g in u_guests:
                # Warm priority: seniors first, then children, then warm-priority adults
                if g.age_band == "senior":
                    coeff += 10 * table.warmth_score
                elif g.age_band == "child":
                    coeff += 7 * table.warmth_score
                elif g.warm_priority:
                    coeff += 4 * table.warmth_score

                # VIP placement
                if g.vip:
                    coeff += 3 * table.vip_score

                # Zone preference rules
                for zone in table.zones:
                    coeff += prefer_zone_bonus.get((g.id, zone), 0)

                # Stability term for late RSVP re-solves
                if prev_assignments.get(g.id) == table.id:
                    coeff += stability_weight
                    prev_votes[t_idx] += 1

            if coeff != 0:
                obj_terms.append(coeff * unit_vars[(u_idx, t_idx)])

        # Warm-start hint: if majority of unit's prior guests sat at one allowed table, hint it.
        if prev_votes:
            best_prev_t = max(prev_votes.items(), key=lambda item: item[1])[0]
            model.AddHint(unit_vars[(u_idx, best_prev_t)], 1)

    # Warm fairness term: ensure every family with warm-needing guests gets at least one warm table
    # before one family monopolizes all warm tables.
    warm_table_indices = [idx for idx, t in enumerate(tables) if t.is_warm]
    if warm_table_indices:
        family_warm_units: dict[str, set[int]] = defaultdict(set)
        for g in guests:
            if g.age_band in ("senior", "child") or g.warm_priority:
                family_warm_units[g.family_id].add(unit_of_guest[g.id])

        for fam_id, u_set in family_warm_units.items():
            warm_vars_for_fam = [
                unit_vars[(u_idx, t_idx)]
                for u_idx in u_set
                for t_idx in warm_table_indices
                if (u_idx, t_idx) in unit_vars
            ]
            if warm_vars_for_fam:
                fam_got_warm = model.NewBoolVar(f"fam_warm_{fam_id}")
                model.Add(fam_got_warm <= sum(warm_vars_for_fam))
                obj_terms.append(350 * fam_got_warm)

    # Soft rules: prefer_together (and soft must_together)
    for r_idx, rule in enumerate(rules):
        is_soft_together = rule.type == "prefer_together" or (rule.type == "must_together" and not rule.hard)
        if not is_soft_together or len(rule.guest_ids) < 2:
            continue
        bonus = rule.weight * 4
        for i in range(len(rule.guest_ids)):
            for j in range(i + 1, len(rule.guest_ids)):
                ga_id, gb_id = rule.guest_ids[i], rule.guest_ids[j]
                if ga_id not in unit_of_guest or gb_id not in unit_of_guest:
                    continue
                ua, ub = unit_of_guest[ga_id], unit_of_guest[gb_id]
                if ua == ub:
                    continue
                shared = set(allowed_tables[ua]).intersection(allowed_tables[ub])
                for t_idx in shared:
                    both = model.NewBoolVar(f"pref_{r_idx}_{i}_{j}_{t_idx}")
                    model.Add(both <= unit_vars[(ua, t_idx)])
                    model.Add(both <= unit_vars[(ub, t_idx)])
                    obj_terms.append(bonus * both)

    model.Maximize(sum(obj_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(request.time_limit_seconds)
    solver.parameters.num_search_workers = 4
    solver.parameters.random_seed = 42

    status = solver.Solve(model)
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        status_name = solver.StatusName(status)
        return SolveResult(
            feasible=False,
            assignments={},
            status=status_name,
            solve_time_ms=elapsed_ms,
            solver_engine="cpsat",
            reasons=[
                f"No feasible seating plan found within {request.time_limit_seconds}s ({status_name}). "
                "Try adding accessible/non-draughty capacity or relaxing hard separation rules."
            ],
        )

    assignments: dict[str, str] = {}
    for u_idx, u_guests in enumerate(units):
        chosen_t_idx = next(
            t_idx for t_idx in allowed_tables[u_idx] if solver.Value(unit_vars[(u_idx, t_idx)]) == 1
        )
        chosen_table_id = tables[chosen_t_idx].id
        for g in u_guests:
            assignments[g.id] = chosen_table_id

    moved_count = sum(
        1
        for gid, prev_tid in prev_assignments.items()
        if gid in assignments and assignments[gid] != prev_tid
    )

    return SolveResult(
        feasible=True,
        assignments=assignments,
        status=solver.StatusName(status),
        solve_time_ms=elapsed_ms,
        solver_engine="cpsat",
        objective_value=float(solver.ObjectiveValue()),
        moved_count=moved_count,
        stats={
            "num_guests": len(guests),
            "num_tables": len(tables),
            "num_units": len(units),
            "num_branches": solver.NumBranches(),
            "num_conflicts": solver.NumConflicts(),
            "wall_time_s": round(solver.WallTime(), 3),
        },
    )
