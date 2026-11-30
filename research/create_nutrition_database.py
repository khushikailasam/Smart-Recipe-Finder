import csv
import sqlite3
import time
import math

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

NUTRITION_DIR = ROOT / "data" / "nutrition"

DB_FILE = ROOT / "data" / "nutrition.db"

TARGET_NUTRIENTS = {
    "1008": "calories",
    "1003": "protein",
    "1004": "fat",
    "1005": "carbohydrates",
    "1079": "fiber",
    "1093": "sodium"
}


def locate_file(filename):

    matches = list(
        NUTRITION_DIR.rglob(filename)
    )

    if len(matches) != 1:

        raise ValueError(
            f"Expected one copy of {filename}, "
            f"found {len(matches)}"
        )

    return matches[0]


def read_rows(filename):

    with open(
        locate_file(filename),
        encoding="utf-8-sig",
        newline=""
    ) as file:

        yield from csv.DictReader(file)


def safe_float(value):

    try:

        number = float(value)

        if math.isfinite(number) and number >= 0:

            return number

    except (ValueError, TypeError):

        pass

    return None


start = time.perf_counter()

print("=" * 60)
print("USDA NUTRITION DATABASE CREATION")
print("=" * 60)

foods = {}

for row in read_rows("food.csv"):

    foods[row["fdc_id"]] = {
        "description": row["description"],
        "data_type": row["data_type"],
        "category": row["food_category_id"],
        "calories": None,
        "protein": None,
        "fat": None,
        "carbohydrates": None,
        "fiber": None,
        "sodium": None
    }

print("Food records loaded:", len(foods))

print("\nLoading nutrient definitions...")

definitions = {
    row["id"]: row
    for row in read_rows("nutrient.csv")
}

expected_units = {
    "1008": "KCAL",
    "1003": "G",
    "1004": "G",
    "1005": "G",
    "1079": "G",
    "1093": "MG"
}

for nutrient_id, unit in expected_units.items():

    actual = definitions[nutrient_id]["unit_name"]

    if actual.upper() != unit:

        raise ValueError(
            f"Unexpected unit for {nutrient_id}: {actual}"
        )

print("Nutrient unit verification: PASSED")

print("\nLoading nutrient values...")

nutrient_count = 0
conflicting_values = set()

for row in read_rows("food_nutrient.csv"):

    food_id = row["fdc_id"]

    nutrient_id = row["nutrient_id"]

    if food_id not in foods:

        continue

    if nutrient_id not in TARGET_NUTRIENTS:

        continue

    amount = safe_float(row["amount"])

    if amount is None:

        continue

    field = TARGET_NUTRIENTS[nutrient_id]

    key = (food_id, field)

    if key in conflicting_values:

        continue

    previous = foods[food_id][field]

    if previous is not None and previous != amount:

        conflicting_values.add(key)

        foods[food_id][field] = None

        continue

    foods[food_id][field] = amount

    nutrient_count += 1

print("Relevant nutrient records loaded:", nutrient_count)

print(
    "Conflicting nutrient values:",
    len(conflicting_values)
)

units = {
    row["id"]: row["name"]
    for row in read_rows("measure_unit.csv")
}

print("Measurement units loaded:", len(units))

portions = []

for row in read_rows("food_portion.csv"):

    food_id = row["fdc_id"]

    if food_id not in foods:

        continue

    amount = safe_float(row["amount"])

    gram_weight = safe_float(row["gram_weight"])

    if amount is None or amount <= 0:

        continue

    if gram_weight is None or gram_weight <= 0:

        continue

    unit_name = units.get(
        row["measure_unit_id"],
        ""
    )

    portions.append((
        int(row["id"]),
        int(food_id),
        amount,
        unit_name,
        row["portion_description"],
        row["modifier"],
        gram_weight
    ))

print("Valid portion records:", len(portions))

connection = sqlite3.connect(DB_FILE)

connection.execute("PRAGMA foreign_keys = ON")

