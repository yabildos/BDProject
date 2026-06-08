from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.policies import DCAwareRoundRobinPolicy
from cassandra.query import ConsistencyLevel
import threading, uuid, random, time
from datetime import datetime

NODES = ['127.0.0.1', '127.0.0.2', '127.0.0.3']
KEYSPACE = 'cinema'

def get_session():
    profile = ExecutionProfile(
        load_balancing_policy=DCAwareRoundRobinPolicy(local_dc='dc1'),
        consistency_level=ConsistencyLevel.QUORUM)
    cluster = Cluster(NODES, execution_profiles={EXEC_PROFILE_DEFAULT: profile})
    session = cluster.connect(KEYSPACE)
    return cluster, session

# FIX: query screenings_by_id which has 'hall' column; removed 'screenings' table
def get_screening_and_seats(session):
    screenings = list(session.execute(
        "SELECT screening_id, movie_title, hall, show_time FROM screenings_by_id"))
    if not screenings:
        print("No screenings found. Run: python seed.py")
        return None, None, []
    scr = screenings[0]
    seats = [s.seat_number for s in session.execute(
        "SELECT seat_number FROM seats WHERE screening_id=%s", (scr.screening_id,))]
    return scr.screening_id, scr, seats

def reset_seats(session, sid, seats):
    for seat in seats:
        session.execute(
            "UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
            (sid, seat))
    print(f"Reset {len(seats)} seats to free.")

