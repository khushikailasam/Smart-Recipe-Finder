import re
import unicodedata

from fractions import Fraction


UNICODE_FRACTIONS = {
    "¼": "1/4",
    "½": "1/2",
    "¾": "3/4",
    "⅓": "1/3",
    "⅔": "2/3",
    "⅛": "1/8",
    "⅜": "3/8",
    "⅝": "5/8",
    "⅞": "7/8",
    "⅕": "1/5",
    "⅖": "2/5",
    "⅗": "3/5",
    "⅘": "4/5",
    "⅙": "1/6",
    "⅚": "5/6"
}

UNIT_ALIASES = {
    "tablespoon": "tbsp",
    "tablespoons": "tbsp",
    "tbsp": "tbsp",
    "tbs": "tbsp",
    "teaspoon": "tsp",
    "teaspoons": "tsp",
    "tsp": "tsp",
    "cup": "cup",
    "cups": "cup",
    "gram": "g",
    "grams": "g",
    "g": "g",
    "kilogram": "kg",
    "kilograms": "kg",
    "kg": "kg",
    "milligram": "mg",
    "milligrams": "mg",
    "mg": "mg",
    "ounce": "oz",
    "ounces": "oz",
    "oz": "oz",
    "pound": "lb",
    "pounds": "lb",
    "lb": "lb",
    "lbs": "lb",
    "milliliter": "ml",
    "milliliters": "ml",
    "millilitre": "ml",
    "millilitres": "ml",
    "ml": "ml",
    "liter": "l",
    "liters": "l",
    "litre": "l",
    "litres": "l",
    "l": "l",
    "clove": "clove",
    "cloves": "clove",
    "slice": "slice",
    "slices": "slice",
    "piece": "piece",
    "pieces": "piece",
    "stick": "stick",
    "sticks": "stick",
    "pinch": "pinch",
    "pinches": "pinch",
    "dash": "dash",
    "dashes": "dash",
    "bunch": "bunch",
    "bunches": "bunch",
    "sprig": "sprig",
    "sprigs": "sprig",
    "can": "can",
    "cans": "can",
    "package": "package",
    "packages": "package",
    "packet": "packet",
    "packets": "packet",
    "bottle": "bottle",
    "bottles": "bottle",
    "jar": "jar",
    "jars": "jar",
    "large": "large",
    "medium": "medium",
    "small": "small"
}

MASS_FACTORS = {
    "mg": 0.001,
    "g": 1.0,
    "kg": 1000.0,
    "oz": 28.349523125,
    "lb": 453.59237
}

NUMBER_PATTERN = (
    r"(?:"
    r"\d+\s+\d+/\d+"
    r"|\d+/\d+"
    r"|\d+(?:\.\d+)?"
    r"|\.\d+"
    r")"
)

RANGE_PATTERN = re.compile(
    rf"^({NUMBER_PATTERN})"
    rf"\s*(?:-|to)\s*"
    rf"({NUMBER_PATTERN})(?![\d/])"
)

QUANTITY_PATTERN = re.compile(
    rf"^({NUMBER_PATTERN})(?![\d/])"
)

UNIT_PATTERN = re.compile(
    r"^("
    + "|".join(
        re.escape(unit)
        for unit in sorted(
            UNIT_ALIASES,
            key=len,
            reverse=True
        )
    )
    + r")\b\.?\s*"
)

UNKNOWN_QUANTITY_PATTERN = re.compile(
    r"\b("
    r"to taste|"
    r"as needed|"
    r"as required|"
    r"to serve|"
    r"for garnish"
    r")\b"
)

PREPARATION_WORDS = [
    "finely chopped",
    "roughly chopped",
    "thinly sliced",
    "freshly grated",
    "finely minced",
    "chopped",
    "diced",
    "minced",
    "sliced",
    "grated",
    "shredded",
    "crushed",
    "peeled",
    "softened",
    "melted",
    "divided",
    "trimmed",
    "rinsed",
    "drained"
]


