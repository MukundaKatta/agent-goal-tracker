"""Track agent goals and sub-goals as a tree with status.

An agent often pursues a hierarchy of objectives: a top-level goal broken
into sub-goals, each of which may be further subdivided.  :class:`GoalTracker`
maintains that tree, lets you update each node's :class:`GoalStatus`, and
provides queries for roots, leaves, and goals filtered by status.

IDs are caller-supplied strings so they can be meaningful (e.g. ``"search"``,
``"fetch-page-1"``).  Duplicate IDs raise :class:`DuplicateGoalError`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class GoalStatus(str, Enum):
    """Lifecycle status of a single goal node.

    Values are lowercase strings for clean JSON round-trips.
    """

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    ABANDONED = "abandoned"


class DuplicateGoalError(ValueError):
    """Raised when a goal ID is already registered."""

    def __init__(self, goal_id: str) -> None:
        self.goal_id = goal_id
        super().__init__(f"Goal {goal_id!r} already exists.")


class GoalNotFoundError(KeyError):
    """Raised when a goal ID is not found."""

    def __init__(self, goal_id: str) -> None:
        self.goal_id = goal_id
        super().__init__(f"Goal {goal_id!r} not found.")


@dataclass
class Goal:
    """A single node in the goal tree.

    Attributes:
        id: Unique identifier within the tracker.
        description: Human-readable goal description.
        status: Current lifecycle status.
        parent_id: ID of the parent goal, or ``None`` for a root goal.
        children: Ordered list of child goal IDs.
        metadata: Arbitrary extra data.
        created_at: Unix timestamp of creation.
        updated_at: Unix timestamp of last status change.
    """

    id: str
    description: str
    status: GoalStatus = GoalStatus.PENDING
    parent_id: str | None = None
    children: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: float = 0.0
    updated_at: float = 0.0

    @property
    def is_terminal(self) -> bool:
        """``True`` for COMPLETED or ABANDONED goals."""
        return self.status in (GoalStatus.COMPLETED, GoalStatus.ABANDONED)

    @property
    def is_leaf(self) -> bool:
        """``True`` when the goal has no children."""
        return len(self.children) == 0

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable dict."""
        return {
            "id": self.id,
            "description": self.description,
            "status": self.status.value,
            "parent_id": self.parent_id,
            "children": list(self.children),
            "metadata": dict(self.metadata),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Goal:
        """Reconstruct a :class:`Goal` from a plain dict."""
        return cls(
            id=data["id"],
            description=data["description"],
            status=GoalStatus(data.get("status", GoalStatus.PENDING.value)),
            parent_id=data.get("parent_id"),
            children=list(data.get("children") or []),
            metadata=dict(data.get("metadata") or {}),
            created_at=float(data.get("created_at", 0.0)),
            updated_at=float(data.get("updated_at", 0.0)),
        )

    def __repr__(self) -> str:
        preview = (
            self.description[:35] + "..."
            if len(self.description) > 35
            else self.description
        )
        return f"Goal(id={self.id!r}, status={self.status.value!r}, desc={preview!r})"


class GoalTracker:
    """A tree of :class:`Goal` nodes with status management.

    Args:
        clock: Callable returning the current Unix time.  Defaults to
            :func:`time.time`.

    Example::

        tracker = GoalTracker()
        tracker.add("root", "Summarise the inbox")
        tracker.add_subgoal("root", "fetch", "Fetch all emails")
        tracker.add_subgoal("root", "summarise", "Write summary")
        tracker.update_status("fetch", GoalStatus.COMPLETED)
        tracker.update_status("summarise", GoalStatus.IN_PROGRESS)
        print(tracker.by_status(GoalStatus.COMPLETED))
    """

    def __init__(self, *, clock: Callable[[], float] | None = None) -> None:
        self._goals: dict[str, Goal] = {}
        self._clock: Callable[[], float] = clock if clock is not None else time.time

    # ------------------------------------------------------------------
    # Adding goals
    # ------------------------------------------------------------------

    def add(
        self,
        goal_id: str,
        description: str,
        *,
        status: GoalStatus = GoalStatus.PENDING,
        metadata: dict[str, Any] | None = None,
    ) -> Goal:
        """Add a root-level goal.

        Args:
            goal_id: Unique identifier.
            description: Human-readable description.
            status: Initial status (default ``PENDING``).
            metadata: Optional extra data.

        Returns:
            The new :class:`Goal`.

        Raises:
            DuplicateGoalError: If *goal_id* is already registered.
        """
        if goal_id in self._goals:
            raise DuplicateGoalError(goal_id)
        now = self._clock()
        goal = Goal(
            id=goal_id,
            description=description,
            status=status,
            parent_id=None,
            metadata=dict(metadata or {}),
            created_at=now,
            updated_at=now,
        )
        self._goals[goal_id] = goal
        return goal

    def add_subgoal(
        self,
        parent_id: str,
        goal_id: str,
        description: str,
        *,
        status: GoalStatus = GoalStatus.PENDING,
        metadata: dict[str, Any] | None = None,
    ) -> Goal:
        """Add a child goal under *parent_id*.

        Args:
            parent_id: ID of the parent goal.
            goal_id: Unique ID for the new child goal.
            description: Human-readable description.
            status: Initial status.
            metadata: Optional extra data.

        Returns:
            The new :class:`Goal`.

        Raises:
            GoalNotFoundError: If *parent_id* does not exist.
            DuplicateGoalError: If *goal_id* is already registered.
        """
        if parent_id not in self._goals:
            raise GoalNotFoundError(parent_id)
        if goal_id in self._goals:
            raise DuplicateGoalError(goal_id)
        now = self._clock()
        goal = Goal(
            id=goal_id,
            description=description,
            status=status,
            parent_id=parent_id,
            metadata=dict(metadata or {}),
            created_at=now,
            updated_at=now,
        )
        self._goals[goal_id] = goal
        self._goals[parent_id].children.append(goal_id)
        return goal

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    def get(self, goal_id: str) -> Goal:
        """Return the goal with *goal_id*.

        Raises:
            GoalNotFoundError: If not found.
        """
        if goal_id not in self._goals:
            raise GoalNotFoundError(goal_id)
        return self._goals[goal_id]

    def __contains__(self, goal_id: str) -> bool:
        return goal_id in self._goals

    def __len__(self) -> int:
        return len(self._goals)

    def all(self) -> list[Goal]:
        """All goals in insertion order."""
        return list(self._goals.values())

    def roots(self) -> list[Goal]:
        """Goals with no parent, in insertion order."""
        return [g for g in self._goals.values() if g.parent_id is None]

    def leaves(self) -> list[Goal]:
        """Goals with no children, in insertion order."""
        return [g for g in self._goals.values() if g.is_leaf]

    def children_of(self, goal_id: str) -> list[Goal]:
        """Return direct children of *goal_id* in order.

        Raises:
            GoalNotFoundError: If *goal_id* is not found.
        """
        parent = self.get(goal_id)
        return [self._goals[cid] for cid in parent.children]

    def by_status(self, status: GoalStatus) -> list[Goal]:
        """Return all goals with the given status."""
        return [g for g in self._goals.values() if g.status is status]

    # ------------------------------------------------------------------
    # Status updates
    # ------------------------------------------------------------------

    def update_status(self, goal_id: str, status: GoalStatus) -> None:
        """Change the status of *goal_id*.

        Raises:
            GoalNotFoundError: If *goal_id* is not found.
        """
        goal = self.get(goal_id)
        goal.status = status
        goal.updated_at = self._clock()

    def complete(self, goal_id: str) -> None:
        """Shorthand for ``update_status(goal_id, GoalStatus.COMPLETED)``."""
        self.update_status(goal_id, GoalStatus.COMPLETED)

    def abandon(self, goal_id: str) -> None:
        """Shorthand for ``update_status(goal_id, GoalStatus.ABANDONED)``."""
        self.update_status(goal_id, GoalStatus.ABANDONED)

    def block(self, goal_id: str) -> None:
        """Shorthand for ``update_status(goal_id, GoalStatus.BLOCKED)``."""
        self.update_status(goal_id, GoalStatus.BLOCKED)

    def start(self, goal_id: str) -> None:
        """Shorthand for ``update_status(goal_id, GoalStatus.IN_PROGRESS)``."""
        self.update_status(goal_id, GoalStatus.IN_PROGRESS)

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Serialise the entire tracker as a plain dict."""
        return {"goals": [g.to_dict() for g in self._goals.values()]}

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        *,
        clock: Callable[[], float] | None = None,
    ) -> GoalTracker:
        """Reconstruct a :class:`GoalTracker` from a plain dict."""
        tracker = cls(clock=clock)
        for gd in data.get("goals", []):
            goal = Goal.from_dict(gd)
            tracker._goals[goal.id] = goal
        return tracker

    # ------------------------------------------------------------------
    # Misc
    # ------------------------------------------------------------------

    def clear(self) -> None:
        """Remove all goals."""
        self._goals.clear()

    def __repr__(self) -> str:
        return f"GoalTracker(count={len(self._goals)})"