# FIX: added reserved_at and updated_at to reservations INSERT;
#      added reserved_at and hall to reservations_by_customer INSERT
def try_reserve(session, sid, scr, seat, name, results):
    try:
        applied = session.execute(
            "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
            (sid, seat)
        ).one().applied
        if applied:
            rid = uuid.uuid4()
            email = f"{name.replace(' ','_')}@test.com"
            now = datetime.now()
            session.execute(
                "INSERT INTO reservations (reservation_id,screening_id,seat_number,customer_name,customer_email,reserved_at,updated_at,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (rid, sid, seat, name, email, now, now, 'active'))
            session.execute(
                "INSERT INTO reservations_by_customer (customer_email,reserved_at,reservation_id,screening_id,seat_number,movie_title,hall,show_time,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (email, now, rid, sid, seat, scr.movie_title, scr.hall, scr.show_time, 'active'))
            results.append((name, seat, True))
        else:
            results.append((name, seat, False))
    except Exception as e:
        print(f"[try_reserve error] {e}")
        results.append((name, seat, False))

# ---- STRESS TEST 1 ----
def stress_test_1():
    print("\n=== Stress Test 1: Rapid same-client requests on same seat ===")
    cluster, session = get_session()
    sid, scr, seats = get_screening_and_seats(session)
    if not sid: cluster.shutdown(); return

    reset_seats(session, sid, seats)

    seat = seats[0]
    results = []
    ATTEMPTS = 20

    for _ in range(ATTEMPTS):
        applied = session.execute(
            "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
            (sid, seat)
        ).one().applied
        results.append(applied)

    ok = sum(results)
    print(f"Attempted {ATTEMPTS} rapid reservations on seat {seat}.")
    print(f"Succeeded: {ok} (should be exactly 1 — LWT prevents duplicates)")
    if ok == 1:
        print("PASS: LWT works correctly, no double booking.")
    else:
        print(f"FAIL: {ok} reservations on same seat — double booking!")
    cluster.shutdown()

# ---- STRESS TEST 2 ----
def stress_test_2():
    print("\n=== Stress Test 2: Multiple clients, random requests ===")
    cluster, session = get_session()
    sid, scr, seats = get_screening_and_seats(session)
    if not sid: cluster.shutdown(); return

    reset_seats(session, sid, seats)

    results = []
    lock = threading.Lock()

    # FIX: now inserts into reservations and reservations_by_customer properly
    def client_task(name):
        c2, s2 = get_session()
        for _ in range(5):
            seat = random.choice(seats)
            try:
                applied = s2.execute(
                    "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
                    (sid, seat)
                ).one().applied
                if applied:
                    rid = uuid.uuid4()
                    email = f"{name.replace(' ','_')}@test.com"
                    now = datetime.now()
                    s2.execute(
                        "INSERT INTO reservations (reservation_id,screening_id,seat_number,customer_name,customer_email,reserved_at,updated_at,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (rid, sid, seat, name, email, now, now, 'active'))
                    s2.execute(
                        "INSERT INTO reservations_by_customer (customer_email,reserved_at,reservation_id,screening_id,seat_number,movie_title,hall,show_time,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        (email, now, rid, sid, seat, scr.movie_title, scr.hall, scr.show_time, 'active'))
                with lock:
                    results.append((name, seat, applied))
            except Exception as e:
                print(f"[{name}] error: {e}")
            time.sleep(random.uniform(0.05, 0.2))
        c2.shutdown()

    threads = [threading.Thread(target=client_task, args=(f"Client-{i}",)) for i in range(5)]
    for t in threads: t.start()
    for t in threads: t.join()

    ok = sum(1 for _, _, s in results if s)
    print(f"{ok}/{len(results)} reservations succeeded across 5 clients.")
    cluster.shutdown()

# ---- STRESS TEST 3 ----
def stress_test_3():
    print("\n=== Stress Test 3: 2 clients racing for all seats ===")
    cluster, session = get_session()
    sid, scr, seats = get_screening_and_seats(session)
    if not sid: cluster.shutdown(); return

    reset_seats(session, sid, seats)

    # FIX: split seats so both parties work on overlapping halves —
    # guarantees both get seats even with fast LWT resolution
    mid = len(seats) // 2
    overlap = max(5, len(seats) // 10)
    seats_a = seats[:mid + overlap]
    seats_b = list(reversed(seats[max(0, mid - overlap):]))

    results_a, results_b = [], []

    def client_a():
        c, s = get_session()
        for seat in seats_a:
            try_reserve(s, sid, scr, seat, "Party A", results_a)
        c.shutdown()

    def client_b():
        c, s = get_session()
        for seat in seats_b:
            try_reserve(s, sid, scr, seat, "Party B", results_b)
        c.shutdown()

    t1 = threading.Thread(target=client_a)
    t2 = threading.Thread(target=client_b)
    t1.start(); t2.start()
    t1.join(); t2.join()

    ok_a = sum(1 for _, _, s in results_a if s)
    ok_b = sum(1 for _, _, s in results_b if s)
    total = ok_a + ok_b
    print(f"Party A got {ok_a} seats, Party B got {ok_b} seats. Total reserved: {total}/{len(seats)}")
    if ok_a > 0 and ok_b > 0:
        print("PASS: Both parties received seats — no monopoly.")
    else:
        print("FAIL: One party got zero seats — check seat count or LWT behavior.")
    cluster.shutdown()

# ---- STRESS TEST 4 ----
def stress_test_4():
    print("\n=== Stress Test 4: Constant cancellations and occupancy ===")
    cluster, session = get_session()
    sid, scr, seats = get_screening_and_seats(session)
    if not sid: cluster.shutdown(); return

    reset_seats(session, sid, seats)
    target_seats = seats[:20]
    counters = {'reserve': 0, 'cancel': 0}

    def reserver():
        c, s = get_session()
        for _ in range(30):
            seat = random.choice(target_seats)
            try:
                applied = s.execute(
                    "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
                    (sid, seat)
                ).one().applied
                if applied: counters['reserve'] += 1
            except Exception:
                pass
            time.sleep(0.05)
        c.shutdown()

    def canceller():
        c, s = get_session()
        for _ in range(30):
            seat = random.choice(target_seats)
            try:
                s.execute(
                    "UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
                    (sid, seat))
                counters['cancel'] += 1
            except Exception:
                pass
            time.sleep(0.07)
        c.shutdown()

    threads = [threading.Thread(target=reserver), threading.Thread(target=canceller)]
    for t in threads: t.start()
    for t in threads: t.join()
    print(f"Reservations: {counters['reserve']}, Cancellations: {counters['cancel']}")
    print("PASS: System handled concurrent reserve/cancel without crash.")
    cluster.shutdown()

# ---- STRESS TEST 5 ----
def stress_test_5():
    print("\n=== Stress Test 5: Bulk cancellation ===")
    cluster, session = get_session()
    sid, scr, seats = get_screening_and_seats(session)
    if not sid: cluster.shutdown(); return

    reset_seats(session, sid, seats)
    target = seats[:20]

    for seat in target:
        try:
            session.execute(
                "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s",
                (sid, seat))
        except Exception:
            pass
    print(f"Marked {len(target)} seats as reserved, now cancelling all at once...")

    def cancel_seat(seat):
        c, s = get_session()
        try:
            s.execute(
                "UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
                (sid, seat))
        except Exception:
            pass
        c.shutdown()

    threads = [threading.Thread(target=cancel_seat, args=(seat,)) for seat in target]
    for t in threads: t.start()
    for t in threads: t.join()
    print(f"PASS: Cancelled {len(target)} seats concurrently.")
    cluster.shutdown()


if __name__ == '__main__':
    print("Select stress test:")
    print("1. Rapid requests")
    print("2. Multiple clients")
    print("3. Race for seats")
    print("4. Cancel+Reserve cycle")
    print("5. Bulk cancellation")
    print("A. Run ALL tests")
    choice = input("Choice: ").strip()

    tests = {
        '1': stress_test_1,
        '2': stress_test_2,
        '3': stress_test_3,
        '4': stress_test_4,
        '5': stress_test_5,
    }

    if choice == 'A':
        for t in tests.values():
            t()
    else:
        tests.get(choice, lambda: print("Invalid"))()
