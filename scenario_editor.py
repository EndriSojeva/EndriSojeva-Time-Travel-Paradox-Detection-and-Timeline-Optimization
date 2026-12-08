"""Streamlit forms for authoring a scenario document."""

import json
from copy import deepcopy

import streamlit as st

from ui_language import formatter, input_error, tr

from timetravel.models import EventStatus, RelationKind
from timetravel.repair import EditKind
from timetravel.scenarios import parse_scenario


COLLECTIONS = {
    "Events": "events", "Causal relations": "relations", "Time travel": "travel_actions",
    "Interventions": "interventions", "Prerequisites": "prerequisites", "Repair options": "repair_edits",
}


def event_fields(record):
    return {
        "id": st.text_input(tr("Event ID"), record.get("id", "")),
        "label": st.text_input(tr("Event name"), record.get("label", "")),
        "time": st.text_input(tr("Timestamp"), str(record.get("time", 0))),
        "status": st.selectbox(tr("Event status"), list(EventStatus), format_func=formatter(),
                              index=list(EventStatus).index(record.get("status", "occurred"))),
        "location": st.text_input(tr("Location"), record.get("location") or "") or None,
        "entities": [name.strip() for name in st.text_input(
            tr("Entities (comma separated)"), ", ".join(record.get("entities", []))).split(",") if name.strip()],
        "importance": st.number_input(tr("Importance"), min_value=0.0, value=float(record.get("importance", 1))),
        "modification_cost": st.number_input(tr("Event edit cost"), min_value=0.0,
                                             value=float(record.get("modification_cost", 1))),
        "state_changes": st.text_area(tr("State facts (JSON array)"), json.dumps(record.get("state_changes", []))),
    }


def relation_fields(record):
    return {
        "source": st.text_input(tr("Source event ID"), record.get("source", "")),
        "target": st.text_input(tr("Target event ID"), record.get("target", "")),
        "kind": st.selectbox(tr("Relation kind"), [None, *RelationKind],
                             index=[None, *RelationKind].index(record.get("kind")),
                             format_func=lambda kind, translate=formatter(): translate(kind or "Infer from timestamps")),
        "modification_cost": st.number_input(tr("Relation edit cost"), min_value=0.0,
                                             value=float(record.get("modification_cost", 1))),
    }


def record_fields(collection, record, repair_kind):
    if collection == "events":
        return event_fields(record)
    if collection == "relations":
        return relation_fields(record)
    if collection == "travel_actions":
        trip = [*record, 1.0] if len(record) == 3 else record
        return [st.text_input(tr("Trip ID"), trip[0]), st.text_input(tr("Departure event ID"), trip[1]),
                st.text_input(tr("Arrival event ID"), trip[2]),
                st.number_input(tr("Trip cost"), min_value=0.0, value=float(trip[3]))]
    if collection == "interventions":
        options = [None, *EventStatus]
        facts = record.get("state_changes")
        return {
            "travel_action_id": st.text_input(tr("Trip ID"), record.get("travel_action_id", "")),
            "event_id": st.text_input(tr("Affected event ID"), record.get("event_id", "")),
            "status": st.selectbox(tr("Effect on status"), options, index=options.index(record.get("status")),
                                   format_func=lambda status, translate=formatter(): translate(status or "Keep current status")),
            "state_changes": st.text_area(tr("Replacement state facts (blank keeps current facts)"),
                                         "" if facts is None else json.dumps(facts)),
        }
    if collection == "prerequisites":
        return {"event_id": st.text_input(tr("Dependent event ID"), record.get("event_id", "")),
                "required_event_id": st.text_input(tr("Required event ID"), record.get("required_event_id", ""))}
    target = record.get("target", "")
    if repair_kind in (EditKind.REMOVE_RELATION, EditKind.MODIFY_RELATION):
        source, destination = target if isinstance(target, list) else ("", "")
        target = [st.text_input(tr("Original source ID"), source), st.text_input(tr("Original target ID"), destination)]
    else:
        target = st.text_input(tr("Event or trip ID"), target if isinstance(target, str) else "")
    value = record.get("value")
    if repair_kind == EditKind.RESCHEDULE_EVENT:
        value = st.text_input(tr("New timestamp"), str(value if isinstance(value, (float, int)) else 0))
    elif repair_kind == EditKind.MODIFY_EVENT:
        value = event_fields(value if isinstance(value, dict) else {"id": target})
    elif repair_kind == EditKind.MODIFY_RELATION:
        value = relation_fields(value if isinstance(value, dict) else {})
    else:
        value = None
    fee = record.get("cost")
    use_fee = st.checkbox(tr("Set a specific fee"), value=fee is not None)
    cost = st.number_input(tr("Repair fee"), min_value=0.0, value=float(fee or 0))
    return {"kind": repair_kind, "target": target, "value": value, "cost": cost if use_fee else None}


