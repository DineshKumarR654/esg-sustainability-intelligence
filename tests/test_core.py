from app.core import extract_evidence, find_conflicts, map_question, run_workflow

def test_extracts_value_and_provenance():
    items = extract_evidence("Electricity consumption: 125 MWh FY2024", "report.txt")
    assert len(items) == 1
    assert items[0].metric == "electricity"
    assert items[0].value == 125
    assert items[0].unit.lower() == "mwh"
    assert items[0].year == "2024"
    assert items[0].reference == "line 1"

def test_mapping_requires_relevant_metric():
    evidence = [{"metric":"water","value":10,"unit":"m3","year":"2024","excerpt":"water: 10 m3","source":"x","confidence":.82,"reference":"line 1"}]
    assert map_question("How much water was used?", evidence)
    assert map_question("What is the board diversity policy?", evidence) is None

def test_conflicts_are_not_silently_resolved():
    evidence = [
      {"metric":"electricity","value":10,"unit":"MWh","year":"2024","source":"a","reference":"line 1"},
      {"metric":"electricity","value":12,"unit":"MWh","year":"2024","source":"b","reference":"line 2"}]
    assert len(find_conflicts(evidence)) == 1
    assert len(find_conflicts(evidence)[0]["values"]) == 2

def test_workflow_reports_unknown_as_missing():
    result = run_workflow(["What is the workforce?"], [])
    assert result["answers"][0]["status"] == "missing_disclosure"
    assert len(result["trace"]) == 12
