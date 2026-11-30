import sqlite3
import time
from pathlib import Path
from functools import lru_cache
from ingredient_normalizer import normalize_ingredient

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_FILE = DATA_DIR / "recipes.db"

connection = sqlite3.connect(DB_FILE)
cursor = connection.cursor()

cached_normalize = lru_cache(maxsize=100000)(
    normalize_ingredient
)

cursor.execute("""
    SELECT COUNT(*)
    FROM recipe_ingredients
""")

total = cursor.fetchone()[0]

batch_size = 10000
processed = 0
successful = 0
empty = 0
last_id = 0

start_time = time.perf_counter()

print("=" * 60)
print("FULL DATABASE INGREDIENT NORMALIZATION")
print("=" * 60)

print("Total ingredient entries:", total)

try:

    while True:

        cursor.execute("""
            SELECT ingredient_id, raw_ingredient
            FROM recipe_ingredients
            WHERE ingredient_id > ?
            ORDER BY ingredient_id
            LIMIT ?
        """, (last_id, batch_size))

        rows = cursor.fetchall()

        if not rows:
            break

        updates = []

        for ingredient_id, raw_ingredient in rows:

            normalized = cached_normalize(
                raw_ingredient
            )

            if normalized:
                successful += 1
            else:
                empty += 1

            updates.append((
                normalized or None,
                ingredient_id
            ))

            last_id = ingredient_id
            processed += 1

        cursor.executemany("""
            UPDATE recipe_ingredients
            SET normalized_ingredient = ?
            WHERE ingredient_id = ?
        """, updates)

        connection.commit()

        percentage = processed / total * 100

        print(
            f"Processed: {processed:,}/{total:,}"
            f" | {percentage:.2f}%"
        )

except Exception:

    connection.rollback()
    connection.close()
    raise

elapsed = time.perf_counter() - start_time

print("\n" + "=" * 60)
print("NORMALIZATION SUMMARY")
print("=" * 60)

print("Total ingredients:", total)
print("Processed ingredients:", processed)
print("Successfully normalized:", successful)
print("Empty after normalization:", empty)

if total:
    print(
        f"Nonempty normalization rate: "
        f"{successful / total * 100:.2f}%"
    )

print(f"Processing time: {elapsed:.2f} seconds")

cursor.execute("""
    SELECT COUNT(DISTINCT raw_ingredient)
    FROM recipe_ingredients
""")

unique_raw = cursor.fetchone()[0]

cursor.execute("""
    SELECT COUNT(DISTINCT normalized_ingredient)
    FROM recipe_ingredients
    WHERE normalized_ingredient IS NOT NULL
""")

unique_normalized = cursor.fetchone()[0]

print("\nUnique raw ingredients:", unique_raw)
print("Unique normalized ingredients:", unique_normalized)

if unique_raw:

    reduction = (
        (unique_raw - unique_normalized)
        / unique_raw * 100
    )

    print(f"Vocabulary reduction: {reduction:.2f}%")

print("\n" + "=" * 60)
print("TOP 25 NORMALIZED INGREDIENTS")
print("=" * 60)

cursor.execute("""
    SELECT normalized_ingredient, COUNT(*) AS frequency
    FROM recipe_ingredients
    WHERE normalized_ingredient IS NOT NULL
    GROUP BY normalized_ingredient
    ORDER BY frequency DESC
    LIMIT 25
""")

for rank, (ingredient, frequency) in enumerate(
    cursor.fetchall(), start=1
):
    print(f"{rank}. {ingredient}: {frequency:,}")

print("\n" + "=" * 60)
print("RANDOM NORMALIZATION EXAMPLES")
print("=" * 60)

cursor.execute("""
    SELECT raw_ingredient, normalized_ingredient
    FROM recipe_ingredients
    ORDER BY RANDOM()
    LIMIT 20
""")

for raw, normalized in cursor.fetchall():

    print("\nOriginal:", raw)
    print("Normalized:", normalized)

cursor.execute("PRAGMA integrity_check")

print("\nDatabase integrity:", cursor.fetchone()[0])

connection.close()

print("\nNormalization completed successfully.")