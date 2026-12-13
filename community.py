
from database import (
    create_post,
    get_post,
    get_recent_posts,
    add_vote,
    get_top_posts
)


# Submit a new dish to the community
def submit_dish(
    user_id,
    username,
    dish_name,
    description,
    photo_file_id
):

    dish_name = dish_name.strip()

    if not dish_name:
        return {
            "success": False,
            "message": "Please provide a dish name."
        }

    if not photo_file_id:
        return {
            "success": False,
            "message": "Please upload a food photo."
        }

    post_id = create_post(
        user_id,
        username,
        dish_name,
        description,
        photo_file_id
    )

    return {
        "success": True,
        "post_id": post_id,
        "message": "Your dish was shared successfully!"
    }


# Get recent community dishes
def get_community_feed(limit=10):

    return get_recent_posts(limit)


# Get one dish
def get_dish_details(post_id):

    return get_post(post_id)


# Rate a dish
def rate_dish(post_id, user_id, rating):

    if not isinstance(rating, int) or not 1 <= rating <= 5:
        return {
            "success": False,
            "message": "Please choose a rating from 1 to 5."
        }

    return add_vote(post_id, user_id, rating)


# Get top-rated dishes
def get_leaderboard(limit=10):

    return get_top_posts(limit)


# Display dish information as text
def format_dish(post):

    if not post:
        return "Dish not found."

    name = post["dish_name"]
    username = post["username"] or "Community member"
    description = post["description"] or "No description provided."

    average = post.get("average_rating", 0)
    total_votes = post.get("total_votes", 0)

    if total_votes:
        rating_display = (
            f"⭐ {average:.1f}/5 "
            f"({total_votes} votes)"
        )
    else:
        rating_display = "⭐ Not rated yet"

    message = (
        f"🍽️ {name}\n\n"
        f"👤 Shared by: @{username}\n\n"
        f"📝 {description}\n\n"
        f"{rating_display}\n\n"
        f"🆔 Dish ID: {post['id']}"
    )

    return message


# Format the community leaderboard
def format_leaderboard(posts):

    if not posts:
        return "🏆 No dishes have been shared yet."

    message = "🏆 TOP-RATED COMMUNITY DISHES\n\n"

    for position, post in enumerate(posts, start=1):

        average = post["average_rating"]
        total_votes = post["total_votes"]

        message += (
            f"{position}. 🍽️ {post['dish_name']}\n"
            f"⭐ {average:.1f}/5 "
            f"({total_votes} votes)\n"
            f"🆔 Dish ID: {post['id']}\n\n"
        )

    return message
