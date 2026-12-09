# Stock Price & News Alert System

**Stay informed about significant stock price movements without manually checking the market and searching for news.**

A Python application that connects stock market data, company news and SMS notifications into one automated workflow. When a selected stock moves beyond a configurable percentage threshold, the application retrieves related news and can send a concise alert directly to a mobile phone.

Originally developed as part of my Python bootcamp, this project demonstrates practical API integration, rule-based automation, data processing and notification automation.

## What it does

- Retrieves daily closing prices for a selected US-listed stock.
- Compares the two latest available trading dates before the current US market date, rather than assuming markets trade every day.
- Calculates the percentage rise or fall and checks it against a configurable threshold.
- Fetches up to three related company headlines and article links only when the threshold is exceeded.
- Sends a combined SMS alert through Twilio, or displays a preview without sending a message.
- Keeps API credentials, account identifiers and phone numbers outside the source code.

## How it works

```mermaid
flowchart TD
    A[Run the Python application] --> B[Alpha Vantage: daily closing prices]
    B --> C[Calculate percentage change]
    C --> D{Threshold exceeded?}
    D -->|No| E[Finish without an alert]
    D -->|Yes| F[NewsAPI: related headlines]
    F --> G[Build a stock and news alert]
    G --> H{Preview mode?}
    H -->|Yes| I[Display alert in console]
    H -->|No| J[Twilio: send SMS]
```

## Example alert

The following is an illustrative notification, not live market data or a real news report.

```text
Hello! Here's your stock alert.
TSLA: +2.35%
Trading dates: 2026-01-05 to 2026-01-06
Related news:
1. Example company earnings headline
2. Example market update
3. Example industry news
- Jarvis
```

Actual alerts include article links when available. Fewer than three headlines can be returned.

## Project highlights

| Capability | Implementation |
| --- | --- |
| API integration | Alpha Vantage for stock prices, NewsAPI for headlines and Twilio for messaging |
| Rule-based automation | Close-to-close percentage-change calculation and configurable alert threshold |
| Efficient workflow | News and SMS services are called only when needed |
| Data processing | JSON parsing, selection of trading dates and readable alert formatting |
| Secure configuration | Environment variables, an ignored local configuration file and no embedded credentials |
| Notification delivery | SMS alerts with price movement, trading dates, headlines and links |

**Tech stack:** Python · Requests · REST APIs · Alpha Vantage · NewsAPI · Twilio · python-dotenv

## Getting started

### 1. Install the dependencies

Python 3.10 or newer is recommended. Open a terminal in the project folder and run:

```bash
python -m pip install -r requirements.txt
```

### 2. Configure your private environment variables

Copy `.env.example` to a new file named `.env` in the project folder. Fill in your own credentials locally. The example file contains no actual credentials or phone numbers.

| Environment variable | Purpose | Required when |
| --- | --- | --- |
| `ALPHA_VANTAGE_API_KEY` | Stock market API key | Fetching stock prices |
| `NEWS_API_KEY` | NewsAPI key | Fetching related headlines |
| `TWILIO_ACCOUNT_SID` | Twilio account identifier | Sending SMS |
| `TWILIO_AUTH_TOKEN` | Twilio authentication token | Sending SMS |
| `TWILIO_FROM_NUMBER` | SMS-capable Twilio sender number in international format | Sending SMS |
| `TWILIO_TO_NUMBER` | Authorised recipient number in international format | Sending SMS |
| `STOCK_SYMBOL` | US-listed stock ticker (default: `TSLA`) | Optional |
| `COMPANY_NAME` | Company news search term (default: `Tesla Inc`) | Optional |
| `PRICE_CHANGE_THRESHOLD` | Absolute percentage change required (default: `0.5`) | Optional |

Credentials can also be supplied through system environment variables or PyCharm's **Run > Edit Configurations > Environment variables**. Existing environment variables take priority over `.env` values. Enter values directly, without surrounding quotation marks in PyCharm.

Obtain your credentials through the respective providers:

- [Alpha Vantage API key](https://www.alphavantage.co/support/#api-key) and [API documentation](https://www.alphavantage.co/documentation/)
- [NewsAPI registration](https://newsapi.org/register) and [API documentation](https://newsapi.org/docs/endpoints/everything)
- [Twilio Console](https://console.twilio.com/) and [messaging documentation](https://www.twilio.com/docs/messaging/api/message-resource)

Use an SMS-capable Twilio number and a recipient who has agreed to receive messages. Trial accounts require a verified recipient; destination permissions, provider limits and messaging charges may apply. Phone numbers must include the international country code and a leading `+`.

**Do not commit your `.env` file.** It is excluded by `.gitignore`. Keep `.env.example` blank for all private fields. Environment variables prevent credentials from being embedded in this repository, but they are not encrypted storage. Do not share local configuration, screenshots or request logs that contain secrets. Rotate any credentials previously published or shared in source code.

### 3. Run in preview mode

```bash
python main.py --preview
```

This uses the live stock and, when triggered, news APIs, but never sends an SMS. If the price change does not exceed the configured threshold, the application prints a short status and exits.

### 4. Enable SMS delivery

After configuring your Twilio account and authorised recipient, run:

```bash
python main.py
```

An SMS request is made only when the absolute price change exceeds the configured threshold. Twilio's returned status describes the request or delivery state at that moment; it does not necessarily mean that a message has reached the recipient. Long messages and Unicode characters can result in multiple billable SMS segments.

## Configuration and calculation

The alert threshold is expressed in percentage points. Set `PRICE_CHANGE_THRESHOLD=5` for alerts on movements greater than 5%, or keep the default of `0.5` for movements greater than 0.5%.

The percentage change is calculated as:

```text
(latest close - previous close) / previous close * 100
```

To change the company being monitored, update both `STOCK_SYMBOL` and `COMPANY_NAME` in your private configuration.

## Project structure

```text
stock_news_alert/
├── main.py           # Stock retrieval, news lookup and SMS workflow
├── requirements.txt  # Python dependencies
├── .env.example      # Blank private configuration template
├── .gitignore        # Keeps credentials and local files out of Git
└── README.md         # Project overview and setup instructions
```

## Scope and limitations

This is a personal, educational portfolio project. It runs once when launched; it does not continuously monitor markets or include a scheduler. Repeated runs can send repeated alerts for the same trading dates.

Stock prices are the latest available historical daily records before the current New York market date, not a real-time feed. Provider delays, market holidays, API quotas and account plans can affect availability. The daily endpoint uses unadjusted prices, so stock splits and other corporate actions can affect percentage changes. Related news is informational and does not establish the cause of a price movement. The application does not place trades or provide investment advice.

## Acknowledgement

Inspired by the stock trading news alert exercise in my Python bootcamp. The implementation brings together third-party APIs in a configurable notification workflow.
