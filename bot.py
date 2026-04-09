import os
import logging
from datetime import time, timezone

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ContextTypes, filters
)

import database as db
import ai_processor as ai

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO
)
log = logging.getLogger(__name__)

# ── Helpers ────────────────────────────────────────────────────────────────

def _user_id(update: Update) -> int:
    return update.effective_user.id

def _macro_bar(calories: int, protein: float, carbs: float, fat: float) -> str:
    p = protein or 0
    c = carbs or 0
    f = fat or 0
    total_g = p + c + f
    if total_g == 0:
        return ""
    pb = round((p / total_g) * 10)
    cb = round((c / total_g) * 10)
    fb = 10 - pb - cb
    return (
        f"🔵 Protein  {'█' * pb}{'░' * (10 - pb)}  {p:.0f}g\n"
        f"🟡 Carbs    {'█' * cb}{'░' * (10 - cb)}  {c:.0f}g\n"
        f"🔴 Fat      {'█' * fb}{'░' * (10 - fb)}  {f:.0f}g"
    )

# ── Commands ───────────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.upsert_user(user.id, user.username or "", user.first_name or "")
    name = user.first_name or "there"
    await update.message.reply_text(
        f"Hey {name}! 👋 I'm your fitness tracking buddy.\n\n"
        "Just talk to me naturally — no commands needed:\n\n"
        "🥗  *Logging food:*\n"
        '    "had oats and a banana for breakfast"\n'
        '    "chicken breast 200g, rice, broccoli"\n\n'
        "🏋️  *Logging workouts:*\n"
        '    "just did 45min chest and shoulders"\n'
        '    "bench 100kg 4x5, rows 80kg 4x8"\n\n'
        "⚖️  *Logging weight:*\n"
        '    "weighed in at 83.5kg"\n\n'
        "📊  *Getting summaries:*\n"
        '    "what did I eat today?"\n'
        '    "how was my week?"\n\n'
        "Commands: /today  /week  /help",
        parse_mode="Markdown"
    )

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Commands*\n\n"
        "/today — today's calories & workouts\n"
        "/week  — 7-day summary\n"
        "/weight — weight history (last 30 days)\n"
        "/reminders on|off — toggle daily check-ins\n"
        "/help  — this message\n\n"
        "Or just chat naturally — I understand plain English!",
        parse_mode="Markdown"
    )

