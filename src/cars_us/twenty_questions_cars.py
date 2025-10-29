# !/usr/bin/env python3
"""
20 Questions Game - Car Edition
Guesses what car the player is thinking of by asking strategic questions.
Learns new cars and persists data to a JSON file.
"""

import json
import os
from collections import Counter
from typing import List, Dict, Optional, Tuple

# Configuration
DEFAULT_DB = "cars_db.json"
QUESTION_LIMIT = 20

# Canonical mappings for normalization
SIZE_MAP = {
    "subcompact": "subcompact", "sub-compact": "subcompact", "sub compact": "subcompact",
    "compact": "compact",
    "midsize": "midsize", "mid-size": "midsize", "mid size": "midsize",
    "fullsize": "fullsize", "full-size": "fullsize", "full size": "fullsize",
}

BODY_MAP = {
    "sedan": "sedan",
    "suv": "suv", "crossover": "suv", "cuv": "suv",
    "pickup": "pickup", "pickup truck": "pickup", "truck": "pickup",
    "minivan": "minivan", "van": "minivan",
    "hatchback": "hatchback",
    "wagon": "wagon",
    "sports": "sports", "sport": "sports", "coupe": "sports",
}

FUEL_MAP = {
    "ice": "ICE", "gas": "ICE", "gasoline": "ICE", "petrol": "ICE",
    "hybrid": "HYBRID", "hev": "HYBRID", "phev": "HYBRID",
    "ev": "EV", "electric": "EV",
    "hydrogen": "HYDROGEN", "fcev": "HYDROGEN", "fuel cell": "HYDROGEN",
}

DRIVE_MAP = {
    "fwd": "FWD", "front": "FWD", "front-wheel": "FWD",
    "rwd": "RWD", "rear": "RWD", "rear-wheel": "RWD",
    "awd": "AWD", "all": "AWD",
    "4wd": "4WD", "4x4": "4WD",
}


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def normalize(text: str) -> Optional[str]:
    """Normalize text input."""
    if not text:
        return None
    return text.strip().lower()


def get_yes_no_unknown() -> str:
    """Get y/n/u response from user."""
    while True:
        response = input("Answer with (y)es, (n)o, or (u)nknown: ").strip().lower()
        if response in {"y", "yes"}:
            return "y"
        if response in {"n", "no"}:
            return "n"
        if response in {"u", "unknown", "?"}:
            return "u"
        if response == "":
            print("Please provide an answer.")
            continue
        print("Invalid response. Please enter y, n, or u.")


def load_database(filepath: str) -> List[Dict]:
    """Load cars from JSON database."""
    if not os.path.exists(filepath):
        print(f"Error: {filepath} not found!")
        return []

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Filter out incomplete records
        return [car for car in data if car.get("make") and car.get("model")]
    except Exception as e:
        print(f"Error loading database: {e}")
        return []


def save_database(filepath: str, cars: List[Dict]) -> None:
    """Save cars to JSON database."""
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(cars, f, indent=2, ensure_ascii=False)
        print(f"✓ Database saved ({len(cars)} cars)")
    except Exception as e:
        print(f"Error saving database: {e}")


def get_most_common(candidates: List[Dict], field: str) -> List[Optional[str]]:
    """Get most common values for a field, sorted by frequency."""
    values = [c.get(field) for c in candidates if c.get(field) is not None]
    if not values:
        return []
    counter = Counter(values)
    return [val for val, _ in counter.most_common()]


# ============================================================================
# QUESTIONING STRATEGY
# ============================================================================

def ask_size(candidates: List[Dict], questions_left: int) -> Tuple[Optional[str], List[Dict], int]:
    """Stage 1: Ask about vehicle size."""
    print("\n--- NARROWING DOWN BY SIZE ---")
    print("Let me ask about the vehicle size...\n")

    all_sizes = ["subcompact", "compact", "midsize", "fullsize"]

    for size in all_sizes:
        if questions_left <= 0:
            break

        # Count how many cars match this size
        matching = [c for c in candidates if c.get("size") == size]
        if not matching:
            continue

        print(f"Is it a {size} vehicle? ", end="")
        answer = get_yes_no_unknown()
        questions_left -= 1

        if answer == "y":
            print(f"✓ Got it - {size} vehicle")
            return size, matching, questions_left
        elif answer == "n":
            candidates = [c for c in candidates if c.get("size") != size]
            if not candidates:
                print("No cars match your answers.")
                return None, candidates, questions_left
        else:  # answer == "u"
            continue

    # If only one size remains, assume it
    remaining_sizes = set(c.get("size") for c in candidates if c.get("size"))
    if len(remaining_sizes) == 1:
        size = remaining_sizes.pop()
        print(f"✓ Determined size: {size}")
        return size, candidates, questions_left

    return None, candidates, questions_left


