#!/usr/bin/env python3
"""Helper script to find Jellyfin user IDs."""

import sys
from src.config import settings
from src.jellyfin_client import JellyfinClient
import requests
from urllib.parse import urljoin


def get_all_users():
    """Get all users from Jellyfin server."""
    try:
        # Create a basic client to get access token
        client = JellyfinClient()
        
        # Get all users
        url = urljoin(client.server_url, '/Users')
        response = requests.get(url, headers=client._get_headers())
        response.raise_for_status()
        
        users = response.json()
        
        print("\n" + "="*60)
        print("Jellyfin Users")
        print("="*60)
        
        for user in users:
            print(f"\nUsername: {user.get('Name')}")
            print(f"User ID:  {user.get('Id')}")
            print(f"Admin:    {user.get('Policy', {}).get('IsAdministrator', False)}")
            print("-"*60)
        
        # Find 'parents' user
        parents_user = next((u for u in users if u.get('Name', '').lower() == 'parents'), None)
        
        if parents_user:
            print("\n" + "="*60)
            print("FOUND 'parents' USER!")
            print("="*60)
            print(f"\nTo use this user for film recommendations, add this to your .env file:")
            print(f"\nJELLYFIN_FILM_USER_ID={parents_user['Id']}")
            print("\n" + "="*60)
        else:
            print("\n" + "="*60)
            print("WARNING: 'parents' user not found!")
            print("="*60)
            print("\nPlease check the username is correct (case-sensitive).")
            print("Available users are listed above.")
        
        return users
        
    except Exception as e:
        print(f"\nError: {e}")
        print("\nMake sure your Jellyfin connection is configured correctly in .env")
        sys.exit(1)


if __name__ == "__main__":
    get_all_users()
