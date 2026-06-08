# Project Report — Cinema Reservation System

## Description
A distributed cinema reservation system using Apache Cassandra as the backend database across a 3-node Docker cluster. The application is written in Python and runs as a console application.

## Architecture
- **3 Cassandra nodes** (Docker): cassandra-node1 (seed), node2, node3
- **Replication factor: 3** (NetworkTopologyStrategy, dc1)
- **Consistency level: QUORUM** — ensures data is read/written from majority of nodes
- **LWT (Lightweight Transactions)** — used on seat reservation to prevent race conditions

## Database Schema
- `movies` — stores film catalog
- `screenings` — stores sessions (film + hall + datetime)
- `seats` — seat availability per screening (partition key: screening_id)
- `reservations` — reservation records (partition: screening_id + seat)
- `reservations_by_customer` — denormalized table for fast lookup by customer email

## Problems Encountered
- **Double booking**: solved using Cassandra's `IF is_reserved=false` LWT condition
- **Node startup order**: node2/node3 depend on node1 health check before joining cluster
- **ALLOW FILTERING**: used minimally only where partition key is known to avoid full scans
