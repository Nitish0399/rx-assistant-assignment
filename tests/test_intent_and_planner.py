from app.nlp.intent_classifier import IntentClassifier
from app.orchestrator.planner import QueryPlanner


def test_cancel_flight_intent_and_plan():
    clf = IntentClassifier()
    intent = clf.classify("Cancel my Turkish Airlines flight", None)

    assert intent["intent"] == "cancel_flight"
    assert "gmail" in intent["services"]
    assert "gcal" in intent["services"]

    planner = QueryPlanner()
    plan = planner.build_plan(intent)

    # ensure we have three ordered steps from sample
    assert len(plan.steps) == 3
    ops = [s.operation for s in plan.steps]
    assert ops[0] == "search_gmail_for_booking"
    assert ops[1] == "find_calendar_event"
    assert ops[2] == "draft_cancellation_email"

