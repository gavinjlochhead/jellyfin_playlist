"""Film recommendations based on ratings and genres."""

from typing import List, Dict, Any, Optional
from datetime import datetime

from src.jellyfin_client import JellyfinClient
from src.config import settings


class FilmRecommendationService:
    """Service for generating film recommendations by genre."""
    
    def __init__(self, jellyfin_client: JellyfinClient):
        self.jellyfin = jellyfin_client
    
    def get_recommendations_by_genre(
        self,
        genre: str,
        min_imdb_rating: Optional[float] = None,
        min_rt_rating: Optional[float] = None,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get unwatched film recommendations for a specific genre."""
        # Use settings defaults if not provided
        if min_imdb_rating is None:
            min_imdb_rating = settings.film_min_imdb_rating
        if min_rt_rating is None:
            min_rt_rating = settings.film_min_rt_rating
        
        # Fetch movies from Jellyfin
        movies = self.jellyfin.get_movies_by_genre(
            genre=genre,
            min_imdb_rating=min_imdb_rating,
            min_rt_rating=min_rt_rating,
            limit=limit,
            include_played=False
        )
        
        # Extract and format metadata
        recommendations = []
        for movie in movies:
            metadata = self.jellyfin.get_movie_metadata(movie)
            
            # Add recommendation reason
            reasons = []
            if metadata['imdb_rating'] and metadata['imdb_rating'] >= min_imdb_rating:
                reasons.append(f"IMDB: {metadata['imdb_rating']:.1f}/10")
            if metadata['rt_rating'] and metadata['rt_rating'] >= min_rt_rating:
                reasons.append(f"RT: {metadata['rt_rating']:.0f}%")
            
            metadata['reason'] = ' • '.join(reasons) if reasons else 'Highly rated'
            recommendations.append(metadata)
        
        return recommendations
    
    def get_all_genre_recommendations(
        self,
        genres: Optional[List[str]] = None,
        min_imdb_rating: Optional[float] = None,
        min_rt_rating: Optional[float] = None,
        limit_per_genre: int = 20
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Get recommendations for multiple genres."""
        # Use settings defaults if not provided
        if genres is None:
            genres = settings.film_genres
        if min_imdb_rating is None:
            min_imdb_rating = settings.film_min_imdb_rating
        if min_rt_rating is None:
            min_rt_rating = settings.film_min_rt_rating
        
        recommendations_by_genre = {}
        
        for genre in genres:
            try:
                recommendations = self.get_recommendations_by_genre(
                    genre=genre,
                    min_imdb_rating=min_imdb_rating,
                    min_rt_rating=min_rt_rating,
                    limit=limit_per_genre
                )
                
                if recommendations:
                    recommendations_by_genre[genre] = recommendations
            except Exception as e:
                # Log error but continue with other genres
                print(f"Warning: Failed to get recommendations for {genre}: {e}")
                continue
        
        return recommendations_by_genre
    
    def get_summary_stats(self) -> Dict[str, Any]:
        """Get summary statistics about available unwatched films."""
        try:
            # Get all unwatched movies
            all_movies = self.jellyfin.get_all_movies(include_played=False)
            
            # Count by genre
            genre_counts = {}
            total_unwatched = len(all_movies)
            
            for movie in all_movies:
                genres = movie.get('Genres', [])
                for genre in genres:
                    genre_counts[genre] = genre_counts.get(genre, 0) + 1
            
            # Get highly rated count
            highly_rated_count = 0
            for movie in all_movies:
                imdb_rating = movie.get('CommunityRating', 0)
                rt_rating = movie.get('CriticRating', 0)
                
                if imdb_rating >= settings.film_min_imdb_rating or rt_rating >= settings.film_min_rt_rating:
                    highly_rated_count += 1
            
            return {
                'total_unwatched': total_unwatched,
                'highly_rated_unwatched': highly_rated_count,
                'genre_counts': genre_counts,
                'configured_genres': settings.film_genres,
                'min_imdb_rating': settings.film_min_imdb_rating,
                'min_rt_rating': settings.film_min_rt_rating
            }
        except Exception as e:
            return {
                'error': str(e),
                'total_unwatched': 0,
                'highly_rated_unwatched': 0,
                'genre_counts': {},
                'configured_genres': settings.film_genres,
                'min_imdb_rating': settings.film_min_imdb_rating,
                'min_rt_rating': settings.film_min_rt_rating
            }
