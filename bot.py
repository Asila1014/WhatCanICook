


import os
import logging

from dotenv import load_dotenv
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)


from recipe_engine import (
    
    load_recipe_data,
    validate_ingredients,
    find_matches,
    scale_recipe,
    make_detailed_shopping_list
)
from database import init_db, save_recipe, get_saved_recipes, remove_saved_recipe

from community import (
    submit_dish,
    get_community_feed,
    get_dish_details,
    rate_dish,
    get_leaderboard,
    format_dish,
    format_leaderboard
)

# Load private Telegram API token
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# Load recipe database
RECIPE_DATA = load_recipe_data()

# Main menu
MAIN_MENU = [
    ["🥕 Find Recipes", "🛒 Shopping List"],
    ["♻️ Use Soon", "📖 My Recipes"],
    ["📸 Share My Dish", "👀 Explore Dishes"],
    ["🏆 Top Rated Dishes"]
]

keyboard = ReplyKeyboardMarkup(
    MAIN_MENU,
    resize_keyboard=True
)


# Start command
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    context.user_data.clear()

    welcome_message = (
        "🍳 Welcome to What Can I Cook!\n\n"
        "Your smart kitchen assistant!\n\n"
        "🥕 Find recipes from your ingredients\n"
        "🛒 Create shopping lists\n"
        "♻️ Reduce food waste\n"
        "🍽️ Discover meals from other users\n\n"
        "What would you like to do today?"
    )

    await update.message.reply_text(
        welcome_message,
        reply_markup=keyboard
    )

# Help command
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    help_message = (
        "🍳 What Can I Cook? — Help Center\n\n"
        "🥕 Find Recipes — Find meals using your available ingredients.\n\n"
        "🛒 Shopping List — Create a list of missing ingredients.\n\n"
        "♻️ Use Soon — Prioritize ingredients before they expire.\n\n"
        "❤️ My Recipes — View your saved recipes.\n\n"
        "📸 Share My Dish — Share photos of your homemade meals.\n\n"
        "👀 Explore Dishes — Discover dishes shared by the community.\n\n"
        "🏆 Top Rated Dishes — See the community's favorite dishes.\n\n"
        "Choose an option from the menu to get started! ❤️"
    )

    await update.message.reply_text(
        help_message,
        reply_markup=keyboard
    )


# Display recipe instructions and quantities
def format_recipe(recipe):
    text = f"🍳 {recipe['name']}\n\n"
    text += f"👥 Servings: {recipe['servings']}\n\n"
    text += "🥕 Ingredients:\n"

    for item in recipe["ingredients"]:
        text += (
            f"• {item['name']}: "
            f"{item['quantity']} {item['unit']}\n"
        )

    text += "\n👩‍🍳 Cooking instructions:\n"

    for number, instruction in enumerate(
        recipe["instructions"], start=1
    ):
        text += f"{number}. {instruction}\n"

    text += (
        "\n⚠️ Check ingredients for allergies "
        "and make sure food is safely prepared."
    )

    return text


async def handle_shopping_ingredients(update, context):

    user_input = update.message.text

    validation = validate_ingredients(
        user_input,
        RECIPE_DATA
    )

    if not validation["valid"]:
        await update.message.reply_text(
            validation["error"] +
            "\nPlease enter known ingredients separated by commas."
        )
        return

    ingredients = validation["ingredients"]

    context.user_data["shopping_ingredients"] = ingredients

    matches = find_matches(ingredients, RECIPE_DATA)
    if not matches:
        await update.message.reply_text(
            "No matching recipes found. Try more ingredients."
        )
        context.user_data.clear()
        return

    context.user_data["shopping_matches"] = matches
    context.user_data["stage"] = "shopping_choose_recipe"

    message = "🛒 Choose a recipe for your shopping list:\n\n"

    for number, item in enumerate(matches[:5], start=1):
        message += (
            f"{number}. {item['recipe']['name']}\n"
            f"Match: {item['match_score']}%\n\n"
        )

    message += "Send the recipe number."

    await update.message.reply_text(message)


