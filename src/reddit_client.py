"""
Reddit client module for fetching posts from r/frugalmalefashion.
Uses PRAW (Python Reddit API Wrapper) for Reddit API access.
"""

import logging
from typing import List, Dict, Any, Optional
import praw
from praw.models import Submission, Comment

logger = logging.getLogger(__name__)


class RedditClient:
    """Handles Reddit API interactions."""

    def __init__(self, client_id: str, client_secret: str, user_agent: str):
        """
        Initialize Reddit API client.

        Args:
            client_id: Reddit API client ID
            client_secret: Reddit API client secret
            user_agent: User agent string for API requests
        """
        self.reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent
        )
        self.reddit.read_only = True
        logger.info("Reddit client initialized")

    def get_new_posts(self, subreddit_name: str = "frugalmalefashion",
                     limit: int = 50) -> List[Dict[str, Any]]:
        """
        Fetch new posts from a subreddit.

        Args:
            subreddit_name: Name of subreddit to fetch from
            limit: Maximum number of posts to fetch

        Returns:
            List of post dictionaries with metadata
        """
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            posts = []

            for submission in subreddit.new(limit=limit):
                posts.append(self._submission_to_dict(submission))

            logger.info(f"Fetched {len(posts)} new posts from r/{subreddit_name}")
            return posts

        except Exception as e:
            logger.error(f"Error fetching new posts: {e}")
            return []

    def get_hot_posts(self, subreddit_name: str = "frugalmalefashion",
                     limit: int = 25) -> List[Dict[str, Any]]:
        """
        Fetch hot posts from a subreddit.

        Args:
            subreddit_name: Name of subreddit to fetch from
            limit: Maximum number of posts to fetch

        Returns:
            List of post dictionaries with metadata
        """
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            posts = []

            for submission in subreddit.hot(limit=limit):
                if not submission.stickied:  # Skip pinned posts
                    posts.append(self._submission_to_dict(submission))

            logger.info(f"Fetched {len(posts)} hot posts from r/{subreddit_name}")
            return posts

        except Exception as e:
            logger.error(f"Error fetching hot posts: {e}")
            return []

    def get_post_by_id(self, post_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch a specific post by ID.

        Args:
            post_id: Reddit post ID

        Returns:
            Post dictionary or None if not found
        """
        try:
            submission = self.reddit.submission(id=post_id)
            return self._submission_to_dict(submission)
        except Exception as e:
            logger.error(f"Error fetching post {post_id}: {e}")
            return None

    def get_top_comments(self, post_id: str, limit: int = 20) -> List[str]:
        """
        Get top-level comments from a post.

        Args:
            post_id: Reddit post ID
            limit: Maximum number of comments to fetch

        Returns:
            List of comment text strings
        """
        try:
            submission = self.reddit.submission(id=post_id)
            submission.comment_sort = 'best'
            submission.comments.replace_more(limit=0)  # Don't fetch "more comments"

            comments = []
            for comment in submission.comments[:limit]:
                if isinstance(comment, Comment) and comment.body:
                    # Filter out deleted/removed comments
                    if comment.body not in ['[deleted]', '[removed]']:
                        comments.append(comment.body)

            logger.debug(f"Fetched {len(comments)} comments from post {post_id}")
            return comments

        except Exception as e:
            logger.error(f"Error fetching comments for post {post_id}: {e}")
            return []

    def _submission_to_dict(self, submission: Submission) -> Dict[str, Any]:
        """
        Convert PRAW Submission object to dictionary.

        Args:
            submission: PRAW Submission object

        Returns:
            Dictionary with post data
        """
        return {
            'post_id': submission.id,
            'title': submission.title,
            'selftext': submission.selftext if submission.is_self else '',
            'url': submission.url,
            'permalink': f"https://reddit.com{submission.permalink}",
            'author': str(submission.author) if submission.author else '[deleted]',
            'subreddit': str(submission.subreddit),
            'score': submission.score,
            'num_comments': submission.num_comments,
            'upvote_ratio': submission.upvote_ratio,
            'created_utc': int(submission.created_utc),
            'is_self': submission.is_self,
            'link_flair_text': submission.link_flair_text,
            'domain': submission.domain,
            'over_18': submission.over_18
        }

    def get_combined_posts(self, subreddit_name: str = "frugalmalefashion",
                          new_limit: int = 30, hot_limit: int = 15) -> List[Dict[str, Any]]:
        """
        Fetch both new and hot posts, removing duplicates.

        Args:
            subreddit_name: Name of subreddit
            new_limit: How many new posts to fetch
            hot_limit: How many hot posts to fetch

        Returns:
            Combined list of unique posts
        """
        new_posts = self.get_new_posts(subreddit_name, new_limit)
        hot_posts = self.get_hot_posts(subreddit_name, hot_limit)

        # Combine and deduplicate
        seen_ids = set()
        combined = []

        for post in new_posts + hot_posts:
            if post['post_id'] not in seen_ids:
                seen_ids.add(post['post_id'])
                combined.append(post)

        logger.info(f"Combined {len(combined)} unique posts")
        return combined

    def test_connection(self) -> bool:
        """
        Test Reddit API connection.

        Returns:
            True if connection is successful
        """
        try:
            # Try to fetch one post to verify credentials
            subreddit = self.reddit.subreddit("frugalmalefashion")
            next(subreddit.new(limit=1))
            logger.info("Reddit API connection test successful")
            return True
        except Exception as e:
            logger.error(f"Reddit API connection test failed: {e}")
            return False
