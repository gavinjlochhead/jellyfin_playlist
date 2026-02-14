# Jellyfin Smart Playlists

An AI-powered smart playlist generator for Jellyfin that analyzes audio features and creates playlists based on mood, tempo, and other musical characteristics.

## Features

- 🌐 **Web UI**: Modern, intuitive web interface for easy playlist management
- 🎵 **Audio Feature Extraction**: Analyzes songs using librosa to extract tempo, key, spectral features, MFCCs, and more
- 🤖 **AI-Powered Recommendations**: Uses similarity algorithms to find songs that match your selected seeds
- 📊 **Multiple Generation Strategies**: 
  - Similar: Pure similarity-based recommendations
  - Balanced: Mix of similarity and diversity
  - Exploratory: More variety and discovery
  - Gradual: Smooth transitions between songs
- 📈 **Learning System**: Improves recommendations based on your feedback over time
- 💾 **Smart Caching**: Caches audio features to avoid re-analyzing songs
- 🎯 **Jellyfin Integration**: Seamlessly creates playlists directly in your Jellyfin server
- 🐳 **Docker Ready**: Easy deployment with Docker and docker-compose
- ⚙️ **Settings Management**: Configure everything through the web UI - no .env file needed

### 🆕 New Features

- 🎼 **Standard Playlists**: Pre-configured playlists for different moods and activities
  - Gentle Classical Work, Gym Mix, Early Morning, Sunday Mornings, Sing Along, Rediscover
- 📊 **Dashboard**: Comprehensive listening statistics and trends visualization
- 🤖 **AI Music Discovery**: Get personalized recommendations using Claude or OpenAI based on your listening history
- 🏠 **Home Assistant Integration**: Share listening stats via MQTT with auto-discovery
- 📈 **Listening History**: Track and analyze your music listening patterns over time

**See [`NEW_FEATURES.md`](NEW_FEATURES.md) for detailed documentation on all new features.**

## Architecture

The application consists of several key components:

- **Jellyfin Client**: Connects to Jellyfin API to fetch songs and create playlists
- **Audio Analyzer**: Extracts comprehensive audio features using librosa
- **Similarity Engine**: Calculates similarity between songs using cosine similarity
- **Playlist Generator**: Creates playlists using various strategies
- **Feedback System**: Learns from user interactions to improve recommendations
- **Database**: SQLite database for caching features and storing feedback

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for detailed architecture documentation.

## Installation

### Prerequisites

- Python 3.8 or higher
- Jellyfin server (with API access)
- FFmpeg (required by librosa for audio processing)

### Install FFmpeg

**Ubuntu/Debian:**
```bash
sudo apt-get install ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

**Windows:**
Download from [ffmpeg.org](https://ffmpeg.org/download.html)

### Install Python Dependencies

1. Clone the repository:
```bash
git clone <repository-url>
cd jellyfin-smart-playlists
```

2. Create a virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Configuration

### Web UI Configuration (Recommended)

Configure everything through the web interface:

1. Start the application: `python main.py`
2. Open `http://localhost:5000/settings`
3. Enter your Jellyfin server URL and API key
4. Adjust other settings as needed
5. Click "Save Settings"

Settings are stored in `data/settings.json` - no `.env` file needed!

### Getting a Jellyfin API Key

1. Log into your Jellyfin server
2. Go to Dashboard → API Keys
3. Click "+" to create a new API key
4. Copy the key to the web UI settings page

### Legacy .env Configuration

For CLI-only usage or initial setup, you can still use `.env`:

```bash
cp .env.example .env
```

Edit `.env`:
```env
JELLYFIN_SERVER_URL=http://localhost:8096
JELLYFIN_API_KEY=your_api_key_here
```

The application will automatically migrate to `data/settings.json` on first run.

## Quick Start

### Web UI (Recommended)

The easiest way to use Jellyfin Smart Playlists is through the web interface:

```bash
# Install dependencies
pip install -r requirements.txt

# Start the web UI
python main.py
```

Then open your browser to `http://localhost:5000`

**See [`WEB_UI_GUIDE.md`](WEB_UI_GUIDE.md) for detailed web UI documentation.**

### Docker Deployment

```bash
# Using docker-compose (recommended)
docker-compose up -d

# Or build and run manually
docker build -t jellyfin-smart-playlists .
docker run -d -p 5000:5000 -v $(pwd)/data:/app/data jellyfin-smart-playlists
```

Access the web UI at `http://localhost:5000`

## CLI Usage

The CLI is still available for automation and scripting:

### 1. Analyze Your Music Library

First, analyze your Jellyfin music library to extract audio features:

```bash
python main.py analyze
```

This will:
- Connect to your Jellyfin server
- Download and analyze each song
- Extract audio features (tempo, key, spectral features, etc.)
- Cache the features in a local database

**Note**: This process can take a while for large libraries. Features are cached, so you only need to do this once (or when you add new music).

To analyze only a subset of songs:
```bash
python main.py analyze --limit 100
```

### 2. Search for Songs

Search your library to find song IDs:

```bash
python main.py search "song name"
```

This will display a table with song IDs, titles, artists, and albums.

### 3. Create a Smart Playlist

Create a playlist from seed songs:

```bash
python main.py create \
  --name "My Smart Playlist" \
  --seeds "song-id-1,song-id-2,song-id-3" \
  --length 50 \
  --strategy balanced
```

