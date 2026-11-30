import json
from pathlib import Path
from collections import Counter

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

files = {
    "Allrecipes": "recipes_raw_nosource_ar.json",
    "Epicurious": "recipes_raw_nosource_epi.json",
    "Food Network": "recipes_raw_nosource_fn.json"
}

total_recipes = 0
total_valid = 0
total_missing = 0
all_fields = Counter()

for source, filename in files.items():
    path = DATA_DIR / filename

    print("\n" + "=" * 60)
    print("SOURCE:", source)
    print("=" * 60)

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    recipes = data.values() if isinstance(data, dict) else data

    count = len(data)
    total_recipes += count

    fields = Counter()
    missing = Counter()
    valid = 0
    invalid = 0
    ingredient_counts = []
    sample = None

    for recipe in recipes:
        if not isinstance(recipe, dict):
            invalid += 1
            continue

        fields.update(recipe.keys())

        for field in ["title", "ingredients", "instructions"]:
            if not recipe.get(field):
                missing[field] += 1

        ingredients = recipe.get("ingredients")

        if isinstance(ingredients, list) and ingredients:
            ingredient_counts.append(len(ingredients))

        if (
            recipe.get("title")
            and isinstance(ingredients, list)
            and ingredients
            and recipe.get("instructions")
        ):
            valid += 1

            if sample is None:
                sample = recipe
        else:
            invalid += 1

    all_fields.update(fields)
    total_valid += valid
    total_missing += invalid

    print("Total recipes:", count)
    print("Valid recipes:", valid)
    print("Incomplete recipes:", invalid)

    print("\nAvailable fields:")
    for field, frequency in fields.items():
        print(f"{field}: {frequency}")

    print("\nMissing values:")
    for field in ["title", "ingredients", "instructions"]:
        print(f"{field}: {missing[field]}")

    if ingredient_counts:
        average = sum(ingredient_counts) / len(ingredient_counts)
        print(f"\nAverage ingredients: {average:.2f}")
        print("Minimum ingredients:", min(ingredient_counts))
        print("Maximum ingredients:", max(ingredient_counts))

    print("\nSample recipe:")
    print(json.dumps(sample, indent=2, ensure_ascii=False))

    del data, recipes

print("\n" + "=" * 60)
print("FINAL DATASET SUMMARY")
print("=" * 60)

print("Total recipes:", total_recipes)
print("Valid recipes:", total_valid)
print("Incomplete recipes:", total_missing)

if total_recipes:
    print(f"Valid data percentage: {total_valid / total_recipes * 100:.2f}%")

print("\nCombined dataset fields:")

for field, frequency in all_fields.items():
    print(f"{field}: {frequency}")

print("\nInspection completed successfully.")