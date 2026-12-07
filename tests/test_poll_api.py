"""Tests for the class poll backend: validation, the under-5 rule, reset and what is stored."""
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from api import server as poll

PROPOSALS = ("ahv_vat", "fireworks")
KEY = "test-presenter-key"


@pytest.fixture
def api(tmp_path):
    web_data = tmp_path / "web_data"
    web_data.mkdir()
    (web_data / "proposals.json").write_text(json.dumps({"proposals": [{"id": p} for p in PROPOSALS]}))
    data_file = tmp_path / "api_data" / "poll.json"
    srv = poll.make_server("127.0.0.1", 0, data_file, web_data, KEY)
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{srv.server_port}/api/poll"
    yield base, srv, data_file, web_data
    srv.shutdown()
    srv.server_close()


def call(url, body=None, headers=None, method=None):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    hdrs = {"Content-Type": "application/json"} if data is not None else {}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def answer(age="18-29", region="german", leaning="left", ahv="yes", fw="no"):
    return {"age": age, "region": region, "leaning": leaning, "votes": {"ahv_vat": ahv, "fireworks": fw}}


def test_valid_answer_is_counted(api):
    base, *_ = api
    status, body = call(f"{base}/answer", answer())
    assert status == 201 and body["ok"] is True
    assert call(f"{base}/summary") == (200, {"count": 1})


@pytest.mark.parametrize("bad", [
    {**answer(), "age": "16-17"},
    {**answer(), "region": "Zurich"},
    {**answer(), "leaning": ["left"]},
    {**answer(), "votes": {"ahv_vat": "yes"}},                                    # a proposal missing
    {**answer(), "votes": {"ahv_vat": "yes", "fireworks": "maybe"}},
    {**answer(), "votes": {"ahv_vat": True, "fireworks": "no"}},
    {**answer(), "votes": {"ahv_vat": "yes", "fireworks": "no", "other": "yes"}},
    {**answer(), "name": "Anna"},                                                 # extra field
    [answer()],
])
def test_invalid_answers_are_rejected_and_not_counted(api, bad):
    base, *_ = api
    status, _ = call(f"{base}/answer", bad)
    assert status == 400
    assert call(f"{base}/summary") == (200, {"count": 0})


def test_body_type_and_size_are_checked(api):
    base, *_ = api
    assert call(f"{base}/answer", b"not json")[0] == 400
    assert call(f"{base}/answer", json.dumps(answer()).encode(), {"Content-Type": "text/plain"})[0] == 415
    big = json.dumps({**answer(), "pad": "x" * poll.MAX_BODY}).encode()
    assert call(f"{base}/answer", big)[0] == 413
    assert call(f"{base}/answer", method="GET")[0] == 405
    assert call(f"{base}/summary") == (200, {"count": 0})


def test_summary_holds_only_the_count_below_five(api):
    base, *_ = api
    for _ in range(poll.MIN_COUNT - 1):
        call(f"{base}/answer", answer())
    status, body = call(f"{base}/summary")
    assert status == 200 and body == {"count": poll.MIN_COUNT - 1}
    call(f"{base}/answer", answer(fw="yes"))
    _, body = call(f"{base}/summary")
    assert body["count"] == poll.MIN_COUNT
    assert body["proposals"]["ahv_vat"] == {"yes": 5, "no": 0, "predicted_yes": None}
    assert body["proposals"]["fireworks"] == {"yes": 1, "no": 4, "predicted_yes": None}
    assert body["prediction"] == "missing"
    assert "cells" not in json.dumps(body)  # no breakdown by group ever leaves the server


