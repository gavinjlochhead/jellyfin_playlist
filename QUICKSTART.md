# Quick Start Guide

Get up and running with Jellyfin Smart Playlists in 5 minutes!

## Prerequisites

- Python 3.8+
- Jellyfin server running
- FFmpeg installed

## Installation

```bash
# 1. Install FFmpeg (if not already installed)
# Ubuntu/Debian:
sudo apt-get install ffmpeg

# macOS:
brew install ffmpeg

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure Jellyfin connection
cp .env.example .env
# Edit .env with your Jellyfin server URL and API key
```

## Get Your Jellyfin API Key

1. Open Jellyfin web interface
2. Go to **Dashboard** → **API Keys**
3. Click **+** to create new key
4. Name it "Smart Playlists"
5. Copy the key to your `.env` file

## Basic Usage

### Step 1: Analyze Your Library

```bash
# Analyze all songs (this may take a while)
python main.py analyze

# Or start with a smaller sample
python main.py analyze --limit 100
```

This extracts audio features from your songs. It only needs to be done once (features are cached).

### Step 2: Find Songs

```bash
# Search for songs to use as seeds
python main.py search "your favorite song"
```

Copy the song IDs from the results.

### Step 3: Create a Playlist

```bash
# Create a playlist from 2-3 seed songs
python main.py create \
  --name "My First Smart Playlist" \
  --seeds "song-id-1,song-id-2" \
  --length 30 \
  --strategy balanced
```

The playlist will be created in Jellyfin automatically!

## Strategies Explained

- **similar**: Songs very similar to your seeds (safe, predictable)
- **balanced**: Mix of similar and diverse songs (recommended)
- **exploratory**: More variety, discover new music
- **gradual**: Smooth transitions, like a DJ mix

## Tips

1. **Start small**: Analyze 100-200 songs first to test
2. **Use 2-5 seed songs**: More seeds = better variety
3. **Try different strategies**: Each creates a different vibe
4. **Provide feedback**: Use `python main.py feedback` to improve recommendations
5. **Run learn periodically**: `python main.py learn` adjusts to your taste

## Example: Create a Workout Playlist

```bash
# 1. Search for high-energy songs
python main.py search "Eye of the Tiger"
python main.py search "Lose Yourself"

# 2. Create energetic playlist
python main.py create \
  --name "Workout Mix" \
  --seeds "id1,id2,id3" \
  --length 40 \
  --strategy similar

# 3. The playlist appears in Jellyfin!
```

## Example: Create a Chill Playlist

```bash
# 1. Find relaxing songs
python main.py search "Weightless"
python main.py search "Clair de Lune"

# 2. Create smooth playlist
python main.py create \
  --name "Chill Vibes" \
  --seeds "id1,id2" \
  --length 50 \
  --strategy gradual
```

## Troubleshooting

**"Failed to connect to Jellyfin"**
- Check server URL in `.env`
- Verify API key is correct
- Ensure Jellyfin is running

**"FFmpeg not found"**
- Install FFmpeg (see installation section)
- Restart terminal after installation

**Analysis is slow**
- This is normal for first run
- Features are cached, so it's only slow once
- Use `--limit` to analyze fewer songs initially

## Next Steps

- Read the full [README.md](README.md) for detailed documentation
- Check [ARCHITECTURE.md](ARCHITECTURE.md) to understand how it works
- Experiment with different strategies and settings
- Provide feedback to improve recommendations

## Need Help?

- Check the [README.md](README.md) for detailed usage
- Review [ARCHITECTURE.md](ARCHITECTURE.md) for technical details
- Open an issue on GitHub

Enjoy your AI-powered playlists! 🎵
