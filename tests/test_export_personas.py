"""Tests for the persona explorer export, where an error would silently show a wrong answer."""
import collections
import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from src.export_web import build_explorer, has_broken_accents, proposal_ids_by_anr, repair_accents

VOCAB = collections.Counter({"où": 40, "août": 30, "für": 20, "même": 10, "à": 500})


def test_anr_mapping_follows_the_proposal_config():
    cfg = yaml.safe_load(Path("config/proposals.yaml").read_text())
    assert proposal_ids_by_anr(cfg) == {"690": "ahv_vat", "691": "fireworks",
                                        "692": "married_couples", "693": "war_materiel"}
    with pytest.raises(ValueError):
        proposal_ids_by_anr({"proposals": [{"id": "a", "swissvotes_anr": "1"}, {"id": "b", "swissvotes_anr": 1}]})


def _record(anr, pid, prob, reason="ok"):
    return {"anr": anr, "persona_id": pid, "raw": json.dumps({"reason": reason, "yes_probability": prob})}


def test_answers_land_at_their_persona_whatever_the_line_order():
    personas = pd.DataFrame({"persona_id": ["p0", "p1", "p2"], "canton": ["zh", "ge", "ti"], "age_band": "65+",
                             "sex": "female", "urban": "urban", "language_region": "German",
                             "education": "tertiary", "party": "sps", "attachment": "close", "second_party": ""})
    ids = {"690": "ahv_vat", "691": "fireworks"}
    records = [_record("691", "p2", 80, "drei"), _record("690", "p1", 10), _record("691", "p0", 35, "null"),
               _record("690", "p0", 66), _record("691", "p1", 0)]
    attributes, files, stats = build_explorer(personas, records, ids, ["ahv_vat", "fireworks"])
    assert [row[0] for row in attributes["personas"]] == ["p0", "p1", "p2"]
    assert files["fireworks"]["yes_probability"] == [35, 0, 80]
    assert files["fireworks"]["reason"] == ["null", "ok", "drei"]
    assert files["ahv_vat"]["yes_probability"] == [66, 10, None]  # p2 has no answer on ahv_vat
    assert stats["answers"] == 5 and stats["missing"] == 1

    with pytest.raises(ValueError):  # a second answer for the same persona and proposal
        build_explorer(personas, records + [_record("690", "p1", 90)], ids, ["ahv_vat", "fireworks"])
    with pytest.raises(ValueError):  # a proposal that is not in the config
        build_explorer(personas, [_record("689", "p1", 90)], ids, ["ahv_vat", "fireworks"])
    with pytest.raises(ValueError):  # a persona that is not in the persona file
        build_explorer(personas, [_record("690", "p9", 90)], ids, ["ahv_vat", "fireworks"])


def test_accent_repair_fixes_pairs_and_leaves_clean_text_alone():
    assert repair_accents("Je suis plutĂ´t pour, mĂŞme si la rente est financĂ©e par la TVA.", VOCAB) == \
        "Je suis plutôt pour, même si la rente est financée par la TVA."
    # "à" lost its no-break space: two spaces become one, a full stop stays
    assert repair_accents("attachée Ă  la neutralité, c'est déjĂ.", VOCAB) == "attachée à la neutralité, c'est déjà."
    # "Ăą" is "ù" in one code page and "â" in another: the known word decides
    assert repair_accents("en Valais oĂą la tradition", VOCAB) == "en Valais où la tradition"
    # no reading is a known word: the code page of the other pairs decides ("ĂȘ" exists only in it)
    assert repair_accents("les personnes ĂągĂ©es, mĂȘme si", VOCAB) == "les personnes âgées, même si"
    assert repair_accents("stimme ich fĂźr die Vorlage", VOCAB) == "stimme ich für die Vorlage"
    clean = "Zürich, Ärger, déjà, più, l’AVS, cœur, Genève"
    assert not has_broken_accents(clean) and repair_accents(clean, VOCAB) == clean


def test_accent_repair_leaves_doubtful_words_as_written():
    # the only reading gives "aoît", but "août" is a known word: not repaired
    assert repair_accents("les 1er ao√ģt et Nouvel An", VOCAB) == "les 1er ao√ģt et Nouvel An"
    # "Ãa" is not a pair of any code page
    assert has_broken_accents(repair_accents("mÃame si", VOCAB))
