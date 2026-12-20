"""Unit tests for the CP-SAT solver, independent verifier, prechecks, and heuristic fallback."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from seed_sample import generate_sample_wedding
from solver.cpsat_model import solve_with_cpsat
from solver.heuristic import solve_with_heuristic
from solver.models import Guest, HallConfig, Rule, SolveRequest, Table
from solver.precheck import run_prechecks
from solver.verifier import verify_plan


def _sample_tables() -> list[Table]:
    return [
        Table(id="T1", label="T1", capacity=8, x=2.0, y=2.0, zones=("warm", "accessible"), warmth_score=95, vip_score=90),
        Table(id="T2", label="T2", capacity=8, x=10.0, y=2.0, zones=("warm",), warmth_score=90, vip_score=85),
        Table(id="T3", label="T3", capacity=8, x=2.0, y=12.0, zones=("accessible",), warmth_score=55, vip_score=50),
        Table(id="T4", label="T4", capacity=8, x=14.0, y=12.0, zones=("draughty",), warmth_score=10, vip_score=20),
    ]


def test_capacity_and_wheelchair_clearance() -> None:
    """Wheelchair users consume 2 seats and can only sit at accessible tables."""
    tables = [
        Table(id="T_ACC", label="T_ACC", capacity=4, x=0.0, y=0.0, zones=("accessible",), warmth_score=80),
        Table(id="T_REG", label="T_REG", capacity=4, x=10.0, y=0.0, zones=(), warmth_score=50),
    ]
    guests = [
        Guest(id="g1", name="Elder WC", family_id="f1", age_band="senior", wheelchair=True),
        Guest(id="g2", name="Caregiver", family_id="f1", age_band="adult"),
        Guest(id="g3", name="Guest 3", family_id="f2", age_band="adult"),
        Guest(id="g4", name="Guest 4", family_id="f2", age_band="adult"),
    ]
    req = SolveRequest(guests=guests, tables=tables, hall=HallConfig(min_separation_distance=3.0))
    res = solve_with_cpsat(req)
    assert res.feasible
    assert res.assignments["g1"] == "T_ACC"
    assert res.assignments["g2"] == "T_ACC"  # same household, 2+1 = 3 <= 4
    report = verify_plan(guests, tables, [], res.assignments, req.hall)
    assert report.valid
    assert report.hard_violations == 0

    # Adding one more wheelchair user to f2 overflows accessible capacity (2+1+2 = 5 > 4)
    guests_overflow = guests + [
        Guest(id="g5", name="WC 2", family_id="f3", age_band="adult", wheelchair=True)
    ]
    reasons = run_prechecks(guests_overflow, tables, [], req.hall)
    assert any("accessible" in r.lower() for r in reasons)


def test_draught_protection_for_seniors_and_children() -> None:
    """Seniors and children are never placed at draughty tables."""
    tables = [
        Table(id="T_WARM", label="T_WARM", capacity=4, x=0.0, y=0.0, zones=("warm",), warmth_score=90),
        Table(id="T_DRAUGHT", label="T_DRAUGHT", capacity=4, x=10.0, y=0.0, zones=("draughty",), warmth_score=10),
    ]
    guests = [
        Guest(id="g1", name="Grandma", family_id="f1", age_band="senior"),
        Guest(id="g2", name="Kid", family_id="f1", age_band="child"),
        Guest(id="g3", name="Adult A", family_id="f2", age_band="adult"),
        Guest(id="g4", name="Adult B", family_id="f2", age_band="adult"),
    ]
    req = SolveRequest(guests=guests, tables=tables)
    res = solve_with_cpsat(req)
    assert res.feasible
    assert res.assignments["g1"] == "T_WARM"
    assert res.assignments["g2"] == "T_WARM"
    report = verify_plan(guests, tables, [], res.assignments, req.hall)
    assert report.hard_violations == 0


def test_must_separate_respects_floor_distance() -> None:
    """Separated guests cannot share a table or sit closer than min_separation_distance."""
    tables = [
        Table(id="T1", label="T1", capacity=4, x=0.0, y=0.0, zones=("warm",)),
        Table(id="T2", label="T2", capacity=4, x=2.0, y=0.0, zones=("warm",)),  # too close (< 5.0m)
        Table(id="T3", label="T3", capacity=4, x=10.0, y=0.0, zones=("warm",)),
    ]
    guests = [
        Guest(id="g1", name="Chacha", family_id="f1", age_band="adult"),
        Guest(id="g2", name="Mama", family_id="f2", age_band="adult"),
    ]
    rules = [Rule(id="r1", type="must_separate", guest_ids=("g1", "g2"), hard=True)]
    hall = HallConfig(min_separation_distance=5.0)
    res = solve_with_cpsat(SolveRequest(guests=guests, tables=tables, rules=rules, hall=hall))
    assert res.feasible
    t_map = {t.id: t for t in tables}
    t1, t2 = t_map[res.assignments["g1"]], t_map[res.assignments["g2"]]
    dist = ((t1.x - t2.x) ** 2 + (t1.y - t2.y) ** 2) ** 0.5
    assert dist >= 5.0
    assert verify_plan(guests, tables, rules, res.assignments, hall).hard_violations == 0


def test_large_group_splits_into_fewest_tables() -> None:
    """A 10-guest household on 8-seat tables splits across exactly 2 tables."""
    tables = _sample_tables()
    guests = [Guest(id=f"g{i}", name=f"Guest {i}", family_id="BIG_FAM", age_band="adult") for i in range(10)]
    res = solve_with_cpsat(SolveRequest(guests=guests, tables=tables))
    assert res.feasible
    used_tables = set(res.assignments.values())
    assert len(used_tables) == 2
    assert verify_plan(guests, tables, [], res.assignments, HallConfig()).hard_violations == 0


def test_verifier_catches_injected_violations() -> None:
    """Independent verifier detects capacity, wheelchair, draught, and separation violations."""
    tables = _sample_tables()
    guests = [
        Guest(id="g1", name="WC", family_id="f1", age_band="senior", wheelchair=True),
        Guest(id="g2", name="Rival", family_id="f2", age_band="adult"),
    ]
    rules = [Rule(id="r1", type="must_separate", guest_ids=("g1", "g2"), hard=True)]
    # Deliberately place senior wheelchair guest at draughty non-accessible T4 alongside rival
    bad_assignments = {"g1": "T4", "g2": "T4"}
    report = verify_plan(guests, tables, rules, bad_assignments, HallConfig())
    assert not report.valid
    assert report.hard_violations >= 3  # wheelchair non-accessible, senior draughty, must_separate


def test_400_guest_sample_initial_and_late_rsvp_stability() -> None:
    """
    400-guest sample solves under 30s with 0 hard violations, and late RSVP of 5
    re-solves under 15s moving <= 10 existing guests.
    """
    sample = generate_sample_wedding(total_guests=400, seed=2026)
    hall = HallConfig.from_dict(sample["hall"])
    tables = [Table.from_dict(t) for t in sample["tables"]]
    guests = [Guest.from_dict(g) for g in sample["guests"]]
    rules = [Rule.from_dict(r) for r in sample["rules"]]

    res1 = solve_with_cpsat(
        SolveRequest(guests=guests, tables=tables, rules=rules, hall=hall, time_limit_seconds=20.0)
    )
    assert res1.feasible, f"Initial solve failed: {res1.reasons}"
    assert res1.solve_time_ms < 30_000, f"Initial solve took {res1.solve_time_ms}ms"

    rep1 = verify_plan(guests, tables, rules, res1.assignments, hall)
    assert rep1.valid, f"Hard violations: {rep1.violations}"
    assert rep1.hard_violations == 0

    # Late RSVP family of 5 arrives
    late_guests = [Guest.from_dict(g) for g in sample["late_rsvp_sample"]["guests"]]
    all_guests = guests + late_guests

    res2 = solve_with_cpsat(
        SolveRequest(
            guests=all_guests,
            tables=tables,
            rules=rules,
            hall=hall,
            previous_assignments=res1.assignments,
            time_limit_seconds=15.0,
        )
    )
    assert res2.feasible, f"Late RSVP solve failed: {res2.reasons}"
    assert res2.solve_time_ms < 15_000, f"Re-solve took {res2.solve_time_ms}ms"

    rep2 = verify_plan(
        all_guests, tables, rules, res2.assignments, hall, previous_assignments=res1.assignments
    )
    assert rep2.valid, f"Hard violations on re-solve: {rep2.violations}"
    assert rep2.moved_count <= 10, f"Moved {rep2.moved_count} guests (target <= 10)"
    print(
        f"\n[400-GUEST BENCHMARK] init={res1.solve_time_ms}ms (warm={rep1.warm_priority_score}%, "
        f"soft={rep1.soft_satisfaction_pct}%), rsvp={res2.solve_time_ms}ms, moved={rep2.moved_count}"
    )


def test_heuristic_fallback_solves_basic_instance() -> None:
    """Pure-Python fallback heuristic returns a verified valid assignment."""
    tables = _sample_tables()
    guests = [
        Guest(id="g1", name="Dadi", family_id="f1", age_band="senior", wheelchair=True),
        Guest(id="g2", name="Dada", family_id="f1", age_band="senior"),
        Guest(id="g3", name="Chacha", family_id="f2", age_band="adult"),
        Guest(id="g4", name="Mama", family_id="f3", age_band="adult"),
    ]
    rules = [Rule(id="r1", type="must_separate", guest_ids=("g3", "g4"), hard=True)]
    hall = HallConfig(min_separation_distance=5.0)
    res = solve_with_heuristic(SolveRequest(guests=guests, tables=tables, rules=rules, hall=hall))
    assert res.feasible
    assert verify_plan(guests, tables, rules, res.assignments, hall).hard_violations == 0


def test_prechecks_report_human_readable_infeasibility() -> None:
    """Prechecks detect total seat shortfall, draught shortfall, and conflicting rules."""
    tables = [
        Table(id="T_D", label="T_D", capacity=2, x=0.0, y=0.0, zones=("draughty",)),
        Table(id="T_W", label="T_W", capacity=2, x=10.0, y=0.0, zones=("warm",)),
    ]
    guests = [
        Guest(id="g1", name="S1", family_id="f1", age_band="senior"),
        Guest(id="g2", name="S2", family_id="f1", age_band="senior"),
        Guest(id="g3", name="C1", family_id="f2", age_band="child"),
    ]
    reasons = run_prechecks(guests, tables, [], HallConfig())
    assert any("draughty" in r.lower() for r in reasons)

    conflict_rules = [
        Rule(id="rc1", type="must_together", guest_ids=("g1", "g3"), hard=True),
        Rule(id="rc2", type="must_separate", guest_ids=("g1", "g3"), hard=True),
    ]
    reasons_conflict = run_prechecks(guests[:2] + [guests[2]], tables + [Table(id="T_W2", label="T_W2", capacity=4, x=20.0, y=0.0, zones=("warm",))], conflict_rules, HallConfig())
    assert any("conflicting" in r.lower() for r in reasons_conflict)

