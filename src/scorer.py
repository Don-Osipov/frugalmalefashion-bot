"""
Scoring module for ranking Reddit posts based on multiple factors.
Combines sentiment, trending metrics, and freshness to determine notification worthiness.
"""

import logging
from typing import Dict, Any, List
from datetime import datetime
import math

logger = logging.getLogger(__name__)


class PostScorer:
    """Calculates composite scores for Reddit posts."""

    def __init__(self, sentiment_weight: float = 0.4,
                 trending_weight: float = 0.4,
                 freshness_weight: float = 0.2,
                 min_score: int = 10,
                 min_comments: int = 3):
        """
        Initialize scorer with configurable weights.

        Args:
            sentiment_weight: Weight for sentiment score (0-1)
            trending_weight: Weight for trending score (0-1)
            freshness_weight: Weight for freshness score (0-1)
            min_score: Minimum post score to consider
            min_comments: Minimum comments to consider
        """
        # Normalize weights to sum to 1.0
        total = sentiment_weight + trending_weight + freshness_weight
        self.sentiment_weight = sentiment_weight / total
        self.trending_weight = trending_weight / total
        self.freshness_weight = freshness_weight / total

        self.min_score = min_score
        self.min_comments = min_comments

        logger.info(f"Scorer initialized with weights: sentiment={self.sentiment_weight:.2f}, "
                   f"trending={self.trending_weight:.2f}, freshness={self.freshness_weight:.2f}")

    def calculate_sentiment_score(self, sentiment: float) -> float:
        """
        Normalize sentiment score to 0-1 range.

        Args:
            sentiment: Raw sentiment score (-1 to 1)

        Returns:
            Normalized score (0 to 1)
        """
        # Convert from [-1, 1] to [0, 1]
        # We care more about positive sentiment for deals
        if sentiment > 0:
            # Positive sentiment: scale to 0.5-1.0
            return 0.5 + (sentiment * 0.5)
        else:
            # Negative sentiment: scale to 0-0.5 (but heavily penalize)
            return max(0, 0.5 + (sentiment * 0.5))

    def calculate_trending_score(self, post: Dict[str, Any],
                                 snapshots: List[Dict[str, Any]] = None) -> float:
        """
        Calculate trending score based on velocity and engagement.

        Args:
            post: Post dictionary with score, num_comments, upvote_ratio
            snapshots: Optional historical snapshots for velocity calculation

        Returns:
            Trending score (0 to 1)
        """
        score = post.get('score', 0)
        num_comments = post.get('num_comments', 0)
        upvote_ratio = post.get('upvote_ratio', 0.5)
        created_utc = post.get('created_utc', datetime.utcnow().timestamp())

        # Calculate post age in hours
        now = datetime.utcnow().timestamp()
        age_hours = max((now - created_utc) / 3600, 0.1)  # Minimum 0.1 to avoid division by zero

        # Calculate velocity (score per hour)
        score_velocity = score / age_hours
        comment_velocity = num_comments / age_hours

        # If we have snapshots, calculate actual velocity
        if snapshots and len(snapshots) >= 2:
            recent_velocity = self._calculate_velocity_from_snapshots(snapshots)
            score_velocity = max(score_velocity, recent_velocity)

        # Normalize components
        # Logarithmic scaling for velocity (deals with wide range of values)
        score_component = math.log(score_velocity + 1) / math.log(100)  # Assume 100/hr is excellent
        comment_component = math.log(comment_velocity + 1) / math.log(10)  # Assume 10/hr is excellent

        # Upvote ratio component (already 0-1)
        ratio_component = upvote_ratio

        # Combine components (equal weight)
        trending_score = (score_component + comment_component + ratio_component) / 3

        # Cap at 1.0
        trending_score = min(trending_score, 1.0)

        logger.debug(f"Trending score: {trending_score:.3f} "
                    f"(velocity: {score_velocity:.1f}/hr, ratio: {upvote_ratio:.2f})")
        return trending_score

    def calculate_freshness_score(self, post: Dict[str, Any]) -> float:
        """
        Calculate freshness score based on post age.
        Newer posts score higher, with decay over time.

        Args:
            post: Post dictionary with created_utc

        Returns:
            Freshness score (0 to 1)
        """
        created_utc = post.get('created_utc', datetime.utcnow().timestamp())
        now = datetime.utcnow().timestamp()
        age_hours = (now - created_utc) / 3600

        # Exponential decay: 1.0 at 0 hours, 0.5 at 6 hours, approaches 0 after 24 hours
        # Formula: e^(-age/half_life)
        half_life = 6.0  # hours
        freshness = math.exp(-age_hours / half_life)

        logger.debug(f"Freshness score: {freshness:.3f} (age: {age_hours:.1f} hours)")
        return freshness

    def calculate_overall_score(self, post: Dict[str, Any],
                               sentiment: float,
                               snapshots: List[Dict[str, Any]] = None) -> Dict[str, float]:
        """
        Calculate overall score combining all factors.

        Args:
            post: Post dictionary
            sentiment: Sentiment score from analyzer
            snapshots: Optional historical snapshots

        Returns:
            Dictionary with component scores and overall score
        """
        # Check minimum thresholds
        if post.get('score', 0) < self.min_score:
            logger.debug(f"Post {post.get('post_id')} below minimum score threshold")
            return {
                'sentiment_score': 0.0,
                'trending_score': 0.0,
                'freshness_score': 0.0,
                'overall_score': 0.0,
                'reason': 'Below minimum score'
            }

        if post.get('num_comments', 0) < self.min_comments:
            logger.debug(f"Post {post.get('post_id')} below minimum comments threshold")
            return {
                'sentiment_score': 0.0,
                'trending_score': 0.0,
                'freshness_score': 0.0,
                'overall_score': 0.0,
                'reason': 'Below minimum comments'
            }

        # Calculate component scores
        sentiment_score = self.calculate_sentiment_score(sentiment)
        trending_score = self.calculate_trending_score(post, snapshots)
        freshness_score = self.calculate_freshness_score(post)

        # Calculate weighted overall score
        overall_score = (
            sentiment_score * self.sentiment_weight +
            trending_score * self.trending_weight +
            freshness_score * self.freshness_weight
        )

        logger.info(f"Post {post.get('post_id')} - Overall: {overall_score:.3f} "
                   f"(sentiment: {sentiment_score:.3f}, trending: {trending_score:.3f}, "
                   f"freshness: {freshness_score:.3f})")

        return {
            'sentiment_score': sentiment_score,
            'trending_score': trending_score,
            'freshness_score': freshness_score,
            'overall_score': overall_score
        }

    def should_notify(self, overall_score: float, threshold: float = 0.65) -> bool:
        """
        Determine if a post should trigger a notification.

        Args:
            overall_score: Calculated overall score
            threshold: Minimum score to trigger notification

        Returns:
            True if notification should be sent
        """
        should_send = overall_score >= threshold
        if should_send:
            logger.info(f"Score {overall_score:.3f} exceeds threshold {threshold:.3f} - will notify")
        return should_send

    def _calculate_velocity_from_snapshots(self, snapshots: List[Dict[str, Any]]) -> float:
        """
        Calculate recent velocity from historical snapshots.

        Args:
            snapshots: List of snapshot dictionaries

        Returns:
            Score velocity (points per hour)
        """
        if len(snapshots) < 2:
            return 0.0

        # Get most recent and oldest snapshot
        oldest = snapshots[0]
        newest = snapshots[-1]

        # Calculate change over time
        score_change = newest['score'] - oldest['score']
        time_change = newest['timestamp'] - oldest['timestamp']

        # Convert to per-hour rate
        if time_change > 0:
            velocity = (score_change / time_change) * 3600  # Convert seconds to hours
            return max(velocity, 0)  # Only positive velocity

        return 0.0

    def rank_posts(self, posts_with_scores: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Rank posts by overall score.

        Args:
            posts_with_scores: List of posts with calculated scores

        Returns:
            Sorted list (highest score first)
        """
        return sorted(posts_with_scores,
                     key=lambda x: x.get('overall_score', 0),
                     reverse=True)