def ask_body(candidates: List[Dict], questions_left: int) -> Tuple[Optional[str], List[Dict], int]:
    """Stage 2: Ask about vehicle body type."""
    print("\n--- NARROWING DOWN BY BODY TYPE ---")
    bodies = get_most_common(candidates, "body")
    priority_order = ["suv", "pickup", "sedan", "minivan", "hatchback", "wagon", "sports"]
    ordered = [b for b in priority_order if b in bodies] + [b for b in bodies if b not in priority_order]

    for body in ordered:
        if questions_left <= 0:
            break

        # Format the question nicely
        article = "an" if body == "suv" else "a"
        if body == "pickup":
            prompt_text = "a pickup truck"
        else:
            prompt_text = f"{article} {body}"

        print(f"Is it {prompt_text}? ", end="")
        answer = get_yes_no_unknown()
        questions_left -= 1

        if answer == "y":
            print(f"✓ Got it - {body}")
            return body, [c for c in candidates if c.get("body") == body], questions_left
        elif answer == "n":
            candidates = [c for c in candidates if c.get("body") != body]
            if not candidates:
                print("No cars match.")
                return None, candidates, questions_left
        else:  # answer == "u"
            continue

    # If only one body type remains
    remaining_bodies = set(c.get("body") for c in candidates if c.get("body"))
    if len(remaining_bodies) == 1:
        body = remaining_bodies.pop()
        print(f"✓ Determined body type: {body}")
        return body, candidates, questions_left

    return None, candidates, questions_left


def ask_maker(candidates: List[Dict], questions_left: int) -> Tuple[Optional[str], List[Dict], int]:
    """Stage 3: Ask about vehicle manufacturer."""
    print("\n--- NARROWING DOWN BY MAKER ---")
    makers = get_most_common(candidates, "make")

    # Prioritize popular brands
    popular = ["Toyota", "Honda", "Ford", "Chevrolet", "Nissan", "Hyundai", "Kia"]
    ordered = [m for m in popular if m in makers] + [m for m in makers if m not in popular]

    for maker in ordered:
        if questions_left <= 0:
            break

        print(f"Is it made by {maker}? ", end="")
        answer = get_yes_no_unknown()
        questions_left -= 1

        if answer == "y":
            print(f"✓ Got it - {maker}")
            return maker, [c for c in candidates if c.get("make") == maker], questions_left
        elif answer == "n":
            candidates = [c for c in candidates if c.get("make") != maker]
            if not candidates:
                print("No cars match.")
                return None, candidates, questions_left
        else:  # answer == "u"
            continue

    # If only one maker remains
    remaining_makers = set(c.get("make") for c in candidates if c.get("make"))
    if len(remaining_makers) == 1:
        maker = remaining_makers.pop()
        print(f"✓ Determined maker: {maker}")
        return maker, candidates, questions_left

    return None, candidates, questions_left


def ask_extras(candidates: List[Dict], questions_left: int) -> Tuple[List[Dict], int]:
    """Stage 4: Ask about special features to narrow down further."""
    print("\n--- NARROWING DOWN BY FEATURES ---")

    while questions_left > 0 and len(candidates) > 1:
        # Check for EV
        evs = [c for c in candidates if c.get("fuel") == "EV"]
        non_evs = [c for c in candidates if c.get("fuel") != "EV"]
        if evs and non_evs:
            print("Is it electric (EV)? ", end="")
            if get_yes_no_unknown() == "y":
                candidates = evs
            else:
                candidates = non_evs
            questions_left -= 1
            if len(candidates) <= 1:
                break

        # Check for hybrid
        hybrids = [c for c in candidates if c.get("fuel") == "HYBRID"]
        non_hybrids = [c for c in candidates if c.get("fuel") != "HYBRID"]
        if hybrids and non_hybrids:
            print("Is it a hybrid? ", end="")
            if get_yes_no_unknown() == "y":
                candidates = hybrids
            else:
                candidates = non_hybrids
            questions_left -= 1
            if len(candidates) <= 1:
                break

        # Check for luxury
        luxury = [c for c in candidates if c.get("luxury") is True]
        non_luxury = [c for c in candidates if c.get("luxury") is not True]
        if luxury and non_luxury:
            print("Is it a luxury vehicle? ", end="")
            if get_yes_no_unknown() == "y":
                candidates = luxury
            else:
                candidates = non_luxury
            questions_left -= 1
            if len(candidates) <= 1:
                break

        # Check for 3 rows
        three_row = [c for c in candidates if c.get("rows") == 3]
        other_row = [c for c in candidates if c.get("rows") != 3]
        if three_row and other_row:
            print("Does it have 3 rows of seats? ", end="")
            if get_yes_no_unknown() == "y":
                candidates = three_row
            else:
                candidates = other_row
            questions_left -= 1
            if len(candidates) <= 1:
                break

        # Check for AWD
        awd = [c for c in candidates if c.get("drive") == "AWD"]
        non_awd = [c for c in candidates if c.get("drive") != "AWD"]
        if awd and non_awd:
            print("Is it all-wheel drive (AWD)? ", end="")
            if get_yes_no_unknown() == "y":
                candidates = awd
            else:
                candidates = non_awd
            questions_left -= 1
            if len(candidates) <= 1:
                break

        # No more features can split the pool
        break

    return candidates, questions_left


