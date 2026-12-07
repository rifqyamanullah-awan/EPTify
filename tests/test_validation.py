import json
from eptify.core.validation import validate_json_text


def _minimal_valid_doc():
    return {
        "schema_version": "1.0",
        "kind": "question_set",
        "title": "Test Set",
        "source": {"origin": "own"},
        "sections": [
            {
                "type": "structure_written_expression",
                "items": [
                    {
                        "id": "s1",
                        "format": "structure",
                        "stem": "The bird ____ south every winter.",
                        "choices": {"A": "fly", "B": "flies", "C": "flying", "D": "flown"},
                        "answer": "B",
                    }
                ],
            }
        ],
    }


def test_valid_minimal_document():
    res = validate_json_text(json.dumps(_minimal_valid_doc()))
    assert res.is_valid
    assert res.document is not None
    assert res.errors == []
