"""The review workflow passes things between a person and the API, and decides nothing itself."""

import json
import re

from fraudai.settings import ROOT

WORKFLOW = json.loads((ROOT / "n8n/workflows/review.json").read_text(encoding="utf-8"))
NODES = {node["name"]: node for node in WORKFLOW["nodes"]}
API = "=http://host.docker.internal:8000/runs/"


def test_it_uses_only_forms_requests_and_one_check_of_the_api_answer():
    kinds = {node["type"].removeprefix("n8n-nodes-base.") for node in NODES.values()}
    # No Code, Set or other step that could hold fraud logic.
    assert kinds == {"formTrigger", "form", "httpRequest", "if"}
    (check,) = [node for node in NODES.values() if node["type"].endswith(".if")]
    (condition,) = check["parameters"]["conditions"]["conditions"]
    assert (condition["leftValue"], condition["rightValue"]) == ("={{ $json.statusCode }}", 200)


def test_it_talks_only_to_our_api_and_only_saving_uses_the_key():
    requests = [node for node in NODES.values() if node["type"].endswith("httpRequest")]
    assert len(requests) == 2
    for node in requests:
        assert node["parameters"]["url"].startswith(API)
    saving = NODES["Save the decision"]
    assert saving["parameters"]["method"] == "POST"
    assert "/decisions/" in saving["parameters"]["url"]
    assert saving["credentials"] == {"httpHeaderAuth": {"name": "FraudAI review key"}}
    assert "credentials" not in NODES["Fetch the handler report"]


def test_the_reviewer_can_choose_only_the_three_agreed_decisions():
    fields = NODES["Decide"]["parameters"]["formFields"]["values"]
    (choice,) = [field for field in fields if field["fieldName"] == "decision"]
    options = [value["option"] for value in choice["fieldOptions"]["values"]]
    assert options == ["confirm", "dismiss", "request more information"]


def test_no_secret_or_banned_word_is_in_the_file():
    text = json.dumps(WORKFLOW).lower()
    assert not re.search(r"x-review-key|password|token", text)
    for word in ("fraudulent", "guilty", "reject"):
        assert word not in text