def guess_model(candidates: List[Dict], questions_left: int) -> Tuple[Optional[Dict], int]:
    """Stage 5: Make guesses about the specific model."""
    print("\n--- MAKING GUESSES ---")

    # Sort by make, then model
    candidates = sorted(candidates, key=lambda c: (c.get("make", ""), c.get("model", "").lower()))

    for car in candidates:
        if questions_left <= 0:
            break

        print(f"Is it the {car['make']} {car['model']}? ", end="")
        if get_yes_no_unknown() == "y":
            print("✓ YES! I got it!")
            return car, questions_left

        questions_left -= 1

    return None, questions_left


def learn_new_car(database: List[Dict], db_path: str) -> None:
    """Learn a new car from the player."""
    print("\n" + "=" * 60)
    print("I GIVE UP! Help me learn...")
    print("=" * 60)

    make = input("\nWhat is the MAKE (manufacturer)?\nExample: Toyota, Honda, Ford\nEnter make: ").strip().title()
    if not make:
        print("Skipping - no make provided.")
        return

    model = input("\nWhat is the MODEL?\nExample: Camry, Civic, Mustang\nEnter model: ").strip()
    if not model:
        print("Skipping - no model provided.")
        return

    # Check for duplicates
    if any(c.get("make") == make and c.get("model") == model for c in database):
        print(f"I already know about the {make} {model}!")
        return

    print("\n" + "-" * 60)
    print("Now help me learn about it (press Enter to skip fields):")
    print("-" * 60)

    body_input = input(
        "\nBody type?\nExample: sedan, suv, pickup, minivan, hatchback, wagon, sports\nEnter body type: ").strip()
    body = normalize(body_input)
    body = BODY_MAP.get(body, body) if body else None

    size_input = input("\nVehicle size?\nExample: subcompact, compact, midsize, fullsize\nEnter size: ").strip()
    size = normalize(size_input)
    size = SIZE_MAP.get(size, size) if size else None

    fuel_input = input("\nFuel type?\nExample: ICE, Hybrid, EV, Hydrogen\nEnter fuel type: ").strip()
    fuel = normalize(fuel_input)
    fuel = FUEL_MAP.get(fuel, fuel.upper()) if fuel else None

    drive_input = input("\nDrivetrain?\nExample: FWD, RWD, AWD, 4WD\nEnter drive type: ").strip()
    drive = normalize(drive_input)
    drive = DRIVE_MAP.get(drive, drive.upper()) if drive else None

    rows_input = input("\nNumber of seat rows?\nExample: 2 or 3\nEnter rows: ").strip()
    rows = int(rows_input) if rows_input in {"2", "3"} else None

    luxury_input = input("\nIs it a luxury vehicle?\nExample: y or n\nEnter luxury (y/n): ").strip().lower()
    luxury = luxury_input in {"y", "yes"} if luxury_input else None

    new_car = {
        "make": make,
        "model": model,
        "body": body,
        "size": size,
        "fuel": fuel,
        "drive": drive,
        "rows": rows,
        "luxury": luxury,
        "pickup_size": None
    }

    database.append(new_car)
    save_database(db_path, database)
    print(f"\n✓ Thank you! I learned about the {make} {model}!")


# ============================================================================
# MAIN GAME LOOP
# ============================================================================

def main():
    """Main game loop."""
    db_path = DEFAULT_DB
    database = load_database(db_path)

    if not database:
        print("Cannot start game - no car database found!")
        return

    print("\n" + "=" * 60)
    print("🚗 WELCOME TO 20 QUESTIONS - CAR EDITION 🚗")
    print("=" * 60)
    print(f"Database loaded: {len(database)} cars")
    print("\nThink of a US car (make + model).")
    print("I'll try to guess it in 20 questions!")
    print("Answer: (y)es, (n)o, or (u)nknown\n")

    input("Ready? Press Enter to start...")

    candidates = list(database)
    questions_left = QUESTION_LIMIT

    # Stage 1: Size
    size, candidates, questions_left = ask_size(candidates, questions_left)
    if not candidates:
        learn_new_car(database, db_path)
        return

    # Stage 2: Body
    body, candidates, questions_left = ask_body(candidates, questions_left)
    if not candidates:
        learn_new_car(database, db_path)
        return

    # Stage 3: Maker
    maker, candidates, questions_left = ask_maker(candidates, questions_left)
    if not candidates:
        learn_new_car(database, db_path)
        return

    # Stage 4: Extras
    candidates, questions_left = ask_extras(candidates, questions_left)
    if not candidates:
        learn_new_car(database, db_path)
        return

    # Stage 5: Guess models
    guessed_car, questions_left = guess_model(candidates, questions_left)

    # Calculate questions used
    questions_used = QUESTION_LIMIT - questions_left

    # Summary
    print("\n" + "=" * 60)
    if guessed_car:
        print(f"I used {questions_used} questions!")
    else:
        print(f"I couldn't guess it (used all {QUESTION_LIMIT} questions)")
        learn_new_car(database, db_path)

    print("=" * 60)


if __name__ == "__main__":
    main()