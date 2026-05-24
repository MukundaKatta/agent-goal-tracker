# agent-goal-tracker

Track agent goals and sub-goals as a tree with status.

When an agent breaks a task into sub-tasks, keep the full goal hierarchy in a `GoalTracker`. Each node has a status (`PENDING`, `IN_PROGRESS`, `COMPLETED`, `BLOCKED`, `ABANDONED`) and can be queried by status, depth, or relationship.

## Install

```bash
pip install agent-goal-tracker
```

## Quick start

```python
from agent_goal_tracker import GoalTracker, GoalStatus

tracker = GoalTracker()
tracker.add("root", "Summarise the inbox")
tracker.add_subgoal("root", "fetch",     "Fetch all emails")
tracker.add_subgoal("root", "summarise", "Write the summary")

tracker.complete("fetch")
tracker.start("summarise")

print(tracker.by_status(GoalStatus.COMPLETED))  # [Goal(id='fetch', ...)]
print(tracker.leaves())                          # ['fetch', 'summarise']
```

## API

### `GoalStatus`

`PENDING` · `IN_PROGRESS` · `COMPLETED` · `BLOCKED` · `ABANDONED`

### `GoalTracker`

| Method | Description |
|--------|-------------|
| `add(id, desc, *, status, metadata)` | Add a root goal |
| `add_subgoal(parent_id, id, desc, ...)` | Add a child goal |
| `get(id)` | Return a `Goal` by ID |
| `update_status(id, status)` | Change status |
| `complete(id)` / `abandon(id)` / `block(id)` / `start(id)` | Shorthand updates |
| `roots()` | Goals with no parent |
| `leaves()` | Goals with no children |
| `children_of(id)` | Direct children |
| `by_status(status)` | Filter by status |
| `all()` | All goals in insertion order |
| `to_dict()` / `GoalTracker.from_dict(d)` | Serialise / restore |
| `clear()` | Remove all goals |

### `Goal`

Properties: `is_terminal`, `is_leaf`

Serialisation: `to_dict()` / `Goal.from_dict(d)`

### Errors

- `DuplicateGoalError` — goal ID already exists
- `GoalNotFoundError` — goal ID not found

## License

MIT
