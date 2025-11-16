"""
Notification module for sending email alerts about deals.
Uses SMTP to send formatted email notifications.
"""

import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, List
from datetime import datetime

logger = logging.getLogger(__name__)


class EmailNotifier:
    """Handles email notifications for Reddit deals."""

    def __init__(self, smtp_server: str, smtp_port: int,
                 from_email: str, to_email: str, password: str):
        """
        Initialize email notifier.

        Args:
            smtp_server: SMTP server address
            smtp_port: SMTP server port
            from_email: Sender email address
            to_email: Recipient email address
            password: Email password or app-specific password
        """
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.from_email = from_email
        self.to_email = to_email
        self.password = password

        logger.info(f"Email notifier initialized (from: {from_email}, to: {to_email})")

    def send_deal_notification(self, post: Dict[str, Any],
                              scores: Dict[str, float],
                              sentiment_label: str = None) -> bool:
        """
        Send notification about a single deal.

        Args:
            post: Post dictionary with deal information
            scores: Dictionary with scoring information
            sentiment_label: Human-readable sentiment label

        Returns:
            True if email was sent successfully
        """
        try:
            # Create email
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"🔥 r/frugalmalefashion Deal: {post.get('title', 'New Deal')[:100]}"
            msg['From'] = self.from_email
            msg['To'] = self.to_email

            # Create both plain text and HTML versions
            text_body = self._create_text_body(post, scores, sentiment_label)
            html_body = self._create_html_body(post, scores, sentiment_label)

            # Attach both versions
            part1 = MIMEText(text_body, 'plain')
            part2 = MIMEText(html_body, 'html')
            msg.attach(part1)
            msg.attach(part2)

            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.from_email, self.password)
                server.send_message(msg)

            logger.info(f"Notification sent for post {post.get('post_id')}")
            return True

        except Exception as e:
            logger.error(f"Failed to send notification: {e}")
            return False

    def send_digest(self, posts: List[Dict[str, Any]]) -> bool:
        """
        Send a digest email with multiple deals.

        Args:
            posts: List of post dictionaries with scores

        Returns:
            True if email was sent successfully
        """
        if not posts:
            logger.info("No posts to send in digest")
            return False

        try:
            # Create email
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"🛍️ Daily r/frugalmalefashion Digest - {len(posts)} Deals"
            msg['From'] = self.from_email
            msg['To'] = self.to_email

            # Create both versions
            text_body = self._create_digest_text_body(posts)
            html_body = self._create_digest_html_body(posts)

            # Attach both versions
            part1 = MIMEText(text_body, 'plain')
            part2 = MIMEText(html_body, 'html')
            msg.attach(part1)
            msg.attach(part2)

            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.from_email, self.password)
                server.send_message(msg)

            logger.info(f"Digest sent with {len(posts)} posts")
            return True

        except Exception as e:
            logger.error(f"Failed to send digest: {e}")
            return False

    def _create_text_body(self, post: Dict[str, Any],
                         scores: Dict[str, float],
                         sentiment_label: str = None) -> str:
        """Create plain text email body."""
        title = post.get('title', 'No title')
        url = post.get('permalink', post.get('url', ''))
        score = post.get('score', 0)
        comments = post.get('num_comments', 0)
        overall_score = scores.get('overall_score', 0)

        body = f"""
New Deal Alert from r/frugalmalefashion!

{title}

Score: {overall_score:.0%} ({sentiment_label or 'N/A'})
Reddit Score: {score} points | {comments} comments
Upvote Ratio: {post.get('upvote_ratio', 0):.0%}

Link: {url}

---
Breakdown:
- Sentiment: {scores.get('sentiment_score', 0):.0%}
- Trending: {scores.get('trending_score', 0):.0%}
- Freshness: {scores.get('freshness_score', 0):.0%}

This is an automated notification from your r/frugalmalefashion deal bot.
"""
        return body.strip()

    def _create_html_body(self, post: Dict[str, Any],
                         scores: Dict[str, float],
                         sentiment_label: str = None) -> str:
        """Create HTML email body."""
        title = post.get('title', 'No title')
        url = post.get('permalink', post.get('url', ''))
        score = post.get('score', 0)
        comments = post.get('num_comments', 0)
        overall_score = scores.get('overall_score', 0)
        upvote_ratio = post.get('upvote_ratio', 0)

        # Color code based on overall score
        if overall_score >= 0.8:
            score_color = '#28a745'  # Green
        elif overall_score >= 0.65:
            score_color = '#ffc107'  # Yellow
        else:
            score_color = '#6c757d'  # Gray

        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background-color: #ff4500; color: white; padding: 15px; border-radius: 5px; }}
                .title {{ font-size: 18px; font-weight: bold; margin: 15px 0; }}
                .score-badge {{
                    background-color: {score_color};
                    color: white;
                    padding: 5px 10px;
                    border-radius: 3px;
                    display: inline-block;
                    font-weight: bold;
                }}
                .stats {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 15px 0; }}
                .stat-row {{ margin: 5px 0; }}
                .button {{
                    background-color: #ff4500;
                    color: white;
                    padding: 10px 20px;
                    text-decoration: none;
                    border-radius: 5px;
                    display: inline-block;
                    margin: 15px 0;
                }}
                .breakdown {{ font-size: 12px; color: #666; margin-top: 20px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h2>🔥 New Deal Alert</h2>
                    <p>r/frugalmalefashion</p>
                </div>

                <div class="title">{title}</div>

                <div>
                    <span class="score-badge">{overall_score:.0%} Match</span>
                    {f'<span style="margin-left: 10px;">{sentiment_label}</span>' if sentiment_label else ''}
                </div>

                <div class="stats">
                    <div class="stat-row">⬆️ <strong>{score}</strong> points | 💬 <strong>{comments}</strong> comments</div>
                    <div class="stat-row">📊 Upvote Ratio: <strong>{upvote_ratio:.0%}</strong></div>
                </div>

                <a href="{url}" class="button">View Deal on Reddit</a>

                <div class="breakdown">
                    <strong>Score Breakdown:</strong><br>
                    Sentiment: {scores.get('sentiment_score', 0):.0%} |
                    Trending: {scores.get('trending_score', 0):.0%} |
                    Freshness: {scores.get('freshness_score', 0):.0%}
                </div>

                <p style="font-size: 11px; color: #999; margin-top: 30px;">
                    This is an automated notification from your r/frugalmalefashion deal bot.
                </p>
            </div>
        </body>
        </html>
        """
        return html

    def _create_digest_text_body(self, posts: List[Dict[str, Any]]) -> str:
        """Create plain text digest body."""
        body = f"Your r/frugalmalefashion Daily Digest\n"
        body += f"Found {len(posts)} deals worth checking out:\n\n"

        for i, post_data in enumerate(posts, 1):
            post = post_data.get('post', {})
            scores = post_data.get('scores', {})
            body += f"{i}. {post.get('title', 'No title')}\n"
            body += f"   Score: {scores.get('overall_score', 0):.0%} | "
            body += f"Reddit: {post.get('score', 0)} pts, {post.get('num_comments', 0)} comments\n"
            body += f"   {post.get('permalink', '')}\n\n"

        body += "\n---\nAutomated digest from your deal bot"
        return body

    def _create_digest_html_body(self, posts: List[Dict[str, Any]]) -> str:
        """Create HTML digest body."""
        html = """
        <html>
        <head>
            <style>
                body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
                .container { max-width: 600px; margin: 0 auto; padding: 20px; }
                .header { background-color: #ff4500; color: white; padding: 15px; border-radius: 5px; }
                .deal-item {
                    border-left: 4px solid #ff4500;
                    padding: 15px;
                    margin: 15px 0;
                    background-color: #f8f9fa;
                }
                .deal-title { font-weight: bold; font-size: 16px; margin-bottom: 5px; }
                .deal-stats { font-size: 14px; color: #666; }
                .button {
                    background-color: #ff4500;
                    color: white;
                    padding: 5px 15px;
                    text-decoration: none;
                    border-radius: 3px;
                    display: inline-block;
                    font-size: 14px;
                }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h2>🛍️ Daily Deal Digest</h2>
                    <p>r/frugalmalefashion - """ + datetime.now().strftime('%B %d, %Y') + """</p>
                </div>

                <p>Found <strong>""" + str(len(posts)) + """</strong> deals worth checking out:</p>
        """

        for post_data in posts:
            post = post_data.get('post', {})
            scores = post_data.get('scores', {})
            html += f"""
                <div class="deal-item">
                    <div class="deal-title">{post.get('title', 'No title')}</div>
                    <div class="deal-stats">
                        Score: {scores.get('overall_score', 0):.0%} |
                        {post.get('score', 0)} points, {post.get('num_comments', 0)} comments
                    </div>
                    <a href="{post.get('permalink', '')}" class="button">View Deal</a>
                </div>
            """

        html += """
                <p style="font-size: 11px; color: #999; margin-top: 30px;">
                    This is an automated digest from your r/frugalmalefashion deal bot.
                </p>
            </div>
        </body>
        </html>
        """
        return html

    def test_connection(self) -> bool:
        """
        Test SMTP connection and credentials.

        Returns:
            True if connection successful
        """
        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.from_email, self.password)
            logger.info("SMTP connection test successful")
            return True
        except Exception as e:
            logger.error(f"SMTP connection test failed: {e}")
            return False