def normalize_text(text):

    text = str(text).strip().lower()

    for symbol, replacement in UNICODE_FRACTIONS.items():

        text = re.sub(
            rf"(\d){re.escape(symbol)}",
            rf"\1 {replacement}",
            text
        )

        text = text.replace(
            symbol,
            replacement
        )

    text = unicodedata.normalize(
        "NFKC",
        text
    )

    text = text.replace("⁄", "/")
    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = text.replace("−", "-")

    text = re.sub(
        r"\s*/\s*",
        "/",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def parse_number(value):

    value = value.strip()

    try:

        if " " in value:

            whole, fraction = value.split(
                maxsplit=1
            )

            return (
                float(whole)
                + float(Fraction(fraction))
            )

        if "/" in value:

            return float(Fraction(value))

        return float(value)

    except (
        ValueError,
        ZeroDivisionError
    ):

        return None


def clean_ingredient(text):

    text = text.strip()

    text = re.sub(
        r"^(?:of|a|an)\s+",
        "",
        text
    )

    text = UNKNOWN_QUANTITY_PATTERN.sub(
        "",
        text
    )

    preparation = []

    for word in PREPARATION_WORDS:

        pattern = (
            r"\b"
            + re.escape(word)
            + r"\b"
        )

        if re.search(pattern, text):

            preparation.append(word)

            text = re.sub(
                pattern,
                "",
                text
            )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    text = text.strip(" ,.;")

    return text, preparation


def parse_ingredient(raw_ingredient):

    text = normalize_text(
        raw_ingredient
    )

    result = {
        "raw_ingredient": raw_ingredient,
        "ingredient": "",
        "quantity": None,
        "quantity_min": None,
        "quantity_max": None,
        "unit": None,
        "grams": None,
        "preparation": [],
        "status": "unknown_quantity",
        "reason": None
    }

    if not text:

        result["status"] = "invalid"

        result["reason"] = "Empty ingredient"

        return result

    if UNKNOWN_QUANTITY_PATTERN.search(text):

        ingredient, preparation = clean_ingredient(
            text
        )

        result["ingredient"] = ingredient

        result["preparation"] = preparation

        result["reason"] = (
            "Quantity depends on preference"
        )

        return result

    if (
        "(" in text
        or ")" in text
        or re.search(r"\bor\b", text)
    ):

        result["ingredient"] = text

        result["status"] = "ambiguous"

        result["reason"] = (
            "Parenthetical or alternative quantity "
            "requires additional interpretation"
        )

        return result

    text = re.sub(
        r"^(?:about|approximately|approx\.?)\s+",
        "",
        text
    )

    range_match = RANGE_PATTERN.match(text)

    if range_match:

        lower = parse_number(
            range_match.group(1)
        )

        upper = parse_number(
            range_match.group(2)
        )

        if (
            lower is None
            or upper is None
            or lower <= 0
            or upper < lower
        ):

            result["status"] = "invalid"

            result["reason"] = "Invalid quantity range"

            return result

        result["quantity_min"] = lower

        result["quantity_max"] = upper

        result["status"] = "quantity_range"

        text = text[
            range_match.end():
        ].strip()

    else:

        quantity_match = QUANTITY_PATTERN.match(
            text
        )

        if not quantity_match:

            ingredient, preparation = clean_ingredient(
                text
            )

            result["ingredient"] = ingredient

            result["preparation"] = preparation

            result["reason"] = (
                "No explicit numerical quantity"
            )

            return result

        quantity = parse_number(
            quantity_match.group(1)
        )

        if quantity is None or quantity <= 0:

            result["status"] = "invalid"

            result["reason"] = "Invalid quantity"

            return result

        result["quantity"] = quantity

        result["quantity_min"] = quantity

        result["quantity_max"] = quantity

        result["status"] = "parsed"

        text = text[
            quantity_match.end():
        ].strip()

    unit_match = UNIT_PATTERN.match(text)

    if unit_match:

        unit = UNIT_ALIASES[
            unit_match.group(1)
        ]

        text = text[
            unit_match.end():
        ].strip()

    else:

        unit = "count"

    result["unit"] = unit

    if re.match(r"^\d", text):

        result["status"] = "ambiguous"

        result["reason"] = (
            "Multiple quantities require interpretation"
        )

        result["ingredient"] = text

        return result

    ingredient, preparation = clean_ingredient(
        text
    )

    result["ingredient"] = ingredient

    result["preparation"] = preparation

    if not ingredient:

        result["status"] = "invalid"

        result["reason"] = "Missing ingredient name"

        return result

    if result["status"] == "quantity_range":

        result["reason"] = (
            "Quantity range retained without "
            "assuming a single value"
        )

        return result

    if unit in MASS_FACTORS:

        result["grams"] = (
            result["quantity"]
            * MASS_FACTORS[unit]
        )

        result["status"] = "mass_resolved"

    else:

        result["reason"] = (
            "Ingredient-specific portion conversion required"
        )

    return result


if __name__ == "__main__":

    print("=" * 60)
    print("AUTOMATIC INGREDIENT QUANTITY EXTRACTION")
    print("=" * 60)

    tests = [
        "2 tablespoons olive oil",
        "1/2 cup sugar",
        "1 1/2 cups milk",
        "3 cloves garlic",
        "200 g chicken breast",
        "1 medium onion",
        "Salt to taste",
        "1.5 cups all-purpose flour",
        "½ teaspoon black pepper",
        "1½ cups water",
        "2-3 tablespoons butter",
        "1 to 2 cups cooked rice",
        "250 grams tomato",
        "1 kg potato",
        "8 oz chicken breast",
        "2 pounds carrots",
        "500 ml whole milk",
        "2 eggs",
        "3 large eggs",
        "1 pinch salt",
        "2 tablespoons finely chopped parsley",
        "1 cup onion, chopped",
        "1 tablespoon unsalted butter, melted",
        "1/4 cup grated parmesan cheese",
        "1 cup dried thyme",
        "1 teaspoon ground ginger",
        "2 teaspoons garlic powder",
        "1 (14 ounce) can tomatoes",
        "2 tablespoons olive oil or butter",
        "water as needed",
        "fresh thyme",
        "1/0 cup sugar"
    ]

    status_counts = {}

    for index, ingredient in enumerate(
        tests,
        1
    ):

        result = parse_ingredient(
            ingredient
        )

        status = result["status"]

        status_counts[status] = (
            status_counts.get(status, 0)
            + 1
        )

        print(
            f"\nTest {index}: {ingredient}"
        )

        print("Ingredient:", result["ingredient"])
        print("Quantity:", result["quantity"])
        print("Minimum:", result["quantity_min"])
        print("Maximum:", result["quantity_max"])
        print("Unit:", result["unit"])
        print("Grams:", result["grams"])
        print("Preparation:", result["preparation"])
        print("Status:", result["status"])
        print("Reason:", result["reason"])

    print("\n" + "=" * 60)
    print("QUANTITY PARSER TEST SUMMARY")
    print("=" * 60)

    print("Total tests:", len(tests))

    for status, count in status_counts.items():

        print(
            f"{status:25s}: {count}"
        )

    resolved = (
        status_counts.get("parsed", 0)
        + status_counts.get("mass_resolved", 0)
    )

    print(
        "\nSingle quantities extracted:",
        resolved
    )

    print(
        "Single quantity extraction coverage:",
        f"{resolved / len(tests) * 100:.2f}%"
    )

    print(
        "\nQuantity parser testing completed."
    )