try:

    with connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS nutrition_foods (
                fdc_id INTEGER PRIMARY KEY,
                description TEXT NOT NULL,
                data_type TEXT,
                food_category_id TEXT,
                calories REAL,
                protein REAL,
                fat REAL,
                carbohydrates REAL,
                fiber REAL,
                sodium REAL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS nutrition_portions (
                portion_id INTEGER PRIMARY KEY,
                fdc_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                unit_name TEXT,
                portion_description TEXT,
                modifier TEXT,
                gram_weight REAL NOT NULL,
                FOREIGN KEY (fdc_id)
                    REFERENCES nutrition_foods(fdc_id)
            )
        """)

        connection.execute(
            "DELETE FROM nutrition_portions"
        )

        connection.execute(
            "DELETE FROM nutrition_foods"
        )

        food_records = []

        for food_id, food in foods.items():

            food_records.append((
                int(food_id),
                food["description"],
                food["data_type"],
                food["category"],
                food["calories"],
                food["protein"],
                food["fat"],
                food["carbohydrates"],
                food["fiber"],
                food["sodium"]
            ))

        connection.executemany("""
            INSERT INTO nutrition_foods
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, food_records)

        connection.executemany("""
            INSERT INTO nutrition_portions
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, portions)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_nutrition_description
            ON nutrition_foods(description)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_nutrition_portion_food
            ON nutrition_portions(fdc_id)
        """)

        connection.execute("ANALYZE")

    print("\n" + "=" * 60)
    print("NUTRITION DATABASE VERIFICATION")
    print("=" * 60)

    total_foods = connection.execute("""
        SELECT COUNT(*)
        FROM nutrition_foods
    """).fetchone()[0]

    total_portions = connection.execute("""
        SELECT COUNT(*)
        FROM nutrition_portions
    """).fetchone()[0]

    complete_macros = connection.execute("""
        SELECT COUNT(*)
        FROM nutrition_foods
        WHERE calories IS NOT NULL
          AND protein IS NOT NULL
          AND fat IS NOT NULL
          AND carbohydrates IS NOT NULL
    """).fetchone()[0]

    print("Total foods:", total_foods)

    print("Total portions:", total_portions)

    print(
        "Complete calorie and macro records:",
        complete_macros
    )

    print("\nDatabase integrity:")

    print(
        connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]
    )

    foreign_key_errors = connection.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    print(
        "Foreign key errors:",
        len(foreign_key_errors)
    )

    print("\n" + "=" * 60)
    print("SAMPLE NUTRITION RECORDS")
    print("=" * 60)

    search_patterns = [
        "Tomatoes, red, ripe, raw%",
        "Onions, raw%",
        "Garlic, raw%",
        "Oil, olive%",
        "Salt, table%",
        "Egg, whole, raw%",
        "Butter, without salt%",
        "Milk, whole%",
        "Rice, white, long-grain%",
        "Chicken, broilers or fryers, breast%"
    ]

    for pattern in search_patterns:

        print("\nSearch:", pattern)

        rows = connection.execute("""
            SELECT
                fdc_id,
                description,
                calories,
                protein,
                carbohydrates,
                fat
            FROM nutrition_foods
            WHERE description LIKE ?
            ORDER BY description
            LIMIT 5
        """, (pattern,)).fetchall()

        if not rows:

            print("No matching records")

        for row in rows:

            print(
                "FDC ID:", row[0],
                "|", row[1]
            )

            print(
                "Calories:", row[2],
                "| Protein:", row[3],
                "| Carbs:", row[4],
                "| Fat:", row[5]
            )

    print("\n" + "=" * 60)
    print("SAMPLE PORTION CONVERSIONS")
    print("=" * 60)

    rows = connection.execute("""
        SELECT
            f.description,
            p.amount,
            p.unit_name,
            p.portion_description,
            p.modifier,
            p.gram_weight
        FROM nutrition_portions p
        JOIN nutrition_foods f
            ON p.fdc_id = f.fdc_id
        WHERE f.description LIKE 'Garlic, raw%'
           OR f.description LIKE 'Oil, olive%'
           OR f.description LIKE 'Onions, raw%'
        LIMIT 30
    """).fetchall()

    for row in rows:

        print(row)

finally:

    connection.close()

elapsed = time.perf_counter() - start

print("\n" + "=" * 60)
print("FINAL DATABASE SUMMARY")
print("=" * 60)

print("Database:", DB_FILE)

print(
    "Database size:",
    f"{DB_FILE.stat().st_size / 1024**2:.2f} MB"
)

print("Execution time:", f"{elapsed:.2f} seconds")

print("\nNutrition database creation completed.")