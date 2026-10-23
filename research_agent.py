import os
import time
import feedparser
from google import genai
import requests

# Categorized RSS Feeds tailored for an MBA student
FEEDS = {
    "Geopolitics & Conflict": [
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
    ],
    "Indian Economy & Markets": [
        "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",  # ET Markets
        "https://www.livemint.com/rss/markets",                                 # LiveMint Markets
    ],
    "Global News & US Politics": [
        "https://fs.fsummary.com/rss/apnews/topnews",                          # AP News
        "https://www.reutersagency.com/feed/?best-topics=top-news",             # Reuters
        "http://feeds.bbci.co.uk/news/world/rss.xml",                          # BBC World News
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",               # NYT World
    ],
    "Business, Tech & Strategy": [
        "https://news.ycombinator.com/rss",                                    # Hacker News
        "https://techcrunch.com/category/artificial-intelligence/feed/",        # TechCrunch AI
    ]
}

def fetch_news():
    print("1. Fetching news across global, financial, and geopolitical sources...")
    articles = []
    
    for category, urls in FEEDS.items():
        for url in urls:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:4]:  # Top 4 stories per source
                    title = getattr(entry, 'title', 'No Title').strip()
                    link = getattr(entry, 'link', '#').strip()
                    articles.append(f"[{category}] - [{title}]({link})")
            except Exception as e:
                print(f"Error fetching {url}: {e}")
                
    return "\n".join(articles)

def generate_briefing(news_text):
    print("2. AI analyzing cross-domain trends and preparing executive briefing...")
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    
    prompt = f"""
    You are an executive intelligence analyst briefing an ambitious MBA student. 
    Review the following curated headlines across Geopolitics, Indian Markets, International News, and Tech Strategy:
    
    {news_text}
    
    Provide a highly detailed, comprehensive executive-level summary broken down into these key focus areas:
    1. ⚔️ **Global Conflict & Geopolitics** (Key military developments, international conflicts, major foreign policy shifts)
    2. 📈 **Indian Financial Markets & Economy** (Nifty/Sensex developments, corporate actions, regulatory or economic shifts)
    3. 🌍 **Global Macro & US/International News** (Major international political and macro-economic trends)
    4. 🤖 **Tech, AI & Business Strategy** (Emerging tech innovations, industry moves, or market disruptions)

    Formatting & Style Requirements:
    - Provide deep, analytical coverage (4 to 6 robust bullet points per focus area).
    - Do not artificially constrain the length; prioritize thoroughness and insight.
    - Focus on **strategic impact**, macro implications, and key takeaways useful for business decision-making.
    - For EVERY story mentioned, embed its markdown source link ([Story Title](URL)) directly in the text so the user can click through.
    """
    
    # Active supported Gemini models
    models_to_try = ["gemini-3.8-flash", "gemini-3.5-flash"]
    
    for model_name in models_to_try:
        print(f"   Trying model: {model_name}...")
        # Try up to 3 retries per model for temporary 503 capacity spikes
        for attempt in range(1, 4):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                print(f"   Successfully summarized using {model_name}!")
                return response.text
            except Exception as e:
                err_str = str(e).lower()
                if "503" in err_str or "unavailable" in err_str or "429" in err_str or "busy" in err_str:
                    wait_time = 5 * (2 ** (attempt - 1)) # Waits 5s, 10s, 20s
                    print(f"   [Attempt {attempt}/3 on {model_name} busy, waiting {wait_time}s...]")
                    time.sleep(wait_time)
                else:
                    print(f"   Model {model_name} failed: {e}")
                    break  # Move to next fallback model if it's not a temporary error
            
    raise Exception("All Gemini models failed to generate content.")

def send_telegram(message):
    print("3. Sending to Telegram...")
    token = os.environ.get("TELEGRAM_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    
    # Split the message by double newlines to avoid breaking markdown links
    paragraphs = message.split('\n\n')
    current_chunk = ""
    
    for paragraph in paragraphs:
        # If adding the next paragraph pushes us over the 4000 char safe limit, send what we have
        if len(current_chunk) + len(paragraph) + 2 > 4000:
            payload = {
                "chat_id": chat_id,
                "text": current_chunk,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True
            }
            requests.post(url, json=payload)
            current_chunk = paragraph + "\n\n"  # Start a new chunk
        else:
            current_chunk += paragraph + "\n\n"
            
    # Send whatever is left over at the end
    if current_chunk.strip():
        payload = {
            "chat_id": chat_id,
            "text": current_chunk,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True
        }
        requests.post(url, json=payload)
        
    print("Success! Sent full multi-part briefing to Telegram.")

if __name__ == "__main__":
    news = fetch_news()
    try:
        briefing = generate_briefing(news)
        send_telegram(briefing)
    except Exception as e:
        print(f"AI Generation failed: {e}")
        # Send raw headlines if the API fails entirely
        fallback_message = f"⚠️ *AI Summary unavailable today due to API load.* \n\n*Raw Top Links:*\n\n{news[:3500]}"
        send_telegram(fallback_message)
