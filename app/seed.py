from cassandra.cluster import Cluster
from cassandra.policies import DCAwareRoundRobinPolicy
from cassandra.query import ConsistencyLevel
import uuid
from datetime import datetime

NODES = ['127.0.0.1', '127.0.0.2', '127.0.0.3']
KEYSPACE = 'cinema'

def connect():
    cluster = Cluster(NODES, load_balancing_policy=DCAwareRoundRobinPolicy(local_dc='dc1'))
    session = cluster.connect(KEYSPACE)
    session.default_consistency_level = ConsistencyLevel.QUORUM
    return cluster, session

MOVIES = [
    {
        'title': 'A Minecraft Movie',
        'genre': 'Adventure',
        'duration': 101,
        'screenings': [
            ('Hall A', datetime(2025, 6, 10, 10, 0), 60),
            ('Hall A', datetime(2025, 6, 10, 13, 30), 60),
            ('Hall B', datetime(2025, 6, 11, 11, 0), 45),
            ('Hall C', datetime(2025, 6, 12, 16, 0), 50),
            ('Hall A', datetime(2025, 6, 13, 19, 0), 60),
        ]
    },
    {
        'title': 'Sinners',
        'genre': 'Horror',
        'duration': 137,
        'screenings': [
            ('Hall B', datetime(2025, 6, 10, 20, 30), 40),
            ('Hall B', datetime(2025, 6, 11, 20, 30), 40),
            ('Hall C', datetime(2025, 6, 12, 22, 0), 35),
            ('Hall A', datetime(2025, 6, 14, 18, 0), 60),
        ]
    },
    {
        'title': 'Lilo & Stitch',
        'genre': 'Family',
        'duration': 108,
        'screenings': [
            ('Hall C', datetime(2025, 6, 10, 12, 0), 55),
            ('Hall C', datetime(2025, 6, 10, 15, 0), 55),
            ('Hall B', datetime(2025, 6, 13, 13, 0), 40),
            ('Hall A', datetime(2025, 6, 15, 11, 0), 60),
            ('Hall C', datetime(2025, 6, 15, 14, 30), 55),
        ]
    },
    {
        'title': 'Mission: Impossible - The Final Reckoning',
        'genre': 'Action',
        'duration': 169,
        'screenings': [
            ('Hall A', datetime(2025, 6, 11, 17, 0), 60),
            ('Hall A', datetime(2025, 6, 12, 20, 0), 60),
            ('Hall B', datetime(2025, 6, 14, 19, 30), 45),
            ('Hall C', datetime(2025, 6, 16, 21, 0), 50),
        ]
    },
    {
        'title': 'Thunderbolts*',
        'genre': 'Action',
        'duration': 127,
        'screenings': [
            ('Hall B', datetime(2025, 6, 10, 17, 0), 40),
            ('Hall C', datetime(2025, 6, 11, 19, 30), 50),
            ('Hall A', datetime(2025, 6, 13, 21, 0), 60),
            ('Hall B', datetime(2025, 6, 15, 16, 0), 40),
        ]
    },
    {
        'title': 'The Fantastic Four: First Steps',
        'genre': 'Sci-Fi',
        'duration': 125,
        'screenings': [
            ('Hall A', datetime(2025, 6, 11, 14, 0), 60),
            ('Hall C', datetime(2025, 6, 12, 17, 30), 50),
            ('Hall B', datetime(2025, 6, 14, 21, 0), 45),
            ('Hall A', datetime(2025, 6, 16, 19, 0), 60),
            ('Hall C', datetime(2025, 6, 17, 20, 30), 50),
        ]
    },
    {
        'title': 'Jurassic World: Rebirth',
        'genre': 'Action',
        'duration': 119,
        'screenings': [
            ('Hall B', datetime(2025, 6, 12, 14, 0), 40),
            ('Hall A', datetime(2025, 6, 13, 16, 30), 60),
            ('Hall C', datetime(2025, 6, 15, 19, 0), 50),
            ('Hall B', datetime(2025, 6, 16, 21, 30), 40),
        ]
    },
    {
        'title': 'Final Destination: Bloodlines',
        'genre': 'Horror',
        'duration': 110,
        'screenings': [
            ('Hall C', datetime(2025, 6, 11, 22, 0), 35),
            ('Hall B', datetime(2025, 6, 13, 22, 30), 40),
            ('Hall C', datetime(2025, 6, 16, 22, 0), 35),
        ]
    },
    {
        'title': 'How to Train Your Dragon',
        'genre': 'Animation',
        'duration': 100,
        'screenings': [
            ('Hall C', datetime(2025, 6, 10, 9, 30), 55),
            ('Hall B', datetime(2025, 6, 11, 10, 0), 40),
            ('Hall C', datetime(2025, 6, 14, 12, 0), 55),
            ('Hall A', datetime(2025, 6, 17, 10, 30), 60),
        ]
    },
    {
        'title': 'Superman',
        'genre': 'Action',
        'duration': 129,
        'screenings': [
            ('Hall A', datetime(2025, 6, 12, 12, 0), 60),
            ('Hall B', datetime(2025, 6, 13, 15, 0), 45),
            ('Hall A', datetime(2025, 6, 14, 20, 0), 60),
            ('Hall C', datetime(2025, 6, 15, 18, 30), 50),
            ('Hall B', datetime(2025, 6, 17, 19, 0), 45),
        ]
    },
]

def seed(session):
    now = datetime.now()
    total_screenings = 0
    total_seats = 0

    for movie in MOVIES:
        mid = uuid.uuid4()

        session.execute(
            "INSERT INTO movies (movie_id, title, genre, duration, created_at) VALUES (%s,%s,%s,%s,%s)",
            (mid, movie['title'], movie['genre'], movie['duration'], now))

        for hall, show_time, seats in movie['screenings']:
            sid = uuid.uuid4()

            session.execute(
                "INSERT INTO screenings (movie_id, show_time, screening_id, movie_title, hall, total_seats, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (mid, show_time, sid, movie['title'], hall, seats, now))

            session.execute(
                "INSERT INTO screenings_by_id (screening_id, movie_id, movie_title, hall, show_time, total_seats, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (sid, mid, movie['title'], hall, show_time, seats, now))

            for i in range(1, seats + 1):
                session.execute(
                    "INSERT INTO seats (screening_id, seat_number, is_reserved, updated_at) VALUES (%s,%s,%s,%s)",
                    (sid, i, False, now))

            total_screenings += 1
            total_seats += seats
            print(f"  ✓ {movie['title'][:35]:35s} | {hall} | {show_time.strftime('%Y-%m-%d %H:%M')} | {seats} seats")

    print(f"\nDone! {len(MOVIES)} movies, {total_screenings} screenings, {total_seats} seats total.")

if __name__ == '__main__':
    print("Connecting to Cassandra...")
    try:
        cluster, session = connect()
        print("Connected.\n")
        seed(session)
        cluster.shutdown()
    except Exception as e:
        print(f"Error: {e}")