# Function 2 — Select recipe and generate shopping list
async def handle_shopping_selection(update, context):

    choice = update.message.text.strip()
    matches = context.user_data.get("shopping_matches", [])

    if not choice.isdigit():
        await update.message.reply_text(
            "Please enter a recipe number."
        )
        return

    number = int(choice)

    if number < 1 or number > min(len(matches), 5):
        await update.message.reply_text(
            "Invalid recipe number. Please try again."
        )
        return

    selected = matches[number - 1]

    recipe = selected["recipe"]
    available = context.user_data["shopping_ingredients"]

    shopping_list = make_detailed_shopping_list(
        recipe,
        available
    )

    message = f"🛒 Shopping List: {recipe['name']}\n\n"

    if not shopping_list:
        message += (
            "🎉 You already have all the required ingredients!\n"
            "Nothing to buy."
        )
    else:
        message += "You need to buy:\n\n"

        for item in shopping_list:
            message += (
                f"☐ {item['name'].title()}: "
                f"{item['quantity']} {item['unit']}\n"
            )

    message += (
        "\n💡 Tip: Check your kitchen before shopping!"
    )

    await update.message.reply_text(
        message,
        reply_markup=keyboard
    )

    context.user_data.clear()


# Function 3 — Use Soon priority
async def handle_use_soon(update, context):

    stage = context.user_data.get("stage")

    if stage == "use_soon_ingredients":

        validation = validate_ingredients(
            update.message.text,
            RECIPE_DATA
        )

        if not validation["valid"]:
            await update.message.reply_text(
                validation["error"] +
                "\nPlease enter known ingredients separated by commas."
            )
            return

        context.user_data["available_ingredients"] = (
            validation["ingredients"]
        )

        context.user_data["stage"] = "use_soon_select"

        await update.message.reply_text(
            "♻️ Which ingredients should we prioritize?\n\n"
            "Enter the ingredients you need to use soon.\n"
            "They must be included in your available ingredients.\n\n"
            "Example: spinach, tomatoes"
        )

        return

    if stage == "use_soon_select":

        available = context.user_data["available_ingredients"]

        validation = validate_ingredients(
            update.message.text,
            RECIPE_DATA
        )

        if not validation["valid"]:
            await update.message.reply_text(
                validation["error"] +
                "\nPlease enter known ingredients separated by commas."
            )
            return

        use_soon = set(validation["ingredients"])

        unavailable = use_soon - set(available)

        if unavailable:
            await update.message.reply_text(
                "These ingredients are not in your available list: "
                + ", ".join(sorted(unavailable))
                + "\nPlease enter only ingredients you already have."
            )
            return

        matches = find_matches(
            available,
            RECIPE_DATA,
            use_soon=use_soon
        )

        if not matches:
            await update.message.reply_text(
                "No matching recipes found."
            )
            context.user_data.clear()
            return

        message = "♻️ Recipes prioritizing your Use Soon ingredients:\n\n"

        for number, item in enumerate(matches[:5], start=1):

            recipe = item["recipe"]

            priority_used = (
                set(item["matched_ingredients"]) & use_soon
            )

            message += (
                f"{number}. 🍳 {recipe['name']}\n"
                f"Actual match: {item['match_score']}%\n"
                f"Ranking score: {item['priority_score']}%\n"
            )

            if priority_used:
                message += (
                    "♻️ Uses soon: "
                    + ", ".join(sorted(priority_used))
                    + "\n"
                )

            if item["missing_ingredients"]:
                message += (
                    "Missing: "
                    + ", ".join(item["missing_ingredients"])
                    + "\n"
                )
            else:
                message += "You have all ingredients!\n"

            message += "\n"

        message += (
            "💚 These suggestions help you use ingredients "
            "before they go to waste."
        )

        await update.message.reply_text(
            message,
            reply_markup=keyboard
        )

        context.user_data.clear()
    stage = context.user_data.get("stage")

    if stage == "shopping_ingredients":
        await handle_shopping_ingredients(update, context)
        return

    if stage == "shopping_choose_recipe":
        await handle_shopping_selection(update, context)
        return

    if stage in ("use_soon_ingredients", "use_soon_select"):
        await handle_use_soon(update, context)
        return

