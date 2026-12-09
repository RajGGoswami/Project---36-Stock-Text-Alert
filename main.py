"""Fetch daily stock prices and send a news-based SMS when a threshold is exceeded."""

import argparse
import math
import os
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

# Load private local settings without overriding PyCharm or system variables.
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

STOCK_API_ENDPOINT = "https://www.alphavantage.co/query"
NEWS_API_ENDPOINT = "https://newsapi.org/v2/everything"
REQUEST_TIMEOUT = (10, 30)


class AlertError(Exception):
    """An application error whose message is safe to display."""


def required_env(name):
    # Never use a real credential or phone number as a default value.
    value = os.getenv(name, "").strip()
    if not value:
        raise AlertError(f"Missing environment variable: {name}.")
    return value


def get_json(url, provider, *, params, headers=None):
    # Keep network requests bounded and do not forward credentials on redirects.
    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
    except requests.RequestException:
        # Raw request errors can contain URLs with API keys; do not print them.
        raise AlertError(f"{provider}: network request failed.") from None

    if response.status_code != 200:
        raise AlertError(
            f"{provider}: HTTP {response.status_code}. "
            "Check your credentials, account access and API limits."
        )

    try:
        data = response.json()
    except ValueError:
        raise AlertError(f"{provider}: invalid JSON response.") from None

    if not isinstance(data, dict):
        raise AlertError(f"{provider}: unexpected response format.")
    return data


def get_stock_prices(stock):
    # Alpha Vantage provides dated daily price records, including closing prices.
    data = get_json(
        STOCK_API_ENDPOINT,
        "Alpha Vantage",
        params={
            "function": "TIME_SERIES_DAILY",
            "symbol": stock,
            "outputsize": "compact",
            "apikey": required_env("ALPHA_VANTAGE_API_KEY"),
        },
    )
    daily_prices = data.get("Time Series (Daily)")
    if not isinstance(daily_prices, dict):
        # Alpha Vantage can return a quota or access message with HTTP 200.
        raise AlertError(
            "Alpha Vantage: daily prices unavailable. Check the stock symbol, "
            "API key, subscription access and request quota."
        )

    # Compare the two latest available dates before today in the US market.
    # This avoids guessing trading dates on weekends and market holidays.
    # Excluding today's record also avoids using a potentially unfinished session.
    market_today = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    trading_dates = sorted(
        (day for day in daily_prices if day < market_today), reverse=True
    )
    if len(trading_dates) < 2:
        raise AlertError("Fewer than two previous trading dates are available.")

    latest_date, previous_date = trading_dates[:2]
    try:
        latest_close = float(daily_prices[latest_date]["4. close"])
        previous_close = float(daily_prices[previous_date]["4. close"])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise AlertError("The returned closing prices are missing or invalid.") from None

    if not all(math.isfinite(price) and price > 0 for price in (latest_close, previous_close)):
        raise AlertError("Closing prices must be positive, finite numbers.")

    return latest_date, previous_date, latest_close, previous_close


def get_news(company_name, from_date):
    # Only call the news service once the configured price threshold is exceeded.
    # Put the NewsAPI key in the request header instead of the URL.
    data = get_json(
        NEWS_API_ENDPOINT,
        "NewsAPI",
        params={
            "q": company_name,
            "from": from_date,
            "sortBy": "popularity",
            "language": "en",
            "pageSize": 10,
        },
        headers={"X-Api-Key": required_env("NEWS_API_KEY")},
    )

    if data.get("status") != "ok" or not isinstance(data.get("articles"), list):
        raise AlertError("NewsAPI: articles unavailable. Check API access and limits.")

    # Keep up to three usable, distinct headlines; fewer than three is valid.
    articles = []
    seen = set()
    for article in data["articles"]:
        if not isinstance(article, dict):
            continue
        title = article.get("title")
        if not isinstance(title, str):
            continue
        title = " ".join(title.split())
        if not title or title == "[Removed]" or title.casefold() in seen:
            continue
        seen.add(title.casefold())

        # Include an article link only when it has a valid web URL.
        url = article.get("url")
        if isinstance(url, str):
            try:
                parsed = urlsplit(url)
                if parsed.scheme not in ("https", "http") or not parsed.hostname:
                    url = ""
            except ValueError:
                url = ""
        else:
            url = ""
        articles.append((title, url))
        if len(articles) == 3:
            break
    return articles


