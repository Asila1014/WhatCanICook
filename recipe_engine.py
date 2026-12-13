
import json
from pathlib import Path


# Load recipes from JSON database
def load_recipe_data():
    file_path = Path(__file__).parent / "recipes.json"

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# Normalize ingredient names
def normalize_ingredient(name, aliases):
    name = name.strip().lower()
    return aliases.get(name, name)


# Validate ingredients
def validate_ingredients(ingredients, recipe_data):

    if isinstance(ingredients, str):
        ingredients = ingredients.split(",")

    aliases = recipe_data["ingredient_aliases"]

    known_ingredients = {
        item["name"]
        for recipe in recipe_data["recipes"]
        for item in recipe["ingredients"]
    }

    normalized = []

    for ingredient in ingredients:
        if ingredient.strip():
            name = normalize_ingredient(ingredient, aliases)

            if name not in normalized:
                normalized.append(name)

    if not normalized:
        return {
            "valid": False,
            "ingredients": [],
            "unknown": [],
            "error": "Please enter at least one ingredient."
        }

    unknown = [
        item for item in normalized
        if item not in known_ingredients
    ]

    if unknown:
        return {
            "valid": False,
            "ingredients": normalized,
            "unknown": unknown,
            "error": "Some ingredients are not in our database."
        }

    return {
        "valid": True,
        "ingredients": normalized,
        "unknown": [],
        "error": None
    }


# Calculate recipe match percentage
def calculate_match_score(recipe, available_ingredients):

    required = {
        item["name"] for item in recipe["ingredients"]
    }

    if not required:
        return 0

    matched = required.intersection(available_ingredients)

    return round((len(matched) / len(required)) * 100, 2)


# Create a shopping list
def make_shopping_list(recipe, available_ingredients):

    available_ingredients = set(available_ingredients)

    return [
        item["name"]
        for item in recipe["ingredients"]
        if item["name"] not in available_ingredients
    ]


# Create a detailed shopping list
def make_detailed_shopping_list(recipe, available_ingredients):

    available_ingredients = set(available_ingredients)

    shopping_list = []

    for item in recipe["ingredients"]:

        if item["name"] not in available_ingredients:

            shopping_list.append({
                "name": item["name"],
                "quantity": item["quantity"],
                "unit": item["unit"]
            })

    return shopping_list


# Scale recipe quantities
def scale_recipe(recipe, requested_servings):

    if not isinstance(requested_servings, int) or requested_servings <= 0:
        raise ValueError("Servings must be a positive whole number.")

    original_servings = recipe["servings"]

    factor = requested_servings / original_servings

    scaled_ingredients = []

    for item in recipe["ingredients"]:

        scaled_item = item.copy()

        scaled_item["quantity"] = round(
            item["quantity"] * factor, 2
        )

        scaled_ingredients.append(scaled_item)

    return {
        "name": recipe["name"],
        "servings": requested_servings,
        "ingredients": scaled_ingredients,
        "instructions": recipe["instructions"]
    }


# Find and rank matching recipes
def find_matches(available_ingredients, recipe_data, use_soon=None):

    if use_soon is None:
        use_soon = set()

    available_ingredients = set(available_ingredients)
    use_soon = set(use_soon)

    results = []

    for recipe in recipe_data["recipes"]:

        score = calculate_match_score(
            recipe,
            available_ingredients
        )

        if score == 0:
            continue

        matched = [
            item["name"]
            for item in recipe["ingredients"]
            if item["name"] in available_ingredients
        ]

        missing = make_shopping_list(
            recipe,
            available_ingredients
        )

        # Add 10 ranking points if a Use Soon
        # ingredient is included in the recipe
        bonus = 10 if set(matched) & use_soon else 0

        priority_score = min(100, score + bonus)

        results.append({
            "recipe": recipe,
            "match_score": score,
            "priority_score": priority_score,
            "matched_ingredients": matched,
            "missing_ingredients": missing
        })

    results.sort(
        key=lambda item: (
            item["priority_score"],
            item["match_score"]
        ),
        reverse=True
    )

    return results
