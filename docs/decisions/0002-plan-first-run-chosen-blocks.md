---
date: 2026-11-23
status: accepted
supersedes: "the course is decided without the owner" (rule of 2026-11-18)
---
# 0002. Plan first; run only the blocks chosen in playtest review

## Context
On 22.11 a task to switch off three mechanics went into work straight from a planning note and had to be stopped
by hand. Between 15.11 and 22.11 the main question (runtime modules on, off or deleted) changed six times.

## Decision
- New ideas, course changes and large tasks start as a plan split into blocks.
- Only blocks approved in playtest review are executed. The rest wait.
- A block handed to implementation is a task file in docs/tasks/ (goal, links, files, out of scope, acceptance
  signs, status, commit). A chat message only says the task is ready.

## Consequences
Course changes are recorded as new ADRs in docs/decisions/, never as silent edits of rules or notes.
