# r/frugalmalefashion Deal Alert Bot

An intelligent bot that monitors r/frugalmalefashion and sends you notifications about the best deals based on sentiment analysis, trending metrics, and community engagement.

## Features

- **Sentiment Analysis**: Uses VADER to analyze post titles, descriptions, and top comments to gauge deal quality
- **Trending Detection**: Tracks upvote velocity, comment activity, and engagement metrics
- **Smart Scoring**: Combines sentiment, trending, and freshness into a single score
- **Email Notifications**: Sends formatted email alerts for high-scoring deals
- **Deduplication**: Tracks seen posts to avoid repeat notifications
- **Configurable**: Extensive YAML configuration for customizing behavior
- **Velocity Tracking**: Monitors how quickly posts gain traction

## How It Works

1. **Fetches** new and hot posts from r/frugalmalefashion every 10 minutes (configurable)
2. **Analyzes** post sentiment using top comments and post content
3. **Calculates** trending score based on upvote velocity and engagement
4. **Scores** each post using weighted combination of factors
5. **Notifies** you via email when a deal exceeds the threshold (default: 65%)

## Setup

### Prerequisites

- Python 3.9 or higher
- Reddit API credentials
- Email account (Gmail recommended)

### 1. Install Dependencies

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install requirements
pip install -r requirements.txt

# Download NLTK data (required for VADER)
python -c "import nltk; nltk.download('vader_lexicon')"
```

### 2. Get Reddit API Credentials

1. Go to https://www.reddit.com/prefs/apps
2. Click "create another app..." at the bottom
3. Fill in the form:
   - **name**: frugalmalefashion-bot (or any name)
   - **type**: select "script"
   - **description**: (optional)
   - **about url**: (optional)
   - **redirect uri**: http://localhost:8080
4. Click "create app"
5. Note down:
   - **client_id**: The string under "personal use script"
   - **client_secret**: The secret key

### 3. Configure Email

**For Gmail:**
1. Enable 2-factor authentication on your Google account
2. Generate an app-specific password:
   - Go to https://myaccount.google.com/apppasswords
   - Select "Mail" and "Other (Custom name)"
   - Enter "Reddit Deal Bot"
   - Copy the generated password

**For other email providers:** Use your regular email password or check if they require app-specific passwords.

### 4. Set Up Environment Variables

```bash
# Copy the example file
cp .env.example .env

# Edit .env with your credentials
nano .env  # or use your preferred editor
```

Fill in your credentials:
```env
REDDIT_CLIENT_ID=your_client_id_here
REDDIT_CLIENT_SECRET=your_client_secret_here
REDDIT_USER_AGENT=FrugalMaleFashionBot/1.0

EMAIL_FROM=your_email@gmail.com
EMAIL_TO=your_email@gmail.com
EMAIL_PASSWORD=your_app_specific_password

SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
```

### 5. Customize Configuration (Optional)

Edit `config/config.yaml` to customize:
- Scoring weights
- Notification threshold
- Check interval
- Number of comments to analyze
- And more...

## Running the Bot

### One-time Test Run

```bash
# Activate virtual environment if not already active
source venv/bin/activate

# Run the bot
python src/main.py
```

The bot will:
1. Perform an initial scan
2. Continue running and check every 10 minutes (or your configured interval)
3. Send email notifications for high-scoring deals

### Run in Background

```bash
# Make run script executable
chmod +x run.sh

# Run in background
./run.sh
```

### Stop the Bot

If running in foreground: Press `Ctrl+C`

If running in background:
```bash
# Find the process
ps aux | grep main.py

# Kill it
kill <process_id>
```

## Configuration

### Key Configuration Options

Edit `config/config.yaml`:

```yaml
scoring:
  notification_threshold: 0.65  # 0.0-1.0, higher = fewer notifications
  min_score: 10                 # Minimum Reddit score to consider
  min_comments: 3               # Minimum comments to analyze

