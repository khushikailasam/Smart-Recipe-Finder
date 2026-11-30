import csv
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
NUTRITION_DIR = ROOT / "data" / "nutrition"

REQUIRED_FILES = [
    "food.csv",
    "food_nutrient.csv",
    "nutrient.csv",
    "food_portion.csv",
    "measure_unit.csv"
]


def locate_file(filename):

    matches = list(
        NUTRITION_DIR.rglob(filename)
    )

    if not matches:
        raise FileNotFoundError(filename)

    if len(matches) > 1:
        raise ValueError(
            f"Multiple copies found: {filename}"
        )

    return matches[0]


def read_rows(filename):

    path = locate_file(filename)

    with open(
        path,
        encoding="utf-8-sig",
        newline=""
    ) as file:

        yield from csv.DictReader(file)


print("=" * 60)
print("USDA NUTRITION DATASET INSPECTION")
print("=" * 60)

for filename in REQUIRED_FILES:

    path = locate_file(filename)

    print("\nFile:", filename)

    print(
        "Size:",
        f"{path.stat().st_size / 1024**2:.2f} MB"
    )

    with open(
        path,
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        print("Columns:", reader.fieldnames)

        count = 0

        for row in reader:

            count += 1

            if count == 1:
                print("Sample record:", row)

        print("Total records:", count)


print("\n" + "=" * 60)
print("FOOD DATA TYPES")
print("=" * 60)

foods = {}

data_types = Counter()

for row in read_rows("food.csv"):

    foods[row["fdc_id"]] = row

    data_types[row.get("data_type", "")] += 1

for name, count in data_types.items():

    print(name, ":", count)


print("\n" + "=" * 60)
print("REQUIRED NUTRIENT DEFINITIONS")
print("=" * 60)

target_nutrients = {
    "1008": "Energy",
    "1003": "Protein",
    "1004": "Fat",
    "1005": "Carbohydrates",
    "1079": "Fiber",
    "1093": "Sodium"
}

nutrient_definitions = {}

for row in read_rows("nutrient.csv"):

    nutrient_id = row["id"]

    if nutrient_id in target_nutrients:

        nutrient_definitions[nutrient_id] = row

        print(
            "ID:", nutrient_id,
            "| Name:", row.get("name"),
            "| Unit:", row.get("unit_name")
        )


print("\n" + "=" * 60)
print("NUTRIENT DATA COVERAGE")
print("=" * 60)

nutrient_coverage = {
    nutrient_id: set()
    for nutrient_id in target_nutrients
}

nutrition = {}

for row in read_rows("food_nutrient.csv"):

    nutrient_id = row["nutrient_id"]
    food_id = row["fdc_id"]

    if nutrient_id not in target_nutrients:
        continue

    if food_id not in foods:
        continue

    try:
        amount = float(row["amount"])

    except (ValueError, TypeError):
        continue

    nutrient_coverage[nutrient_id].add(food_id)

    nutrition.setdefault(
        food_id, {}
    )[nutrient_id] = amount

for nutrient_id, name in target_nutrients.items():

    count = len(
        nutrient_coverage[nutrient_id]
    )

    percentage = (
        count / len(foods) * 100
        if foods else 0
    )

    print(
        f"{name:20s}: "
        f"{count} foods "
        f"({percentage:.2f}%)"
    )


print("\n" + "=" * 60)
print("SAMPLE INGREDIENT SEARCH")
print("=" * 60)

ingredients = [
    "tomato",
    "onion",
    "garlic",
    "olive oil",
    "salt",
    "rice",
    "chicken breast",
    "egg",
    "milk",
    "butter"
]

for ingredient in ingredients:

    print("\nIngredient:", ingredient)

    matches = [
        (food_id, row)
        for food_id, row in foods.items()
        if ingredient in row.get(
            "description", ""
        ).lower()
    ]

    print("Matching food records:", len(matches))

    for food_id, row in matches[:5]:

        values = nutrition.get(food_id, {})

        print(
            "FDC ID:", food_id,
            "|", row["description"]
        )

        print(
            "Calories:", values.get("1008", "N/A"),
            "| Protein:", values.get("1003", "N/A"),
            "| Fat:", values.get("1004", "N/A"),
            "| Carbs:", values.get("1005", "N/A")
        )


print("\n" + "=" * 60)
print("PORTION MEASUREMENT INSPECTION")
print("=" * 60)

portion_foods = set()
portion_count = 0

for row in read_rows("food_portion.csv"):

    portion_count += 1

    portion_foods.add(row["fdc_id"])

    if portion_count <= 5:

        print(row)

print("\nTotal portion records:", portion_count)

print(
    "Foods with portion records:",
    len(portion_foods.intersection(foods))
)


print("\n" + "=" * 60)
print("FINAL NUTRITION DATASET SUMMARY")
print("=" * 60)

print("Total foods:", len(foods))

print(
    "Foods with calorie information:",
    len(nutrient_coverage["1008"])
)

print(
    "Foods with protein information:",
    len(nutrient_coverage["1003"])
)

print(
    "Foods with fat information:",
    len(nutrient_coverage["1004"])
)

print(
    "Foods with carbohydrate information:",
    len(nutrient_coverage["1005"])
)

complete_macros = set.intersection(
    nutrient_coverage["1008"],
    nutrient_coverage["1003"],
    nutrient_coverage["1004"],
    nutrient_coverage["1005"]
)

print(
    "Foods with complete calorie and macro data:",
    len(complete_macros)
)

print("\nNutrition dataset inspection completed.")