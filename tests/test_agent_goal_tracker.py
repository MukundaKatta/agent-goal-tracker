"""Tests for agent-goal-tracker."""

from __future__ import annotations

import pytest

from agent_goal_tracker import Goal, GoalStatus, GoalTracker
from agent_goal_tracker.core import DuplicateGoalError, GoalNotFoundError

# ---------------------------------------------------------------------------
# GoalStatus
# ---------------------------------------------------------------------------


def test_status_values():
    assert GoalStatus.PENDING.value == "pending"
    assert GoalStatus.IN_PROGRESS.value == "in_progress"
    assert GoalStatus.COMPLETED.value == "completed"
    assert GoalStatus.BLOCKED.value == "blocked"
    assert GoalStatus.ABANDONED.value == "abandoned"


def test_status_from_string():
    assert GoalStatus("completed") is GoalStatus.COMPLETED


# ---------------------------------------------------------------------------
# Goal — construction and properties
# ---------------------------------------------------------------------------


def test_goal_minimal():
    g = Goal(id="g1", description="do thing")
    assert g.id == "g1"
    assert g.description == "do thing"
    assert g.status is GoalStatus.PENDING
    assert g.parent_id is None
    assert g.children == []
    assert g.metadata == {}


def test_goal_is_terminal_completed():
    g = Goal(id="g", description="d", status=GoalStatus.COMPLETED)
    assert g.is_terminal is True


def test_goal_is_terminal_abandoned():
    g = Goal(id="g", description="d", status=GoalStatus.ABANDONED)
    assert g.is_terminal is True


def test_goal_is_terminal_in_progress():
    g = Goal(id="g", description="d", status=GoalStatus.IN_PROGRESS)
    assert g.is_terminal is False


def test_goal_is_terminal_blocked():
    g = Goal(id="g", description="d", status=GoalStatus.BLOCKED)
    assert g.is_terminal is False


def test_goal_is_leaf_no_children():
    g = Goal(id="g", description="d")
    assert g.is_leaf is True


def test_goal_is_leaf_has_children():
    g = Goal(id="g", description="d", children=["c1"])
    assert g.is_leaf is False


def test_goal_repr_short():
    g = Goal(id="g1", description="short desc", status=GoalStatus.PENDING)
    r = repr(g)
    assert "g1" in r
    assert "pending" in r
    assert "short desc" in r


def test_goal_repr_long_truncated():
    g = Goal(id="g", description="x" * 40)
    assert "..." in repr(g)


# ---------------------------------------------------------------------------
# Goal — serialisation
# ---------------------------------------------------------------------------


def test_goal_to_dict():
    g = Goal(
        id="g1",
        description="fetch",
        status=GoalStatus.COMPLETED,
        parent_id="root",
        children=["c1"],
        metadata={"k": "v"},
        created_at=1.0,
        updated_at=2.0,
    )
    d = g.to_dict()
    assert d["id"] == "g1"
    assert d["status"] == "completed"
    assert d["parent_id"] == "root"
    assert d["children"] == ["c1"]
    assert d["metadata"] == {"k": "v"}
    assert d["created_at"] == pytest.approx(1.0)
    assert d["updated_at"] == pytest.approx(2.0)


def test_goal_from_dict_round_trip():
    original = Goal(
        id="g2",
        description="summarise",
        status=GoalStatus.IN_PROGRESS,
        parent_id="root",
        children=["x"],
        metadata={"n": 1},
        created_at=5.0,
        updated_at=6.0,
    )
    restored = Goal.from_dict(original.to_dict())
    assert restored.id == original.id
    assert restored.description == original.description
    assert restored.status is original.status
    assert restored.parent_id == original.parent_id
    assert restored.children == original.children
    assert restored.metadata == original.metadata


def test_goal_from_dict_defaults():
    g = Goal.from_dict({"id": "x", "description": "y"})
    assert g.status is GoalStatus.PENDING
    assert g.parent_id is None
    assert g.children == []
    assert g.metadata == {}


# ---------------------------------------------------------------------------
# GoalTracker — add
# ---------------------------------------------------------------------------


def test_tracker_add_root():
    tracker = GoalTracker(clock=lambda: 1.0)
    g = tracker.add("root", "summarise inbox")
    assert g.id == "root"
    assert g.parent_id is None
    assert g.created_at == pytest.approx(1.0)


def test_tracker_add_duplicate_raises():
    tracker = GoalTracker()
    tracker.add("root", "d")
    with pytest.raises(DuplicateGoalError) as exc_info:
        tracker.add("root", "other")
    assert exc_info.value.goal_id == "root"


def test_tracker_add_subgoal():
    tracker = GoalTracker()
    tracker.add("root", "root goal")
    child = tracker.add_subgoal("root", "child", "child goal")
    assert child.parent_id == "root"
    assert "child" in tracker.get("root").children


def test_tracker_add_subgoal_unknown_parent_raises():
    tracker = GoalTracker()
    with pytest.raises(GoalNotFoundError) as exc_info:
        tracker.add_subgoal("nope", "c", "d")
    assert exc_info.value.goal_id == "nope"


def test_tracker_add_subgoal_duplicate_raises():
    tracker = GoalTracker()
    tracker.add("root", "r")
    tracker.add_subgoal("root", "c1", "child 1")
    with pytest.raises(DuplicateGoalError):
        tracker.add_subgoal("root", "c1", "dup")


# ---------------------------------------------------------------------------
# GoalTracker — retrieval
# ---------------------------------------------------------------------------


def test_tracker_get():
    tracker = GoalTracker()
    tracker.add("g", "desc")
    assert tracker.get("g").description == "desc"


