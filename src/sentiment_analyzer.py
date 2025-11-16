"""
Sentiment analysis module for analyzing Reddit posts and comments.
Uses VADER (Valence Aware Dictionary and sEntiment Reasoner) for social media text.
"""

import logging
from typing import List, Dict, Any
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
import re

logger = logging.getLogger(__name__)


class SentimentAnalyzer:
    """Analyzes sentiment of Reddit posts and comments."""

    def __init__(self):
        """Initialize VADER sentiment analyzer."""
        self.analyzer = SentimentIntensityAnalyzer()
        logger.info("Sentiment analyzer initialized")

    def analyze_text(self, text: str) -> Dict[str, float]:
        """
        Analyze sentiment of a single text string.

        Args:
            text: Text to analyze

        Returns:
            Dictionary with sentiment scores:
            - compound: Overall sentiment (-1 to 1)
            - pos: Positive sentiment (0 to 1)
            - neu: Neutral sentiment (0 to 1)
            - neg: Negative sentiment (0 to 1)
        """
        if not text or not text.strip():
            return {'compound': 0.0, 'pos': 0.0, 'neu': 1.0, 'neg': 0.0}

        # Clean text (remove excessive whitespace, URLs)
        cleaned_text = self._clean_text(text)

        # Get VADER scores
        scores = self.analyzer.polarity_scores(cleaned_text)

        logger.debug(f"Sentiment scores for text: {scores}")
        return scores

    def analyze_post(self, post: Dict[str, Any]) -> float:
        """
        Analyze sentiment of a post (title + selftext).

        Args:
            post: Post dictionary with 'title' and 'selftext'

        Returns:
            Compound sentiment score (-1 to 1)
        """
        # Combine title and selftext (title is weighted more)
        title = post.get('title', '')
        selftext = post.get('selftext', '')

        # Title gets 60% weight, selftext gets 40%
        title_sentiment = self.analyze_text(title)['compound']
        selftext_sentiment = self.analyze_text(selftext)['compound']

        # Weighted average
        post_sentiment = (title_sentiment * 0.6) + (selftext_sentiment * 0.4)

        logger.debug(f"Post sentiment: {post_sentiment:.3f}")
        return post_sentiment

    def analyze_comments(self, comments: List[str]) -> Dict[str, float]:
        """
        Analyze sentiment of multiple comments.

        Args:
            comments: List of comment text strings

        Returns:
            Dictionary with aggregated sentiment metrics:
            - average_compound: Average sentiment across all comments
            - positive_ratio: Ratio of positive comments
            - negative_ratio: Ratio of negative comments
            - neutral_ratio: Ratio of neutral comments
        """
        if not comments:
            return {
                'average_compound': 0.0,
                'positive_ratio': 0.0,
                'negative_ratio': 0.0,
                'neutral_ratio': 1.0
            }

        scores = []
        positive_count = 0
        negative_count = 0
        neutral_count = 0

        for comment in comments:
            sentiment = self.analyze_text(comment)
            compound = sentiment['compound']
            scores.append(compound)

            # Classify based on compound score
            if compound >= 0.05:
                positive_count += 1
            elif compound <= -0.05:
                negative_count += 1
            else:
                neutral_count += 1

        total = len(comments)
        average_compound = sum(scores) / total if scores else 0.0

        return {
            'average_compound': average_compound,
            'positive_ratio': positive_count / total,
            'negative_ratio': negative_count / total,
            'neutral_ratio': neutral_count / total
        }

    def analyze_post_with_comments(self, post: Dict[str, Any],
                                   comments: List[str]) -> float:
        """
        Analyze overall sentiment combining post and comments.

        Args:
            post: Post dictionary
            comments: List of comment text strings

        Returns:
            Combined sentiment score (-1 to 1)
        """
        # Get post sentiment (40% weight)
        post_sentiment = self.analyze_post(post)

        # Get comment sentiment (60% weight - community reaction matters more)
        comment_analysis = self.analyze_comments(comments)
        comment_sentiment = comment_analysis['average_compound']

        # Weighted combination
        overall_sentiment = (post_sentiment * 0.4) + (comment_sentiment * 0.6)

        logger.info(f"Overall sentiment for post {post.get('post_id')}: {overall_sentiment:.3f}")
        return overall_sentiment

    def interpret_sentiment(self, score: float) -> str:
        """
        Convert numerical sentiment score to human-readable label.

        Args:
            score: Compound sentiment score (-1 to 1)

        Returns:
            Sentiment label: 'Very Positive', 'Positive', 'Neutral', 'Negative', 'Very Negative'
        """
        if score >= 0.5:
            return "Very Positive"
        elif score >= 0.05:
            return "Positive"
        elif score > -0.05:
            return "Neutral"
        elif score > -0.5:
            return "Negative"
        else:
            return "Very Negative"

    def _clean_text(self, text: str) -> str:
        """
        Clean text for sentiment analysis.

        Args:
            text: Raw text

        Returns:
            Cleaned text
        """
        # Remove URLs
        text = re.sub(r'http\S+|www.\S+', '', text)

        # Remove Reddit-specific formatting
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)  # [text](url) -> text

        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text).strip()

        return text

    def get_deal_quality_indicators(self, post: Dict[str, Any],
                                    comments: List[str]) -> Dict[str, Any]:
        """
        Extract deal-quality indicators from sentiment analysis.
        Looks for specific patterns that indicate good vs bad deals.

        Args:
            post: Post dictionary
            comments: List of comment strings

        Returns:
            Dictionary with deal quality metrics
        """
        # Keywords indicating good deals
        positive_keywords = [
            'great deal', 'good deal', 'steal', 'cop', 'copped',
            'thanks op', 'thank you', 'amazing', 'perfect',
            'buy it now', 'don\'t hesitate', 'highly recommend'
        ]

        # Keywords indicating bad deals or concerns
        negative_keywords = [
            'not a deal', 'bad quality', 'overpriced', 'skip',
            'pass', 'terrible', 'waste', 'poor quality',
            'cheaper elsewhere', 'not worth'
        ]

        # Count keyword occurrences in comments
        positive_mentions = 0
        negative_mentions = 0

        combined_text = ' '.join(comments).lower()

        for keyword in positive_keywords:
            positive_mentions += combined_text.count(keyword.lower())

        for negative_keywords in negative_keywords:
            negative_mentions += combined_text.count(negative_keywords.lower())

        # Calculate overall sentiment
        overall_sentiment = self.analyze_post_with_comments(post, comments)

        return {
            'overall_sentiment': overall_sentiment,
            'sentiment_label': self.interpret_sentiment(overall_sentiment),
            'positive_keyword_count': positive_mentions,
            'negative_keyword_count': negative_mentions,
            'deal_enthusiasm': overall_sentiment > 0.1 and positive_mentions > negative_mentions
        }