def build_message(stock, percentage_change, latest_date, previous_date, articles):
    # Format the change direction, actual trading dates and related headlines.
    direction = "\U0001f53a" if percentage_change > 0 else "\U0001f53b"
    lines = [
        "Hello! Here's your stock alert.",
        f"{stock}: {direction} {percentage_change:+.2f}%",
        f"Trading dates: {previous_date} to {latest_date}",
        "Related news:",
    ]
    if not articles:
        lines.append("No matching headlines were returned.")
    else:
        for index, (title, url) in enumerate(articles, start=1):
            lines.append(f"{index}. {title}")
            if url:
                lines.append(url)
    lines.append("- Jarvis")
    return "\n".join(lines)


def send_sms(body):
    # All Twilio credentials and both phone numbers come from private settings.
    account_sid = required_env("TWILIO_ACCOUNT_SID")
    auth_token = required_env("TWILIO_AUTH_TOKEN")
    from_number = required_env("TWILIO_FROM_NUMBER")
    to_number = required_env("TWILIO_TO_NUMBER")

    # Import Twilio only when sending an SMS, not when previewing an alert.
    try:
        from twilio.http.http_client import TwilioHttpClient
        from twilio.rest import Client
    except ImportError:
        raise AlertError("Twilio is missing. Install requirements.txt first.") from None

    # Validate the basic international phone-number format without printing it.
    import re

    for number, name in ((from_number, "TWILIO_FROM_NUMBER"), (to_number, "TWILIO_TO_NUMBER")):
        if not re.fullmatch(r"\+[1-9][0-9]{6,14}", number):
            raise AlertError(f"{name} must use international E.164 format.")

    try:
        client = Client(account_sid, auth_token, http_client=TwilioHttpClient(timeout=30))
        message = client.messages.create(from_=from_number, to=to_number, body=body)
    except Exception:
        # Do not expose provider error details, credentials or recipient numbers.
        # Do not automatically retry a send: a timeout may still have queued it.
        raise AlertError("Twilio: SMS request failed. Check your private console before retrying.") from None

    # An accepted or queued message is not proof that the recipient received it.
    print(f"Twilio message status: {message.status}")


def main(preview=False):
    # Non-sensitive settings can be customised without editing the Python code.
    stock = os.getenv("STOCK_SYMBOL", "TSLA").strip().upper()
    company_name = os.getenv("COMPANY_NAME", "Tesla Inc").strip()
    if not stock or not company_name:
        raise AlertError("STOCK_SYMBOL and COMPANY_NAME must not be empty.")

    try:
        threshold = float(os.getenv("PRICE_CHANGE_THRESHOLD", "0.5"))
    except ValueError:
        raise AlertError("PRICE_CHANGE_THRESHOLD must be a positive number.") from None
    if not math.isfinite(threshold) or threshold <= 0:
        raise AlertError("PRICE_CHANGE_THRESHOLD must be a positive, finite number.")

    latest_date, previous_date, latest_close, previous_close = get_stock_prices(stock)

    # Calculate the usual close-to-close percentage return using the older close.
    percentage_change = (latest_close - previous_close) / previous_close * 100
    if not math.isfinite(percentage_change):
        raise AlertError("The calculated price change is invalid.")

    print(f"{stock}: {previous_date} to {latest_date}: {percentage_change:+.2f}%")

    # No alert means no news request and no SMS. The original 0.5% default remains.
    if abs(percentage_change) <= threshold:
        print(f"Change did not exceed the {threshold:g}% alert threshold.")
        return

    articles = get_news(company_name, previous_date)
    body = build_message(stock, percentage_change, latest_date, previous_date, articles)

    if preview:
        # Preview uses live data APIs, but never sends a message through Twilio.
        print("\nPreview only (no SMS sent):\n")
        print(body)
    else:
        send_sms(body)


if __name__ == "__main__":
    # Support an optional preview mode for inspecting alerts before sending SMS.
    parser = argparse.ArgumentParser(description="Stock price and news SMS alerts")
    parser.add_argument("--preview", action="store_true", help="Do not send SMS")
    args = parser.parse_args()
    try:
        main(preview=args.preview)
    except AlertError as error:
        # Only controlled application messages are displayed, not raw API errors.
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
