"""Read the project scenario format and its declared rule parameters."""

import json
from dataclasses import dataclass
from pathlib import Path

import networkx as nx

from .constraints import (
    DEFAULT_CONSTRAINTS, EventPreconditions, EventPrerequisite, ForbidCycles, NoDoublePresence, RequiredEvents,
    TimelineConstraint,
)
from .graph import build_graph
from .models import CausalRelation, Event, require_text
from .operations import Intervention, apply_interventions, travel_to_past
from .repair import EditKind, RepairEdit


@dataclass(frozen=True)
class Scenario:
    description: str
    graph: nx.DiGraph
    constraints: tuple[TimelineConstraint, ...]
    data: dict
    repair_edits: tuple[RepairEdit, ...] | None = None


def _repair_edit(kind, target, value=None, cost=None) -> RepairEdit:
    kind = EditKind(kind)
    if kind in (EditKind.REMOVE_RELATION, EditKind.MODIFY_RELATION) and isinstance(target, list):
        target = tuple(target)
    if kind == EditKind.MODIFY_EVENT and isinstance(value, dict):
        value = Event(**value)
    elif kind == EditKind.MODIFY_RELATION and isinstance(value, dict):
        value = CausalRelation(**value)
    return RepairEdit(kind, target, value, cost)


def load_scenario(path: Path) -> Scenario:
    return parse_scenario(path.read_bytes())


def parse_scenario(source: str | bytes) -> Scenario:
    """Read and validate the JSON shared by files and Streamlit uploads."""
    data = json.loads(source)
    if not isinstance(data, dict):
        raise ValueError("Scenario must be a JSON object")
    version = data.get("schema_version", 1)
    if type(version) is not int or version != 1:
        raise ValueError("schema_version must be 1")
    require_text(data.get("description"), "description")

    def array(name, *, required=False):
        if name not in data and required:
            raise ValueError(f"{name} is required")
        value = data.get(name, [])
        if not isinstance(value, list):
            raise ValueError(f"{name} must be an array")
        return value

    def records(name, constructor, *, required=False):
        for index, value in enumerate(array(name, required=required)):
            if not isinstance(value, dict):
                raise ValueError(f"{name}[{index}] must be an object")
            try:
                yield constructor(**value)
            except (TypeError, ValueError) as error:
                raise ValueError(f"{name}[{index}]: {error}") from error

    events = tuple(records("events", Event, required=True))
    if "event_count" in data and (type(data["event_count"]) is not int or data["event_count"] != len(events)):
        raise ValueError("event_count must equal the number of events")
    graph = build_graph(events, records("relations", CausalRelation, required=True))
    for index, action in enumerate(array("travel_actions")):
        if not isinstance(action, list) or len(action) not in (3, 4):
            raise ValueError(f"travel_actions[{index}] must contain id, source, target and optional cost")
        try:
            graph = travel_to_past(graph, *action).graph
        except (TypeError, ValueError) as error:
            raise ValueError(f"travel_actions[{index}]: {error}") from error
    effects = tuple(records("interventions", Intervention))
    if effects:
        try:
            graph = apply_interventions(graph, effects)
        except ValueError as error:
            raise ValueError(f"interventions: {error}") from error
    edits = tuple(records("repair_edits", _repair_edit)) if "repair_edits" in data else None
    prerequisites = tuple(records("prerequisites", EventPrerequisite))
    required = tuple(array("required_events"))
    protected = array("protected_events")
    for field, ids in (("required_events", required), ("protected_events", protected)):
        for index, event_id in enumerate(ids):
            require_text(event_id, f"{field}[{index}]")
            if field == "protected_events" and event_id not in graph:
                raise ValueError(f"{field}[{index}] does not name an existing event")
    policy = data.get("cycle_policy", "allow_consistent")
    if policy not in ("allow_consistent", "forbid"):
        raise ValueError("cycle_policy must be allow_consistent or forbid")
    presence = data.get("no_double_presence", False)
    if type(presence) is not bool:
        raise ValueError("no_double_presence must be a boolean")
    rules = [*DEFAULT_CONSTRAINTS, EventPreconditions(prerequisites), RequiredEvents(required)]
    if policy == "forbid":
        rules.append(ForbidCycles())
    if presence:
        rules.append(NoDoublePresence())
    return Scenario(data["description"], graph, tuple(rules), data, edits)
