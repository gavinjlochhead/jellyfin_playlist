# Jellyfin Smart Playlists - Project Summary

## Overview

A complete AI-powered smart playlist generator for Jellyfin that analyzes audio features and creates intelligent playlists based on seed songs. The system learns from user feedback to improve recommendations over time.

## Project Structure

```
jellyfin-smart-playlists/
├── src/
│   ├── __init__.py              # Package initialization
│   ├── config.py                # Configuration management with Pydantic
│   ├── database.py              # SQLite database for caching and feedback
│   ├── jellyfin_client.py       # Jellyfin API client
│   ├── audio_analyzer.py        # Audio feature extraction with librosa
│   ├── similarity_engine.py     # Song similarity calculation
│   ├── playlist_generator.py    # Playlist generation algorithms
│   └── feedback_system.py       # User feedback learning system
├── main.py                      # CLI application entry point
├── requirements.txt             # Python dependencies
├── setup.py                     # Package setup script
├── .env.example                 # Example environment configuration
├── .gitignore                   # Git ignore rules
├── README.md                    # Comprehensive documentation
├── QUICKSTART.md               # Quick start guide
├── ARCHITECTURE.md             # Detailed architecture documentation
└── PROJECT_SUMMARY.md          # This file

Data directories (created at runtime):
├── data/                        # SQLite database storage
└── temp/                        # Temporary audio file downloads
```

## Core Components

### 1. Configuration System ([`src/config.py`](src/config.py))
- Pydantic-based settings management
- Environment variable support via `.env`
- Configurable feature weights
- Audio analysis parameters

### 2. Database Layer ([`src/database.py`](src/database.py))
- SQLite database for persistence
- Tables:
  - `audio_features`: Cached song features
  - `user_feedback`: User interaction history
  - `playlist_history`: Generated playlists
  - `feature_weights`: Learned preferences
- Context manager for safe transactions

### 3. Jellyfin Integration ([`src/jellyfin_client.py`](src/jellyfin_client.py))
- API authentication (API key or username/password)
- Library browsing and song fetching
- Playlist creation and management
- Song download for analysis
- Search functionality

### 4. Audio Analysis ([`src/audio_analyzer.py`](src/audio_analyzer.py))
- Librosa-based feature extraction
- Extracted features:
  - Tempo and beat tracking
  - Musical key and mode estimation
  - Spectral features (centroid, rolloff, contrast, bandwidth)
  - MFCCs (13 coefficients)
  - Chroma features (12 pitch classes)
  - Zero crossing rate
  - RMS energy
  - Tonnetz (tonal centroid)
  - Onset strength
- Feature vector generation (~100 dimensions)

### 5. Similarity Engine ([`src/similarity_engine.py`](src/similarity_engine.py))
- Cosine similarity calculation
- Feature vector normalization with StandardScaler
- Weighted feature importance
- Multiple similarity metrics
- Diversity selection algorithms
- Efficient similarity search

### 6. Playlist Generator ([`src/playlist_generator.py`](src/playlist_generator.py))
- Four generation strategies:
  - **Similar**: Pure similarity-based
  - **Balanced**: Similarity + diversity
  - **Exploratory**: High diversity for discovery
  - **Gradual**: Smooth transitions (DJ-style)
- Playlist extension
- Radio station mode
- Next song prediction

### 7. Feedback System ([`src/feedback_system.py`](src/feedback_system.py))
- Feedback types:
  - Liked, skipped, completed, repeated, removed
- Song scoring based on feedback history
- Feature weight adjustment via learning
- Trending song detection
- Feedback-based re-ranking

### 8. CLI Application ([`main.py`](main.py))
- Rich terminal UI with tables and progress bars
- Commands:
  - `analyze`: Extract audio features from library
  - `search`: Find songs by name/artist
  - `create`: Generate smart playlists
  - `feedback`: Record user feedback
  - `learn`: Adjust weights from feedback
  - `stats`: View statistics
  - `clear-cache`: Clear cached features

## Key Features

### Audio Feature Extraction
- Comprehensive audio analysis using librosa
- ~100-dimensional feature vectors per song
- Caching to avoid re-analysis
- Support for various audio formats

### Smart Playlist Generation
- Multiple generation strategies for different use cases
- Seed-based recommendations
- Diversity control to avoid repetition
- Smooth transitions between songs

### Learning System
- Tracks user interactions
- Adjusts feature weights based on preferences
- Improves recommendations over time
- Feedback-based song scoring

### Jellyfin Integration
- Seamless API integration
- Automatic playlist creation
- Library synchronization
- Search and discovery

## Data Flow

1. **Initial Setup**
   ```
   User → Configure .env → Connect to Jellyfin → Fetch library
   ```

2. **Analysis Phase**
   ```
   Songs → Download → Extract features → Cache in DB → Add to engine
   ```

3. **Playlist Generation**
   ```
   Seed songs → Find similar → Apply strategy → Generate playlist → Create in Jellyfin
   ```

4. **Learning Loop**
   ```
   User feedback → Record in DB → Analyze patterns → Adjust weights → Improve future playlists
   ```

## Technology Stack

- **Python 3.8+**: Core language
- **librosa**: Audio analysis and feature extraction
- **scikit-learn**: ML utilities and similarity metrics
- **numpy/scipy**: Numerical computations
- **SQLite**: Local database (via sqlite3)
- **Pydantic**: Configuration validation
- **Click**: CLI framework
- **Rich**: Terminal UI
- **Requests**: HTTP client for Jellyfin API

## Usage Workflow

1. **Setup**: Configure Jellyfin connection in `.env`
2. **Analyze**: Extract features from music library
3. **Search**: Find songs to use as seeds
4. **Create**: Generate playlists with chosen strategy
5. **Listen**: Enjoy playlists in Jellyfin
6. **Feedback**: Record likes/skips
7. **Learn**: Improve recommendations
8. **Repeat**: Create better playlists

## Configuration

All settings configurable via `.env`:
- Jellyfin connection (URL, API key)
- Audio analysis parameters (sample rate, MFCC count)
- Playlist generation (length, diversity)
- Feature weights (tempo, key, spectral, etc.)
- Cache settings

## Performance Considerations

- **First-time analysis**: CPU-intensive, can take time for large libraries
- **Caching**: Features cached in SQLite, analysis only needed once
- **Incremental analysis**: Can analyze in batches with `--limit`
- **Memory usage**: Feature vectors kept in memory for fast similarity search
- **Database**: Indexed for fast lookups

## Future Enhancements

- Web UI for easier interaction
- Real-time playlist updates
- Collaborative filtering
- Genre/mood tagging
- MusicBrainz/Last.fm integration
- Multi-user support
- Playlist import/export
- Advanced ML models (neural networks)

## Getting Started

See [`QUICKSTART.md`](QUICKSTART.md) for a 5-minute setup guide.

See [`README.md`](README.md) for comprehensive documentation.

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for technical details.

## Development

To extend the application:

1. **Add new features**: Modify [`audio_analyzer.py`](src/audio_analyzer.py)
2. **New strategies**: Extend [`playlist_generator.py`](src/playlist_generator.py)
3. **Better learning**: Enhance [`feedback_system.py`](src/feedback_system.py)
4. **UI improvements**: Update [`main.py`](main.py)

## License

MIT License - Free to use and modify.
