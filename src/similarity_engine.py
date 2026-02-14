"""Similarity calculation and song matching engine."""

import numpy as np
from typing import List, Dict, Any, Tuple, Optional
from sklearn.metrics.pairwise import cosine_similarity, euclidean_distances
from sklearn.preprocessing import StandardScaler

from src.config import settings
from src.audio_analyzer import AudioAnalyzer


class SimilarityEngine:
    """Calculate similarity between songs based on audio features."""
    
    def __init__(self):
        self.analyzer = AudioAnalyzer()
        self.scaler = StandardScaler()
        self.feature_vectors = {}
        self.song_features = {}  # Store original feature dicts
        self.song_metadata = {}
        self.is_fitted = False
        
        # Feature weights (can be adjusted by learning system)
        self.weights = self._get_default_weights()
    
    def _get_default_weights(self) -> Dict[str, float]:
        """Get default feature weights from settings."""
        return {
            'tempo': settings.weight_tempo,
            'key': settings.weight_key,
            'spectral': settings.weight_spectral,
            'mfcc': settings.weight_mfcc,
            'chroma': settings.weight_chroma,
            'energy': settings.weight_energy
        }
    
    def set_weights(self, weights: Dict[str, float]):
        """Update feature weights."""
        self.weights.update(weights)
    
    def add_song(
        self,
        song_id: str,
        features: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Add a song to the similarity engine.
        
        Args:
            song_id: Unique song identifier
            features: Extracted audio features
            metadata: Optional song metadata
        """
        vector = self.analyzer.features_to_vector(features)
        self.feature_vectors[song_id] = vector
        self.song_features[song_id] = features  # Store original features
        
        if metadata:
            self.song_metadata[song_id] = metadata
        
        # Mark as not fitted since we added new data
        self.is_fitted = False
    
    def fit(self):
        """Fit the scaler on all feature vectors."""
        if not self.feature_vectors:
            raise ValueError("No songs added to similarity engine")
        
        vectors = np.array(list(self.feature_vectors.values()))
        self.scaler.fit(vectors)
        self.is_fitted = True
    
    def _get_scaled_vector(self, song_id: str) -> np.ndarray:
        """Get scaled feature vector for a song."""
        if not self.is_fitted:
            self.fit()
        
        vector = self.feature_vectors[song_id]
        return self.scaler.transform(vector.reshape(1, -1))[0]
    
    def _apply_feature_weights(self, vector: np.ndarray) -> np.ndarray:
        """
        Apply feature weights to a vector.
        
        This is a simplified approach - in practice, you'd need to know
        which indices correspond to which features.
        """
        # For now, return the vector as-is
        # In a production system, you'd map feature indices to weights
        return vector
    
    def calculate_similarity(
        self,
        song_id1: str,
        song_id2: str,
        metric: str = 'cosine'
    ) -> float:
        """
        Calculate similarity between two songs.
        
        Args:
            song_id1: First song ID
            song_id2: Second song ID
            metric: Similarity metric ('cosine' or 'euclidean')
            
        Returns:
            Similarity score (higher = more similar)
        """
        vec1 = self._get_scaled_vector(song_id1)
        vec2 = self._get_scaled_vector(song_id2)
        
        vec1 = self._apply_feature_weights(vec1)
        vec2 = self._apply_feature_weights(vec2)
        
        if metric == 'cosine':
            similarity = cosine_similarity(
                vec1.reshape(1, -1),
                vec2.reshape(1, -1)
            )[0][0]
            return float(similarity)
        elif metric == 'euclidean':
            distance = euclidean_distances(
                vec1.reshape(1, -1),
                vec2.reshape(1, -1)
            )[0][0]
            # Convert distance to similarity (inverse)
            return float(1.0 / (1.0 + distance))
        else:
            raise ValueError(f"Unknown metric: {metric}")
    
    def find_similar_songs(
        self,
        song_id: str,
        n: int = 10,
        exclude_ids: Optional[List[str]] = None,
        metric: str = 'cosine'
    ) -> List[Tuple[str, float]]:
        """
        Find the most similar songs to a given song.
        
        Args:
            song_id: Reference song ID
            n: Number of similar songs to return
            exclude_ids: Song IDs to exclude from results
            metric: Similarity metric to use
            
        Returns:
            List of (song_id, similarity_score) tuples, sorted by similarity
        """
        if song_id not in self.feature_vectors:
            raise ValueError(f"Song {song_id} not found in similarity engine")
        
        exclude_ids = exclude_ids or []
        exclude_ids.append(song_id)  # Exclude the query song itself
        
        similarities = []
        for other_id in self.feature_vectors:
            if other_id not in exclude_ids:
                sim = self.calculate_similarity(song_id, other_id, metric)
                similarities.append((other_id, sim))
        
        # Sort by similarity (descending)
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        return similarities[:n]
    
    def find_similar_to_multiple(
        self,
        song_ids: List[str],
        n: int = 10,
        exclude_ids: Optional[List[str]] = None,
        metric: str = 'cosine',
        aggregation: str = 'mean'
    ) -> List[Tuple[str, float]]:
        """
        Find songs similar to multiple seed songs.
        
        Args:
            song_ids: List of seed song IDs
            n: Number of similar songs to return
            exclude_ids: Song IDs to exclude from results
            metric: Similarity metric to use
            aggregation: How to aggregate similarities ('mean', 'max', 'min')
            
        Returns:
            List of (song_id, similarity_score) tuples
        """
        exclude_ids = exclude_ids or []
        exclude_ids.extend(song_ids)  # Exclude seed songs
        
        # Calculate similarity to each seed song
        all_similarities = {}
        
        for seed_id in song_ids:
            if seed_id not in self.feature_vectors:
                continue
            
            for other_id in self.feature_vectors:
                if other_id not in exclude_ids:
                    sim = self.calculate_similarity(seed_id, other_id, metric)
                    
                    if other_id not in all_similarities:
                        all_similarities[other_id] = []
                    all_similarities[other_id].append(sim)
        
        # Aggregate similarities
        aggregated = []
        for song_id, sims in all_similarities.items():
            if aggregation == 'mean':
                score = np.mean(sims)
            elif aggregation == 'max':
                score = np.max(sims)
            elif aggregation == 'min':
                score = np.min(sims)
            else:
                raise ValueError(f"Unknown aggregation: {aggregation}")
            
            aggregated.append((song_id, float(score)))
        
        # Sort by score (descending)
        aggregated.sort(key=lambda x: x[1], reverse=True)
        
        return aggregated[:n]
    
    def get_diverse_selection(
        self,
        candidates: List[Tuple[str, float]],
        n: int,
        diversity_factor: float = 0.3
    ) -> List[Tuple[str, float]]:
        """
        Select diverse songs from candidates.
        
        Args:
            candidates: List of (song_id, score) tuples
            n: Number of songs to select
            diversity_factor: Balance between similarity and diversity (0-1)
            
        Returns:
            List of selected (song_id, score) tuples
        """
        if len(candidates) <= n:
            return candidates
        
        selected = []
        remaining = list(candidates)
        
        # Always include the top candidate
        selected.append(remaining.pop(0))
        
        while len(selected) < n and remaining:
            best_score = -float('inf')
            best_idx = 0
            
            for idx, (candidate_id, candidate_score) in enumerate(remaining):
                # Calculate diversity penalty
                diversity_penalty = 0.0
                
                for selected_id, _ in selected:
                    sim = self.calculate_similarity(candidate_id, selected_id)
                    diversity_penalty += sim
                
                diversity_penalty /= len(selected)
                
                # Combined score
                combined_score = (
                    (1 - diversity_factor) * candidate_score -
                    diversity_factor * diversity_penalty
                )
                
                if combined_score > best_score:
                    best_score = combined_score
                    best_idx = idx
            
            selected.append(remaining.pop(best_idx))
        
        return selected
    
    def get_song_count(self) -> int:
        """Get number of songs in the engine."""
        return len(self.feature_vectors)
    
    def has_song(self, song_id: str) -> bool:
        """Check if a song is in the engine."""
        return song_id in self.feature_vectors
    
    def remove_song(self, song_id: str):
        """Remove a song from the engine."""
        if song_id in self.feature_vectors:
            del self.feature_vectors[song_id]
        if song_id in self.song_features:
            del self.song_features[song_id]
        if song_id in self.song_metadata:
            del self.song_metadata[song_id]
        self.is_fitted = False
    
    def clear(self):
        """Clear all songs from the engine."""
        self.feature_vectors.clear()
        self.song_features.clear()
        self.song_metadata.clear()
        self.is_fitted = False
    
    def get_all_song_ids(self) -> List[str]:
        """Get all song IDs in the engine."""
        return list(self.feature_vectors.keys())
    
    def get_song_features(self, song_id: str) -> Optional[Dict[str, Any]]:
        """Get the original features for a song."""
        return self.song_features.get(song_id)
    
    def get_song_metadata(self, song_id: str) -> Optional[Dict[str, Any]]:
        """Get metadata for a song."""
        return self.song_metadata.get(song_id)
