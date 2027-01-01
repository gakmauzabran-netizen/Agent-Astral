# Layout notes

- Write path: batch for 5 seconds, then append immutable 2 GB segments.
- Read path: per-segment inverted index plus bloom filters; cache hot ranges.
- Metadata: SQLite on local NVMe; catalog in object storage.
- Failure handling: 3x logical replication plus two segment replicas.