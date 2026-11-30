from lib.format_providers import decisions

def test_tied_or_missing_clef_answers_remain_uncertain():
    req = {"questions":{"a":{"criteria":{"other":"other", "five":"5e"}},"b":{"criteria":{"other":"other", "five":"5e"}}}}
    assert decisions(req, {"answers":{"a":{"probabilities":{"other":0.5,"five":0.5}}}}) == {"a":"uncertain","b":"uncertain"}


def test_invalid_answer_shapes_leave_individual_questions_uncertain():
    questions = {"a": {"criteria": {"other": "other", "five": "5e"}}}
    for response in (None, {"answers": None}, {"answers": {"a": []}},
                     {"answers": {"a": {"probabilities": None}}}):
        assert decisions({"questions": questions}, response) == {"a": "uncertain"}
