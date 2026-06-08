from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.policies import DCAwareRoundRobinPolicy
from cassandra.query import ConsistencyLevel
import uuid
from datetime import datetime

NODES    = ['127.0.0.1', '127.0.0.2', '127.0.0.3']
KEYSPACE = 'cinema'

def fmt(dt):
    return dt.strftime("%d %b %Y  %H:%M") if dt else ""

def connect():
    profile = ExecutionProfile(
        load_balancing_policy=DCAwareRoundRobinPolicy(local_dc='dc1'),
        consistency_level=ConsistencyLevel.QUORUM)
    cluster = Cluster(NODES, execution_profiles={EXEC_PROFILE_DEFAULT: profile})
    return cluster, cluster.connect(KEYSPACE)

def make_reservation(session):
    screenings = sorted(
        session.execute("SELECT screening_id,movie_title,hall,show_time FROM screenings_by_id"),
        key=lambda r: r.show_time)
    if not screenings: print("No screenings available."); return
    for i, r in enumerate(screenings):
        print(f"  [{i}] {r.movie_title:30s} {r.hall}  {fmt(r.show_time)}")
    try:
        idx = int(input("Choose screening: "))
        if not (0 <= idx < len(screenings)): raise ValueError
    except ValueError: print("Invalid choice."); return
    scr = screenings[idx]

    seats = sorted(session.execute(
        "SELECT seat_number,is_reserved FROM seats WHERE screening_id=%s", (scr.screening_id,)),
        key=lambda s: s.seat_number)
    free = [s.seat_number for s in seats if not s.is_reserved]
    if not free: print("No free seats."); return
    print(f"  Free seats: {free}")
    try:
        seat = int(input("Choose seat: "))
        if seat not in free: raise ValueError
    except ValueError: print("Invalid seat."); return

    name  = input("Your name:  ").strip()
    email = input("Your email: ").strip()
    if not name or not email: print("Name and email required."); return

    try:
        applied = session.execute(
            "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
            (scr.screening_id, seat)).one().applied
        if not applied: print("Sorry, seat just taken!"); return
        rid = uuid.uuid4(); now = datetime.now()
        session.execute(
            "INSERT INTO reservations (reservation_id,screening_id,seat_number,customer_name,customer_email,reserved_at,updated_at,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (rid, scr.screening_id, seat, name, email, now, now, 'active'))
        session.execute(
            "INSERT INTO reservations_by_customer (customer_email,reserved_at,reservation_id,screening_id,seat_number,movie_title,hall,show_time,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (email, now, rid, scr.screening_id, seat, scr.movie_title, scr.hall, scr.show_time, 'active'))
        print(f"  Confirmed! Seat {seat} — {scr.movie_title}  {fmt(scr.show_time)}")
        print(f"  Reservation ID: {rid}")
    except Exception as e:
        print(f"  Error: {e}")

def update_reservation(session):
    email = input("Your email: ").strip()
    try:
        rows = list(session.execute(
            "SELECT reservation_id,reserved_at,movie_title,seat_number,show_time,screening_id,status FROM reservations_by_customer WHERE customer_email=%s",
            (email,)))
    except Exception as e: print(f"Error: {e}"); return
    active = [r for r in rows if r.status == 'active']
    if not active: print("No active reservations."); return
    for i, r in enumerate(active):
        print(f"  [{i}] {r.movie_title:28s} Seat {r.seat_number:>3}   {fmt(r.show_time)}")
    try:
        idx = int(input("Choose reservation: "))
        if not (0 <= idx < len(active)): raise ValueError
    except ValueError: print("Invalid choice."); return
    res = active[idx]

    seats = sorted(session.execute(
        "SELECT seat_number,is_reserved FROM seats WHERE screening_id=%s", (res.screening_id,)),
        key=lambda s: s.seat_number)
    free = [s.seat_number for s in seats if not s.is_reserved]
    print(f"  Free seats: {free}")
    try:
        new_seat = int(input("New seat: "))
        if new_seat not in free: raise ValueError
    except ValueError: print("Invalid seat."); return

    try:
        applied = session.execute(
            "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
            (res.screening_id, new_seat)).one().applied
        if not applied: print("Seat just taken!"); return
        session.execute(
            "UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
            (res.screening_id, res.seat_number))
        old = session.execute(
            "SELECT * FROM reservations WHERE screening_id=%s AND seat_number=%s AND reservation_id=%s",
            (res.screening_id, res.seat_number, res.reservation_id)).one()
        if old:
            session.execute(
                "DELETE FROM reservations WHERE screening_id=%s AND seat_number=%s AND reservation_id=%s",
                (res.screening_id, res.seat_number, res.reservation_id))
            session.execute(
                "INSERT INTO reservations (reservation_id,screening_id,seat_number,customer_name,customer_email,reserved_at,updated_at,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (old.reservation_id, res.screening_id, new_seat,
                 old.customer_name, old.customer_email, old.reserved_at, datetime.now(), 'active'))
        session.execute(
            "UPDATE reservations_by_customer SET seat_number=%s WHERE customer_email=%s AND reserved_at=%s AND reservation_id=%s",
            (new_seat, email, res.reserved_at, res.reservation_id))
        print(f"  Updated to seat {new_seat}")
    except Exception as e:
        print(f"  Error: {e}")

def see_reservations(session):
    email = input("Your email: ").strip()
    try:
        rows = sorted(session.execute(
            "SELECT * FROM reservations_by_customer WHERE customer_email=%s", (email,)),
            key=lambda r: r.reserved_at, reverse=True)
    except Exception as e: print(f"Error: {e}"); return
    if not rows: print("No reservations found."); return
    for r in rows:
        icon = "●" if r.status == "active" else "○"
        print(f"  {icon} {r.movie_title:28s} Seat {r.seat_number:>3}   {fmt(r.show_time)}   [{r.status}]")

def cancel_reservation(session):
    email = input("Your email: ").strip()
    try:
        rows = list(session.execute(
            "SELECT reservation_id,reserved_at,movie_title,seat_number,show_time,screening_id,status FROM reservations_by_customer WHERE customer_email=%s",
            (email,)))
    except Exception as e: print(f"Error: {e}"); return
    active = [r for r in rows if r.status == 'active']
    if not active: print("No active reservations."); return
    for i, r in enumerate(active):
        print(f"  [{i}] {r.movie_title:28s} Seat {r.seat_number:>3}   {fmt(r.show_time)}")
    try:
        idx = int(input("Choose to cancel: "))
        if not (0 <= idx < len(active)): raise ValueError
    except ValueError: print("Invalid choice."); return
    res = active[idx]
    try:
        session.execute(
            "UPDATE reservations SET status='cancelled' WHERE screening_id=%s AND seat_number=%s AND reservation_id=%s",
            (res.screening_id, res.seat_number, res.reservation_id))
        session.execute(
            "UPDATE reservations_by_customer SET status='cancelled' WHERE customer_email=%s AND reserved_at=%s AND reservation_id=%s",
            (email, res.reserved_at, res.reservation_id))
        session.execute(
            "UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
            (res.screening_id, res.seat_number))
        print("  Cancelled.")
    except Exception as e:
        print(f"  Error: {e}")

def cancel_many(session):
    email = input("Your email: ").strip()
    try:
        rows = list(session.execute(
            "SELECT reservation_id,reserved_at,movie_title,seat_number,show_time,screening_id,status FROM reservations_by_customer WHERE customer_email=%s",
            (email,)))
    except Exception as e: print(f"Error: {e}"); return
    active = [r for r in rows if r.status == 'active']
    if not active: print("No active reservations."); return
    for i, r in enumerate(active):
        print(f"  [{i}] {r.movie_title:28s} Seat {r.seat_number:>3}")
    idxs = input("Numbers to cancel (comma-separated or 'all'): ").strip()
    try:
        chosen = active if idxs == 'all' else [active[int(x)] for x in idxs.split(',')]
    except (ValueError, IndexError): print("Invalid input."); return
    for res in chosen:
        try:
            session.execute(
                "UPDATE reservations SET status='cancelled' WHERE screening_id=%s AND seat_number=%s AND reservation_id=%s",
                (res.screening_id, res.seat_number, res.reservation_id))
            session.execute(
                "UPDATE reservations_by_customer SET status='cancelled' WHERE customer_email=%s AND reserved_at=%s AND reservation_id=%s",
                (email, res.reserved_at, res.reservation_id))
            session.execute(
                "UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
                (res.screening_id, res.seat_number))
        except Exception as e:
            print(f"  Error seat {res.seat_number}: {e}")
    print(f"  Cancelled {len(chosen)} reservation(s).")

def menu():
    try:
        cluster, session = connect()
    except Exception as e:
        print(f"Cannot connect: {e}"); return
    print("\n  ══════════════════════════════")
    print("    🎬  Cinema Reservation System")
    print("  ══════════════════════════════")
    while True:
        print("\n  1  Make reservation")
        print("  2  Update reservation")
        print("  3  See my reservations")
        print("  4  Cancel reservation")
        print("  5  Cancel multiple")
        print("  0  Exit\n")
        choice = input("  › ").strip()
        if   choice == '1': make_reservation(session)
        elif choice == '2': update_reservation(session)
        elif choice == '3': see_reservations(session)
        elif choice == '4': cancel_reservation(session)
        elif choice == '5': cancel_many(session)
        elif choice == '0': break
        else: print("  Invalid choice.")
    cluster.shutdown()

if __name__ == '__main__':
    menu()
