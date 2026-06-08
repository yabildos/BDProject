CREATE KEYSPACE IF NOT EXISTS cinema
    WITH replication = {
        'class': 'NetworkTopologyStrategy',
        'dc1': 3
    }
    AND durable_writes = true;

USE cinema;

CREATE TABLE IF NOT EXISTS movies (
    movie_id    UUID,
    title       TEXT,
    genre       TEXT,
    duration    INT,
    created_at  TIMESTAMP,
    PRIMARY KEY (movie_id)
);

CREATE TABLE IF NOT EXISTS screenings (
    movie_id      UUID,
    show_time     TIMESTAMP,
    screening_id  UUID,
    movie_title   TEXT,
    hall          TEXT,
    total_seats   INT,
    created_at    TIMESTAMP,
    PRIMARY KEY (movie_id, show_time, screening_id)
) WITH CLUSTERING ORDER BY (show_time ASC, screening_id ASC);

CREATE TABLE IF NOT EXISTS screenings_by_id (
    screening_id  UUID,
    movie_id      UUID,
    movie_title   TEXT,
    hall          TEXT,
    show_time     TIMESTAMP,
    total_seats   INT,
    created_at    TIMESTAMP,
    PRIMARY KEY (screening_id)
);

CREATE TABLE IF NOT EXISTS seats (
    screening_id  UUID,
    seat_number   INT,
    is_reserved   BOOLEAN,
    reserved_by   TEXT,
    updated_at    TIMESTAMP,
    PRIMARY KEY (screening_id, seat_number)
) WITH CLUSTERING ORDER BY (seat_number ASC);

CREATE TABLE IF NOT EXISTS reservations (
    screening_id    UUID,
    seat_number     INT,
    reservation_id  UUID,
    customer_name   TEXT,
    customer_email  TEXT,
    reserved_at     TIMESTAMP,
    updated_at      TIMESTAMP,
    status          TEXT,
    PRIMARY KEY (screening_id, seat_number, reservation_id)
) WITH CLUSTERING ORDER BY (seat_number ASC, reservation_id DESC);

CREATE TABLE IF NOT EXISTS reservations_by_customer (
    customer_email  TEXT,
    reserved_at     TIMESTAMP,
    reservation_id  UUID,
    screening_id    UUID,
    seat_number     INT,
    movie_title     TEXT,
    hall            TEXT,
    show_time       TIMESTAMP,
    status          TEXT,
    PRIMARY KEY (customer_email, reserved_at, reservation_id)
) WITH CLUSTERING ORDER BY (reserved_at DESC, reservation_id DESC);
