"""User feedback learning system to improve recommendations."""

from typing import Dict, List, Optional, Any
import numpy as np
from datetime import datetime, timedelta

from src.database import Database
from src.similarity_engine import SimilarityEngine
from src.config import settings


class FeedbackSystem:
    """Learn from user feedback to improve playlist recommendations."""
    
    # Feedback types
    FEEDBACK_LIKED = 'liked'
    FEEDBACK_SKIPPED = 'skipped'
    FEEDBACK_COMPLETED = 'completed'
    FEEDBACK_REPEATED = 'repeated'
    FEEDBACK_REMOVED = 'removed'
    
    def __init__(self, database: Database, similarity_engine: SimilarityEngine):
        self.db = database
        self.engine = similarity_engine
        self.feature_weights = self._load_weights()
    
    def _load_weights(self) -> Dict[str, float]:
        """Load feature weights from database or use defaults."""
        weights = self.db.get_feature_weights()
        if weights:
            return weights
        
        # Return default weights
        return {
            'tempo': settings.weight_tempo,
            'key': settings.weight_key,
            'spectral': settings.weight_spectral,
            'mfcc': settings.weight_mfcc,
            'chroma': settings.weight_chroma,
            'energy': settings.weight_energy
        }
    
    def _save_weights(self):
        """Save current feature weights to database."""
        self.db.save_feature_weights(self.feature_weights)
        self.engine.set_weights(self.feature_weights)
    
    def record_feedback(
        self,
        song_id: str,
        feedback_type: str,
        context_songs: Optional[List[str]] = None
    ):
        """
        Record user feedback for a song.
        
        Args:
            song_id: Song that received feedback
            feedback_type: Type of feedback (liked, skipped, etc.)
            context_songs: Songs that were playing before/after
        """
        # Validate feedback type
        valid_types = [
            self.FEEDBACK_LIKED,
            self.FEEDBACK_SKIPPED,
            self.FEEDBACK_COMPLETED,
            self.FEEDBACK_REPEATED,
            self.FEEDBACK_REMOVED
        ]
        
        if feedback_type not in valid_types:
            raise ValueError(f"Invalid feedback type: {feedback_type}")
        
        # Save to database
        self.db.save_feedback(song_id, feedback_type, context_songs)
    
    def get_song_score(self, song_id: str) -> float:
        """
        Calculate a score for a song based on feedback history.
        
        Returns:
            Score between -1 (negative feedback) and 1 (positive feedback)
        """
        stats = self.db.get_feedback_stats(song_id)
        
        if not stats:
            return 0.0  # Neutral for songs with no feedback
        
        # Weight different feedback types
        weights = {
            self.FEEDBACK_LIKED: 1.0,
            self.FEEDBACK_COMPLETED: 0.5,
            self.FEEDBACK_REPEATED: 0.8,
            self.FEEDBACK_SKIPPED: -0.7,
            self.FEEDBACK_REMOVED: -1.0
        }
        
        total_score = 0.0
        total_count = 0
        
        for feedback_type, count in stats.items():
            weight = weights.get(feedback_type, 0.0)
            total_score += weight * count
            total_count += count
        
        if total_count == 0:
            return 0.0
        
        # Normalize to [-1, 1]
        score = total_score / total_count
        return max(-1.0, min(1.0, score))
    
    def adjust_weights_from_feedback(self, learning_rate: float = 0.1):
        """
        Adjust feature weights based on accumulated feedback.
        
        This is a simplified learning approach. In production, you'd use
        more sophisticated ML techniques.
        
        Args:
            learning_rate: How much to adjust weights (0-1)
        """
        # Get all songs with feedback
        all_features = self.db.get_all_features()
        
        if not all_features:
            return
        
        # Analyze patterns in liked vs skipped songs
        liked_features = []
        disliked_features = []
        
        for song_data in all_features:
            song_id = song_data['song_id']
            score = self.get_song_score(song_id)
            
            if score > 0.3:  # Liked
                liked_features.append(song_data['features'])
            elif score < -0.3:  # Disliked
                disliked_features.append(song_data['features'])
        
        if not liked_features or not disliked_features:
            return
        
        # Calculate feature importance
        # This is a simplified approach - compare variance in liked vs disliked
        adjustments = {}
        
        # Tempo variance
        liked_tempos = [f.get('tempo', 0) for f in liked_features]
        disliked_tempos = [f.get('tempo', 0) for f in disliked_features]
        
        if liked_tempos and disliked_tempos:
            tempo_importance = abs(np.mean(liked_tempos) - np.mean(disliked_tempos)) / 100
            adjustments['tempo'] = tempo_importance
        
        # Energy variance
        liked_energy = [f.get('rms_mean', 0) for f in liked_features]
        disliked_energy = [f.get('rms_mean', 0) for f in disliked_features]
        
        if liked_energy and disliked_energy:
            energy_importance = abs(np.mean(liked_energy) - np.mean(disliked_energy))
            adjustments['energy'] = energy_importance
        
        # Apply adjustments with learning rate
        for feature, adjustment in adjustments.items():
            if feature in self.feature_weights:
                current = self.feature_weights[feature]
                self.feature_weights[feature] = (
                    current * (1 - learning_rate) +
                    adjustment * learning_rate
                )
        
        # Normalize weights
        total = sum(self.feature_weights.values())
        if total > 0:
            for key in self.feature_weights:
                self.feature_weights[key] /= total
                self.feature_weights[key] *= len(self.feature_weights)
        
        # Save updated weights
        self._save_weights()
    
    def get_feedback_summary(self) -> Dict[str, Any]:
        """Get summary of feedback statistics."""
        stats = self.db.get_stats()
        
        return {
            'total_feedback_entries': stats['feedback_entries'],
            'current_weights': self.feature_weights.copy()
        }
    
    def recommend_with_feedback(
        self,
        candidates: List[str],
        boost_factor: float = 0.2
    ) -> List[tuple[str, float]]:
        """
        Re-rank candidates based on feedback history.
        
        Args:
            candidates: List of candidate song IDs
            boost_factor: How much to boost/penalize based on feedback (0-1)
            
        Returns:
            List of (song_id, adjusted_score) tuples
        """
        ranked = []
        
        for song_id in candidates:
            feedback_score = self.get_song_score(song_id)
            
            # Adjust score based on feedback
            # Positive feedback boosts, negative penalizes
            adjusted_score = 1.0 + (feedback_score * boost_factor)
            
            ranked.append((song_id, adjusted_score))
        
        # Sort by adjusted score
        ranked.sort(key=lambda x: x[1], reverse=True)
        
        return ranked
    
    def get_trending_songs(
        self,
        time_window_days: int = 30,
        min_feedback_count: int = 3
    ) -> List[tuple[str, float]]:
        """
        Get songs that are trending positively based on recent feedback.
        
        Args:
            time_window_days: Look at feedback from last N days
            min_feedback_count: Minimum feedback entries to consider
            
        Returns:
            List of (song_id, score) tuples
        """
        # This would require timestamp-based queries
        # Simplified implementation
        all_features = self.db.get_all_features()
        
        trending = []
        for song_data in all_features:
            song_id = song_data['song_id']
            stats = self.db.get_feedback_stats(song_id)
            
            total_feedback = sum(stats.values())
            if total_feedback >= min_feedback_count:
                score = self.get_song_score(song_id)
                if score > 0:
                    trending.append((song_id, score))
        
        trending.sort(key=lambda x: x[1], reverse=True)
        return trending
    
    def reset_weights(self):
        """Reset feature weights to defaults."""
        self.feature_weights = {
            'tempo': settings.weight_tempo,
            'key': settings.weight_key,
            'spectral': settings.weight_spectral,
            'mfcc': settings.weight_mfcc,
            'chroma': settings.weight_chroma,
            'energy': settings.weight_energy
        }
        self._save_weights()
