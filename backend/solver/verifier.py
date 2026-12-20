"""Independent hard-constraint verifier and soft-score / diff calculator.

Intentionally written independently of cpsat_model.py and precheck.py so that
verification acts as an external safety gate before any plan is persisted.
"""

from __future__ import annotations

from collections import defaultdict
import math

from .models import Guest, HallConfig, Rule, Table, VerificationReport


def _distance(t1: Table, t2: Table) -> float:
    return math.hypot(t1.x - t2.x, t1.y - t2.y)


def _guest_allowed_table(g: Guest, t: Table) -> bool:
    if g.wheelchair and "accessible" not in t.zones:
        return False
    if g.age_band in ("senior", "child") and "draughty" in t.zones:
        return False
    return True


def verify_plan(
    guests: list[Guest],
    tables: list[Table],
    rules: list[Rule],
    assignments: dict[str, str],
    hall: HallConfig,
    previous_assignments: dict[str, str] | None = None,
) -> VerificationReport:
    """
    Independently verify every hard constraint and score soft objectives.

    Hard checks:
    1. Every guest placed at exactly one valid table.
    2. Table capacities respected (wheelchair guest = 2 seat slots).
    3. Wheelchair users only at 'accessible' tables.
    4. Seniors and children never at 'draughty' tables.
    5. Hard 'must_separate' pairs never share a table and obey min floor distance.
    6. Households and hard 'must_together' groups share one table if a compatible
       table fits them; otherwise split without trivially mergeable fragments.
    """
    violations: list[str] = []
    guest_by_id = {g.id: g for g in guests}
    table_by_id = {t.id: t for t in tables}

    # 1. Exact assignment completeness
    missing_guests = [g.id for g in guests if g.id not in assignments]
    if missing_guests:
        violations.append(f"Unassigned guests: {', '.join(missing_guests[:5])}")

    extra_guests = [gid for gid in assignments if gid not in guest_by_id]
    if extra_guests:
        violations.append(f"Unknown guests in plan: {', '.join(extra_guests[:5])}")

    invalid_tables = [
        f"{gid}->{tid}" for gid, tid in assignments.items() if tid not in table_by_id
    ]
    if invalid_tables:
        violations.append(f"Assignments point to unknown tables: {', '.join(invalid_tables[:5])}")

    # 2, 3, 4. Capacity, wheelchair accessibility, and winter draught checks
    seats_used_by_table: dict[str, int] = defaultdict(int)
    guests_by_table: dict[str, list[Guest]] = defaultdict(list)

    for g in guests:
        tid = assignments.get(g.id)
        if not tid or tid not in table_by_id:
            continue
        t = table_by_id[tid]
        seats_used_by_table[tid] += 2 if g.wheelchair else 1
        guests_by_table[tid].append(g)

        if g.wheelchair and "accessible" not in t.zones:
            violations.append(f"Wheelchair guest {g.name} ({g.id}) placed at non-accessible table {t.id}.")
        if g.age_band in ("senior", "child") and "draughty" in t.zones:
            violations.append(
                f"{g.age_band.capitalize()} guest {g.name} ({g.id}) placed at draughty table {t.id}."
            )

    for t in tables:
        used = seats_used_by_table[t.id]
        if used > t.capacity:
            violations.append(f"Table {t.id} over capacity: {used}/{t.capacity} seat-slots used.")

    # 5. Hard must_separate & floor distance checks
    sep_pairs: set[tuple[str, str]] = set()
    for r in rules:
        if r.type == "must_separate" and r.hard and len(r.guest_ids) >= 2:
            for i in range(len(r.guest_ids)):
                for j in range(i + 1, len(r.guest_ids)):
                    ga, gb = r.guest_ids[i], r.guest_ids[j]
                    if ga not in assignments or gb not in assignments:
                        continue
                    ta = table_by_id.get(assignments[ga])
                    tb = table_by_id.get(assignments[gb])
                    if not ta or not tb:
                        continue
                    sep_pairs.add((min(ga, gb), max(ga, gb)))
                    if ta.id == tb.id:
                        violations.append(
                            f"Separated pair {guest_by_id[ga].name} and {guest_by_id[gb].name} "
                            f"share table {ta.id}."
                        )
                    elif _distance(ta, tb) < hall.min_separation_distance - 1e-6:
                        violations.append(
                            f"Separated pair {guest_by_id[ga].name} and {guest_by_id[gb].name} "
                            f"are only {_distance(ta, tb):.2f}m apart (min {hall.min_separation_distance}m)."
                        )

    # 6. Grouping check (explicit hard must_together + family households without intra-family separation)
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

    for r in rules:
        if r.type == "must_together" and r.hard and len(r.guest_ids) >= 2:
            valid = [gid for gid in r.guest_ids if gid in guest_by_id]
            for i in range(len(valid) - 1):
                union(valid[i], valid[i + 1])

    by_family: dict[str, list[str]] = defaultdict(list)
    for g in guests:
        by_family[g.family_id].append(g.id)
    for fam_members in by_family.values():
        for i in range(len(fam_members)):
            for j in range(i + 1, len(fam_members)):
                a, b = fam_members[i], fam_members[j]
                ra, rb = find(a), find(b)
                if ra == rb:
                    continue
                members_a = [gid for gid in guest_by_id if find(gid) == ra]
                members_b = [gid for gid in guest_by_id if find(gid) == rb]
                if not any((min(u, v), max(u, v)) in sep_pairs for u in members_a for v in members_b):
                    union(a, b)

    groups: dict[str, list[Guest]] = defaultdict(list)
    for g in guests:
        groups[find(g.id)].append(g)

    for grp in groups.values():
        if len(grp) <= 1:
            continue
        grp_seats = sum(2 if g.wheelchair else 1 for g in grp)
        fits_one_table = any(
            t.capacity >= grp_seats and all(_guest_allowed_table(g, t) for g in grp)
            for t in tables
        )
        used_tids = {assignments[g.id] for g in grp if g.id in assignments}
        if fits_one_table:
            if len(used_tids) > 1:
                names = ", ".join(g.name for g in grp[:3])
                violations.append(
                    f"Group ({names}...) fits on a single table ({grp_seats} seats) "
                    f"but was split across {sorted(used_tids)}."
                )
        elif len(used_tids) > 1:
            # Verify no two sub-clusters of this split group could trivially merge into an existing table used by it.
            sub_by_tid: dict[str, list[Guest]] = defaultdict(list)
            for g in grp:
                if g.id in assignments:
                    sub_by_tid[assignments[g.id]].append(g)
            tids_list = sorted(sub_by_tid.keys())
            for i in range(len(tids_list)):
                for j in range(i + 1, len(tids_list)):
                    ta = table_by_id[tids_list[i]]
                    tb = table_by_id[tids_list[j]]
                    sub_b = sub_by_tid[tb.id]
                    seats_b = sum(2 if g.wheelchair else 1 for g in sub_b)
                    if (
                        seats_used_by_table[ta.id] + seats_b <= ta.capacity
                        and all(_guest_allowed_table(g, ta) for g in sub_b)
                    ):
                        violations.append(
                            f"Split group could have merged fragment from {tb.id} into {ta.id}."
                        )

    # Soft metrics calculation
    warm_needing = [g for g in guests if g.age_band in ("senior", "child") or g.warm_priority]
    max_warmth = max((t.warmth_score for t in tables if not t.is_draughty), default=100) or 100
    if warm_needing:
        warm_earned = 0.0
        warm_ideal = 0.0
        for g in warm_needing:
            w = 3.0 if g.age_band == "senior" else (2.0 if g.age_band == "child" else 1.0)
            warm_ideal += w * max_warmth
            tid = assignments.get(g.id)
            if tid and tid in table_by_id:
                warm_earned += w * table_by_id[tid].warmth_score
        warm_priority_score = round(min(100.0, (warm_earned / warm_ideal) * 100.0), 1)
    else:
        warm_priority_score = 100.0

    # Soft rules + VIP + warm combined satisfaction percentage
    soft_earned = 0.0
    soft_possible = 0.0

    for rule in rules:
        if rule.type == "prefer_together" or (rule.type == "must_together" and not rule.hard):
            for i in range(len(rule.guest_ids)):
                for j in range(i + 1, len(rule.guest_ids)):
                    ga, gb = rule.guest_ids[i], rule.guest_ids[j]
                    if ga in assignments and gb in assignments:
                        soft_possible += rule.weight
                        if assignments[ga] == assignments[gb]:
                            soft_earned += rule.weight
        elif rule.type == "prefer_zone" and rule.zone:
            for gid in rule.guest_ids:
                if gid in assignments and assignments[gid] in table_by_id:
                    soft_possible += rule.weight
                    if rule.zone in table_by_id[assignments[gid]].zones:
                        soft_earned += rule.weight

    vips = [g for g in guests if g.vip]
    max_vip_score = max((t.vip_score for t in tables), default=100) or 100
    for g in vips:
        soft_possible += 50.0
        tid = assignments.get(g.id)
        if tid and tid in table_by_id:
            soft_earned += 50.0 * (table_by_id[tid].vip_score / max_vip_score)

    if soft_possible > 0:
        soft_rule_pct = (soft_earned / soft_possible) * 100.0
        soft_satisfaction_pct = round(0.6 * warm_priority_score + 0.4 * soft_rule_pct, 1)
    else:
        soft_satisfaction_pct = warm_priority_score

    # Diff vs previous assignments
    moved: list[dict[str, str]] = []
    if previous_assignments:
        for gid, prev_tid in sorted(previous_assignments.items()):
            new_tid = assignments.get(gid)
            if new_tid and new_tid != prev_tid:
                guest = guest_by_id.get(gid)
                moved.append(
                    {
                        "guest": gid,
                        "name": guest.name if guest else gid,
                        "from": prev_tid,
                        "to": new_tid,
                    }
                )

    return VerificationReport(
        valid=len(violations) == 0,
        hard_violations=len(violations),
        violations=violations,
        soft_satisfaction_pct=soft_satisfaction_pct,
        warm_priority_score=warm_priority_score,
        moved_count=len(moved),
        moved=moved,
    )
