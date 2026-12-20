"""Deterministic 400-guest winter wedding generator for Shaadi Seating Solver."""

from __future__ import annotations

import json
from pathlib import Path
import random
from typing import Any


FIRST_NAMES_F = [
    "Aarohi", "Ananya", "Bhavna", "Chitra", "Deepika", "Divya", "Gauri", "Ishita",
    "Jaya", "Kavita", "Kiran", "Lakshmi", "Meera", "Nandini", "Neha", "Pallavi",
    "Pooja", "Priya", "Radha", "Rekha", "Ritu", "Roshni", "Sangeeta", "Shalini",
    "Shruti", "Sneha", "Sunita", "Swati", "Tanvi", "Usha", "Vandana", "Vidya",
]
FIRST_NAMES_M = [
    "Aarav", "Aditya", "Ajay", "Alok", "Amit", "Anil", "Arjun", "Ashok",
    "Deepak", "Dev", "Gaurav", "Harish", "Karan", "Kartik", "Manish", "Mohan",
    "Nikhil", "Nitin", "Prakash", "Pranav", "Rahul", "Rajesh", "Rakesh", "Rohan",
    "Rohit", "Sanjay", "Siddharth", "Sumanth", "Vikram", "Vinod", "Vivek", "Yash",
]
LAST_NAMES = [
    "Sharma", "Verma", "Kapoor", "Malhotra", "Gupta", "Singhania", "Agarwal", "Mehta",
    "Joshi", "Kulkarni", "Nair", "Iyer", "Bhatia", "Khanna", "Chopra", "Chauhan",
    "Desai", "Patel", "Rao", "Reddy", "Bose", "Sen", "Tiwari", "Pandey",
]


