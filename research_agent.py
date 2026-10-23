import os
import time
import feedparser
from google import genai
import requests

FEEDS = {
    "Geopolitics & Conflict": [
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
    ],
    "Indian Economy & Markets": [
        "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        "https://www.livemint.com/rss/markets",
    ],
    "Global News & US Politics": [
        "https://fs.fsummary.com/rss/apnews/topnews",
        "https://www.reutersagency.com/feed/?best-topics=top-news",
        "http://feeds.bbci.co.uk/news/world/rss.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
    ],
    "Business, Tech & Strategy": [
        "https://news.ycombinator.com/rss",
        "https://techcrunch.com/category/artificial-intelligence/feed/",
    ]
}

SEEN_FILE = "seen_urls.txt"

def load_seen_urls():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(f.read().splitlines())
    return set()

def save_seen_urls(seen_urls):
    # Save up to 200 URLs so the file never gets too large
    with open(SEEN_FILE, "w") as f:
        f.write("\n".join(list(seen_urls)[-200:]))

def fetch_news(seen_urls):
    print("1. Fetching news across global, financial, and geopolitical sources...")
    articles = []
    failed_feeds = []
    
    for category, urls in FEEDS.items():
        for url in urls:
            try:
                feed = feedparser.parse(url)
                # Check if feed failed to load or is empty
                if not feed.entries:
                    failed_feeds.append(url)
                    continue
                    
                for entry in feed.entries[:4]:
                    title = getattr(entry, 'title', 'No Title').strip()
                    link = getattr(entry, 'link', '#').strip()
                    
                    # Deduplication check
                    if link in seen_urls:
                        continue
                        
                    seen_urls.add(link)
                    articles.append(f"[{category}] - [{title}]({link})")
            except Exception as e:
                print(f"Error fetching {url}: {e}")
                failed_feeds.append(url)
                
    return "\n".join(articles), failed_feeds

def generate_briefing(news_text):
    print("2. AI analyzing cross-domain trends and preparing executive briefing...")
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    
    prompt = f"""
    You are an executive intelligence analyst briefing an ambitious MBA student. 
    Review the following curated headlines across Geopolitics, Indian Markets, International News, and Tech Strategy:
    
    {news_text}
    
    Provide a highly detailed, comprehensive executive-level summary broken down into these key focus areas:
    1. ⚔️ **Global Conflict & Geopolitics**
    2. 📈 **Indian Financial Markets & Economy**
    3. 🌍 **Global Macro & US/International News**
    4. 🤖 **Tech, AI & Business Strategy**

    Formatting & Style Requirements:
    - Provide deep, analytical coverage (4 to 6 robust bullet points per focus area).
    - Do not artificially constrain the length; prioritize thoroughness and insight.
    - Focus on **strategic impact**, macro implications, and key takeaways useful for business decision-making.
    - For EVERY story mentioned, embed its markdown source link ([Story Title](URL)) directly in the text so the user can click through.
    """
    
    models_to_try = ["gemini-3.8-flash", "gemini-3.5-flash"]
    
    for model_name in models_to_try:
        print(f"   Trying model: {model_name}...")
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
                    wait_time = 5 * (2 ** (attempt - 1))
                    print(f"   [Attempt {attempt}/3 on {model_name} busy, waiting {wait_time}s...]")
                    time.sleep(wait_time)
                else:
                    print(f"   Model {model_name} failed: {e}")
                    break
            
    raise Exception("All Gemini models failed to generate content.")

def send_telegram(message):
    print("3. Sending to Telegram...")
    token = os.environ.get("TELEGRAM_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    
    paragraphs = message.split('\n\n')
    current_chunk = ""
    
    for paragraph in paragraphs:
        if len(current_chunk) + len(paragraph) + 2 > 4000:
            payload = {
                "chat_id": chat_id,
                "text": current_chunk,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True
            }
            requests.post(url, json=payload)
            current_chunk = paragraph + "\n\n"
        else:
            current_chunk += paragraph + "\n\n"
            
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
    seen_urls = load_seen_urls()
    news_text, failed_feeds = fetch_news(seen_urls)
    
    if not news_text.strip():
        print("No new articles to send today.")
        exit(0)
        
    try:
        briefing = generate_briefing(news_text)
        
        # Dead Feed Alert
        if failed_feeds:
            warning = "\n\n⚠️ *Warning: The following feeds failed to load today:*\n" + "\n".join([f"- {f}" for f in failed_feeds])
            briefing += warning
            
        send_telegram(briefing)
        save_seen_urls(seen_urls)
        
    except Exception as e:
        print(f"AI Generation failed: {e}")
        
        # Cleaner line-by-line fallback formatting
        fallback_lines = []
        current_len = 0
        for line in news_text.split('\n'):
            if current_len + len(line) > 3500:
                break
            fallback_lines.append(line)
            current_len += len(line) + 1
            
        fallback_message = "⚠️ *AI Summary unavailable today due to API load.* \n\n*Raw Top Links:*\n\n" + "\n".join(fallback_lines)
        
        if failed_feeds:
            fallback_message += "\n\n⚠️ *Additionally, these feeds failed to load:*\n" + "\n".join([f"- {f}" for f in failed_feeds])
            
        send_telegram(fallback_message)
