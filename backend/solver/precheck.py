"""Pre-solve feasibility checks and helper functions for group/constraint analysis."""

from __future__ import annotations

from collections import defaultdict
import math

from .models import Guest, HallConfig, Rule, Table


def table_distance(t1: Table, t2: Table) -> float:
    """Euclidean distance between two tables on the hall floor."""
    return math.hypot(t1.x - t2.x, t1.y - t2.y)


def is_guest_compatible_with_table(guest: Guest, table: Table) -> bool:
    """Return True if a single guest satisfies unary table zone constraints."""
    if guest.wheelchair and not table.is_accessible:
        return False
    if guest.no_draught and table.is_draughty:
        return False
    return True


def build_together_groups(
    guests: list[Guest],
    rules: list[Rule],
) -> tuple[list[list[Guest]], list[str]]:
    """
    Build connected groups that should share a table (household family_id + hard must_together).

    Returns (groups, conflict_reasons). If a hard must_together rule explicitly conflicts
    with a must_separate rule, returns a descriptive conflict reason.
    """
    by_id = {g.id: g for g in guests}
    parent = {g.id: g.id for g in guests}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    # Collect hard separation pairs first to detect conflicts and avoid merging separated family members.
    hard_separate_pairs: set[tuple[str, str]] = set()
    for r in rules:
        if r.type == "must_separate" and r.hard and len(r.guest_ids) >= 2:
            for i in range(len(r.guest_ids)):
                for j in range(i + 1, len(r.guest_ids)):
                    a, b = r.guest_ids[i], r.guest_ids[j]
                    if a in by_id and b in by_id:
                        hard_separate_pairs.add((min(a, b), max(a, b)))

    conflicts: list[str] = []

    # 1. Explicit hard must_together rules
    for r in rules:
        if r.type == "must_together" and r.hard and len(r.guest_ids) >= 2:
            valid_ids = [gid for gid in r.guest_ids if gid in by_id]
            for i in range(len(valid_ids) - 1):
                union(valid_ids[i], valid_ids[i + 1])

    # Check if any explicit must_together closure directly violates a hard must_separate pair.
    explicit_components: dict[str, list[str]] = defaultdict(list)
    for gid in by_id:
        explicit_components[find(gid)].append(gid)
    for a, b in hard_separate_pairs:
        if find(a) == find(b):
            conflicts.append(
                f"Conflicting rules: {by_id[a].name} ({a}) and {by_id[b].name} ({b}) "
                f"are constrained to be both together and separated."
            )

    # 2. Merge household family groups unless a separation pair exists inside that family.
    families: dict[str, list[str]] = defaultdict(list)
    for g in guests:
        families[g.family_id].append(g.id)

    for _fam_id, members in families.items():
        if len(members) <= 1:
            continue
        # Union each member with the first compatible member in the family that doesn't violate separation.
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                ra, rb = find(a), find(b)
                if ra == rb:
                    continue
                # Check if any pair across ra and rb has a hard separation constraint.
                members_ra = [gid for gid in by_id if find(gid) == ra]
                members_rb = [gid for gid in by_id if find(gid) == rb]
                blocked = any(
                    (min(u, v), max(u, v)) in hard_separate_pairs
                    for u in members_ra
                    for v in members_rb
                )
                if not blocked:
                    union(a, b)

    grouped: dict[str, list[Guest]] = defaultdict(list)
    for g in guests:
        grouped[find(g.id)].append(g)

    # Sort deterministically by first guest id for reproducible solving.
    groups = sorted(grouped.values(), key=lambda grp: min(m.id for m in grp))
    return groups, conflicts