def build_hall_layout() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Create a 53-table (424 seats) winter banquet hall with warm, draughty, and accessible zones."""
    hall = {
        "name": "Royal Bagh Winter Mandap",
        "width": 28.0,
        "height": 18.0,
        "min_separation_distance": 5.5,
        "stage": {"x": 14.0, "y": 1.6, "label": "Mandap & Stage"},
        "heaters": [
            {"id": "H1", "x": 6.2, "y": 4.2, "label": "Heater West"},
            {"id": "H2", "x": 14.0, "y": 4.2, "label": "Heater Center"},
            {"id": "H3", "x": 21.8, "y": 4.2, "label": "Heater East"},
        ],
        "doors": [
            {"id": "D1", "x": 1.2, "y": 15.2, "label": "Garden Entrance (Draught)"},
            {"id": "D2", "x": 26.8, "y": 15.2, "label": "Lawn Exit (Draught)"},
            {"id": "D3", "x": 26.8, "y": 9.2, "label": "Service Door (Draught)"},
        ],
    }

    tables: list[dict[str, Any]] = []
    # Grid of tables across 6 rows x 9 cols (leaving central wheelchair aisle at x=10.5 and x=17.5, skipping stage space)
    xs = [3.0, 6.0, 9.0, 12.2, 14.0, 15.8, 19.0, 22.0, 25.0]
    ys = [4.8, 7.2, 9.6, 12.0, 14.4, 16.4]

    t_num = 1
    for r_idx, y in enumerate(ys):
        for c_idx, x in enumerate(xs):
            # Leave front-center open right in front of the stage at r_idx == 0, c_idx == 4
            if r_idx == 0 and c_idx == 4:
                continue
            tid = f"T{t_num:02d}"
            zones: list[str] = []

            # Warm zone: rows 0 and 1 near heaters (y <= 7.5), except far outer corners
            if r_idx in (0, 1) and 1 <= c_idx <= 7:
                zones.append("warm")
            if r_idx == 0 and 2 <= c_idx <= 6:
                zones.append("vip")

            # Draughty zone: perimeter tables near garden doors / service doors (back row or right edge near doors)
            is_near_back_doors = r_idx == 5 and (c_idx <= 2 or c_idx >= 6)
            is_near_side_door = r_idx in (2, 3, 4) and c_idx == 8
            if is_near_back_doors or is_near_side_door:
                zones.append("draughty")

            # Accessible aisle tables: wide central aisle columns (c_idx in {2, 3, 5, 6}) away from draughts
            if c_idx in (2, 6) and not ("draughty" in zones) and r_idx in (0, 1, 2, 3, 4):
                zones.append("accessible")

            # Compute warmth & VIP scores from physical proximity to heaters & stage
            min_heater_dist = min(
                ((x - h["x"]) ** 2 + (y - h["y"]) ** 2) ** 0.5 for h in hall["heaters"]
            )
            min_door_dist = min(
                ((x - d["x"]) ** 2 + (y - d["y"]) ** 2) ** 0.5 for d in hall["doors"]
            )
            warmth_score = int(max(8, min(98, 95 - min_heater_dist * 6.0 + min(15, min_door_dist * 1.4))))
            if "draughty" in zones:
                warmth_score = min(warmth_score, 18)
            elif "warm" in zones:
                warmth_score = max(warmth_score, 82)

            stage_dist = ((x - hall["stage"]["x"]) ** 2 + (y - hall["stage"]["y"]) ** 2) ** 0.5
            vip_score = int(max(15, min(98, 100 - stage_dist * 5.0)))

            tables.append(
                {
                    "id": tid,
                    "label": tid,
                    "capacity": 8,
                    "x": round(x, 2),
                    "y": round(y, 2),
                    "zones": zones,
                    "warmth_score": warmth_score,
                    "vip_score": vip_score,
                }
            )
            t_num += 1

    return hall, tables


def generate_sample_wedding(total_guests: int = 400, seed: int = 2026) -> dict[str, Any]:
    """Generate a reproducible 400-guest winter wedding dataset with realistic constraints."""
    rng = random.Random(seed)
    hall, tables = build_hall_layout()

    guests: list[dict[str, Any]] = []

    # Named hero guests for immediate recognition in UI and demo script
    hero_guests = [
        {"id": "g001", "name": "Dadi Savitri Devi", "family_id": "FAM001", "age_band": "senior", "wheelchair": False, "warm_priority": True, "vip": True, "side": "groom"},
        {"id": "g002", "name": "Dada Harishankar", "family_id": "FAM001", "age_band": "senior", "wheelchair": False, "warm_priority": True, "vip": True, "side": "groom"},
        {"id": "g003", "name": "Chacha Mahendra Singh", "family_id": "FAM002", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": True, "side": "groom"},
        {"id": "g004", "name": "Chachi Sunita Singh", "family_id": "FAM002", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": True, "side": "groom"},
        {"id": "g005", "name": "Mama Suresh Kapoor", "family_id": "FAM003", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": True, "side": "bride"},
        {"id": "g006", "name": "Mami Kavita Kapoor", "family_id": "FAM003", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": True, "side": "bride"},
        {"id": "g007", "name": "Nana Raghavendra Rao", "family_id": "FAM004", "age_band": "senior", "wheelchair": True, "warm_priority": True, "vip": True, "side": "bride"},
        {"id": "g008", "name": "Nani Lakshmi Rao", "family_id": "FAM004", "age_band": "senior", "wheelchair": False, "warm_priority": True, "vip": True, "side": "bride"},
        {"id": "g009", "name": "Bua Kamla Verma", "family_id": "FAM005", "age_band": "senior", "wheelchair": True, "warm_priority": True, "vip": False, "side": "groom"},
        {"id": "g010", "name": "Fufa Mohan Verma", "family_id": "FAM005", "age_band": "senior", "wheelchair": False, "warm_priority": True, "vip": False, "side": "groom"},
        {"id": "g011", "name": "Rohan Sharma", "family_id": "FAM006", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": False, "side": "groom"},
        {"id": "g012", "name": "Vikram Malhotra", "family_id": "FAM007", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": False, "side": "bride"},
    ]
    guests.extend(hero_guests)

    fam_counter = 8
    g_counter = len(guests) + 1
    wheelchair_count = sum(1 for g in guests if g["wheelchair"])

    while len(guests) < total_guests:
        remaining = total_guests - len(guests)
        fam_size = min(remaining, rng.choices([2, 3, 4, 5, 6], weights=[20, 30, 30, 15, 5])[0])
        fam_id = f"FAM{fam_counter:03d}"
        last_name = rng.choice(LAST_NAMES)
        side = rng.choice(["bride", "groom"])
        is_vip_fam = fam_counter <= 14

        for member_idx in range(fam_size):
            # Realistic age distribution (~12% senior, ~11% child, ~77% adult)
            r = rng.random()
            if r < 0.11:
                age_band = "senior"
            elif r < 0.22:
                age_band = "child"
            else:
                age_band = "adult"

            # Keep total wheelchair users around 10 so accessible capacity remains realistic + leaves room for late RSVP
            wheelchair = False
            if wheelchair_count < 10 and member_idx == 0 and age_band == "senior" and rng.random() < 0.35:
                wheelchair = True
                wheelchair_count += 1

            is_female = rng.random() < 0.5
            first_name = rng.choice(FIRST_NAMES_F if is_female else FIRST_NAMES_M)
            warm_priority = (age_band in ("senior", "child")) or (rng.random() < 0.08)

            guests.append(
                {
                    "id": f"g{g_counter:03d}",
                    "name": f"{first_name} {last_name}",
                    "family_id": fam_id,
                    "age_band": age_band,
                    "wheelchair": wheelchair,
                    "warm_priority": warm_priority,
                    "vip": is_vip_fam and member_idx < 2,
                    "side": side,
                }
            )
            g_counter += 1

        fam_counter += 1

    rules = [
        {
            "id": "R001",
            "type": "must_separate",
            "guest_ids": ["g003", "g005"],
            "hard": True,
            "weight": 100,
            "description": "Keep Chacha Mahendra Singh and Mama Suresh Kapoor separated across the hall",
        },
        {
            "id": "R002",
            "type": "must_separate",
            "guest_ids": ["g013", "g025"],
            "hard": True,
            "weight": 100,
            "description": "Keep rival business cousins at separate ends of the hall",
        },
        {
            "id": "R003",
            "type": "must_together",
            "guest_ids": ["g011", "g012"],
            "hard": True,
            "weight": 90,
            "description": "College friends Rohan Sharma and Vikram Malhotra sit together",
        },
        {
            "id": "R004",
            "type": "prefer_zone",
            "guest_ids": ["g001", "g002", "g007", "g008"],
            "hard": False,
            "weight": 80,
            "zone": "warm",
            "description": "Keep grandparents near the central heaters",
        },
        {
            "id": "R005",
            "type": "prefer_together",
            "guest_ids": ["g001", "g007"],
            "hard": False,
            "weight": 60,
            "description": "Prefer both sets of grandparents at adjacent or same warm tables",
        },
    ]

    late_rsvp_sample_family = {
        "family_name": "Late RSVP: Mehta Family (5 guests)",
        "family_id": "FAM_LATE_01",
        "guests": [
            {"id": "g401", "name": "Dada Prem Mehta", "family_id": "FAM_LATE_01", "age_band": "senior", "wheelchair": True, "warm_priority": True, "vip": False, "side": "bride"},
            {"id": "g402", "name": "Dadi Sudha Mehta", "family_id": "FAM_LATE_01", "age_band": "senior", "wheelchair": False, "warm_priority": True, "vip": False, "side": "bride"},
            {"id": "g403", "name": "Rajiv Mehta", "family_id": "FAM_LATE_01", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": False, "side": "bride"},
            {"id": "g404", "name": "Pooja Mehta", "family_id": "FAM_LATE_01", "age_band": "adult", "wheelchair": False, "warm_priority": False, "vip": False, "side": "bride"},
            {"id": "g405", "name": "Aryan Mehta", "family_id": "FAM_LATE_01", "age_band": "child", "wheelchair": False, "warm_priority": True, "vip": False, "side": "bride"},
        ],
    }

    return {
        "name": "Sharma-Kapoor Winter Wedding (400 Guests)",
        "hall": hall,
        "tables": tables,
        "guests": guests,
        "rules": rules,
        "late_rsvp_sample": late_rsvp_sample_family,
    }


def main() -> None:
    sample = generate_sample_wedding()
    out_dir = Path(__file__).resolve().parent.parent / "frontend" / "src" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "sampleWedding.json"
    out_path.write_text(json.dumps(sample, indent=2), encoding="utf-8")
    print(
        f"Generated {len(sample['guests'])} guests across {len(sample['tables'])} tables "
        f"({sum(t['capacity'] for t in sample['tables'])} seats) -> {out_path}"
    )


if __name__ == "__main__":
    main()
