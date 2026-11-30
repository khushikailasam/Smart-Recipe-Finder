import re
import unicodedata

UNITS = (
    r"tablespoons?|teaspoons?|tbsp|tsp|"
    r"cups?|ounces?|oz|pounds?|lbs?|"
    r"kilograms?|kg|grams?|g|"
    r"milliliters?|millilitres?|ml|"
    r"liters?|litres?|"
    r"pinches?|dashes?|"
    r"packages?|packets?|cans?|"
    r"bottles?|jars?|cloves?|"
    r"slices?|pieces?|sticks?|"
    r"bunches?|sprigs?"
)

DESCRIPTORS = {
    "fresh", "freshly", "finely", "coarsely",
    "roughly", "thinly", "thickly", "chopped",
    "diced", "minced", "sliced", "grated",
    "shredded", "crushed", "peeled",
    "large", "small", "medium",
    "skinless", "boneless",
    "halves", "cubed", "quartered"
}

ALIASES = {
    "tomatoes": "tomato",
    "onions": "onion",
    "potatoes": "potato",
    "carrots": "carrot",
    "eggs": "egg",
    "garlic cloves": "garlic",
    "clove garlic": "garlic",
    "cloves garlic": "garlic",
    "chicken breasts": "chicken breast",
    "chicken thighs": "chicken thigh",
    "green onions": "green onion",
    "bell peppers": "bell pepper",
    "green peppers": "green pepper",
    "red peppers": "red pepper",
    "mushrooms": "mushroom",
    "lemons": "lemon",
    "limes": "lime",
    "apples": "apple",
    "bananas": "banana",
    "scallions": "green onion",
    "scallion": "green onion",
    "spring onions": "green onion",
    "spring onion": "green onion",
    "coriander leaves": "cilantro",
    "fresh coriander leaves": "cilantro",
    "aubergine": "eggplant",
    "aubergines": "eggplant",
    "courgette": "zucchini",
    "courgettes": "zucchini",
    "capsicum": "bell pepper",
    "garbanzo beans": "chickpeas",
    "confectioners sugar": "powdered sugar",
    "icing sugar": "powdered sugar"
}


def normalize_ingredient(ingredient):

    if not isinstance(ingredient, str):
        return ""

    text = unicodedata.normalize(
        "NFKC", ingredient
    ).lower()

    text = text.replace("⁄", "/")

    text = re.sub(
        r"\badvertisement\b", "", text
    )

    text = re.sub(r"\([^)]*\)", " ", text)

    text = re.sub(
        r"^(?:\s*(?:\d+(?:[./]\d+)?|"
        r"\d+\s+\d+/\d+)\s*)+",
        "",
        text
    )

    text = re.sub(
        r"^\s*(?:to|-|–)\s*\d+(?:/\d+)?",
        "",
        text
    )

    text = re.sub(
        rf"^\s*(?:{UNITS})\b\.?",
        "",
        text
    )

    text = re.sub(
        r"^\s*(?:of|a|an)\s+",
        "",
        text
    )

    text = re.sub(
        r"\b(?:to taste|as needed|"
        r"for garnish|for serving|"
        r"for decoration|optional)\b",
        "",
        text
    )

    text = re.sub(
        r"^\s*garnish\s*:\s*",
        "",
        text
    )

    text = re.sub(r"[,;:]", " ", text)

    text = re.sub(
        r"[^\w\s'-]",
        " ",
        text
    )

    words = [
        word for word in text.split()
        if word not in DESCRIPTORS
    ]

    text = " ".join(words).strip()

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    text = ALIASES.get(text, text)

    return text


if __name__ == "__main__":

    samples = [
        "2 tablespoons butter",
        "1 onion, finely diced",
        "4 skinless, boneless chicken breast halves",
        "1/2 cup chopped parsley",
        "3 cloves garlic, minced",
        "2 cups fresh tomatoes",
        "1 teaspoon salt",
        "1 tablespoon olive oil",
        "2 large eggs",
        "1/4 cup heavy cream",
        "1 1/2 cups sugar",
        "2 tablespoons garlic powder",
        "3 tablespoons coconut oil",
        "2 fresh spring onions",
        "Salt to taste",
        "ADVERTISEMENT"
    ]

    print("=" * 60)
    print("INGREDIENT NORMALIZATION TEST")
    print("=" * 60)

    for ingredient in samples:

        normalized = normalize_ingredient(
            ingredient
        )

        print("\nOriginal:", ingredient)
        print("Normalized:", normalized)

    print("\nNormalization test completed.")