async def cmd_today(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = _user_id(update)
    totals = db.get_daily_totals(uid)
    meals = db.get_meals_today(uid)
    workouts = db.get_workouts_today(uid)

    cal = totals.get("total_calories") or 0
    prot = totals.get("total_protein") or 0
    carbs = totals.get("total_carbs") or 0
    fat = totals.get("total_fat") or 0
    count = totals.get("meal_count") or 0

    meal_lines = "\n".join([f"  • {m['description']} ({m['calories'] or '?'} cal)" for m in meals]) or "  Nothing logged yet"
    workout_lines = "\n".join([f"  • {w['description']}" for w in workouts]) or "  No workouts yet today"

    bar = _macro_bar(cal, prot, carbs, fat)

    await update.message.reply_text(
        f"📅 *Today so far*\n\n"
        f"🔥 *{cal} calories* across {count} meal{'s' if count != 1 else ''}\n\n"
        f"*Meals:*\n{meal_lines}\n\n"
        f"*Workouts:*\n{workout_lines}\n\n"
        + (f"*Macros:*\n{bar}" if bar else ""),
        parse_mode="Markdown"
    )

async def cmd_week(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = _user_id(update)
    await update.message.reply_text("⏳ Generating your weekly summary…")
    meals = db.get_meals_this_week(uid)
    workouts = db.get_workouts_this_week(uid)
    summary = ai.generate_weekly_summary(
        [dict(m) for m in meals],
        [dict(w) for w in workouts]
    )
    await update.message.reply_text(summary)

async def cmd_weight(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = _user_id(update)
    history = db.get_weight_history(uid, days=30)
    if not history:
        await update.message.reply_text("No weight entries logged yet.\n\nSay something like: \"weighed in at 83kg\"")
        return
    lines = [f"  {w['logged_at'][:10]}  →  {w['weight_kg']} kg" for w in history]
    # Simple trend
    if len(history) >= 2:
        diff = history[-1]["weight_kg"] - history[0]["weight_kg"]
        trend = f"📈 +{diff:.1f} kg" if diff > 0 else f"📉 {diff:.1f} kg"
        trend_line = f"\n*30-day change:* {trend}"
    else:
        trend_line = ""
    await update.message.reply_text(
        f"⚖️ *Weight log (last 30 days)*\n\n" + "\n".join(lines) + trend_line,
        parse_mode="Markdown"
    )

async def cmd_reminders(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = _user_id(update)
    args = ctx.args
    if not args or args[0].lower() not in ("on", "off"):
        await update.message.reply_text("Usage: /reminders on  or  /reminders off")
        return
    state = 1 if args[0].lower() == "on" else 0
    with db.get_db() as conn:
        conn.execute("UPDATE users SET reminders = ? WHERE user_id = ?", (state, uid))
    msg = "✅ Daily reminders turned *on*! I'll check in with you each evening." if state else "🔕 Reminders turned *off*."
    await update.message.reply_text(msg, parse_mode="Markdown")

# ── Natural language message handler ──────────────────────────────────────

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.upsert_user(user.id, user.username or "", user.first_name or "")
    uid = user.id
    text = update.message.text.strip()

    await update.message.chat.send_action("typing")

    try:
        category = ai.classify_message(text)
        log.info(f"[{uid}] '{text[:60]}' → {category}")
    except Exception as e:
        log.error(f"Classify error: {e}")
        await update.message.reply_text("⚠️ Something went wrong classifying your message. Try again!")
        return

    if category == "MEAL":
        try:
            data = ai.parse_meal(text)
            db.log_meal(uid, data["description"], data.get("calories"),
                        data.get("protein_g"), data.get("carbs_g"), data.get("fat_g"), text)
            await update.message.reply_text(data.get("confirmation", "✅ Meal logged!"))
        except Exception as e:
            log.error(f"Meal parse error: {e}")
            await update.message.reply_text("✅ Meal noted (couldn't extract full nutrition data).")

    elif category == "WORKOUT":
        try:
            data = ai.parse_workout(text)
            db.log_workout(uid, data["description"], data.get("duration_min"),
                           data.get("muscle_groups"), data.get("exercises"), text)
            await update.message.reply_text(data.get("confirmation", "✅ Workout logged! 💪"))
        except Exception as e:
            log.error(f"Workout parse error: {e}")
            await update.message.reply_text("✅ Workout logged!")

    elif category == "WEIGHT":
        try:
            data = ai.parse_weight(text)
            if data.get("weight_kg"):
                db.log_weight(uid, data["weight_kg"], data.get("notes", ""))
                await update.message.reply_text(data.get("confirmation", "✅ Weight logged!"))
            else:
                await update.message.reply_text("Couldn't find a weight value. Try: \"83.5kg\" or \"184 lbs\"")
        except Exception as e:
            log.error(f"Weight parse error: {e}")
            await update.message.reply_text("✅ Weight logged!")

    elif category == "QUERY_TODAY":
        await cmd_today(update, ctx)

    elif category == "QUERY_WORKOUT":
        uid = _user_id(update)
        workouts = db.get_workouts_this_week(uid)
        if not workouts:
            await update.message.reply_text("No workouts logged this week yet. Let's fix that! 💪")
        else:
            lines = [f"• {w['logged_at'][:10]} — {w['description']} ({w['muscle_groups'] or 'general'})" for w in workouts]
            await update.message.reply_text("🏋️ *Recent workouts:*\n\n" + "\n".join(lines), parse_mode="Markdown")

    elif category == "QUERY_WEEK":
        await cmd_week(update, ctx)

    elif category == "WEIGHT_HISTORY":
        await cmd_weight(update, ctx)

    elif category == "REMINDER_ON":
        with db.get_db() as conn:
            conn.execute("UPDATE users SET reminders = 1 WHERE user_id = ?", (uid,))
        await update.message.reply_text("✅ Daily reminders turned on!")

    elif category == "REMINDER_OFF":
        with db.get_db() as conn:
            conn.execute("UPDATE users SET reminders = 0 WHERE user_id = ?", (uid,))
        await update.message.reply_text("🔕 Reminders turned off.")

    else:
        await update.message.reply_text(
            "I'm not sure what you mean! Try:\n\n"
            "🥗 Log food: \"had eggs and toast\"\n"
            "🏋️ Log workout: \"did back and biceps, 1 hour\"\n"
            "⚖️ Log weight: \"weighed in at 82kg\"\n"
            "📊 Summary: \"how was my week?\"\n\n"
            "Type /help for all commands."
        )

# ── Daily reminder job ─────────────────────────────────────────────────────

async def send_daily_reminders(ctx: ContextTypes.DEFAULT_TYPE):
    users = db.get_all_users_with_reminders()
    for user in users:
        uid = user["user_id"]
        totals = db.get_daily_totals(uid)
        cal = totals.get("total_calories") or 0
        meal_count = totals.get("meal_count") or 0
        workouts = db.get_workouts_today(uid)

        if meal_count == 0 and not workouts:
            msg = (
                f"Hey {user['first_name'] or 'there'} 👋 Don't forget to log today!\n\n"
                "Just tell me what you ate or if you hit the gym 💪"
            )
        elif meal_count > 0:
            wkt = f" + a workout 🏋️" if workouts else ""
            msg = (
                f"Evening check-in! 🌙\n\n"
                f"You've logged {cal} cal today{wkt}.\n"
                "Anything else to add before tomorrow?"
            )
        else:
            continue

        try:
            await ctx.bot.send_message(chat_id=uid, text=msg)
        except Exception as e:
            log.warning(f"Reminder failed for {uid}: {e}")

# ── Main ───────────────────────────────────────────────────────────────────

def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN environment variable not set!")

    db.init_db()

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("today", cmd_today))
    app.add_handler(CommandHandler("week", cmd_week))
    app.add_handler(CommandHandler("weight", cmd_weight))
    app.add_handler(CommandHandler("reminders", cmd_reminders))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Daily reminder at 8pm UTC (adjust to your timezone)
    app.job_queue.run_daily(
        send_daily_reminders,
        time=time(hour=10, minute=0, tzinfo=timezone.utc),  # 8pm AEST = 10am UTC
    )

    log.info("🤖 Fitness bot is running!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
