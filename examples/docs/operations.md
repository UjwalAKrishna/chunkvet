# Operations

## Deploying a new version

Deploys are rolling. Each instance finishes the requests it already accepted, closes its database connections and only then restarts, so a deploy of ten instances usually takes between four and six minutes. The load balancer stops sending traffic to an instance as soon as its health check reports that it is draining, and it starts again when the check has passed three times in a row. If an instance does not become healthy within two minutes the deploy stops and the previous version stays in service on the remaining instances.

## Rolling back

Run the rollback command with the version you want to return to. Database migrations are not reverted, so check the release notes first.

## On-call checklist

- Acknowledge the page within ten minutes.
- Check the status dashboard for a wider incident.
- Post a first update in the incident channel.
