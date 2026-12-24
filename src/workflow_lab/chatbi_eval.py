"""Score a single synthetic row; do not persist inputs or infer model health."""

from workflow_lab.chatbi_protocol import STANDARD, Data


def evaluate(http: int, reply: Data, expected: Data) -> dict[str, bool]:
    results = reply["results"]
    served = http == 200 and reply["statusCode"] == 203 and bool(results)
    item = results[0] if served and len(results) == 1 else {}
    actual = STANDARD.fullmatch(item.get("standardQuestion", ""))
    label = STANDARD.fullmatch(expected["standardQuestion"])
    return {
        "service_success": served,
        "model_success": reply["modelStatus"] == "succeeded",
        "fields_match": all(
            item.get(k) == expected[k] for k in ("scenario", "attributes")
        ),
        "semantic_match": bool(actual and label and actual.groups() == label.groups()),
    }