def test_tracker_get_missing_raises():
    tracker = GoalTracker()
    with pytest.raises(GoalNotFoundError):
        tracker.get("nope")


def test_tracker_contains():
    tracker = GoalTracker()
    tracker.add("g", "d")
    assert "g" in tracker
    assert "x" not in tracker


def test_tracker_len():
    tracker = GoalTracker()
    tracker.add("a", "d")
    tracker.add("b", "d")
    assert len(tracker) == 2


def test_tracker_all():
    tracker = GoalTracker()
    tracker.add("a", "d")
    tracker.add("b", "d")
    ids = [g.id for g in tracker.all()]
    assert "a" in ids and "b" in ids


def test_tracker_roots():
    tracker = GoalTracker()
    tracker.add("root1", "r1")
    tracker.add("root2", "r2")
    tracker.add_subgoal("root1", "child", "c")
    root_ids = [g.id for g in tracker.roots()]
    assert root_ids == ["root1", "root2"]


def test_tracker_leaves():
    tracker = GoalTracker()
    tracker.add("root", "r")
    tracker.add_subgoal("root", "leaf1", "l1")
    tracker.add_subgoal("root", "leaf2", "l2")
    leaf_ids = [g.id for g in tracker.leaves()]
    assert "leaf1" in leaf_ids
    assert "leaf2" in leaf_ids
    assert "root" not in leaf_ids


def test_tracker_children_of():
    tracker = GoalTracker()
    tracker.add("root", "r")
    tracker.add_subgoal("root", "c1", "child 1")
    tracker.add_subgoal("root", "c2", "child 2")
    children = tracker.children_of("root")
    assert [c.id for c in children] == ["c1", "c2"]


def test_tracker_children_of_unknown_raises():
    tracker = GoalTracker()
    with pytest.raises(GoalNotFoundError):
        tracker.children_of("nope")


def test_tracker_by_status():
    tracker = GoalTracker()
    tracker.add("a", "d", status=GoalStatus.COMPLETED)
    tracker.add("b", "d", status=GoalStatus.PENDING)
    tracker.add("c", "d", status=GoalStatus.COMPLETED)
    completed = tracker.by_status(GoalStatus.COMPLETED)
    assert len(completed) == 2
    assert all(g.status is GoalStatus.COMPLETED for g in completed)


# ---------------------------------------------------------------------------
# GoalTracker — status updates
# ---------------------------------------------------------------------------


def test_update_status():
    tracker = GoalTracker()
    tracker.add("g", "d")
    tracker.update_status("g", GoalStatus.IN_PROGRESS)
    assert tracker.get("g").status is GoalStatus.IN_PROGRESS


def test_update_status_updates_timestamp():
    t = [0.0]
    tracker = GoalTracker(clock=lambda: t[0])
    tracker.add("g", "d")
    t[0] = 9.0
    tracker.update_status("g", GoalStatus.COMPLETED)
    assert tracker.get("g").updated_at == pytest.approx(9.0)


def test_update_status_unknown_raises():
    tracker = GoalTracker()
    with pytest.raises(GoalNotFoundError):
        tracker.update_status("nope", GoalStatus.COMPLETED)


def test_complete_shorthand():
    tracker = GoalTracker()
    tracker.add("g", "d")
    tracker.complete("g")
    assert tracker.get("g").status is GoalStatus.COMPLETED


def test_abandon_shorthand():
    tracker = GoalTracker()
    tracker.add("g", "d")
    tracker.abandon("g")
    assert tracker.get("g").status is GoalStatus.ABANDONED


def test_block_shorthand():
    tracker = GoalTracker()
    tracker.add("g", "d")
    tracker.block("g")
    assert tracker.get("g").status is GoalStatus.BLOCKED


def test_start_shorthand():
    tracker = GoalTracker()
    tracker.add("g", "d")
    tracker.start("g")
    assert tracker.get("g").status is GoalStatus.IN_PROGRESS


# ---------------------------------------------------------------------------
# GoalTracker — serialisation
# ---------------------------------------------------------------------------


def test_to_dict_round_trip():
    tracker = GoalTracker(clock=lambda: 0.0)
    tracker.add("root", "root goal")
    tracker.add_subgoal("root", "sub", "sub goal")
    tracker.complete("sub")

    restored = GoalTracker.from_dict(tracker.to_dict())
    assert "root" in restored
    assert "sub" in restored
    assert restored.get("sub").status is GoalStatus.COMPLETED
    assert "sub" in restored.get("root").children


def test_to_dict_empty():
    tracker = GoalTracker()
    d = tracker.to_dict()
    assert d == {"goals": []}


def test_from_dict_preserves_children_order():
    tracker = GoalTracker(clock=lambda: 0.0)
    tracker.add("root", "r")
    tracker.add_subgoal("root", "c1", "child 1")
    tracker.add_subgoal("root", "c2", "child 2")

    restored = GoalTracker.from_dict(tracker.to_dict())
    assert [c.id for c in restored.children_of("root")] == ["c1", "c2"]


def test_from_dict_uses_provided_clock():
    restored = GoalTracker.from_dict(
        {"goals": [{"id": "g", "description": "d"}]},
        clock=lambda: 7.0,
    )
    restored.update_status("g", GoalStatus.COMPLETED)
    assert restored.get("g").updated_at == pytest.approx(7.0)


# ---------------------------------------------------------------------------
# GoalTracker — clear and repr
# ---------------------------------------------------------------------------


def test_clear():
    tracker = GoalTracker()
    tracker.add("g", "d")
    tracker.clear()
    assert len(tracker) == 0


def test_repr():
    tracker = GoalTracker()
    assert "GoalTracker" in repr(tracker)