# Handle ingredient input
async def handle_ingredients(update, context):

    user_input = update.message.text

    validation = validate_ingredients(
        user_input,
        RECIPE_DATA
    )

    if not validation["valid"]:

        error_message = validation["error"]

        if validation["unknown"]:
            error_message += (
                "\n\nUnknown ingredients: "
                + ", ".join(validation["unknown"])
            )

        error_message += (
            "\n\nPlease enter known ingredients "
            "separated by commas."
        )

        await update.message.reply_text(error_message)
        return

    ingredients = validation["ingredients"]

    matches = find_matches(
        ingredients,
        RECIPE_DATA
    )

    if not matches:
        await update.message.reply_text(
            "I couldn't find a matching recipe.\n"
            "Try entering more ingredients."
        )
        return

    # Store results for the next conversation step
    context.user_data["matches"] = matches
    context.user_data["stage"] = "choose_recipe"

    message = "🔎 Here are your matching recipes!\n\n"

    for number, item in enumerate(matches[:5], start=1):

        recipe = item["recipe"]

        message += (
            f"{number}. 🍳 {recipe['name']}\n"
            f"Match: {item['match_score']}%\n"
        )

        if item["missing_ingredients"]:
            message += (
                "Missing: "
                + ", ".join(item["missing_ingredients"])
                + "\n"
            )
        else:
            message += "You have all required ingredients! 🎉\n"

        message += "\n"

    message += (
        "Reply with the recipe number "
        "you want to cook (1, 2, 3...)."
    )

    await update.message.reply_text(message)


# Handle recipe selection
async def choose_recipe(update, context):

    choice = update.message.text.strip()

    if not choice.isdigit():
        await update.message.reply_text(
            "Please enter a recipe number, such as 1 or 2."
        )
        return

    number = int(choice)

    matches = context.user_data.get("matches", [])

    if number < 1 or number > min(len(matches), 5):
        await update.message.reply_text(
            "That recipe number is not available. "
            "Please choose a number from the list."
        )
        return

    selected = matches[number - 1]["recipe"]

    context.user_data["selected_recipe"] = selected
    context.user_data["stage"] = "servings"

    await update.message.reply_text(
        f"🍳 You selected: {selected['name']}\n\n"
        f"The original recipe serves {selected['servings']} people.\n\n"
        "How many servings would you like?"
    )


# Handle serving quantity
async def choose_servings(update, context):

    value = update.message.text.strip()

    try:
        servings = int(value)

        if servings <= 0:
            raise ValueError

        if servings > 100:
            await update.message.reply_text(
                "Please enter a reasonable serving count "
                "between 1 and 100."
            )
            return

    except ValueError:
        await update.message.reply_text(
            "Please enter a positive whole number of servings."
        )
        return

    recipe = context.user_data["selected_recipe"]

    scaled = scale_recipe(recipe, servings)

    context.user_data["selected_recipe"] = recipe
    context.user_data["stage"] = "recipe_displayed"

    save_button = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "❤️ Save Recipe",
            callback_data=f"save_recipe_{recipe['id']}"
        )]
    ])

    await update.message.reply_text(
        format_recipe(scaled),
        reply_markup=save_button
    )

    context.user_data.clear()


# Receive a food photo
async def handle_community_photo(update, context):

    if context.user_data.get("stage") != "community_photo":
        await update.message.reply_text(
            "Please select 📸 Share My Dish from the main menu first.",
            reply_markup=keyboard
        )
        return

    # Get the highest-resolution Telegram photo
    photo = update.message.photo[-1]

    context.user_data["community_photo_id"] = photo.file_id
    context.user_data["stage"] = "community_dish_name"

    await update.message.reply_text(
        "📸 Beautiful! Your photo has been received.\n\n"
        "What is the name of your dish?\n\n"
        "Example: Homemade Chicken Pasta"
    )


# Receive the dish name
async def handle_community_dish_name(update, context):

    dish_name = update.message.text.strip()

    if not dish_name or len(dish_name) > 100:
        await update.message.reply_text(
            "Please enter a dish name between 1 and 100 characters."
        )
        return

    context.user_data["community_dish_name"] = dish_name
    context.user_data["stage"] = "community_description"

    await update.message.reply_text(
        "📝 Tell us something about your dish!\n\n"
        "You can describe the ingredients or cooking method.\n\n"
        "If you don't want to add a description, type SKIP."
    )


# Display recent community dishes
async def show_community_dishes(update, context):

    posts = get_community_feed(10)

    if not posts:
        await update.message.reply_text(
            "🍽️ No dishes have been shared yet.\n\n"
            "Be the first to share your meal!",
            reply_markup=keyboard
        )
        return

    for post in posts:

        caption = format_dish(post)

        # Users cannot rate their own dishes
        if post["user_id"] == update.effective_user.id:
            await update.message.reply_photo(
                photo=post["photo_file_id"],
                caption=caption
            )
            continue

        buttons = [
            [
                InlineKeyboardButton(
                    f"⭐ {rating}",
                    callback_data=f"rate:{post['id']}:{rating}"
                )
                for rating in range(1, 6)
            ]
        ]

        await update.message.reply_photo(
            photo=post["photo_file_id"],
            caption=caption,
            reply_markup=InlineKeyboardMarkup(buttons)
        )