def normalize_record(record):
    if isinstance(record, dict):
        if "time" in record:
            record["time"] = json.loads(record["time"])
        if record.get("kind") == EditKind.RESCHEDULE_EVENT:
            record["value"] = json.loads(record["value"])
        if "state_changes" in record:
            encoded = record["state_changes"]
            facts = json.loads(encoded) if encoded.strip() else ([] if "id" in record else None)
            if facts is not None and not isinstance(facts, list):
                raise ValueError("State facts must use a JSON array")
            record["state_changes"] = facts
        if isinstance(record.get("value"), dict):
            normalize_record(record["value"])
    return record


def save_draft(draft):
    st.session_state["scenario-draft"] = draft
    st.session_state["editor-revision"] = st.session_state.get("editor-revision", 0) + 1
    st.rerun()


def new_scenario_draft():
    return {"schema_version": 1, "description": "Untitled scenario", "events": [], "relations": []}


def show_editor(scenario):
    st.subheader(tr("Scenario editor"))
    left, right = st.columns(2)
    if left.button(tr("New scenario")):
        save_draft(new_scenario_draft())
    if scenario is not None and right.button(tr("Edit a copy of this scenario")):
        save_draft(deepcopy(scenario.data))
    draft = st.session_state.get("scenario-draft")
    if draft is None:
        return
    revision = st.session_state["editor-revision"]
    with st.form(f"scenario-details-{revision}"):
        display_description = tr(draft["description"])
        description = st.text_input(tr("Scenario description"), display_description)
        ids = [event["id"] for event in draft["events"]]
        required = st.text_input(tr("Required event IDs (comma separated)"), ", ".join(draft.get("required_events", [])))
        protected = st.multiselect(tr("Protected event IDs"), ids,
                                   default=[event for event in draft.get("protected_events", []) if event in ids])
        custom = st.checkbox(tr("Use a custom repair catalog"), value="repair_edits" in draft)
        policy = st.selectbox(tr("Cycle policy"), ["allow_consistent", "forbid"],
                              index=int(draft.get("cycle_policy") == "forbid"), format_func=formatter())
        presence = st.checkbox(tr("Check for double presence"), value=draft.get("no_double_presence", False))
        if st.form_submit_button(tr("Save scenario settings")):
            draft.update(description=draft["description"] if description == display_description else description,
                         required_events=[item.strip() for item in required.split(",")
                         if item.strip()], protected_events=protected)
            draft.update(cycle_policy=policy, no_double_presence=presence)
            if custom:
                draft.setdefault("repair_edits", [])
            else:
                draft.pop("repair_edits", None)
            save_draft(draft)
    label = st.selectbox(tr("Edit collection"), list(COLLECTIONS), format_func=formatter(), key="edit-collection")
    collection = COLLECTIONS[label]
    if collection != "repair_edits" or collection in draft:
        rows = draft.get(collection, [])
        selected = st.selectbox(tr("Record"), [None, *range(len(rows))], key=f"record-{collection}-{revision}",
                                format_func=lambda index, translate=formatter(): translate("New record") if index is None else
                                f"{index + 1}. {json.dumps(rows[index], ensure_ascii=False)[:100]}")
        record = rows[selected] if selected is not None else (["", "", "", 1.0] if collection == "travel_actions" else {})
        repair_kind = None
        if collection == "repair_edits":
            repair_kind = st.selectbox(tr("Repair operation"), list(EditKind), format_func=formatter(),
                                       index=list(EditKind).index(record.get("kind", EditKind.REMOVE_EVENT)),
                                       key=f"repair-kind-{selected}-{revision}")
        with st.form(f"editor-{collection}-{revision}-{selected}-{repair_kind}"):
            values = record_fields(collection, record, repair_kind)
            save = st.form_submit_button(tr("Save record"))
            delete = st.form_submit_button(tr("Remove record"), disabled=selected is None)
        if save or delete:
            try:
                if delete:
                    rows.pop(selected)
                elif selected is None:
                    rows.append(normalize_record(values))
                else:
                    rows[selected] = normalize_record(values)
                draft[collection] = rows
                save_draft(draft)
            except ValueError as error:
                st.error(tr("Cannot save record. {error}", error=input_error(error)))
    else:
        st.info(tr("Enable the custom repair catalog in scenario settings to enter repair options."))
    candidate = {**draft, "event_count": len(draft["events"])}
    content = json.dumps(candidate, ensure_ascii=False, indent=2)
    if not candidate["events"]:
        st.caption(tr("Add at least one event to use this draft."))
        return
    try:
        parse_scenario(content)
    except (ValueError, TypeError) as error:
        st.error(tr("Draft validation: {error}", error=input_error(error)))
        return
    def activate():
        st.session_state["edited-scenario"] = content.encode("utf-8")
        st.session_state["use-edited-scenario"] = True

    st.button(tr("Use this scenario"), type="primary", on_click=activate)
    st.download_button(tr("Download scenario JSON"), content, "timeline.json", "application/json")
