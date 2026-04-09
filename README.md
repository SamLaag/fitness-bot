# 🏋️ Fitness Tracking Telegram Bot

Your personal AI-powered fitness tracker. Log meals and workouts in plain English, get smart summaries, and stay on track — all from Telegram on your phone.

---

## What it does

- 🥗 **Log meals** — "had chicken and rice for lunch" → calories + macros extracted automatically
- 🏋️ **Log workouts** — "45min chest day, bench 100kg 4x5" → full workout stored
- ⚖️ **Track weight** — "weighed in at 83.5kg" → logged with trend over time
- 📊 **Daily summary** — "what did I eat today?" → full breakdown with macro bar
- 📈 **Weekly summary** — "how was my week?" → AI-generated coaching summary
- ⏰ **Daily reminders** — 8pm check-in nudge if you forget to log

---

## Setup (15 minutes)

### Step 1 — Create your Telegram bot

1. Open Telegram and search for **@BotFather**
2. Send `/newbot`
3. Choose a name (e.g. "My Fitness Bot")
4. Choose a username ending in `bot` (e.g. `myfitness_tracker_bot`)
5. Copy the **token** it gives you — looks like `7812345678:AAFxy...`

### Step 2 — Get your API keys

- **Anthropic API key**: Sign up at https://console.anthropic.com → API Keys → Create key
  - Free tier gives you plenty of usage to start

### Step 3 — Deploy to Railway (free)

1. Push this folder to a GitHub repo (or fork it)
2. Go to https://railway.app and sign in with GitHub
3. Click **New Project → Deploy from GitHub repo**
4. Select your repo
5. Go to **Variables** and add:
   ```
   TELEGRAM_BOT_TOKEN = your_token_from_step_1
   ANTHROPIC_API_KEY  = your_key_from_step_2
   ```
6. Railway auto-detects the `Procfile` and deploys. Done!

### Step 4 — Start chatting

Open Telegram, find your bot, send `/start` and you're off!

---

## Running locally (optional)

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export TELEGRAM_BOT_TOKEN="your_token_here"
export ANTHROPIC_API_KEY="your_key_here"

# Run
python bot.py
```

---

## Example conversations

```
You:  had scrambled eggs on toast and a coffee for breakfast
Bot:  Logged! Scrambled eggs on toast — ~420 cal, 22g protein 🍳

You:  just finished chest day — bench 100kg 4x5, incline dumbbell 28kg 3x10, cable fly
Bot:  Chest day logged! ~55 min session 🏋️

You:  what did I eat today?
Bot:  📅 Today so far
      🔥 1,240 calories across 3 meals
      ...

You:  how was my week?
Bot:  💪 What a solid week! You consumed an average of 2,100 cal/day...
```

---

## Adjusting the reminder time

In `bot.py`, find this line and change the hour to suit your timezone:

```python
# 8pm AEST = 10am UTC
time=time(hour=10, minute=0, tzinfo=timezone.utc)
```

UTC offsets: Sydney = UTC+10 (UTC+11 in summer), London = UTC+0/+1, New York = UTC-5/-4

---

## Files

| File | Purpose |
|---|---|
| `bot.py` | Main bot — Telegram handlers, commands, routing |
| `ai_processor.py` | Claude API calls — classifies and parses messages |
| `database.py` | SQLite — stores all meals, workouts, weight |
| `requirements.txt` | Python dependencies |
| `Procfile` | Railway deployment config |
