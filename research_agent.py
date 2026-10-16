import feedparser
from google import genai
import requests
import time
import os

# --- YOUR KEYS (Paste inside quotes for local testing) ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AQ.Ab8RN6LH9UDInODgpFtXK5A59dQvr7R-Bzysyu8qwqUJkYzRbg")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "8889143043:AAEAM4ZJ9q2auTpl-oC9S87Z6QQlhUcLJgw")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "8975212426")
# ---------------------------------------------------------

print("1. Fetching news...")
feed_url = 'https://www.reddit.com/r/artificial/top/.rss?t=day'
feed = feedparser.parse(feed_url)

raw_news = "Here are today's top AI headlines:\n\n"
for entry in feed.entries[:5]:
    raw_news += f"Title: {entry.title}\nSummary: {entry.summary}\n\n"

print("2. AI analyzing trends...")
client = genai.Client(api_key=GEMINI_API_KEY)

prompt = f"""
You are an executive research assistant. Identify the 3 most important 
overarching trends from these raw news items and write a concise briefing. 
Use plain text with bullet points (•) and plain newlines. Do NOT use HTML or Markdown tags.

Raw News:
{raw_news}
"""

models_to_try = ['gemini-3.8-flash', 'gemini-3.5-flash']
ai_briefing = ""

for model_name in models_to_try:
    if ai_briefing:
        break
    print(f"   Trying model: {model_name}...")
    for attempt in range(1, 4):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt
            )
            ai_briefing = response.text
            print(f"   Successfully summarized using {model_name}!")
            break
        except Exception as e:
            print(f"   [Attempt {attempt}/3 on {model_name} busy, waiting 5s...]")
            time.sleep(5)

if not ai_briefing:
    print("Google's servers are still congested. Give it a minute and run again!")
    exit()

print("3. Sending to Telegram...")
telegram_url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
payload = {
    "chat_id": TELEGRAM_CHAT_ID,
    "text": f"DAILY EXECUTIVE BRIEFING\n\n{ai_briefing}"
}

response = requests.post(telegram_url, json=payload)

if response.status_code == 200:
    print("Success! Check your Telegram app.")
else:
    print(f"Failed to send to Telegram. Error: {response.text}")