"""
Database module for tracking Reddit posts and notifications.
Uses SQLite to store post metadata, scores, and notification history.
"""

import sqlite3
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)


class Database:
    """Handles all database operations for the bot."""

    def __init__(self, db_path: str = "data/posts.db"):
        """
        Initialize database connection and create tables if needed.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path

        # Ensure data directory exists
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row  # Enable column access by name
        self._create_tables()

    def _create_tables(self):
        """Create database tables if they don't exist."""
        cursor = self.conn.cursor()

        # Table for tracking posts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                post_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                url TEXT,
                author TEXT,
                subreddit TEXT,
                score INTEGER,
                num_comments INTEGER,
                upvote_ratio REAL,
                created_utc INTEGER,
                first_seen_utc INTEGER,
                last_checked_utc INTEGER,
                sentiment_score REAL,
                trending_score REAL,
                overall_score REAL,
                notified BOOLEAN DEFAULT 0,
                notified_utc INTEGER
            )
        """)

        # Table for tracking post snapshots (for velocity calculation)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS post_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                score INTEGER,
                num_comments INTEGER,
                upvote_ratio REAL,
                FOREIGN KEY (post_id) REFERENCES posts(post_id)
            )
        """)

        # Index for faster queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_post_snapshots_post_id
            ON post_snapshots(post_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_posts_notified
            ON posts(notified, overall_score)
        """)

        self.conn.commit()
        logger.info("Database tables initialized")

    def post_exists(self, post_id: str) -> bool:
        """
        Check if a post has been seen before.

        Args:
            post_id: Reddit post ID

        Returns:
            True if post exists in database
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT 1 FROM posts WHERE post_id = ?", (post_id,))
        return cursor.fetchone() is not None

    def add_post(self, post_data: Dict[str, Any]) -> bool:
        """
        Add a new post to the database.

        Args:
            post_data: Dictionary containing post information

        Returns:
            True if post was added, False if it already exists
        """
        if self.post_exists(post_data['post_id']):
            return False

        cursor = self.conn.cursor()
        now = int(datetime.utcnow().timestamp())

        cursor.execute("""
            INSERT INTO posts (
                post_id, title, url, author, subreddit,
                score, num_comments, upvote_ratio, created_utc,
                first_seen_utc, last_checked_utc,
                sentiment_score, trending_score, overall_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            post_data['post_id'],
            post_data['title'],
            post_data.get('url'),
            post_data.get('author'),
            post_data.get('subreddit'),
            post_data.get('score', 0),
            post_data.get('num_comments', 0),
            post_data.get('upvote_ratio', 0.0),
            post_data.get('created_utc', now),
            now,
            now,
            post_data.get('sentiment_score', 0.0),
            post_data.get('trending_score', 0.0),
            post_data.get('overall_score', 0.0)
        ))

        self.conn.commit()
        logger.debug(f"Added post {post_data['post_id']} to database")
        return True

    def update_post_scores(self, post_id: str, score: int, num_comments: int,
                          upvote_ratio: float, sentiment_score: float,
                          trending_score: float, overall_score: float):
        """
        Update post metrics and scores.

        Args:
            post_id: Reddit post ID
            score: Current post score (upvotes - downvotes)
            num_comments: Number of comments
            upvote_ratio: Ratio of upvotes to total votes
            sentiment_score: Calculated sentiment score
            trending_score: Calculated trending score
            overall_score: Combined overall score
        """
        cursor = self.conn.cursor()
        now = int(datetime.utcnow().timestamp())

        cursor.execute("""
            UPDATE posts
            SET score = ?, num_comments = ?, upvote_ratio = ?,
                sentiment_score = ?, trending_score = ?, overall_score = ?,
                last_checked_utc = ?
            WHERE post_id = ?
        """, (score, num_comments, upvote_ratio, sentiment_score,
              trending_score, overall_score, now, post_id))

        self.conn.commit()

    def add_snapshot(self, post_id: str, score: int, num_comments: int,
                    upvote_ratio: float):
        """
        Add a snapshot of post metrics for velocity tracking.

        Args:
            post_id: Reddit post ID
            score: Current post score
            num_comments: Number of comments
            upvote_ratio: Upvote ratio
        """
        cursor = self.conn.cursor()
        now = int(datetime.utcnow().timestamp())

        cursor.execute("""
            INSERT INTO post_snapshots (post_id, timestamp, score, num_comments, upvote_ratio)
            VALUES (?, ?, ?, ?, ?)
        """, (post_id, now, score, num_comments, upvote_ratio))

        self.conn.commit()

    def get_post_snapshots(self, post_id: str, hours: int = 24) -> List[Dict[str, Any]]:
        """
        Get recent snapshots for a post to calculate velocity.

        Args:
            post_id: Reddit post ID
            hours: How many hours back to look

        Returns:
            List of snapshot dictionaries
        """
        cursor = self.conn.cursor()
        cutoff = int(datetime.utcnow().timestamp()) - (hours * 3600)

        cursor.execute("""
            SELECT * FROM post_snapshots
            WHERE post_id = ? AND timestamp >= ?
            ORDER BY timestamp ASC
        """, (post_id, cutoff))

        return [dict(row) for row in cursor.fetchall()]

    def mark_notified(self, post_id: str):
        """
        Mark a post as having been notified.

        Args:
            post_id: Reddit post ID
        """
        cursor = self.conn.cursor()
        now = int(datetime.utcnow().timestamp())

        cursor.execute("""
            UPDATE posts
            SET notified = 1, notified_utc = ?
            WHERE post_id = ?
        """, (now, post_id))

        self.conn.commit()
        logger.info(f"Marked post {post_id} as notified")

    def was_notified(self, post_id: str) -> bool:
        """
        Check if user was already notified about this post.

        Args:
            post_id: Reddit post ID

        Returns:
            True if user was notified
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT notified FROM posts WHERE post_id = ?", (post_id,))
        row = cursor.fetchone()
        return row and row['notified']

    def get_top_unnotified_posts(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get top scoring posts that haven't been notified yet.

        Args:
            limit: Maximum number of posts to return

        Returns:
            List of post dictionaries
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM posts
            WHERE notified = 0
            ORDER BY overall_score DESC
            LIMIT ?
        """, (limit,))

        return [dict(row) for row in cursor.fetchall()]

    def cleanup_old_posts(self, days: int = 7):
        """
        Remove posts and snapshots older than specified days.

        Args:
            days: Number of days to keep
        """
        cursor = self.conn.cursor()
        cutoff = int(datetime.utcnow().timestamp()) - (days * 24 * 3600)

        # Delete old snapshots
        cursor.execute("DELETE FROM post_snapshots WHERE timestamp < ?", (cutoff,))

        # Delete old posts
        cursor.execute("DELETE FROM posts WHERE created_utc < ?", (cutoff,))

        deleted_snapshots = cursor.rowcount
        self.conn.commit()

        logger.info(f"Cleaned up posts and snapshots older than {days} days")

    def get_stats(self) -> Dict[str, int]:
        """
        Get database statistics.

        Returns:
            Dictionary with counts of posts, snapshots, etc.
        """
        cursor = self.conn.cursor()

        cursor.execute("SELECT COUNT(*) as count FROM posts")
        total_posts = cursor.fetchone()['count']

        cursor.execute("SELECT COUNT(*) as count FROM posts WHERE notified = 1")
        notified_posts = cursor.fetchone()['count']

        cursor.execute("SELECT COUNT(*) as count FROM post_snapshots")
        total_snapshots = cursor.fetchone()['count']

        return {
            'total_posts': total_posts,
            'notified_posts': notified_posts,
            'unnotified_posts': total_posts - notified_posts,
            'total_snapshots': total_snapshots
        }

    def close(self):
        """Close database connection."""
        self.conn.close()
        logger.debug("Database connection closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