def test_prediction_is_weighted_by_cell_counts_and_needs_a_complete_table(api):
    base, _, _, web_data = api
    table = {c: 0.0 for c in poll.CELLS}
    table["18-29|german|left"] = 80.0
    table["65+|abroad|none"] = 20.0
    lookup = web_data / "class_lookup.json"
    lookup.write_text(json.dumps({"proposals": {"ahv_vat": table, "fireworks": table}}))
    for _ in range(3):
        call(f"{base}/answer", answer())
    for _ in range(2):
        call(f"{base}/answer", answer(age="65+", region="abroad", leaning="none"))
    _, body = call(f"{base}/summary")
    assert body["prediction"] == "ok"
    assert body["proposals"]["ahv_vat"]["predicted_yes"] == round((3 * 80 + 2 * 20) / 5)

    gap = dict(table)
    del gap["30-44|italian|right"]
    lookup.write_text(json.dumps({"proposals": {"ahv_vat": table, "fireworks": gap}}))
    _, body = call(f"{base}/summary")
    assert body["prediction"] == "incomplete"
    assert body["proposals"]["ahv_vat"]["predicted_yes"] == 56
    assert body["proposals"]["fireworks"]["predicted_yes"] is None

    lookup.write_text(json.dumps({"proposals": {"ahv_vat": {**table, "18-29|german|left": 101}}}))
    _, body = call(f"{base}/summary")
    assert body["proposals"]["ahv_vat"]["predicted_yes"] is None


def test_file_holds_aggregates_only_and_survives_a_restart(api):
    base, srv, data_file, web_data = api
    for _ in range(2):
        call(f"{base}/answer", answer())
    call(f"{base}/answer", answer(age="30-44", ahv="no"))
    stored = json.loads(data_file.read_text())
    assert set(stored) == {"round", "cells", "votes"}
    assert stored["cells"] == {"18-29|german|left": 2, "30-44|german|left": 1}
    assert stored["votes"]["ahv_vat"] == {"yes": 2, "no": 1}
    again = poll.PollStore(data_file, PROPOSALS)
    assert again.state == srv.store.state


def test_reset_needs_the_presenter_key_and_deletes_everything(api):
    base, srv, data_file, _ = api
    for _ in range(6):
        call(f"{base}/answer", answer())
    old_round = call(f"{base}/health")[1]["round"]
    assert call(f"{base}/reset", b"")[0] == 403
    assert call(f"{base}/reset", b"", {"X-Presenter-Key": "wrong"})[0] == 403
    assert call(f"{base}/reset?key={KEY}", b"")[0] == 403  # a key in the URL is not accepted
    assert call(f"{base}/summary")[1]["count"] == 6
    assert call(f"{base}/reset", b"", {"X-Presenter-Key": KEY}) == (200, {"ok": True, "count": 0})
    assert call(f"{base}/summary") == (200, {"count": 0})
    assert not data_file.exists()
    assert call(f"{base}/health")[1]["round"] != old_round


def test_reset_is_off_without_a_presenter_key(api):
    base, srv, *_ = api
    srv.presenter_key = ""
    assert call(f"{base}/reset", b"", {"X-Presenter-Key": ""})[0] == 503


def test_poll_can_ask_a_subset_of_the_proposals(tmp_path):
    web_data = tmp_path / "web_data"
    web_data.mkdir()
    (web_data / "proposals.json").write_text(json.dumps({"proposals": [{"id": p} for p in ("ahv_vat", "fireworks", "war_materiel")]}))
    assert poll.proposal_ids(web_data) == ("ahv_vat", "fireworks", "war_materiel")
    (web_data / "poll_proposals.json").write_text(json.dumps({"proposals": ["war_materiel", "fireworks"]}))
    assert poll.proposal_ids(web_data) == ("fireworks", "war_materiel")   # order of proposals.json
    cell, votes = poll.parse_answer(json.dumps({"age": "18-29", "region": "german", "leaning": "left",
                                                "votes": {"fireworks": "yes", "war_materiel": "no"}}).encode(),
                                    poll.proposal_ids(web_data))
    assert votes == {"fireworks": "yes", "war_materiel": "no"}
    for bad in ({"proposals": []}, {"proposals": ["unknown"]}, {}):
        (web_data / "poll_proposals.json").write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            poll.proposal_ids(web_data)


def test_the_committed_poll_asks_only_the_fireworks_initiative():
    assert poll.proposal_ids(Path("web/data")) == ("fireworks",)
