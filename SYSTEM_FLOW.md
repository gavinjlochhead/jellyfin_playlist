# System Flow Diagram

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         User Interface                           │
│                         (CLI - main.py)                          │
└────────────┬────────────────────────────────────────────────────┘
             │
             ├─────────────────────────────────────────────────────┐
             │                                                     │
             ▼                                                     ▼
┌────────────────────────┐                          ┌─────────────────────┐
│   Jellyfin Client      │                          │   Audio Analyzer    │
│  (jellyfin_client.py)  │                          │ (audio_analyzer.py) │
└────────┬───────────────┘                          └──────────┬──────────┘
         │                                                     │
         │ Fetch Songs                                         │ Extract Features
         │ Create Playlists                                    │ (librosa)
         │                                                     │
         ▼                                                     ▼
┌────────────────────────┐                          ┌─────────────────────┐
│   Jellyfin Server      │                          │  Feature Vectors    │
│   (External API)       │                          │  (~100 dimensions)  │
└────────────────────────┘                          └──────────┬──────────┘
                                                               │
                                                               ▼
                                              ┌────────────────────────────┐
                                              │   Similarity Engine        │
                                              │  (similarity_engine.py)    │
                                              │  - Cosine Similarity       │
                                              │  - Feature Weighting       │
                                              │  - Diversity Selection     │
                                              └──────────┬─────────────────┘
                                                         │
                                                         ▼
                                              ┌────────────────────────────┐
                                              │   Playlist Generator       │
                                              │ (playlist_generator.py)    │
                                              │  - Similar Strategy        │
                                              │  - Balanced Strategy       │
                                              │  - Exploratory Strategy    │
                                              │  - Gradual Strategy        │
                                              └──────────┬─────────────────┘
                                                         │
                                                         ▼
                                              ┌────────────────────────────┐
                                              │   Feedback System          │
                                              │  (feedback_system.py)      │
                                              │  - Record Feedback         │
                                              │  - Adjust Weights          │
                                              │  - Learn Preferences       │
                                              └──────────┬─────────────────┘
                                                         │
                                                         ▼
                                              ┌────────────────────────────┐
                                              │   Database (SQLite)        │
                                              │    (database.py)           │
                                              │  - Cached Features         │
                                              │  - User Feedback           │
                                              │  - Playlist History        │
                                              │  - Feature Weights         │
                                              └────────────────────────────┘
```

## Detailed Workflow

### 1. Initial Setup & Library Analysis

```
User runs: python main.py analyze
    │
    ├─► Connect to Jellyfin Server
    │       │
    │       └─► Authenticate (API Key or Username/Password)
    │
    ├─► Fetch All Songs from Library
    │       │
    │       └─► Get song metadata (title, artist, album, duration)
    │
    └─► For each song:
            │
            ├─► Check if features cached in database
            │       │
            │       ├─► If cached: Skip
            │       │
            │       └─► If not cached:
            │               │
            │               ├─► Download song temporarily
            │               │
            │               ├─► Extract audio features with librosa:
            │               │   ├─► Tempo (BPM)
            │               │   ├─► Key & Mode
            │               │   ├─► Spectral features
            │               │   ├─► MFCCs
            │               │   ├─► Chroma features
            │               │   ├─► Energy (RMS)
            │               │   └─► Other features
            │               │
            │               ├─► Convert to feature vector (~100 dims)
            │               │
            │               ├─► Save to database
            │               │
            │               ├─► Add to similarity engine
            │               │
            │               └─► Delete temporary file
            │
            └─► Fit StandardScaler on all vectors
```

### 2. Playlist Generation

```
User runs: python main.py create --seeds "id1,id2" --strategy balanced
    │
    ├─► Load cached features from database
    │       │
    │       └─► Populate similarity engine
    │
    ├─► Validate seed songs exist
    │
    ├─► Select generation strategy:
    │   │
    │   ├─► Similar Strategy:
    │   │   └─► Find songs most similar to seeds
    │   │
    │   ├─► Balanced Strategy:
    │   │   ├─► Find similar songs (3x desired count)
    │   │   └─► Apply diversity selection
    │   │
    │   ├─► Exploratory Strategy:
    │   │   ├─► Find similar songs (4x desired count)
    │   │   └─► Apply high diversity selection
    │   │
    │   └─► Gradual Strategy:
    │       └─► Build chain: each song similar to previous
    │
    ├─► Generate playlist (list of song IDs)
    │
    ├─► Create playlist in Jellyfin
    │       │
    │       ├─► Create empty playlist
    │       │
    │       └─► Add songs to playlist
    │
    └─► Save to database (playlist history)
