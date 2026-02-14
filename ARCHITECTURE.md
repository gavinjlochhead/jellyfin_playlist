# Jellyfin Smart Playlists - Architecture

## Overview
An AI-powered smart playlist generator for Jellyfin that analyzes audio features and creates playlists based on seed songs selected by the user.

## System Components

### 1. Jellyfin API Integration (`jellyfin_client.py`)
- Connect to Jellyfin server
- Authenticate and manage sessions
- Fetch library items (songs)
- Create and update playlists
- Download audio files for analysis

### 2. Audio Feature Extraction (`audio_analyzer.py`)
- Extract audio features using librosa:
  - Tempo (BPM)
  - Key and mode
  - Spectral features (centroid, rolloff, contrast)
  - MFCCs (Mel-frequency cepstral coefficients)
  - Chroma features
  - Zero crossing rate
  - RMS energy
- Generate feature vectors for each song

### 3. Embedding & Similarity System (`similarity_engine.py`)
- Store song feature vectors
- Calculate similarity between songs using:
  - Cosine similarity
  - Euclidean distance
  - Weighted feature importance
- Support for multiple similarity metrics

### 4. Playlist Generation (`playlist_generator.py`)
- Take seed songs as input
- Find similar songs based on audio features
- Apply diversity constraints (avoid too similar consecutive songs)
- Generate playlist of desired length
- Support different generation strategies:
  - Pure similarity-based
  - Gradual transition (smooth changes)
  - Exploration mode (more variety)

### 5. User Feedback & Learning (`feedback_system.py`)
- Track user interactions:
  - Songs skipped
  - Songs liked/favorited
  - Manual playlist edits
- Adjust feature weights based on feedback
- Store feedback in local database
- Improve recommendations over time

### 6. Data Storage (`database.py`)
- SQLite database for:
  - Cached audio features
  - User feedback history
  - Feature weight adjustments
  - Playlist history
- Avoid re-analyzing songs

### 7. Configuration (`config.py`)
- Jellyfin server settings
- Feature extraction parameters
- Playlist generation settings
- Database location

### 8. Main Application (`main.py`)
- CLI interface for:
  - Analyzing library
  - Creating playlists from seed songs
  - Managing feedback
  - Viewing statistics

## Data Flow

1. **Initial Setup**
   - User configures Jellyfin connection
   - App fetches music library
   - Audio features extracted and cached

2. **Playlist Generation**
   - User selects seed songs
   - System finds similar songs
   - Playlist generated and created in Jellyfin

3. **Learning Loop**
   - User provides feedback (implicit or explicit)
   - System adjusts feature weights
   - Future recommendations improve

## Technology Stack

- **Python 3.8+**
- **librosa**: Audio analysis
- **numpy/scipy**: Numerical computations
- **scikit-learn**: ML utilities and similarity metrics
- **requests**: HTTP client for Jellyfin API
- **sqlite3**: Local database
- **pydantic**: Configuration validation
- **click**: CLI interface

## Feature Vector Composition

Each song will be represented as a feature vector containing:
- Tempo (normalized)
- Key (one-hot encoded, 12 dimensions)
- Mode (major/minor)
- Spectral centroid (mean, std)
- Spectral rolloff (mean, std)
- Spectral contrast (mean, std per band)
- MFCCs (mean, std for 13 coefficients)
- Chroma features (mean, std for 12 pitches)
- Zero crossing rate (mean, std)
- RMS energy (mean, std)

Total: ~80-100 dimensional feature vector

## Similarity Calculation

Weighted cosine similarity:
```
similarity = Σ(w_i * feature_i_a * feature_i_b) / (||a|| * ||b||)
```

Where weights (w_i) are adjusted based on user feedback.

## Future Enhancements

- Web UI for easier interaction
- Support for mood/genre tags
- Collaborative filtering
- Integration with music databases (MusicBrainz, Last.fm)
- Real-time playlist updates
- Multi-user support
