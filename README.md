# Cinema Reservation System

Distributed cinema reservation system built with **Python** and **Apache Cassandra** (3-node cluster via Docker).

## Requirements
- Docker & Docker Compose
- Python 3.8+
- `pip install cassandra-driver`

## Run

```bash
# 1. Start Cassandra cluster (3 nodes)
docker-compose up -d

# 2. Wait ~60s for nodes to fully join, then apply schema
docker exec -i cassandra-node1 cqlsh < schema.cql

# 3. Seed the database with movies and screenings
python seed.py

# 4a. Run the console app
python app.py

# 4b. Run the GUI app (recommended for pairs)
python gui.py

# 5. Run stress tests
python stress_test.py
```

## Features
- Make / Update / View reservations (shows customer name)
- Cancel one or multiple reservations
- LWT (Lightweight Transactions) to prevent double-booking
- QUORUM consistency across all nodes
- 5 stress tests with multithreading