reddit:
  check_interval_minutes: 10    # How often to check
  comments_to_analyze: 20       # More = better sentiment accuracy

notifications:
  mode: "immediate"             # or "digest" for daily summary
```

### Scoring Weights

Adjust how different factors influence the overall score:

```yaml
scoring:
  sentiment_weight: 0.4   # Community reaction (comments + post)
  trending_weight: 0.4    # Upvote velocity and engagement
  freshness_weight: 0.2   # How recent the post is
```

## Project Structure

```
frugalmalefashion/
├── src/
│   ├── main.py              # Main bot orchestration
│   ├── reddit_client.py     # Reddit API wrapper
│   ├── sentiment_analyzer.py # VADER sentiment analysis
│   ├── scorer.py            # Scoring algorithm
│   ├── notifier.py          # Email notifications
│   └── database.py          # SQLite database operations
├── config/
│   └── config.yaml          # Configuration file
├── data/
│   └── posts.db            # SQLite database (created automatically)
├── tests/                   # Unit tests
├── .env                     # Your credentials (don't commit!)
├── .env.example            # Template for credentials
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## Deployment Options

### Option 1: Local Machine / Home Server

Run continuously on your computer or home server:

```bash
# Using screen (keeps running after logout)
screen -S dealbot
source venv/bin/activate
python src/main.py
# Press Ctrl+A then D to detach

# Re-attach later
screen -r dealbot
```

### Option 2: Cloud Server (DigitalOcean, AWS EC2, etc.)

1. Set up a small Linux server ($5-10/month)
2. Clone repository and configure as above
3. Set up systemd service for auto-restart:

```bash
sudo nano /etc/systemd/system/dealbot.service
```

```ini
[Unit]
Description=Reddit Deal Bot
After=network.target

[Service]
Type=simple
User=your_username
WorkingDirectory=/path/to/frugalmalefashion
Environment="PATH=/path/to/frugalmalefashion/venv/bin"
ExecStart=/path/to/frugalmalefashion/venv/bin/python src/main.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable dealbot
sudo systemctl start dealbot
sudo systemctl status dealbot
```

### Option 3: AWS Lambda (Advanced)

For serverless deployment, you'd need to:
1. Package dependencies with your code
2. Set up EventBridge rule for scheduling
3. Configure environment variables in Lambda
4. Adjust code for Lambda handler format

## Troubleshooting

### "Failed to connect to Reddit API"

- Check your Reddit credentials in `.env`
- Make sure the app type is "script" not "web app"
- Verify client ID and secret are correct

### "Failed to connect to email server"

- For Gmail: Make sure you're using an app-specific password, not your regular password
- Check that 2FA is enabled on your Google account
- Verify SMTP server and port are correct

### "No notifications being sent"

- Check if `test_mode` is enabled in `config/config.yaml` (should be `false`)
- Lower the `notification_threshold` in config (try 0.5)
- Check logs for scoring details

### Database Errors

```bash
# Remove and recreate database
rm data/posts.db
python src/main.py  # Will create fresh database
```

## Advanced Usage

### Test Mode

Enable in `config/config.yaml`:
```yaml
advanced:
  test_mode: true
```

This will log what *would* be sent without actually sending emails.

### Custom Filters

You can modify `src/scorer.py` to add custom logic, such as:
- Filtering by specific brands
- Excluding certain domains
- Boosting posts with specific keywords

### Digest Mode

Instead of immediate notifications, get a daily summary:

```yaml
notifications:
  mode: "digest"
  digest_time: "09:00"
  digest_timezone: "America/New_York"
```

## Contributing

Feel free to:
- Open issues for bugs or feature requests
- Submit pull requests
- Share improvements to the scoring algorithm

## License

MIT License - feel free to use and modify as needed.

## Disclaimer

This bot is for personal use only. Be respectful of Reddit's API rate limits and terms of service. The bot only reads public data and doesn't post or vote.

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review logs for error messages
3. Ensure all configuration is correct

Happy deal hunting! 🛍️