**Parameters:**
- `--name`: Name for the playlist
- `--seeds`: Comma-separated list of seed song IDs
- `--length`: Number of songs in the playlist (default: 50)
- `--strategy`: Generation strategy (default: balanced)
  - `similar`: Pure similarity-based
  - `balanced`: Mix of similarity and diversity
  - `exploratory`: More variety
  - `gradual`: Smooth transitions

### 4. Provide Feedback

Record feedback to improve future recommendations:

```bash
python main.py feedback \
  --song-id "song-id" \
  --feedback-type liked
```

**Feedback types:**
- `liked`: You enjoyed this song
- `skipped`: You skipped this song
- `completed`: You listened to the full song
- `repeated`: You replayed this song
- `removed`: You removed this song from a playlist

### 5. Learn from Feedback

Adjust the recommendation algorithm based on accumulated feedback:

```bash
python main.py learn
```

This analyzes your feedback patterns and adjusts feature weights to better match your preferences.

### 6. View Statistics

See statistics about your cached songs and feedback:

```bash
python main.py stats
```

### 7. Clear Cache

Clear all cached audio features:

```bash
python main.py clear-cache
```

## Example Workflow

Here's a complete example workflow:

```bash
# 1. Analyze your library (first time only)
python main.py analyze

# 2. Search for songs you like
python main.py search "Bohemian Rhapsody"
# Note the song IDs from the results

# 3. Create a playlist based on those songs
python main.py create \
  --name "Rock Classics Radio" \
  --seeds "abc123,def456,ghi789" \
  --length 50 \
  --strategy gradual

# 4. Listen to the playlist in Jellyfin

# 5. Provide feedback on songs
python main.py feedback --song-id "xyz123" --feedback-type liked
python main.py feedback --song-id "uvw456" --feedback-type skipped

# 6. Improve recommendations based on feedback
python main.py learn

# 7. Create another playlist with improved recommendations
python main.py create \
  --name "Rock Classics Radio v2" \
  --seeds "abc123,def456,ghi789" \
  --length 50 \
  --strategy balanced
```

## How It Works

### Audio Feature Extraction

The app extracts comprehensive audio features from each song:

- **Tempo**: Beats per minute
- **Key & Mode**: Musical key (C, D, E, etc.) and mode (major/minor)
- **Spectral Features**: Centroid, rolloff, contrast, bandwidth
- **MFCCs**: Mel-frequency cepstral coefficients (timbre)
- **Chroma Features**: Pitch class distribution
- **Energy**: RMS energy levels
- **Tonnetz**: Tonal centroid features

These features are combined into a ~100-dimensional feature vector for each song.

### Similarity Calculation

Songs are compared using weighted cosine similarity:

1. Feature vectors are normalized
2. Similarity is calculated between vectors
3. Feature weights can be adjusted based on feedback

### Playlist Generation Strategies

- **Similar**: Finds songs most similar to your seeds
- **Balanced**: Balances similarity with diversity to avoid repetition
- **Exploratory**: Includes more variety for music discovery
- **Gradual**: Each song is similar to the previous one, creating smooth transitions

### Learning from Feedback

The feedback system:

1. Tracks your interactions (likes, skips, etc.)
2. Analyzes patterns in liked vs. disliked songs
3. Adjusts feature weights to emphasize characteristics you prefer
4. Improves future recommendations

## Configuration Options

All settings can be configured in `.env`:

### Audio Analysis
- `JELLYFIN_SAMPLE_RATE`: Sample rate for analysis (default: 22050)
- `JELLYFIN_N_MFCC`: Number of MFCCs to extract (default: 13)
- `JELLYFIN_N_CHROMA`: Number of chroma features (default: 12)

### Playlist Generation
- `JELLYFIN_DEFAULT_PLAYLIST_LENGTH`: Default playlist length (default: 50)
- `JELLYFIN_DIVERSITY_FACTOR`: Balance between similarity and diversity (default: 0.3)

### Feature Weights
Adjust these to emphasize different musical characteristics:
- `JELLYFIN_WEIGHT_TEMPO`: Tempo importance (default: 1.0)
- `JELLYFIN_WEIGHT_KEY`: Key/mode importance (default: 0.8)
- `JELLYFIN_WEIGHT_SPECTRAL`: Spectral features importance (default: 1.0)
- `JELLYFIN_WEIGHT_MFCC`: Timbre importance (default: 1.2)
- `JELLYFIN_WEIGHT_CHROMA`: Pitch importance (default: 0.9)
- `JELLYFIN_WEIGHT_ENERGY`: Energy importance (default: 0.7)

## Troubleshooting

### "Failed to connect to Jellyfin"
- Check that your Jellyfin server is running
- Verify the server URL in `.env`
- Ensure your API key is correct

### "Failed to analyze song"
- Ensure FFmpeg is installed
- Check that the audio file format is supported
- Some DRM-protected files may not be analyzable

### "Song not found in similarity engine"
- Run `python main.py analyze` to analyze your library first
- The song may not have been analyzed yet

### Slow analysis
- Audio analysis is CPU-intensive
- Consider analyzing in batches using `--limit`
- Features are cached, so this only needs to be done once

## Future Enhancements

- ✅ ~~Web UI for easier interaction~~ (Completed!)
- Support for mood/genre tags
- Collaborative filtering
- Integration with MusicBrainz/Last.fm
- Real-time playlist updates
- Multi-user support
- Playlist export/import
- Mobile-responsive design improvements
- Playlist editing and management

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## License

MIT License - see LICENSE file for details

## Acknowledgments

- [librosa](https://librosa.org/) for audio analysis
- [Jellyfin](https://jellyfin.org/) for the media server
- [scikit-learn](https://scikit-learn.org/) for ML utilities
