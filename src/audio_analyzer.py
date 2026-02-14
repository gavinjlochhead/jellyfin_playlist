"""Audio feature extraction using librosa."""

import numpy as np
import librosa
from pathlib import Path
from typing import Dict, Any, Optional
import warnings

from src.config import settings

warnings.filterwarnings('ignore', category=UserWarning)


class AudioAnalyzer:
    """Extract audio features from music files."""
    
    def __init__(
        self,
        sample_rate: Optional[int] = None,
        n_mfcc: Optional[int] = None,
        n_chroma: Optional[int] = None
    ):
        self.sample_rate = sample_rate or settings.sample_rate
        self.n_mfcc = n_mfcc or settings.n_mfcc
        self.n_chroma = n_chroma or settings.n_chroma
    
    def analyze_file(self, file_path: Path) -> Dict[str, Any]:
        """
        Extract comprehensive audio features from a file.
        
        Args:
            file_path: Path to audio file
            
        Returns:
            Dictionary containing extracted features
        """
        # Load audio file
        y, sr = librosa.load(str(file_path), sr=self.sample_rate)
        
        # Extract all features
        features = {}
        
        # Tempo and beat features
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        features['tempo'] = float(tempo)
        features['beat_frames'] = len(beats)
        
        # Key and mode estimation
        chroma_cq = librosa.feature.chroma_cqt(y=y, sr=sr)
        key = self._estimate_key(chroma_cq)
        features['key'] = key['key']
        features['mode'] = key['mode']
        features['key_confidence'] = key['confidence']
        
        # Spectral features
        spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
        features['spectral_centroid_mean'] = float(np.mean(spectral_centroids))
        features['spectral_centroid_std'] = float(np.std(spectral_centroids))
        
        spectral_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
        features['spectral_rolloff_mean'] = float(np.mean(spectral_rolloff))
        features['spectral_rolloff_std'] = float(np.std(spectral_rolloff))
        
        spectral_contrast = librosa.feature.spectral_contrast(y=y, sr=sr)
        features['spectral_contrast_mean'] = [float(x) for x in np.mean(spectral_contrast, axis=1)]
        features['spectral_contrast_std'] = [float(x) for x in np.std(spectral_contrast, axis=1)]
        
        spectral_bandwidth = librosa.feature.spectral_bandwidth(y=y, sr=sr)[0]
        features['spectral_bandwidth_mean'] = float(np.mean(spectral_bandwidth))
        features['spectral_bandwidth_std'] = float(np.std(spectral_bandwidth))
        
        # MFCCs (Mel-frequency cepstral coefficients)
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=self.n_mfcc)
        features['mfcc_mean'] = [float(x) for x in np.mean(mfccs, axis=1)]
        features['mfcc_std'] = [float(x) for x in np.std(mfccs, axis=1)]
        
        # Chroma features
        chroma = librosa.feature.chroma_stft(y=y, sr=sr, n_chroma=self.n_chroma)
        features['chroma_mean'] = [float(x) for x in np.mean(chroma, axis=1)]
        features['chroma_std'] = [float(x) for x in np.std(chroma, axis=1)]
        
        # Zero crossing rate
        zcr = librosa.feature.zero_crossing_rate(y)[0]
        features['zcr_mean'] = float(np.mean(zcr))
        features['zcr_std'] = float(np.std(zcr))
        
        # RMS energy
        rms = librosa.feature.rms(y=y)[0]
        features['rms_mean'] = float(np.mean(rms))
        features['rms_std'] = float(np.std(rms))
        
        # Tonnetz (tonal centroid features)
        tonnetz = librosa.feature.tonnetz(y=y, sr=sr)
        features['tonnetz_mean'] = [float(x) for x in np.mean(tonnetz, axis=1)]
        features['tonnetz_std'] = [float(x) for x in np.std(tonnetz, axis=1)]
        
        # Onset strength
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        features['onset_strength_mean'] = float(np.mean(onset_env))
        features['onset_strength_std'] = float(np.std(onset_env))
        
        # Duration
        features['duration'] = float(librosa.get_duration(y=y, sr=sr))
        
        return features
    
    def _estimate_key(self, chroma: np.ndarray) -> Dict[str, Any]:
        """
        Estimate musical key using chroma features.
        
        Args:
            chroma: Chroma feature matrix
            
        Returns:
            Dictionary with key, mode, and confidence
        """
        # Average chroma across time
        chroma_mean = np.mean(chroma, axis=1)
        
        # Key profiles (Krumhansl-Schmuckler)
        major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 
                                  2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
        minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53,
                                  2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
        
        # Normalize profiles
        major_profile = major_profile / np.linalg.norm(major_profile)
        minor_profile = minor_profile / np.linalg.norm(minor_profile)
        
        # Calculate correlation for each key
        major_correlations = []
        minor_correlations = []
        
        for i in range(12):
            # Rotate chroma to test each key
            rotated_chroma = np.roll(chroma_mean, i)
            rotated_chroma = rotated_chroma / np.linalg.norm(rotated_chroma)
            
            major_correlations.append(np.dot(rotated_chroma, major_profile))
            minor_correlations.append(np.dot(rotated_chroma, minor_profile))
        
        # Find best match
        max_major = np.max(major_correlations)
        max_minor = np.max(minor_correlations)
        
        key_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 
                     'F#', 'G', 'G#', 'A', 'A#', 'B']
        
        if max_major > max_minor:
            key_idx = np.argmax(major_correlations)
            return {
                'key': key_names[key_idx],
                'mode': 'major',
                'confidence': float(max_major)
            }
        else:
            key_idx = np.argmax(minor_correlations)
            return {
                'key': key_names[key_idx],
                'mode': 'minor',
                'confidence': float(max_minor)
            }
    
    def features_to_vector(self, features: Dict[str, Any]) -> np.ndarray:
        """
        Convert feature dictionary to a flat numpy vector.
        
        Args:
            features: Dictionary of extracted features
            
        Returns:
            Flat numpy array of features
        """
        vector_parts = []
        
        # Scalar features
        scalar_features = [
            'tempo',
            'spectral_centroid_mean', 'spectral_centroid_std',
            'spectral_rolloff_mean', 'spectral_rolloff_std',
            'spectral_bandwidth_mean', 'spectral_bandwidth_std',
            'zcr_mean', 'zcr_std',
            'rms_mean', 'rms_std',
            'onset_strength_mean', 'onset_strength_std',
            'key_confidence'
        ]
        
        for feat in scalar_features:
            if feat in features:
                vector_parts.append([features[feat]])
        
        # Key (one-hot encoded)
        key_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 
                     'F#', 'G', 'G#', 'A', 'A#', 'B']
        key_vector = np.zeros(12)
        if features.get('key') in key_names:
            key_idx = key_names.index(features['key'])
            key_vector[key_idx] = 1.0
        vector_parts.append(key_vector)
        
        # Mode (binary)
        mode_value = 1.0 if features.get('mode') == 'major' else 0.0
        vector_parts.append([mode_value])
        
        # Array features
        array_features = [
            'spectral_contrast_mean', 'spectral_contrast_std',
            'mfcc_mean', 'mfcc_std',
            'chroma_mean', 'chroma_std',
            'tonnetz_mean', 'tonnetz_std'
        ]
        
        for feat in array_features:
            if feat in features:
                vector_parts.append(features[feat])
        
        # Concatenate all parts
        flat_vector = []
        for part in vector_parts:
            if isinstance(part, (list, np.ndarray)):
                flat_vector.extend(part)
            else:
                flat_vector.append(part)
        
        return np.array(flat_vector, dtype=np.float32)
    
    def normalize_vector(self, vector: np.ndarray) -> np.ndarray:
        """
        Normalize feature vector to unit length.
        
        Args:
            vector: Feature vector
            
        Returns:
            Normalized vector
        """
        norm = np.linalg.norm(vector)
        if norm > 0:
            return vector / norm
        return vector