```

### 3. Similarity Calculation

```
Calculate similarity between Song A and Song B:
    │
    ├─► Get feature vectors for both songs
    │
    ├─► Normalize vectors with StandardScaler
    │
    ├─► Apply feature weights
    │   │
    │   └─► Weight different features based on importance:
    │       ├─► Tempo weight
    │       ├─► Key weight
    │       ├─► Spectral weight
    │       ├─► MFCC weight
    │       ├─► Chroma weight
    │       └─► Energy weight
    │
    ├─► Calculate cosine similarity:
    │   │
    │   └─► similarity = (A · B) / (||A|| × ||B||)
    │
    └─► Return similarity score (0 to 1)
```

### 4. Feedback & Learning Loop

```
User provides feedback:
    │
    ├─► Record feedback in database
    │   │
    │   └─► Types: liked, skipped, completed, repeated, removed
    │
    └─► User runs: python main.py learn
            │
            ├─► Fetch all songs with feedback
            │
            ├─► Separate into liked vs disliked
            │
            ├─► Analyze feature patterns:
            │   │
            │   ├─► Calculate mean features for liked songs
            │   │
            │   ├─► Calculate mean features for disliked songs
            │   │
            │   └─► Determine which features differ most
            │
            ├─► Adjust feature weights:
            │   │
            │   └─► Increase weight for discriminative features
            │
            ├─► Save updated weights to database
            │
            └─► Apply weights to similarity engine
                    │
                    └─► Future playlists use adjusted weights
```

### 5. Data Storage

```
SQLite Database Structure:

┌─────────────────────────────────────────────────────────────┐
│ audio_features                                              │
├─────────────────────────────────────────────────────────────┤
│ song_id (PK)  │ jellyfin_id │ title │ artist │ album       │
│ duration      │ features_json        │ analyzed_at         │
│ file_hash     │                                            │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ Referenced by
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ user_feedback                                               │
├─────────────────────────────────────────────────────────────┤
│ id (PK)       │ song_id (FK) │ feedback_type              │
│ context_songs │ timestamp                                  │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ playlist_history                                            │
├─────────────────────────────────────────────────────────────┤
│ id (PK)       │ playlist_name │ seed_songs                 │
│ generated_songs │ created_at  │ jellyfin_playlist_id       │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ feature_weights                                             │
├─────────────────────────────────────────────────────────────┤
│ id (PK=1)     │ weights_json  │ updated_at                 │
└─────────────────────────────────────────────────────────────┘
```

## Feature Vector Composition

```
Feature Vector (~100 dimensions):

Scalar Features (14):
├─► Tempo (BPM)
├─► Spectral Centroid (mean, std)
├─► Spectral Rolloff (mean, std)
├─► Spectral Bandwidth (mean, std)
├─► Zero Crossing Rate (mean, std)
├─► RMS Energy (mean, std)
├─► Onset Strength (mean, std)
└─► Key Confidence

Key (12 - one-hot encoded):
└─► [C, C#, D, D#, E, F, F#, G, G#, A, A#, B]

Mode (1 - binary):
└─► Major (1.0) or Minor (0.0)

Spectral Contrast (14):
└─► Mean and std for 7 frequency bands

MFCCs (26):
└─► Mean and std for 13 coefficients

Chroma (24):
└─► Mean and std for 12 pitch classes

Tonnetz (12):
└─► Mean and std for 6 tonal centroids

Total: ~103 dimensions
```

## Strategy Comparison

```
Similar Strategy:
Seeds → Find top N most similar → Done
└─► Best for: Consistent mood/style

Balanced Strategy:
Seeds → Find top 3N similar → Apply diversity selection → Done
└─► Best for: Variety while staying on theme

Exploratory Strategy:
Seeds → Find top 4N similar → Apply high diversity → Done
└─► Best for: Music discovery

Gradual Strategy:
Seeds → Pick random seed → Find similar to current → Add to playlist → Repeat
└─► Best for: Smooth transitions (DJ mix style)
```

## Performance Characteristics

```
Operation                    | Time Complexity | Notes
─────────────────────────────┼─────────────────┼──────────────────────
Feature Extraction           | O(n)            | Per song, ~5-30 seconds
Similarity Calculation       | O(1)            | Single pair
Find Similar (brute force)   | O(n)            | n = library size
Playlist Generation          | O(n × m)        | m = playlist length
Database Lookup              | O(log n)        | Indexed queries
```

## Memory Usage

```
Component                    | Memory Usage
─────────────────────────────┼──────────────────────────────
Feature Vector (per song)    | ~400 bytes (100 floats)
10,000 songs in engine       | ~4 MB
Database (10,000 songs)      | ~50-100 MB
Temporary audio file         | ~5-10 MB (deleted after analysis)
```
