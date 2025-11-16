"""
Main bot application for r/frugalmalefashion deal notifications.
Orchestrates all components: Reddit client, sentiment analysis, scoring, and notifications.
"""

import os
import sys
import logging
import yaml
from datetime import datetime
from typing import Dict, Any, List
from pathlib import Path

from dotenv import load_dotenv
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

# Import our modules
from database import Database
from reddit_client import RedditClient
from sentiment_analyzer import SentimentAnalyzer
from scorer import PostScorer
from notifier import EmailNotifier

# Setup logging
def setup_logging(config: Dict[str, Any]):
    """Configure logging based on config."""
    log_level = config.get('logging', {}).get('level', 'INFO')
    log_format = config.get('logging', {}).get('format',
                                               '%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    # Use colored logs if available and enabled
    if config.get('logging', {}).get('console_colors', True):
        try:
            import colorlog
            handler = colorlog.StreamHandler()
            handler.setFormatter(colorlog.ColoredFormatter(
                '%(log_color)s' + log_format,
                log_colors={
                    'DEBUG': 'cyan',
                    'INFO': 'green',
                    'WARNING': 'yellow',
                    'ERROR': 'red',
                    'CRITICAL': 'red,bg_white',
                }
            ))
            logging.basicConfig(level=log_level, handlers=[handler])
        except ImportError:
            logging.basicConfig(level=log_level, format=log_format)
    else:
        logging.basicConfig(level=log_level, format=log_format)


class DealBot:
    """Main bot class that coordinates all components."""

    def __init__(self, config_path: str = "config/config.yaml"):
        """
        Initialize the deal bot.

        Args:
            config_path: Path to configuration file
        """
        # Load environment variables
        load_dotenv()

        # Load configuration
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        # Setup logging
        setup_logging(self.config)
        self.logger = logging.getLogger(__name__)
        self.logger.info("=" * 60)
        self.logger.info("Starting r/frugalmalefashion Deal Bot")
        self.logger.info("=" * 60)

        # Initialize components
        self._init_components()

        # Test mode flag
        self.test_mode = self.config.get('advanced', {}).get('test_mode', False)
        if self.test_mode:
            self.logger.warning("⚠️  Running in TEST MODE - notifications will not be sent")

    def _init_components(self):
        """Initialize all bot components."""
        # Database
        db_path = self.config.get('database', {}).get('path', 'data/posts.db')
        self.db = Database(db_path)
        self.logger.info(f"Database initialized: {db_path}")

        # Reddit client
        reddit_client_id = os.getenv('REDDIT_CLIENT_ID')
        reddit_client_secret = os.getenv('REDDIT_CLIENT_SECRET')
        reddit_user_agent = os.getenv('REDDIT_USER_AGENT', 'FrugalMaleFashionBot/1.0')

        if not reddit_client_id or not reddit_client_secret:
            self.logger.error("Reddit API credentials not found in .env file")
            sys.exit(1)

        self.reddit = RedditClient(reddit_client_id, reddit_client_secret, reddit_user_agent)

        if not self.reddit.test_connection():
            self.logger.error("Failed to connect to Reddit API")
            sys.exit(1)

        # Sentiment analyzer
        self.sentiment = SentimentAnalyzer()

        # Post scorer
        scoring_config = self.config.get('scoring', {})
        self.scorer = PostScorer(
            sentiment_weight=scoring_config.get('sentiment_weight', 0.4),
            trending_weight=scoring_config.get('trending_weight', 0.4),
            freshness_weight=scoring_config.get('freshness_weight', 0.2),
            min_score=scoring_config.get('min_score', 10),
            min_comments=scoring_config.get('min_comments', 3)
        )

        # Email notifier
        smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        email_from = os.getenv('EMAIL_FROM')
        email_to = os.getenv('EMAIL_TO')
        email_password = os.getenv('EMAIL_PASSWORD')

        if not email_from or not email_to or not email_password:
            self.logger.error("Email credentials not found in .env file")
            sys.exit(1)

        self.notifier = EmailNotifier(smtp_server, smtp_port, email_from, email_to, email_password)

        if not self.notifier.test_connection():
            self.logger.error("Failed to connect to email server")
            sys.exit(1)

        self.logger.info("All components initialized successfully")

    def process_post(self, post: Dict[str, Any]) -> bool:
        """
        Process a single post: analyze, score, and potentially notify.

        Args:
            post: Post dictionary from Reddit

        Returns:
            True if notification was sent
        """
        post_id = post['post_id']

        # Check if already notified
        if self.db.was_notified(post_id):
            self.logger.debug(f"Already notified about post {post_id}, skipping")
            return False

        # Fetch and analyze comments
        comments_limit = self.config.get('reddit', {}).get('comments_to_analyze', 20)
        comments = self.reddit.get_top_comments(post_id, comments_limit)

        # Perform sentiment analysis
        sentiment_score = self.sentiment.analyze_post_with_comments(post, comments)
        deal_quality = self.sentiment.get_deal_quality_indicators(post, comments)

        # Get historical snapshots for velocity calculation
        snapshots = self.db.get_post_snapshots(post_id)

        # Calculate scores
        scores = self.scorer.calculate_overall_score(post, sentiment_score, snapshots)

        # Add post to database if new
        if not self.db.post_exists(post_id):
            post_data = {
                **post,
                'sentiment_score': scores['sentiment_score'],
                'trending_score': scores['trending_score'],
                'overall_score': scores['overall_score']
            }
            self.db.add_post(post_data)
        else:
            # Update existing post
            self.db.update_post_scores(
                post_id,
                post['score'],
                post['num_comments'],
                post['upvote_ratio'],
                scores['sentiment_score'],
                scores['trending_score'],
                scores['overall_score']
            )

        # Add snapshot if enabled
        if self.config.get('advanced', {}).get('enable_snapshots', True):
            self.db.add_snapshot(post_id, post['score'], post['num_comments'], post['upvote_ratio'])

        # Check if should notify
        threshold = self.config.get('scoring', {}).get('notification_threshold', 0.65)
        should_notify = self.scorer.should_notify(scores['overall_score'], threshold)

        if should_notify:
            self.logger.info(f"🔔 High-value deal detected: {post['title'][:60]}...")
            self.logger.info(f"   Score: {scores['overall_score']:.2%}, Sentiment: {deal_quality['sentiment_label']}")

            # Send notification (unless in test mode)
            if not self.test_mode:
                success = self.notifier.send_deal_notification(
                    post,
                    scores,
                    deal_quality['sentiment_label']
                )
                if success:
                    self.db.mark_notified(post_id)
                    return True
            else:
                self.logger.info("   [TEST MODE] Would have sent notification")
                return True

        return False

    def scan_reddit(self):
        """Main scanning function - fetches and processes posts."""
        self.logger.info("Starting Reddit scan...")

        try:
            # Fetch posts
            subreddit = self.config.get('reddit', {}).get('subreddit', 'frugalmalefashion')
            new_limit = self.config.get('reddit', {}).get('new_posts_limit', 30)
            hot_limit = self.config.get('reddit', {}).get('hot_posts_limit', 15)

            posts = self.reddit.get_combined_posts(subreddit, new_limit, hot_limit)
            self.logger.info(f"Fetched {len(posts)} posts from r/{subreddit}")

            # Process each post
            notifications_sent = 0
            for post in posts:
                try:
                    if self.process_post(post):
                        notifications_sent += 1
                except Exception as e:
                    self.logger.error(f"Error processing post {post.get('post_id')}: {e}")

            self.logger.info(f"Scan complete. Sent {notifications_sent} notifications.")

            # Print stats
            stats = self.db.get_stats()
            self.logger.info(f"Database stats: {stats['total_posts']} total posts, "
                           f"{stats['notified_posts']} notified, "
                           f"{stats['unnotified_posts']} pending")

        except Exception as e:
            self.logger.error(f"Error during Reddit scan: {e}", exc_info=True)

    def cleanup_database(self):
        """Clean up old database entries."""
        cleanup_days = self.config.get('database', {}).get('cleanup_days', 7)
        self.logger.info(f"Cleaning up database (removing posts older than {cleanup_days} days)")
        self.db.cleanup_old_posts(cleanup_days)

    def run(self):
        """Run the bot with scheduling."""
        # Run initial scan if configured
        if self.config.get('advanced', {}).get('run_initial_scan', True):
            self.logger.info("Running initial scan...")
            self.scan_reddit()

        # Setup scheduler
        scheduler = BlockingScheduler()

        # Schedule regular scans
        check_interval = self.config.get('reddit', {}).get('check_interval_minutes', 10)
        scheduler.add_job(
            self.scan_reddit,
            trigger=IntervalTrigger(minutes=check_interval),
            id='scan_reddit',
            name='Scan Reddit for new posts',
            replace_existing=True
        )
        self.logger.info(f"Scheduled Reddit scans every {check_interval} minutes")

        # Schedule database cleanup (daily at 3 AM)
        scheduler.add_job(
            self.cleanup_database,
            trigger=CronTrigger(hour=3, minute=0),
            id='cleanup_db',
            name='Clean up old database entries',
            replace_existing=True
        )
        self.logger.info("Scheduled database cleanup daily at 3:00 AM")

        # Start scheduler
        self.logger.info("=" * 60)
        self.logger.info("Bot is now running. Press Ctrl+C to stop.")
        self.logger.info("=" * 60)

        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            self.logger.info("Shutting down bot...")
            scheduler.shutdown()
            self.db.close()
            self.logger.info("Bot stopped.")


def main():
    """Main entry point."""
    # Check if config file exists
    config_path = "config/config.yaml"
    if not Path(config_path).exists():
        print(f"Error: Configuration file not found at {config_path}")
        sys.exit(1)

    # Check if .env file exists
    if not Path(".env").exists():
        print("Warning: .env file not found. Please copy .env.example to .env and configure it.")
        sys.exit(1)

    # Create and run bot
    bot = DealBot(config_path)
    bot.run()


if __name__ == "__main__":
    main()
