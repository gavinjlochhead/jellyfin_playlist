# Film Recommendations User Fix

## Problem
The film recommendations feature was showing no watched films because it was using the admin account (the first user returned by the API) instead of the 'parents' user who actually watches films.

## Solution
Added a new configuration option `JELLYFIN_FILM_USER_ID` that allows you to specify which user's watch history should be used for film recommendations.

## How to Fix

### Step 1: Find the User ID for 'parents'

Run the helper script to find the user ID:

```bash
python get_user_id.py
```

This will display all users on your Jellyfin server and their IDs. Look for the 'parents' user and copy their User ID.

### Step 2: Configure the User ID

Add the following line to your `.env` file:

```bash
JELLYFIN_FILM_USER_ID=<user_id_from_step_1>
```

For example:
```bash
JELLYFIN_FILM_USER_ID=a1b2c3d4e5f6g7h8i9j0
```

### Step 3: Restart the Application

Restart your Jellyfin Smart Playlists application for the changes to take effect:

```bash
# If running with Python
python main.py web

# If running with Docker
docker-compose restart
```

## What Changed

### Configuration (`src/config.py`)
- Added `film_user_id` field to Settings class

### Jellyfin Client (`src/jellyfin_client.py`)
- Added `film_user_id` parameter to constructor
- Added `_get_film_user_id()` method that returns the configured film user ID or falls back to the default user
- Updated all movie-related methods to use `_get_film_user_id()` instead of `_get_user_id()`:
  - `get_movie_libraries()`
  - `get_all_movies()`
  - `get_movies_by_genre()`

### Environment Configuration (`.env.example`)
- Added documentation for the new `JELLYFIN_FILM_USER_ID` configuration option

## Technical Details

When using an API key for authentication, Jellyfin returns all users and the code was defaulting to the first user (typically the admin). By specifying a `film_user_id`, the system now queries the correct user's watch history, ensuring that:

1. Watched films are properly filtered out
2. Recommendations are based on the correct user's viewing habits
3. The "unwatched" count is accurate

## Verification

After applying the fix, you should see:

1. Film recommendations showing only unwatched films for the 'parents' user
2. Accurate counts of unwatched films in the dashboard
3. Proper filtering based on the 'parents' user's watch history

## Fallback Behavior

If `JELLYFIN_FILM_USER_ID` is not configured, the system will continue to use the default authenticated user (typically the admin when using an API key). This maintains backward compatibility.
