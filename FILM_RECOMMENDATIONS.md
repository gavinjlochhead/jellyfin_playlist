# Film Recommendations Feature

## Overview

The Jellyfin Smart Playlists application now includes a comprehensive film recommendation system that creates curated lists of unwatched films across multiple genres, filtered by rating thresholds.

## Features

### 1. Genre-Based Recommendations
- Automatically generates recommendation lists for 5-6 different film genres
- Default genres: Action, Comedy, Drama, Thriller, Science Fiction, Horror
- Genres are fully configurable via the admin page

### 2. Rating Filters
- **IMDB Rating**: Minimum threshold (default: 7.5/10)
- **Rotten Tomatoes Rating**: Minimum threshold (default: 75%)
- Films must meet at least one of these thresholds to be recommended
- Both thresholds are user-configurable

### 3. Sorting and Display
- Films are sorted by most recent release date (newest first)
- Shows up to 20 films per genre
- Only includes unwatched films
- Displays film title, year, genres, and rating information

## User Interface

### Film Recommendations Page (`/film-recommendations`)
- **Summary Statistics**: Shows total unwatched films, highly-rated count, and current rating thresholds
- **Genre Lists**: Organized sections for each configured genre
- **Film Details**: Each film shows:
  - Title and release year
  - Genre tags
  - Rating information (IMDB and/or RT scores)
- **Refresh Button**: Reload recommendations on demand
- **Admin Link**: Quick access to edit rating thresholds

### Admin Settings Page (`/admin`)
- Configure minimum IMDB rating (0-10 scale)
- Configure minimum Rotten Tomatoes rating (0-100% scale)
- Edit the list of genres to track (comma-separated)
- Also includes playlist generation settings
- Changes are saved to the application configuration

## Technical Implementation

### New Files Created

1. **`src/film_recommendations.py`**
   - [`FilmRecommendationService`](src/film_recommendations.py:10) class
   - Methods for fetching recommendations by genre
   - Summary statistics generation
   - Integrates with Jellyfin API

2. **Configuration Updates** ([`src/config.py`](src/config.py))
   - `film_min_imdb_rating`: Minimum IMDB rating threshold
   - `film_min_rt_rating`: Minimum Rotten Tomatoes rating threshold
   - `film_genres`: List of genres to track

### Enhanced Files

1. **[`src/jellyfin_client.py`](src/jellyfin_client.py)**
   - [`get_movie_libraries()`](src/jellyfin_client.py:291): Fetch movie library collections
   - [`get_all_movies()`](src/jellyfin_client.py:304): Get all movies with filters
   - [`get_movies_by_genre()`](src/jellyfin_client.py:329): Get movies filtered by genre and ratings
   - [`get_movie_metadata()`](src/jellyfin_client.py:368): Extract movie metadata

2. **[`src/dashboard.py`](src/dashboard.py)**
   - Updated constructor to accept film service
   - [`get_film_recommendations()`](src/dashboard.py:177): Aggregate film data for dashboard
   - Integrated into complete dashboard data

3. **[`main.py`](main.py)**
   - Added film service initialization
   - New routes: `/film-recommendations` and `/admin`
   - New API endpoints:
     - `GET /api/film-recommendations`: Get all genre recommendations
     - `GET /api/film-recommendations/<genre>`: Get specific genre
   - Updated navigation to include Films link

## API Endpoints

### GET `/api/film-recommendations`
Returns recommendations for all configured genres with summary statistics.

**Response:**
```json
{
  "recommendations": {
    "Action": [
      {
        "id": "movie-id",
        "title": "Film Title",
        "year": 2024,
        "genres": ["Action", "Thriller"],
        "imdb_rating": 8.2,
        "rt_rating": 85,
        "reason": "IMDB: 8.2/10 • RT: 85%"
      }
    ]
  },
  "stats": {
    "total_unwatched": 150,
    "highly_rated_unwatched": 45,
    "min_imdb_rating": 7.5,
    "min_rt_rating": 75.0
  }
}
```

### GET `/api/film-recommendations/<genre>`
Returns recommendations for a specific genre.

**Query Parameters:**
- `limit` (optional): Maximum number of films to return (default: 20)

### GET/POST `/api/settings`
Get or update application settings including film rating thresholds.

## Usage Instructions

1. **Access Film Recommendations**
   - Navigate to the "Films" tab in the web interface
   - Or visit `http://localhost:5000/film-recommendations`

2. **View Recommendations**
   - Browse films organized by genre
   - Each film shows its ratings and genres
   - Only unwatched films are displayed

3. **Customize Settings**
   - Click "Edit Rating Thresholds" or visit `/admin`
   - Adjust IMDB and RT minimum ratings
   - Add or remove genres from the tracking list
   - Click "Save Settings" to apply changes

4. **Refresh Recommendations**
   - Click the "Refresh Recommendations" button
   - Recommendations update based on current library state

## Configuration Example

In your `.env` file or settings:

```env
JELLYFIN_FILM_MIN_IMDB_RATING=7.5
JELLYFIN_FILM_MIN_RT_RATING=75.0
JELLYFIN_FILM_GENRES=Action,Comedy,Drama,Thriller,Science Fiction,Horror
```

Or configure via the Admin page in the web interface.

## Integration with Dashboard

Film recommendations are automatically included in the dashboard data when the film service is initialized. The dashboard will show film statistics alongside music listening data.

## Notes

- Films must have either IMDB or Rotten Tomatoes ratings in Jellyfin metadata
- The system uses Jellyfin's `CommunityRating` field for IMDB scores
- The system uses Jellyfin's `CriticRating` field for Rotten Tomatoes scores
- Only unwatched films (not marked as played) are included
- Films are sorted by premiere date in descending order (newest first)
- The feature requires a Jellyfin server with movie libraries configured

## Future Enhancements

Potential improvements for future versions:
- Create Jellyfin collections from recommended films
- Add filtering by decade or director
- Include user ratings in the recommendation algorithm
- Export recommendations to external services
- Add watchlist functionality
- Email notifications for new highly-rated films
