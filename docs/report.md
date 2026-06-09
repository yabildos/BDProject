# Cinema Reservation System

## 1. What We Built

For this project, we built a distributed cinema reservation system using Apache Cassandra as the database and Python for the application. The idea was straightforward: a system where users can book cinema seats, change them, and cancel them, while the data lives across multiple database nodes at the same time.

We ended up with two versions of the interface:

* The main one is a GUI built with Tkinter. It includes a visual seat map where users can click directly on seats, which makes the application feel much closer to a real-world booking system.
* We also kept a console version, which is simpler but provides the exact same functionality underneath. It was especially useful during development and testing.

The database runs as a three-node Cassandra cluster inside Docker on a single machine. All three nodes contain replicated copies of the data, so even if one node fails, the system continues to work.

---

## 2. Features

### Make Reservation

* Browse available screenings
* Select seats directly from the seat grid
* Enter customer name and email
* Confirm reservation

The system uses a Cassandra **Lightweight Transaction (LWT)** to ensure that two users cannot reserve the same seat simultaneously.

### Update Reservation

* Search reservations by customer email
* Select an existing booking
* Choose a new seat

The old seat is released and the new one is reserved atomically.

### See Reservations

* Enter customer email
* Display all reservations associated with that email
* Show both active and cancelled bookings

### Cancel Reservation

* Cancel a single reservation

### Cancel Multiple Reservations

* Use `Ctrl + Click` to select multiple reservations
* Cancel several reservations at once
* Includes a **Cancel All** option

---

We also created a separate stress testing module with five scenarios required by the project specification:

1. Rapid reservation requests
2. Multiple clients reserving seats simultaneously
3. Two clients racing to reserve all seats
4. Mixed reservation and cancellation workload
5. Bulk cancellation operations

These tests helped verify system stability and exposed several bugs during development.

---

## 3. Database Schema

The keyspace is called `cinema` and uses `NetworkTopologyStrategy` with a replication factor of **3**, meaning each row is replicated across all three Cassandra nodes.

The project contains six tables in total.

### Design Decision

One of the most important design choices was duplicating reservation data across multiple tables with different partition keys.

Cassandra does not support:

* SQL-style joins
* Arbitrary `WHERE` queries on non-key columns

Queries must be based on the partition key. Because of this:

* One reservations table is optimized for looking up reservations by seat
* Another is optimized for retrieving all reservations by customer email

Every reservation is therefore written to both tables simultaneously.

---

## Tables

### `movies`

| PK / CK | Column     |
| ------- | ---------- |
| PK      | movie_id   |
|         | title      |
|         | genre      |
|         | duration   |
|         | created_at |

---

### `screenings`

| PK / CK | Column       |
| ------- | ------------ |
| PK      | movie_id     |
| CK      | show_time    |
|         | screening_id |
|         | movie_title  |
|         | hall         |
|         | total_seats  |

---

### `screenings_by_id`

| PK / CK | Column       |
| ------- | ------------ |
| PK      | screening_id |
|         | movie_id     |
|         | movie_title  |
|         | hall         |
|         | show_time    |
|         | total_seats  |

---

### `seats`

| PK / CK | Column       |
| ------- | ------------ |
| PK      | screening_id |
| CK      | seat_number  |
|         | is_reserved  |
|         | updated_at   |

---

### `reservations`

| PK / CK | Column         |
| ------- | -------------- |
| PK      | screening_id   |
| CK      | seat_number    |
| CK      | reservation_id |
|         | customer_name  |
|         | customer_email |
|         | reserved_at    |
|         | updated_at     |
|         | status         |

---

### `reservations_by_customer`

| PK / CK | Column         |
| ------- | -------------- |
| PK      | customer_email |
| CK      | reserved_at    |
| CK      | reservation_id |
|         | screening_id   |
|         | seat_number    |
|         | movie_title    |
|         | hall           |
|         | show_time      |
|         | status         |

---

**PK** = Partition Key
**CK** = Clustering Key

---

## Lightweight Transaction (LWT)

The `seats` table contains the anti-double-booking logic.

Every reservation attempt executes the following query:

```sql
UPDATE seats
SET is_reserved = true
WHERE screening_id = ?
AND seat_number = ?
IF is_reserved = false;
```

The condition `IF is_reserved = false` creates a **Lightweight Transaction**.

Cassandra performs the check and update atomically, meaning that even if two clients try to reserve the same seat at the exact same moment, only one reservation succeeds.

---

## 4. Problems We Ran Into

### Node 2 Kept Crashing

This was the most frustrating issue during development.

Node 2 would start correctly and then crash repeatedly after a few minutes. Eventually we discovered the problem was memory usage.

By default, Cassandra attempts to allocate around **2 GB of JVM heap memory per node**. Running three Cassandra nodes on a single laptop exceeded available memory.

The solution was adding the following configuration to `docker-compose.yml`:

```yaml
MAX_HEAP_SIZE=512M
```

This limited each Cassandra node to 512 MB of heap memory, after which the cluster became stable.

---

### Applying the Schema

The `schema.cql` file is not loaded automatically after running:

```bash
docker compose up
```

Instead, the schema must be copied manually into a container using:

```bash
docker cp
```

and then executed inside Cassandra using:

```bash
cqlsh
```

At first we were unaware of this, which caused repeated `keyspace not found` errors during application startup.

---

### Deprecated Driver Warnings

The original implementation produced multiple `DeprecationWarning` messages related to legacy Cassandra driver configuration.

The issue came from configuring:

* load balancing policies
* consistency levels

directly on `Cluster` and `Session` objects.

This approach is deprecated in newer versions of the `cassandra-driver` library.

We fixed the issue by migrating the configuration to `ExecutionProfile`, which is the modern recommended approach.

---

### LWT Error During Stress Test

During stress test scenario 3, where two clients simultaneously attempt to reserve all seats, we occasionally encountered the following error:

```text
CAS operation result is unknown — proposal accepted by 1 but not a quorum
```

This happened when one Cassandra node was temporarily unavailable.

Because Lightweight Transactions require quorum confirmation, Cassandra refused to commit the reservation when consistency could not be guaranteed.

Although the behaviour was correct from Cassandra’s perspective, it was unexpected at first and required additional investigation.