def run_prechecks(
    guests: list[Guest],
    tables: list[Table],
    rules: list[Rule],
    hall: HallConfig,
) -> list[str]:
    """
    Run fast deterministic feasibility checks before invoking CP-SAT.

    Returns a list of plain-language infeasibility reasons (empty if prechecks pass).
    """
    reasons: list[str] = []

    if not guests:
        return ["No guests provided. Import a guest list or load the sample wedding first."]
    if not tables:
        return ["No tables configured in the hall layout."]

    guest_ids = [g.id for g in guests]
    if len(guest_ids) != len(set(guest_ids)):
        reasons.append("Duplicate guest IDs found in guest list.")

    table_ids = [t.id for t in tables]
    if len(table_ids) != len(set(table_ids)):
        reasons.append("Duplicate table IDs found in hall layout.")

    guest_map = {g.id: g for g in guests}

    # Check rule references
    for r in rules:
        missing = [gid for gid in r.guest_ids if gid not in guest_map]
        if missing:
            reasons.append(f"Rule '{r.id}' references unknown guest IDs: {', '.join(missing)}.")

    # Total capacity vs effective seat demand (wheelchair = 2 seats)
    total_cap = sum(t.capacity for t in tables)
    total_needed = sum(g.seat_cost for g in guests)
    if total_needed > total_cap:
        shortfall = total_needed - total_cap
        reasons.append(
            f"Need {shortfall} more total seats ({total_needed} seat-slots needed "
            f"with wheelchair clearance, {total_cap} available)."
        )

    # Rule conflicts and grouping analysis (must run before capacity breakdown so household constraints apply)
    groups, conflicts = build_together_groups(guests, rules)
    reasons.extend(conflicts)

    # Compute effective seat demands accounting for household/must_together groups that fit on one table
    wc_group_needed = 0
    wc_nondraught_group_needed = 0
    nondraught_group_needed = 0
    restricted_union_needed = 0

    for grp in groups:
        grp_seats = sum(g.seat_cost for g in grp)
        fits_one = any(
            t.capacity >= grp_seats and all(is_guest_compatible_with_table(g, t) for g in grp)
            for t in tables
        )
        if fits_one:
            has_wc = any(g.wheelchair for g in grp)
            has_nd = any(g.no_draught for g in grp)
            if has_wc:
                wc_group_needed += grp_seats
            if has_wc and has_nd:
                wc_nondraught_group_needed += grp_seats
            if has_nd:
                nondraught_group_needed += grp_seats
            if has_wc or has_nd:
                restricted_union_needed += grp_seats
        else:
            wc_group_needed += sum(g.seat_cost for g in grp if g.wheelchair)
            wc_nondraught_group_needed += sum(g.seat_cost for g in grp if g.wheelchair and g.no_draught)
            nondraught_group_needed += sum(g.seat_cost for g in grp if g.no_draught)
            restricted_union_needed += sum(g.seat_cost for g in grp if g.wheelchair or g.no_draught)

    # Accessible table capacity check
    accessible_tables = [t for t in tables if t.is_accessible]
    accessible_cap = sum(t.capacity for t in accessible_tables)
    wheelchair_guests = [g for g in guests if g.wheelchair]
    if wc_group_needed > accessible_cap:
        shortfall = wc_group_needed - accessible_cap
        reasons.append(
            f"Need {shortfall} more seats at accessible tables "
            f"({wc_group_needed} needed including households with {len(wheelchair_guests)} wheelchair guest(s), "
            f"{accessible_cap} available)."
        )

    # Accessible AND non-draughty check for wheelchair seniors/children
    accessible_nondraught_cap = sum(t.capacity for t in accessible_tables if not t.is_draughty)
    if wc_nondraught_group_needed > accessible_nondraught_cap:
        shortfall = wc_nondraught_group_needed - accessible_nondraught_cap
        reasons.append(
            f"Need {shortfall} more seats at accessible, non-draughty tables for elderly/child wheelchair guests."
        )

    # Non-draughty capacity check for seniors and children
    nondraught_tables = [t for t in tables if not t.is_draughty]
    nondraught_cap = sum(t.capacity for t in nondraught_tables)
    if nondraught_group_needed > nondraught_cap:
        shortfall = nondraught_group_needed - nondraught_cap
        reasons.append(
            f"Need {shortfall} more seats away from draughty tables "
            f"({nondraught_group_needed} needed for seniors, children, and their households, {nondraught_cap} available)."
        )

    # Joint union check: restricted groups can only sit in (accessible U non_draughty)
    union_cap = sum(t.capacity for t in tables if t.is_accessible or not t.is_draughty)
    if restricted_union_needed > union_cap:
        shortfall = restricted_union_needed - union_cap
        reasons.append(
            f"Need {shortfall} more accessible or non-draughty seats for guests with mobility/warmth restrictions."
        )

    # Unary table check per guest
    for g in guests:
        compat = [t for t in tables if is_guest_compatible_with_table(g, t) and t.capacity >= g.seat_cost]
        if not compat:
            reasons.append(
                f"No single table satisfies zone and seat-clearance requirements for guest '{g.name}' ({g.id})."
            )
            break

    for r in rules:
        if r.type == "must_separate" and r.hard and len(r.guest_ids) >= 2:
            for i in range(len(r.guest_ids)):
                for j in range(i + 1, len(r.guest_ids)):
                    ga = guest_map.get(r.guest_ids[i])
                    gb = guest_map.get(r.guest_ids[j])
                    if not ga or not gb:
                        continue
                    compat_a = [t for t in tables if is_guest_compatible_with_table(ga, t)]
                    compat_b = [t for t in tables if is_guest_compatible_with_table(gb, t)]
                    possible_pair = any(
                        ta.id != tb.id and table_distance(ta, tb) >= hall.min_separation_distance
                        for ta in compat_a
                        for tb in compat_b
                    )
                    if not possible_pair:
                        reasons.append(
                            f"Cannot keep {ga.name} and {gb.name} at least "
                            f"{hall.min_separation_distance}m apart given their zone restrictions."
                        )

    return reasons
