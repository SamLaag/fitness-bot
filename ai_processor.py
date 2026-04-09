import os
import json
import re
from anthropic import Anthropic

client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

CLASSIFY_PROMPT = """You are a fitness tracking assistant. Classify the user's message into one of these categories:
- MEAL: they are logging food or drink
- WORKOUT: they are logging exercise or gym session
- WEIGHT: they are logging their body weight
- QUERY_TODAY: they want to know today's food/calorie totals
- QUERY_WORKOUT: they want to know about today's or recent workouts  
- QUERY_WEEK: they want a weekly summary
- WEIGHT_HISTORY: they want to see their weight trend
- REMINDER_ON: they want to turn on daily reminders
- REMINDER_OFF: they want to turn off daily reminders
- UNKNOWN: none of the above

Reply with ONLY the category word, nothing else."""

MEAL_PROMPT = """You are a nutrition expert. The user logged a meal. Extract structured data.

User message: "{message}"

Reply ONLY with a JSON object (no markdown, no extra text):
{{
  "description": "clean description of what was eaten",
  "calories": <integer estimate, or null if truly unknown>,
  "protein_g": <float grams, or null>,
  "carbs_g": <float grams, or null>,
  "fat_g": <float grams, or null>,
  "confirmation": "friendly one-line confirmation message e.g. 'Logged! Chicken & rice — ~520 cal, 45g protein 💪'"
}}

For calories/macros, give your best estimate based on typical serving sizes. 
If they specify quantities (e.g. "200g chicken"), use those.
Use Australian/metric units."""

WORKOUT_PROMPT = """You are a personal trainer. The user logged a workout. Extract structured data.

User message: "{message}"

Reply ONLY with a JSON object (no markdown, no extra text):
{{
  "description": "clean summary of the workout",
  "duration_min": <integer minutes, or null if not mentioned>,
  "muscle_groups": "comma-separated list e.g. chest,shoulders,triceps",
  "exercises": "brief list of exercises mentioned e.g. bench press, incline dumbbell, cable fly",
  "confirmation": "friendly one-line confirmation e.g. 'Chest day logged! 45 min session 🏋️'"
}}"""

WEIGHT_PROMPT = """The user is logging their body weight.

User message: "{message}"

Reply ONLY with a JSON object:
{{
  "weight_kg": <float — convert to kg if they said lbs, else null>,
  "notes": "any notes they added",
  "confirmation": "friendly one-line confirmation e.g. 'Weight logged: 82.5 kg ✅'"
}}"""

SUMMARY_PROMPT = """You are a supportive fitness coach. Generate a motivating weekly summary.

Data for the past 7 days:

MEALS:
{meals_data}

WORKOUTS:
{workouts_data}

Write a concise, friendly Telegram message (use emojis, keep it under 300 words).
Include:
- Total calories consumed this week and daily average
- Top protein sources
- Number of gym sessions and which muscle groups were hit
- One specific positive observation
- One small, actionable suggestion for next week

Use plain text with emojis — no markdown headers."""


def classify_message(text: str) -> str:
    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=20,
        messages=[
            {"role": "user", "content": f"{CLASSIFY_PROMPT}\n\nUser message: {text}"}
        ]
    )
    return resp.content[0].text.strip().upper()


def _parse_json_response(text: str) -> dict:
    """Safely parse JSON from Claude response, stripping any accidental markdown."""
    text = text.strip()
    # Remove ```json fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def parse_meal(message: str) -> dict:
    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=300,
        messages=[
            {"role": "user", "content": MEAL_PROMPT.format(message=message)}
        ]
    )
    return _parse_json_response(resp.content[0].text)


def parse_workout(message: str) -> dict:
    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=300,
        messages=[
            {"role": "user", "content": WORKOUT_PROMPT.format(message=message)}
        ]
    )
    return _parse_json_response(resp.content[0].text)


def parse_weight(message: str) -> dict:
    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=200,
        messages=[
            {"role": "user", "content": WEIGHT_PROMPT.format(message=message)}
        ]
    )
    return _parse_json_response(resp.content[0].text)


def generate_weekly_summary(meals: list, workouts: list) -> str:
    meals_text = "\n".join([
        f"- {m['logged_at'][:10]}: {m['description']} ({m['calories'] or '?'} cal, "
        f"{m['protein_g'] or '?'}g protein)"
        for m in meals
    ]) or "No meals logged this week."

    workouts_text = "\n".join([
        f"- {w['logged_at'][:10]}: {w['description']} "
        f"({w['duration_min'] or '?'} min, {w['muscle_groups'] or 'unknown muscles'})"
        for w in workouts
    ]) or "No workouts logged this week."

    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        messages=[
            {"role": "user", "content": SUMMARY_PROMPT.format(
                meals_data=meals_text,
                workouts_data=workouts_text
            )}
        ]
    )
    return resp.content[0].text.strip()
