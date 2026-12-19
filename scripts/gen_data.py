"""Deterministic synthetic data generator for Shaadi Seating Solver demos.

Generates:
  - data/demo_baseline.json    (both heaters enabled; feasible, scarce warm zone)
  - data/demo_heater_off.json  (identical guests & tables, ONLY H1/H2 disabled;
                                strictly infeasible on elder draughty rule)

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import sys
from typing import Any

# Allow running directly as `python scripts/gen_data.py` from repo root.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.models import (
    Fixture,
    Guest,
    Table,
    Venue,
    validate_guest_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import compute_table_warmth

# Diverse Indian wedding name pools (distinct first names paired with regional surnames).
MALE_FIRST_NAMES: tuple[str, ...] = (
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Reyansh", "Kabir", "Rohan",
    "Karthik", "Siddharth", "Vikram", "Nikhil", "Pranav", "Varun", "Kunal", "Rajesh",
    "Sunil", "Anil", "Manoj", "Deepak", "Sandeep", "Amit", "Sumit", "Rahul",
    "Gaurav", "Harsh", "Yash", "Dev", "Rishi", "Tarun", "Ashish", "Pankaj",
    "Sanjay", "Vijay", "Ajay", "Mohit", "Rohit", "Saurabh", "Ankit", "Abhishek",
    "Vishal", "Karan", "Akash", "Mayank", "Naveen", "Prakash", "Ramesh", "Suresh",
    "Mahesh", "Dinesh", "Ganesh", "Girish", "Harish", "Satish", "Naresh", "Mukesh",
    "Yogesh", "Kamlesh", "Nitin", "Sachin", "Chetan", "Kishore", "Mohan", "Sohan",
    "Shyam", "Gopal", "Krishna", "Arvind", "Ravi", "Shankar", "Madhav", "Raghav",
    "Dhruv", "Ishaan", "Aryan", "Keshav", "Lakshay", "Naman", "Om", "Parth",
    "Sameer", "Shubham", "Tushar", "Uday", "Vikas", "Vivek", "Alok", "Anup",
    "Bhavin", "Chirag", "Darshan", "Eshan", "Hemant", "Jatin", "Kiran", "Lalit",
    "Milind", "Neeraj", "Piyush", "Rajat", "Subodh", "Tejas", "Venkat", "Srinivas",
    "Pradeep", "Sudhir", "Balaji", "Murali", "Shashi", "Dilip", "Jagdish", "Prem",
)

FEMALE_FIRST_NAMES: tuple[str, ...] = (
    "Aadhya", "Diya", "Ananya", "Saanvi", "Pari", "Myra", "Aarohi", "Riya",
    "Priya", "Neha", "Pooja", "Kavya", "Shruti", "Meera", "Divya", "Sneha",
    "Swati", "Nidhi", "Anjali", "Komal", "Rekha", "Sunita", "Anita", "Kavita",
    "Savita", "Mamta", "Geeta", "Seema", "Meena", "Veena", "Usha", "Asha",
    "Lata", "Sudha", "Radha", "Sita", "Kamla", "Sarla", "Shobha", "Pushpa",
    "Vandana", "Archana", "Bhavna", "Deepa", "Hema", "Jyoti", "Kiran", "Madhu",
    "Nandini", "Pallavi", "Rashmi", "Ritu", "Sadhna", "Sangeeta", "Shilpa", "Sonal",
    "Suman", "Varsha", "Vidya", "Aarti", "Aditi", "Akshara", "Alka", "Aparna",
    "Arpita", "Chitra", "Damini", "Esha", "Gargi", "Harini", "Ishita", "Jhanvi",
    "Kalpana", "Kritika", "Lavanya", "Malini", "Manisha", "Maya", "Naina", "Namrata",
    "Nikita", "Nisha", "Padma", "Payal", "Pragya", "Preeti", "Priyanka", "Rachna",
    "Ragini", "Ramaa", "Rani", "Revathi", "Roshni", "Rupa", "Sakshi", "Sanika",
    "Shalini", "Sharda", "Shweta", "Simran", "Smriti", "Sonali", "Sujata", "Supriya",
    "Tanvi", "Tripti", "Uma", "Vaishali", "Vasudha", "Yamini", "Zoya", "Indira",
)

CHILD_FIRST_NAMES: tuple[str, ...] = (
    "Aarv", "Advait", "Aarna", "Amaira", "Anvi", "Atharv", "Avni", "Ayaan",
    "Ira", "Kashvi", "Kiara", "Krish", "Mahira", "Misha", "Neev", "Pihu",
    "Prisha", "Reet", "Reyansh", "Rudra", "Samaira", "Shaurya", "Shanaya", "Siya",
    "Tara", "Vanya", "Ved", "Viaan", "Yuvraj", "Zara",
)

SURNAMES: tuple[str, ...] = (
    "Sharma", "Verma", "Gupta", "Patel", "Mehta", "Iyer", "Nair", "Reddy",
    "Rao", "Kulkarni", "Joshi", "Deshmukh", "Banerjee", "Mukherjee", "Chatterjee",
    "Kapoor", "Malhotra", "Khanna", "Singh", "Kaur", "Gill", "Agarwal", "Jain",
    "Shah", "Desai", "Bhat", "Menon", "Pillai", "Krishnan", "Subramanian",
    "Bose", "Sen", "Dutta", "Choudhary", "Yadav", "Mishra", "Tiwari", "Dubey",
    "Saxena", "Rastogi", "Bansal", "Mittal", "Goyal", "Singhal", "Tandon", "Sethi",
    "Arora", "Bhatia", "Chopra", "Bedi", "Kohli", "Walia", "Suri", "Bakshi",
    "Pandey", "Shukla", "Tripathi", "Srivastava", "Mathur", "Nigam", "Bhargava",
    "Purohit", "Vyas", "Trivedi", "Parekh", "Modi", "Gokhale", "Apte", "Patwardhan",
    "Sawant", "Jadhav", "Ghosh", "Das", "Mitra", "Roy", "Biswas", "Saha",
    "Varma", "Murthy", "Sastry", "Hegde", "Kamath", "Pai", "Shetty", "Shenoy",
    "Chauhan", "Rathore", "Shekhawat", "Sisodia", "Solanki", "Parmar", "Khatri",
    "Dhillon", "Sandhu", "Grewal", "Bajaj", "Luthra", "Nanda", "Oberoi", "Talwar",
)

FRIEND_GROUPS: tuple[str, ...] = (
    "college_friends",
    "bride_office",
    "groom_office",
    "delhi_club",
    "childhood_gang",
    "sangeet_squad",
    "neighborhood_circle",
    "gym_crew",
)

TABLE_XS: tuple[float, ...] = (2.0, 5.5, 9.0, 15.0, 18.5, 22.0)
TABLE_YS: tuple[float, ...] = (2.0, 4.3, 6.6, 8.9, 11.2, 13.5, 15.8)


def build_base_fixtures(heaters_enabled: bool) -> list[Fixture]:
    """Build the 7 venue fixtures (2 heaters, 2 doors, 3 windows).

    Weights are tuned with DEFAULT_CONFIG (warm >= 0.45, draughty <= -0.25) so:
      - baseline: 4 warm tables (40 seats), 19 neutral tables (190 seats),
                  230 non-draughty seats, 19 draughty tables (190 seats),
                  all 6 accessible tables non-draughty (2 warm, 4 neutral).
      - heater_off: 0 non-draughty tables (0 seats), max warmth -0.301 <= -0.25.
    """
    return [
        Fixture(
            id="H1",
            type="heater",
            x=9.0,
            y=7.75,
            weight=8.0,
            enabled=heaters_enabled,
            label="West Aisle Patio Heater",
        ),
        Fixture(
            id="H2",
            type="heater",
            x=15.0,
            y=10.05,
            weight=8.0,
            enabled=heaters_enabled,
            label="East Aisle Patio Heater",
        ),
        Fixture(
            id="D1",
            type="door",
            x=12.0,
            y=0.0,
            weight=10.0,
            enabled=True,
            label="Main Entrance Door",
        ),
        Fixture(
            id="D2",
            type="door",
            x=12.0,
            y=18.0,
            weight=10.0,
            enabled=True,
            label="Garden Courtyard Door",
        ),
        Fixture(
            id="W1",
            type="window",
            x=0.0,
            y=5.0,
            weight=8.0,
            enabled=True,
            label="West North Window",
        ),
        Fixture(
            id="W2",
            type="window",
            x=0.0,
            y=13.0,
            weight=8.0,
            enabled=True,
            label="West South Window",
        ),
        Fixture(
            id="W3",
            type="window",
            x=24.0,
            y=9.0,
            weight=8.0,
            enabled=True,
            label="East Lawn Window",
        ),
    ]


def build_venue(heaters_enabled: bool) -> Venue:
    """Create the 24m x 18m banquet hall with central accessible aisle."""
    return Venue(
        name="Winter Shaadi Pavilion",
        width_m=24.0,
        height_m=18.0,
        aisle_x_min=10.5,
        aisle_x_max=13.5,
        fixtures=build_base_fixtures(heaters_enabled=heaters_enabled),
    )


def build_tables(venue: Venue, config: SolverConfig = DEFAULT_CONFIG) -> list[Table]:
    """Create 40 main tables + 2 reserve tables (42 x 10 = 420 seats)."""
    raw_tables: list[Table] = []
    idx = 1
    for row, y in enumerate(TABLE_YS):
        for x in TABLE_XS:
            tid = f"T{idx:02d}"
            near_aisle = x in (9.0, 15.0)
            accessible = near_aisle and row in (1, 3, 5)
            label = f"{tid} (Reserve)" if idx in (41, 42) else tid
            raw_tables.append(
                Table(
                    id=tid,
                    x=x,
                    y=y,
                    capacity=10,
                    accessible=accessible,
                    near_aisle=near_aisle,
                    label=label,
                )
            )
            idx += 1
    return compute_table_warmth(raw_tables, venue, config)


class _NameBank:
    """Ensures unique, culturally diverse Indian full names."""

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng
        self._used: set[str] = set()
        self._pools: dict[str, list[str]] = {
            "male": list(MALE_FIRST_NAMES),
            "female": list(FEMALE_FIRST_NAMES),
            "child": list(CHILD_FIRST_NAMES),
        }
        for pool in self._pools.values():
            self._rng.shuffle(pool)
        self._cursors: dict[str, int] = {"male": 0, "female": 0, "child": 0}

    def pick(self, surname: str, kind: str) -> str:
        pool = self._pools[kind]
        start = self._cursors[kind]
        for offset in range(len(pool)):
            idx = (start + offset) % len(pool)
            full = f"{pool[idx]} {surname}"
            if full not in self._used:
                self._used.add(full)
                self._cursors[kind] = (idx + 1) % len(pool)
                return full
        # Fallback with shuffled combination if a surname repeats heavily.
        for _ in range(200):
            first = self._rng.choice(pool)
            full = f"{first} {surname}"
            if full not in self._used:
                self._used.add(full)
                return full
        raise RuntimeError(f"Exhausted unique names for surname {surname!r}")


def _allocate_family_sizes(
    rng: random.Random,
    num_families: int,
    total_guests: int,
    min_sizes: list[int],
) -> list[int]:
    """Allocate integer family sizes summing to total_guests (each in [min_size, 6])."""
    sizes = list(min_sizes)
    remaining = total_guests - sum(sizes)
    if remaining < 0:
        raise ValueError("Minimum family sizes exceed total_guests")

    eligible = [i for i in range(num_families) if sizes[i] < 6]
    while remaining > 0:
        idx = rng.choice(eligible)
        sizes[idx] += 1
        remaining -= 1
        if sizes[idx] >= 6:
            eligible.remove(idx)
    return sizes


def generate_guests_and_late_rsvp(
    seed: int,
    config: SolverConfig = DEFAULT_CONFIG,
) -> tuple[list[Guest], list[Guest]]:
    """Generate exactly 400 baseline guests (~110 families) and 5 late RSVP demo guests."""
    rng = random.Random(seed)
    names = _NameBank(rng)

    num_families = 110
    total_guests = 400
    target_elders = 14
    target_wheelchairs = 6
    target_minors = 25

    # Assign sides (~42% bride, ~42% groom, ~16% both) and diets (~50% veg, ~20% jain, ~30% non_veg).
    sides_pool = ["bride"] * 46 + ["groom"] * 46 + ["both"] * 18
    rng.shuffle(sides_pool)
    diets_pool = ["veg"] * 55 + ["jain"] * 22 + ["non_veg"] * 33
    rng.shuffle(diets_pool)

    # Guarantee distinct surnames for first 100 families, then reuse smoothly.
    surnames = list(SURNAMES)
    rng.shuffle(surnames)
    while len(surnames) < num_families:
        extra = list(SURNAMES)
        rng.shuffle(extra)
        surnames.extend(extra)
    family_surnames = surnames[:num_families]

    # Pin Family 0 (groom) and Family 1 (bride) for the signature Chacha/Mama uncle feud,
    # and Family 2 (bride) / Family 3 (groom) for the Bua/Mausa pair so sides match labels.
    sides_pool[0] = "groom"
    family_surnames[0] = "Sharma"
    sides_pool[1] = "bride"
    family_surnames[1] = "Verma"
    sides_pool[2] = "bride"
    sides_pool[3] = "groom"

    # Pin 4 extra feud pairs across distinct non-overlapping families (F02..F09).
    feud_family_pairs: list[tuple[int, int, str, str, str]] = [
        (0, 1, "Chacha", "Mama", "old land dispute"),
        (2, 3, "Bua", "Mausa", "seating etiquette disagreement"),
        (4, 5, "Family Friend", "Family Friend", "former business partners"),
        (6, 7, "Neighbor", "Neighbor", "rival society committee members"),
        (8, 9, "College Alumnus", "College Alumnus", "long-standing cricket club rivalry"),
    ]
    reserved_feud_families = {i for pair in feud_family_pairs for i in pair[:2]}

    # Distribute 14 elders across 12 families (2 elder couples + 10 single elders) outside feud anchors.
    candidate_special = [i for i in range(num_families) if i not in reserved_feud_families]
    rng.shuffle(candidate_special)
    elder_counts: dict[int, int] = {}
    for fi in candidate_special[:2]:
        elder_counts[fi] = 2
    for fi in candidate_special[2:12]:
        elder_counts[fi] = 1
    assert sum(elder_counts.values()) == target_elders

    # Distribute 6 wheelchair users across 6 distinct families:
    # 2 elder wheelchair users (higher elder_priority) + 4 non-elder adult wheelchair users.
    wheelchair_elder_families = candidate_special[2:4]
    wheelchair_adult_families = candidate_special[12:16]
    wheelchair_families = set(wheelchair_elder_families) | set(wheelchair_adult_families)
    assert len(wheelchair_families) == target_wheelchairs

    # Distribute 25 minors across 15 families (10 families with 2 minors, 5 families with 1 minor).
    minor_pool = candidate_special[16:31]
    minor_counts: dict[int, int] = {}
    for fi in minor_pool[:10]:
        minor_counts[fi] = 2
    for fi in minor_pool[10:15]:
        minor_counts[fi] = 1
    assert sum(minor_counts.values()) == target_minors

    # Minimum required size per family ensures:
    #   - at least 1 adult guardian (age 28-55) in every family with minors
    #   - at least 1 non-elder non-wheelchair adult in feud families
    #   - space for all assigned elders, wheelchair adults, and minors
    min_sizes: list[int] = []
    for fi in range(num_families):
        req_elders = elder_counts.get(fi, 0)
        req_minors = minor_counts.get(fi, 0)
        req_wc_adult = 1 if fi in wheelchair_adult_families else 0
        req_guardian = 1 if req_minors > 0 else 0
        req_adults = max(req_wc_adult, req_guardian, 1 if fi in reserved_feud_families else 0)
        min_sizes.append(max(2, req_elders + req_minors + req_adults))

    family_sizes = _allocate_family_sizes(rng, num_families, total_guests, min_sizes)
    assert len(family_sizes) == num_families
    assert sum(family_sizes) == total_guests

    # Track one designated feud guest index per family in F00..F09.
    feud_member_ids: dict[int, str] = {}
    guests: list[Guest] = []
    guest_seq = 1

    for fi in range(num_families):
        fid = f"F{fi + 1:03d}"
        surname = family_surnames[fi]
        side = sides_pool[fi]
        base_diet = diets_pool[fi]
        size = family_sizes[fi]

        # Occasional friend group attached to a family's adult members (kept consistent inside cohort).
        fam_friend_group: str | None = None
        if fi not in elder_counts and rng.random() < 0.36:
            fam_friend_group = rng.choice(FRIEND_GROUPS)

        # Build member specs: (role, age, is_elder, wheelchair, gender_kind, relation_note, feud_slot)
        specs: list[tuple[str, int, bool, bool, str, str, bool]] = []

        # 1. Elders
        n_elders = elder_counts.get(fi, 0)
        wc_elder_pending = fi in wheelchair_elder_families
        for ei in range(n_elders):
            age = rng.randint(71, 86)
            gender = "male" if ei % 2 == 0 else "female"
            wc = wc_elder_pending
            wc_elder_pending = False
            role = "Dada/Nana" if gender == "male" else "Dadi/Nani"
            note = f"{role} (elder" + (", wheelchair)" if wc else ")")
            specs.append(("elder", age, True, wc, gender, note, False))

        # 2. Minors
        n_minors = minor_counts.get(fi, 0)
        for _ in range(n_minors):
            age = rng.randint(4, 17)
            specs.append(("minor", age, False, False, "child", "Minor (requires guardian)", False))

        # 3. Remaining adult slots (strictly < elder_age_threshold and >= minor_age_threshold)
        remaining_adults = size - len(specs)
        assert remaining_adults >= 0
        wc_adult_pending = fi in wheelchair_adult_families
        feud_pending = fi in reserved_feud_families

        for ai in range(remaining_adults):
            gender = "male" if ai % 2 == 0 else "female"
            is_feud = feud_pending
            feud_pending = False
            wc = False
            if not is_feud and wc_adult_pending:
                wc = True
                wc_adult_pending = False
            age = rng.randint(36, 58) if is_feud else rng.randint(24, 62)
            if wc:
                note = "Adult (wheelchair)"
            elif is_feud:
                note = ""  # populated with pair details below
            elif n_minors > 0 and ai == 0:
                note = "Parent / Guardian"
            else:
                note = "Family member"
            specs.append(("adult", age, False, wc, gender, note, is_feud))

        assert not wc_elder_pending and not wc_adult_pending and not feud_pending

        for idx_in_fam, (role, age, is_elder, wc, gender, note, is_feud) in enumerate(specs):
            gid = f"G{guest_seq:03d}"
            guest_seq += 1

            # Signature uncle names for the primary demo feud.
            if fi == 0 and is_feud:
                full_name = "Ramesh Sharma"
                names._used.add(full_name)
                gender = "male"
                age = 56
                note = "Chacha (groom's paternal uncle)"
            elif fi == 1 and is_feud:
                full_name = "Suresh Verma"
                names._used.add(full_name)
                gender = "male"
                age = 58
                note = "Mama (bride's maternal uncle)"
            elif fi == 2 and is_feud:
                gender = "female"
                full_name = names.pick(surname, gender)
            elif fi == 3 and is_feud:
                gender = "male"
                full_name = names.pick(surname, gender)
            else:
                full_name = names.pick(surname, gender)

            # Mostly keep family diet cohesive; small chance non-jain young adults prefer veg/non_veg.
            diet = base_diet
            if base_diet == "non_veg" and role == "adult" and idx_in_fam == 1 and rng.random() < 0.15:
                diet = "veg"

            fg = fam_friend_group if (role == "adult" and not wc) else None
            guest = Guest(
                id=gid,
                name=full_name,
                family_id=fid,
                age=age,
                is_elder=is_elder,
                wheelchair=wc,
                is_minor=(age < config.minor_age_threshold),
                can_be_guardian=(age >= config.minor_age_threshold),
                side=side,
                diet=diet,
                friend_group=fg,
                feud_ids=[],
                is_late_rsvp=False,
                frozen=False,
                relation_note=note,
            )
            guests.append(guest)
            if is_feud:
                feud_member_ids[fi] = gid

    assert len(guests) == total_guests

    # Wire symmetric feud pairs and clear relation notes.
    by_id = {g.id: g for g in guests}
    for fa, fb, role_a, role_b, pair_note in feud_family_pairs:
        ga = by_id[feud_member_ids[fa]]
        gb = by_id[feud_member_ids[fb]]
        assert ga.family_id != gb.family_id
        ga.feud_ids.append(gb.id)
        gb.feud_ids.append(ga.id)
        ga.relation_note = f"{role_a} — feud with {gb.name} ({role_b}): {pair_note}"
        gb.relation_note = f"{role_b} — feud with {ga.name} ({role_a}): {pair_note}"

    # Build late_rsvp_demo family (5 guests: 2 adults, 1 elder age 74, 2 minors).
    late_rsvp_demo = [
        Guest(
            id="G401",
            name=names.pick("Kulkarni", "male"),
            family_id="F_LATE_DEMO",
            age=44,
            side="bride",
            diet="veg",
            is_late_rsvp=True,
            relation_note="Late RSVP parent / guardian",
        ),
        Guest(
            id="G402",
            name=names.pick("Kulkarni", "female"),
            family_id="F_LATE_DEMO",
            age=41,
            side="bride",
            diet="veg",
            is_late_rsvp=True,
            relation_note="Late RSVP parent / guardian",
        ),
        Guest(
            id="G403",
            name=names.pick("Kulkarni", "female"),
            family_id="F_LATE_DEMO",
            age=74,
            is_elder=True,
            side="bride",
            diet="veg",
            is_late_rsvp=True,
            relation_note="Late RSVP Dadi (elder, age 74)",
        ),
        Guest(
            id="G404",
            name=names.pick("Kulkarni", "child"),
            family_id="F_LATE_DEMO",
            age=11,
            is_minor=True,
            can_be_guardian=False,
            side="bride",
            diet="veg",
            is_late_rsvp=True,
            relation_note="Late RSVP minor (requires guardian)",
        ),
        Guest(
            id="G405",
            name=names.pick("Kulkarni", "child"),
            family_id="F_LATE_DEMO",
            age=7,
            is_minor=True,
            can_be_guardian=False,
            side="bride",
            diet="veg",
            is_late_rsvp=True,
            relation_note="Late RSVP minor (requires guardian)",
        ),
    ]

    return guests, late_rsvp_demo


def verify_dataset(payload: dict[str, Any], scenario: str) -> dict[str, Any]:
    """Validate schemas, invariants, counts, warmth zones, and feasibility arithmetic."""
    venue = validate_venue_dict(payload["venue"])
    tables = [validate_table_dict(t) for t in payload["tables"]]
    guests = [validate_guest_dict(g) for g in payload["guests"]]
    late_rsvp = [validate_guest_dict(g) for g in payload["late_rsvp_demo"]]
    config = SolverConfig.from_dict(payload["config"])

    # Recompute warmth from venue and confirm serialized tables match.
    recomputed = compute_table_warmth(tables, venue, config)
    for t_raw, t_chk in zip(tables, recomputed):
        assert abs(t_raw.warmth - round(t_chk.warmth, 4)) <= 1e-4, (
            f"Warmth mismatch for {t_raw.id}: {t_raw.warmth} vs {t_chk.warmth}"
        )
        assert t_raw.zone == t_chk.zone, f"Zone mismatch for {t_raw.id}: {t_raw.zone} vs {t_chk.zone}"

    # Count checks
    assert len(tables) == 42, f"Expected 42 tables, got {len(tables)}"
    total_seats = sum(t.capacity for t in tables)
    assert total_seats == 420, f"Expected 420 seats, got {total_seats}"
    assert tables[40].label == "T41 (Reserve)" and tables[41].label == "T42 (Reserve)"
    assert len(guests) == 400, f"Expected 400 guests, got {len(guests)}"
    assert len({g.id for g in guests}) == 400
    assert len({g.name for g in guests}) == 400, "Duplicate guest names found"

    elders = [g for g in guests if g.is_elder or g.age >= config.elder_age_threshold]
    wheelchairs = [g for g in guests if g.wheelchair]
    minors = [g for g in guests if g.is_minor or g.age < config.minor_age_threshold]
    families = {}
    for g in guests:
        families.setdefault(g.family_id, []).append(g)

    assert len(elders) == 14, f"Expected 14 elders, got {len(elders)}"
    assert len(wheelchairs) == 6, f"Expected 6 wheelchair users, got {len(wheelchairs)}"
    assert len(minors) == 25, f"Expected 25 minors, got {len(minors)}"
    assert len(families) == 110, f"Expected 110 families, got {len(families)}"

    # Every family with a minor must have >= 1 adult guardian.
    for fid, members in families.items():
        if any(m.is_minor for m in members):
            assert any(m.age >= config.minor_age_threshold and m.can_be_guardian for m in members), (
                f"Family {fid} has a minor without an adult guardian"
            )

    # Symmetric feud check; no intra-family feuds.
    by_id = {g.id: g for g in guests}
    feud_pairs: set[tuple[str, str]] = set()
    for g in guests:
        for other_id in g.feud_ids:
            assert other_id != g.id, f"Self-feud on {g.id}"
            assert other_id in by_id, f"Unknown feud target {other_id}"
            other = by_id[other_id]
            assert g.id in other.feud_ids, f"Asymmetric feud {g.id} <-> {other_id}"
            assert g.family_id != other.family_id, f"Intra-family feud {g.id} <-> {other_id}"
            feud_pairs.add(tuple(sorted((g.id, other_id))))
    assert len(feud_pairs) == 5, f"Expected 5 symmetric feud pairs, got {len(feud_pairs)}"

    # late_rsvp_demo checks
    assert len(late_rsvp) == 5
    assert all(g.family_id == "F_LATE_DEMO" and g.is_late_rsvp for g in late_rsvp)
    assert sum(1 for g in late_rsvp if g.is_elder) == 1
    assert sum(1 for g in late_rsvp if g.is_minor) == 2
    assert sum(1 for g in late_rsvp if not g.is_elder and not g.is_minor) == 2
    assert len({g.name for g in guests} & {g.name for g in late_rsvp}) == 0

    # Warmth zone stats
    zone_tables = {z: sum(1 for t in recomputed if t.zone == z) for z in ("warm", "neutral", "draughty")}
    zone_seats = {z: sum(t.capacity for t in recomputed if t.zone == z) for z in ("warm", "neutral", "draughty")}
    non_draughty_tables = zone_tables["warm"] + zone_tables["neutral"]
    non_draughty_seats = zone_seats["warm"] + zone_seats["neutral"]
    accessible_tables = [t for t in recomputed if t.accessible]
    accessible_seats = sum(t.capacity for t in accessible_tables)
    accessible_wc_slots = len(accessible_tables) * config.max_wheelchairs_per_table
    accessible_zones = {
        z: sum(1 for t in accessible_tables if t.zone == z) for z in ("warm", "neutral", "draughty")
    }

    seat_equiv = len(guests) + len(wheelchairs) * config.wheelchair_extra_seats
    assert seat_equiv == 406 <= total_seats
    assert seat_equiv + len(late_rsvp) == 411 <= total_seats
    assert accessible_wc_slots >= len(wheelchairs)

    min_threshold_margin = min(
        min(abs(t.warmth - config.warmth.warm_threshold), abs(t.warmth - config.warmth.draughty_threshold))
        for t in recomputed
    )
    assert min_threshold_margin >= 0.01, f"Borderline table warmth margin: {min_threshold_margin:.4f}"

    if scenario == "baseline":
        assert 3 <= zone_tables["warm"] <= 5, f"Expected 3-5 warm tables, got {zone_tables['warm']}"
        assert zone_seats["warm"] >= len(elders)
        assert non_draughty_seats >= len(elders)
        assert 220 <= non_draughty_seats <= 320, f"Unexpected non-draughty seats: {non_draughty_seats}"
    elif scenario == "heater_off":
        assert non_draughty_seats < len(elders), (
            f"Heater-off must be infeasible on elder rule, got {non_draughty_seats} non-draughty seats"
        )

    return {
        "scenario": scenario,
        "tables_total": len(tables),
        "seats_total": total_seats,
        "zone_tables": zone_tables,
        "zone_seats": zone_seats,
        "non_draughty_tables": non_draughty_tables,
        "non_draughty_seats": non_draughty_seats,
        "accessible_tables": len(accessible_tables),
        "accessible_seats": accessible_seats,
        "accessible_wc_slots": accessible_wc_slots,
        "accessible_zones": accessible_zones,
        "guests": len(guests),
        "seat_equivalents": seat_equiv,
        "seat_equivalents_with_late_rsvp": seat_equiv + len(late_rsvp),
        "families": len(families),
        "elders": len(elders),
        "wheelchairs": len(wheelchairs),
        "minors": len(minors),
        "feud_pairs": len(feud_pairs),
        "late_rsvp_demo": len(late_rsvp),
        "min_threshold_margin": round(min_threshold_margin, 4),
        "min_warmth": round(min(t.warmth for t in recomputed), 4),
        "max_warmth": round(max(t.warmth for t in recomputed), 4),
        "diet_counts": {d: sum(1 for g in guests if g.diet == d) for d in ("veg", "jain", "non_veg")},
        "side_counts": {s: sum(1 for g in guests if g.side == s) for s in ("bride", "groom", "both")},
        "friend_grouped_guests": sum(1 for g in guests if g.friend_group is not None),
        "elder_wheelchair_overlap": sum(1 for g in guests if g.is_elder and g.wheelchair),
    }


def build_payload(
    scenario: str,
    guests: list[Guest],
    late_rsvp_demo: list[Guest],
    config: SolverConfig = DEFAULT_CONFIG,
) -> dict[str, Any]:
    """Assemble full scenario JSON payload."""
    if scenario == "baseline":
        heaters_enabled = True
        event_id = "demo-baseline"
        name = "Sharma–Verma Winter Shaadi (Baseline)"
    elif scenario == "heater_off":
        heaters_enabled = False
        event_id = "demo-heater-off"
        name = "Sharma–Verma Winter Shaadi (Heaters Off)"
    else:
        raise ValueError(f"Unknown scenario: {scenario!r}")

    venue = build_venue(heaters_enabled=heaters_enabled)
    tables = build_tables(venue, config)

    return {
        "event_id": event_id,
        "name": name,
        "scenario": scenario,
        "venue": venue.to_dict(),
        "tables": [t.to_dict() for t in tables],
        "guests": [g.to_dict() for g in guests],
        "config": config.to_dict(),
        "late_rsvp_demo": [g.to_dict() for g in late_rsvp_demo],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Shaadi Seating Solver demo datasets.")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42)")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "data",
        help="Output directory for generated JSON files (default: data/)",
    )
    args = parser.parse_args()

    guests, late_rsvp_demo = generate_guests_and_late_rsvp(seed=args.seed, config=DEFAULT_CONFIG)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    for scenario, filename in (
        ("baseline", "demo_baseline.json"),
        ("heater_off", "demo_heater_off.json"),
    ):
        payload = build_payload(scenario, guests, late_rsvp_demo, DEFAULT_CONFIG)
        stats = verify_dataset(payload, scenario)
        out_path = args.output_dir / filename
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")
        print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