# Handle star-rating button clicks
async def handle_rating(update, context):

    query = update.callback_query

    await query.answer()

    try:
        _, post_id, rating = query.data.split(":")

        post_id = int(post_id)
        rating = int(rating)

    except (ValueError, AttributeError):
        await query.message.reply_text(
            "Invalid rating request."
        )
        return

    result = rate_dish(
        post_id=post_id,
        user_id=query.from_user.id,
        rating=rating
    )

    if result["success"]:

        post = get_dish_details(post_id)

        await query.message.reply_text(
            f"⭐ You rated {post['dish_name']} "
            f"{rating}/5 stars!\n\n"
            "Thank you for participating!"
        )

    else:

        await query.message.reply_text(
            f"⚠️ {result['message']}"
        )


# Display the community leaderboard
async def show_top_dishes(update, context):

    posts = get_leaderboard(10)

    message = format_leaderboard(posts)

    await update.message.reply_text(
        message,
        reply_markup=keyboard
    )


# Receive the dish description and publish the post
async def handle_community_description(update, context):

    description = update.message.text.strip()

    if description.upper() == "SKIP":
        description = ""

    if len(description) > 500:
        await update.message.reply_text(
            "Your description is too long. Please use 500 characters or fewer."
        )
        return

    user = update.effective_user
    dish_name = context.user_data["community_dish_name"]

    result = submit_dish(
        user_id=user.id,
        username=user.username or user.first_name,
        dish_name=dish_name,
        description=description,
        photo_file_id=context.user_data["community_photo_id"]
    )

    context.user_data.clear()

    if result["success"]:
        await update.message.reply_text(
            "🎉 Your dish has been shared with the community!\n\n"
            f"🍽️ Dish: {dish_name}\n"
            f"🆔 Post ID: {result['post_id']}\n\n"
            "Other users can now discover and rate your dish!",
            reply_markup=keyboard
        )
    else:
        await update.message.reply_text(
            result["message"],
            reply_markup=keyboard
        )


# Handle menu buttons and conversation messages

async def handle_menu(update, context):

    choice = update.message.text.strip()

    menu_buttons = [
        "🥕 Find Recipes",
        "🛒 Shopping List",
        "♻️ Use Soon",
        "📖 My Recipes",
        "📸 Share My Dish",
        "👀 Explore Dishes",
        "🏆 Top Rated Dishes"
    ]

    # If a menu button is selected, start a new action
    if choice in menu_buttons:
        context.user_data.clear()

        if choice == "🥕 Find Recipes":
            context.user_data["stage"] = "ingredients"
            await update.message.reply_text(
                "🥕 What ingredients do you have at home?\n\n"
                "Enter them separated by commas.\n\n"
                "Example: eggs, potatoes, onions"
            )
            return

        elif choice == "🛒 Shopping List":
            context.user_data["stage"] = "shopping_ingredients"
            await update.message.reply_text(
                "🛒 Let's create your shopping list!\n\n"
                "First, tell me which ingredients you already have.\n\n"
                "Example: eggs, potatoes, onions"
            )
            return

        elif choice == "♻️ Use Soon":
            context.user_data["stage"] = "use_soon_ingredients"
            await update.message.reply_text(
                "♻️ Let's reduce food waste!\n\n"
                "Enter all ingredients you currently have.\n\n"
                "Example: eggs, potatoes, spinach, tomatoes"
            )
            return

        elif choice == "📖 My Recipes":
            saved = get_saved_recipes(update.effective_user.id)

            if not saved:
                await update.message.reply_text(
                    "📖 You haven't saved any recipes yet.\n\n"
                    "Find a recipe and save your favorites!"
                )
                return

            recipes = load_recipe_data()["recipes"]
            saved_ids = [row["recipe_id"] for row in saved]

            for recipe in recipes:
                if recipe["id"] in saved_ids:
                    await update.message.reply_text(
                        f"❤️ {recipe['name']}\n"
                        f"Recipe ID: {recipe['id']}"
                    )
            return

        elif choice == "📸 Share My Dish":
            context.user_data["stage"] = "community_photo"
            await update.message.reply_text(
                "📸 What did you cook today?\n\n"
                "Send me a photo of your dish!"
            )
            return

        elif choice == "👀 Explore Dishes":
            await show_community_dishes(update, context)
            return

        elif choice == "🏆 Top Rated Dishes":
            await show_top_dishes(update, context)
            return

    # Continue the active conversation
    stage = context.user_data.get("stage")

    if stage == "community_dish_name":
        await handle_community_dish_name(update, context)
        return

    if stage == "community_description":
        await handle_community_description(update, context)
        return

    if stage == "shopping_ingredients":
        await handle_shopping_ingredients(update, context)
        return

    if stage == "shopping_choose_recipe":
        await handle_shopping_selection(update, context)
        return

    if stage in ("use_soon_ingredients", "use_soon_select"):
        await handle_use_soon(update, context)
        return

    if stage == "ingredients":
        await handle_ingredients(update, context)
        return

    if stage == "choose_recipe":
        await choose_recipe(update, context)
        return

    if stage == "servings":
        await choose_servings(update, context)
        return

    await update.message.reply_text(
        "Please select an option from the menu.",
        reply_markup=keyboard
    )
