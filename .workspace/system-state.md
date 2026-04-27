# System State Coordination File

This file is used by Theo's heartbeat monitor to detect stalled agents.

## Purpose
Coordination file for Theo heartbeat to detect stalled agents. When an agent starts a task,
it updates the corresponding `last_start` and sets `status: "running"`. On completion, it
sets `status: "idle"` and updates `last_finish`.

## Write Protocol
- Atomic write via temp file + rename
- fcntl.LOCK_EX | fcntl.LOCK_NB with 10s timeout
- Always write complete state (no partial updates)

## Failure Detection
- If status="running" persists >2x expected run time, Theo sends Telegram alert to Rhigden
- Expected run times are configured in Theo heartbeat

## Recovery
- If an agent stalls, Rhigden can manually set status to "failed" to unblock
- Next agent run will overwrite "failed" with fresh state

## Schema

kurt:
  social-run:
    last_start: null
    last_finish: null
    status: "idle"
  social-engage:
    last_start: null
    last_finish: null
    status: "idle"
ryan:
  research-signals:
    last_start: null
    last_finish: null
    status: "idle"
  research-leads:
    last_start: null
    last_finish: null
    status: "idle"
  research-competitor:
    last_start: null
    last_finish: null
    status: "idle"
  research-digest:
    last_start: null
    last_finish: null
    status: "idle"
rob:
  fetch-content:
    last_start: null
    last_finish: null
    status: "idle"
  curate-posts:
    last_start: null
    last_finish: null
    status: "idle"
  monitor-feed:
    last_start: null
    last_finish: null
    status: "idle"
theo:
  heartbeat:
    last_start: null
    last_finish: null
    status: "idle"
  dispatch-jobs:
    last_start: null
    last_finish: null
    status: "idle"
