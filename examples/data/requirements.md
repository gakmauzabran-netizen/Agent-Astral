# Log index requirements

- Peak ingest: 40,000 events/s
- Average event size: 800 bytes
- Retention: 180 days
- Replication: 3x logical
- Query target: p95 < 250 ms for 7-day ranges