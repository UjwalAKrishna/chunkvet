# Quickstart

This guide sends your first event and reads it back. It takes about five minutes and needs Python 3.10 or later.

## Install the client

Install the package from PyPI, then export the API key from your workspace settings.

```bash
pip install acme-events
export ACME_API_KEY="your-key"
```

## Send an event

The client batches events in memory and sends them every second. Call `flush` before the process exits, or the last batch is lost.

```python
from acme_events import Client

client = Client()


def track_signup(user_id: str, plan: str) -> None:
    client.send(
        name="signup",
        user=user_id,
        properties={"plan": plan},
    )
    client.flush()


track_signup("user_42", plan="team")
```

## Read it back

Events are available for queries within a few seconds. Filter by name, by user or by time range, and page through the results with the cursor that each response returns.
