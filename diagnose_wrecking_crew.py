#!/usr/bin/env python3
"""Diagnose 'The Wrecking Crew' duplicate entries and provider data"""

import mysql.connector
from mysql.connector import Error

def main():
    try:
        # Database connection
        conn = mysql.connector.connect(
            host='localhost',
            database='ejaguiar1_tvmoviestrailers',
            user='ejaguiar1_tvmoviestrailers',
            password='D41$4Jci6T9W2PsJdagLEr*KMo96nrCD'
        )

        if not conn.is_connected():
            print("Failed to connect to database")
            return

        cursor = conn.cursor(dictionary=True)

        print("=== THE WRECKING CREW DIAGNOSTIC ===\n")

        # 1. Check for all "The Wrecking Crew" entries
        print("1. ALL ENTRIES FOR 'THE WRECKING CREW':")
        print("-" * 40)

        cursor.execute("""
            SELECT
                m.id,
                m.title,
                m.type,
                m.release_year,
                m.imdb_rating,
                m.imdb_id,
                m.tmdb_id,
                m.created_at,
                t.youtube_id
            FROM movies m
            LEFT JOIN trailers t ON m.id = t.movie_id
            WHERE m.title LIKE '%Wrecking Crew%'
            ORDER BY m.id
        """)

        movies = cursor.fetchall()
        movie_ids = []

        for movie in movies:
            movie_ids.append(movie['id'])
            print(f"\nID: {movie['id']}")
            print(f"  Title: {movie['title']}")
            print(f"  Type: {movie['type']}")
            print(f"  Year: {movie['release_year']}")
            print(f"  IMDB Rating: {movie['imdb_rating']}")
            print(f"  IMDB ID: {movie['imdb_id']}")
            print(f"  TMDB ID: {movie['tmdb_id']}")
            print(f"  YouTube: {movie['youtube_id']}")
            print(f"  Created: {movie['created_at']}")

        # 2. Check streaming providers
        print("\n\n2. STREAMING PROVIDER DATA:")
        print("-" * 30)

        if movie_ids:
            placeholders = ','.join(['%s'] * len(movie_ids))
            cursor.execute(f"""
                SELECT
                    movie_id,
                    provider_id,
                    provider_name,
                    display_priority,
                    is_active,
                    last_checked
                FROM streaming_providers
                WHERE movie_id IN ({placeholders})
                ORDER BY movie_id, display_priority
            """, movie_ids)

            providers = cursor.fetchall()

            if not providers:
                print("❌ NO PROVIDER DATA FOUND for any Wrecking Crew entry!")
            else:
                for p in providers:
                    print(f"\nMovie ID {p['movie_id']}:")
                    print(f"  Provider: {p['provider_name']} (ID: {p['provider_id']})")
                    print(f"  Priority: {p['display_priority']}")
                    print(f"  Active: {p['is_active']}")
                    print(f"  Last Checked: {p['last_checked']}")

        # 3. Check for other duplicates
        print("\n\n3. OTHER DUPLICATE MOVIES:")
        print("-" * 30)

        cursor.execute("""
            SELECT title, release_year, COUNT(*) as count, GROUP_CONCAT(id) as ids
            FROM movies
            GROUP BY title, release_year
            HAVING count > 1
            ORDER BY count DESC
            LIMIT 10
        """)

        dupes = cursor.fetchall()

        if not dupes:
            print("No other duplicates found.")
        else:
            for d in dupes:
                print(f"  '{d['title']}' ({d['release_year']}): {d['count']} entries (IDs: {d['ids']})")

        print("\n\n=== RECOMMENDED ACTIONS ===")
        print("1. Add Prime Video (provider_id=9) to streaming_providers for movie ID 280")
        print("2. Delete movie ID 14 (incomplete duplicate)")
        print("3. Re-run YouTube provider scraper for ID 280")

        cursor.close()
        conn.close()

    except Error as e:
        print(f"Database error: {e}")

if __name__ == '__main__':
    main()