# Save a recipe when the button is pressed
async def handle_save_recipe(update, context):

    query = update.callback_query
    await query.answer()

    recipe_id = int(query.data.replace("save_recipe_", ""))
    user_id = query.from_user.id

    success = save_recipe(user_id, recipe_id)

    if success:
        await query.message.reply_text(
            "❤️ Recipe saved successfully!\n\n"
            "You can find it in 📖 My Recipes."
        )
    else:
        await query.message.reply_text(
            "ℹ️ This recipe is already in your saved recipes."
        )
         # Shopping command
async def shopping_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["stage"] = "shopping_ingredients"
    await update.message.reply_text(
        "🛒 Enter the ingredients you have, separated by commas:"
    )
    # Recipes command
async def recipes_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["stage"] = "ingredients"
    await update.message.reply_text(
        "🥕 Enter the ingredients you have, separated by commas:"
    )
    # Use Soon command
async def use_soon_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["stage"] = "use_soon_ingredients"
    await update.message.reply_text(
        "♻️ Enter the ingredients you want to use soon, separated by commas:"
    )
    # My Recipes command
async def my_recipes_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    saved = get_saved_recipes(update.effective_user.id)

    if not saved:
        await update.message.reply_text(
            "📖 You haven't saved any recipes yet.\n\n"
            "Find a recipe and save your favorites!"
        )
        return

    recipes = load_recipe_data()["recipes"]
    saved_ids = [row["recipe_id"] for row in saved]

    for recipe in recipes:
        if recipe["id"] in saved_ids:
            await update.message.reply_text(
                f"❤️ {recipe['name']}\n"
                f"Recipe ID: {recipe['id']}"
            )
            # Share Dish command
async def share_dish_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["stage"] = "community_photo"
    await update.message.reply_text(
        "📸 Send a photo of the dish you cooked today!"
    )
    # Explore command
async def explore_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dishes = get_community_feed()

    if not dishes:
        await update.message.reply_text(
            "👀 No dishes shared yet. Be the first to share one!"
        )
        return

    for dish in dishes:
        await update.message.reply_text(format_dish(dish))
        # Top Rated command
async def top_rated_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    leaderboard = get_leaderboard()

    if not leaderboard:
        await update.message.reply_text(
            "🏆 No rated dishes yet. Be the first to share a dish!"
        )
        return

    await update.message.reply_text(format_leaderboard(leaderboard))
# Main function
def main():

    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN is missing from .env file!")
    init_db()
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("recipes", recipes_command))
    app.add_handler(CommandHandler("shopping", shopping_command))
    app.add_handler(CommandHandler("use_soon", use_soon_command))
    app.add_handler(CommandHandler("my_recipes", my_recipes_command))
    app.add_handler(CommandHandler("share_dish", share_dish_command))
    app.add_handler(CommandHandler("explore", explore_command))
    app.add_handler(CommandHandler("top_rated", top_rated_command))
    # Receive food photos
    app.add_handler(
        MessageHandler(
            filters.PHOTO,
            handle_community_photo
        )
    )

    # Handle star-rating buttons
    app.add_handler(
        CallbackQueryHandler(
            handle_rating,
            pattern=r"^rate:\d+:[1-5]$"
        )
    )
    # Handle saved recipe buttons
    app.add_handler(
        CallbackQueryHandler(
            handle_save_recipe,
            pattern=r"^save_recipe_\d+$"
        )
    )
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_menu
        )
    )

    print("What Can I Cook? bot is running!")

    app.run_polling()


if __name__ == "__main__":
    main()
