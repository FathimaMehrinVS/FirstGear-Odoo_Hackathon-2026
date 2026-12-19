# FirstGear training operations

Start with [the journal](DEV_LOG.md), [requests](API_REFERENCE.md), [checks](TESTING.md) and [team contracts](INTEGRATION.md).

The runtime and login API are implemented. A working connection and M3 migrations are required for live data.

```mermaid
flowchart LR
 Browser -->|Bearer token| FastAPI
 FastAPI -->|verify token and reload user| Guard
 Guard -->|allowed role| Service
 Service -->|session| PostgreSQL
```

A session tracks a unit of work. A service commits once after all related writes succeed. On an exception the shared dependency rolls back so a partial change cannot survive.
## Instructor roster
A user signs in once and has one instructor profile. The roster joins active accounts with profiles without returning pay. The shift helper converts both ends to school time and checks the whole lesson fits.
