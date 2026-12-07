"""Tests for the functions where an error would silently change a reported number."""
import numpy as np
import pandas as pd
import pytest

from src.aggregate import (bootstrap_national, canton_weights, canton_yes_shares,
                           national_from_cantons, poll_yes_share, silicon_national)
from src.personas import allocate, assign_attachment, assign_attitudes, fixed_counts, respondent_pool


def _vote_canton():
    rows = []
    for i, date in enumerate(["2020-01-01", "2021-01-01", "2022-01-01"]):
        for kt in [f"c{j:02d}" for j in range(26)]:
            valid = 300 if kt == "c00" else 100
            if date == "2022-01-01":
                valid *= 10  # must not leak into weights computed before 2022
            rows.append({"anr": str(i), "date": date, "canton": kt, "valid_votes": valid, "yes_share": 50.0})
    return pd.DataFrame(rows)


def test_canton_weights_sum_to_one_and_use_only_earlier_votes():
    w = canton_weights(_vote_canton(), before="2022-01-01", n_votes=2)
    assert w.sum() == pytest.approx(1.0)
    assert w["c00"] == pytest.approx(300 / (300 + 25 * 100))
    with pytest.raises(ValueError):
        canton_weights(_vote_canton(), before="2020-06-01", n_votes=2)


def test_national_is_weighted_sum_and_rejects_missing_cantons():
    w = pd.Series({"a": 0.75, "b": 0.25})
    assert national_from_cantons(pd.Series({"a": 40.0, "b": 80.0}), w) == pytest.approx(50.0)
    with pytest.raises(ValueError):
        national_from_cantons(pd.Series({"a": 40.0}), w)


def _answers():
    return pd.DataFrame({
        "canton": ["a", "a", "a", "a", "b", "b"],
        "votes": [True, True, False, True, True, True],
        "choice": ["yes", "no", "yes", "yes", "no", "no"],
    })


def test_yes_share_among_voters_and_everyone_votes_variant():
    voters = canton_yes_shares(_answers())
    assert voters["a"] == pytest.approx(100 * 2 / 3)
    assert voters["b"] == pytest.approx(0.0)
    everyone = canton_yes_shares(_answers(), everyone_votes=True)
    assert everyone["a"] == pytest.approx(75.0)
    w = pd.Series({"a": 0.5, "b": 0.5})
    assert silicon_national(_answers(), w) == pytest.approx(100 / 3)


def test_bootstrap_interval_contains_point_estimate():
    rng = np.random.default_rng(1)
    a = pd.DataFrame({"canton": ["a"] * 200 + ["b"] * 200, "votes": True,
                      "choice": rng.choice(["yes", "no"], 400)})
    w = pd.Series({"a": 0.6, "b": 0.4})
    lo, hi = bootstrap_national(a, w, n_boot=500, seed=1)
    assert lo < silicon_national(a, w) < hi
    assert hi - lo < 25


def test_poll_conversion():
    assert poll_yes_share(46, 51) == pytest.approx(100 * 46 / 97)
    assert poll_yes_share(50, 50) == 50.0
    with pytest.raises(ValueError):
        poll_yes_share(0, 0)


def test_allocation_respects_floor_and_total():
    w = pd.Series({"big": 0.7, "mid": 0.29, "tiny": 0.01})
    alloc = allocate(w, n=300, floor=50)
    assert alloc.sum() == 300
    assert alloc.min() >= 50
    assert alloc["big"] > alloc["mid"] > alloc["tiny"]


def test_forward_validation_never_trains_on_the_test_date(monkeypatch):
    """Every model that predicts a vote date must be fitted on strictly earlier dates only."""
    from src import statmodel

    votes, vc = statmodel.load()
    d = statmodel.design(votes, vc)
    seen = []
    real_fit = statmodel.fit

    def spy(train, cols, alpha):
        seen.append(train["date"].max())
        return real_fit(train, cols, alpha)

    monkeypatch.setattr(statmodel, "fit", spy)
    res = statmodel.forward_validation(d, vc, start=2000, alpha=1000.0, first_test="2024-01-01")
    test_days = sorted(res["date"].unique())
    assert len(seen) == len(test_days) > 0
    for train_max, day in zip(seen, test_days):
        assert train_max < day


def test_party_following_and_minority_share():
    """The 96 percent finding drives the method decision, so its counting rule is fixed here."""
    from src.backtest_silicon import follows_party, party_minority_share

    votes = pd.DataFrame({"rec_svp": ["no"], "rec_sps": ["free"]}, index=pd.Index(["1"], name="anr"))
    ans = pd.DataFrame({"anr": ["1"] * 5, "party": ["svp", "svp", "sps", "other", "svp"],
                        "choice": ["no", "yes", "yes", "no", "no"]})
    f = follows_party(ans, votes)
    assert f.tolist()[:2] == [1.0, 0.0]
    assert f.iloc[2:4].isna().all()  # free vote, and a party without a column, are not counted
    assert f.mean() == pytest.approx(2 / 3)
    m = party_minority_share(ans, min_size=3)
    assert m["1"] == pytest.approx(100 / 3)  # only svp has 3 personas: 1 of 3 against the majority


def test_party_gap_is_signed_by_the_recommendations():
    from src.backtest_silicon import party_gap

    votes = pd.DataFrame({"rec_svp": ["no", "yes"], "rec_sps": ["yes", "yes"]},
                         index=pd.Index(["1", "2"], name="anr"))
    ans = pd.DataFrame({"anr": ["1"] * 4 + ["2"] * 2, "party": ["svp", "svp", "sps", "sps", "svp", "sps"],
                        "choice": ["no", "yes", "yes", "yes", "yes", "yes"]})
    gap = party_gap(ans, votes)
    assert gap["1"] == pytest.approx(100 - 50)  # SP (recommends yes) 100 percent yes, SVP 50 percent yes
    assert "2" not in gap.index  # same recommendation: left out


def test_attachment_counts_and_second_party():
    """Fixed shares per canton; the second party is never the own party and needs agreement data."""
    assert fixed_counts(21, {"close": 0.47, "lean": 0.38, "none": 0.15}) == {"close": 10, "lean": 8, "none": 3}
    n = 1000
    personas = pd.DataFrame({"persona_id": range(n), "canton": ["a", "b"] * (n // 2), "age_band": "30-44",
                             "party": ["svp", "sps", "other", "glp"] * (n // 4)})
    strength = pd.DataFrame({"canton": ["a"] * 4 + ["b"] * 4, "party": ["svp", "sps", "fdp", "other"] * 2,
                             "strength": [30.0, 20.0, 10.0, 5.0] * 2})
    agreement = pd.DataFrame({"party": ["svp", "svp", "sps", "sps"], "other": ["fdp", "sps", "svp", "fdp"],
                              "agreement": [70.0, 0.0, 0.0, 40.0]})
    out = assign_attachment(personas, strength, agreement, seed=1)
    counts = out.groupby("canton")["attachment"].value_counts().unstack()
    assert (counts["none"] == 75).all() and (counts["lean"] == 190).all() and (counts["close"] == 235).all()
    assert (out.loc[out["attachment"] == "none", "party"] == "none").all()
    kept = out["attachment"] != "none"
    assert (out.loc[kept, "party"] == personas.loc[kept, "party"]).all()
    pd.testing.assert_frame_equal(out[["persona_id", "canton", "age_band"]], personas[["persona_id", "canton", "age_band"]])
    lean = out[out["attachment"] == "lean"]
    assert (lean.loc[lean["party"] == "svp", "second_party"] == "fdp").all()  # SP has agreement 0
    assert (lean.loc[lean["party"] == "sps", "second_party"] == "fdp").all()
    assert (lean.loc[lean["party"].isin(["other", "glp"]), "second_party"] == "").all()  # no agreement data
    assert (out.loc[out["attachment"] != "lean", "second_party"] == "").all()
    assert out.equals(assign_attachment(personas, strength, agreement, seed=1))  # reproducible


def test_prompt_v2_party_tie_and_own_recommendation():
    """The persona sees only its own party's recommendation; no party means no party line."""
    from src.silicon import own_party_rec_text, party_tie_text

    vote = pd.Series({"rec_svp": "no", "rec_gps": "free"})
    base = {"persona_id": "p1"}
    assert party_tie_text({**base, "party": "none", "attachment": "none"}) == \
        "You do not feel close to any political party."
    assert "on some issues you have also agreed with FDP" in party_tie_text(
        {**base, "party": "svp", "attachment": "lean", "second_party": "fdp"})
    assert "agreed" not in party_tie_text({**base, "party": "other", "attachment": "lean", "second_party": ""})
    assert own_party_rec_text({"party": "svp"}, vote) == "Your party (SVP) recommends No."
    assert own_party_rec_text({"party": "gps"}, vote) == "Your party (Greens) leaves the vote free."
    assert own_party_rec_text({"party": "none"}, vote) == ""
    assert own_party_rec_text({"party": "other"}, vote) == ""


def test_probability_answers_average_and_match_yes_no_answers():
    """Prompt v3: the canton share is the mean probability; 0/1 probabilities equal yes/no counting."""
    from src.silicon import parse_answer

    yes_no = _answers()
    as_prob = yes_no.assign(p_yes=(yes_no["choice"] == "yes").astype(float))
    pd.testing.assert_series_equal(canton_yes_shares(yes_no), canton_yes_shares(as_prob))
    w = pd.Series({"a": 0.5, "b": 0.5})
    assert bootstrap_national(yes_no, w, n_boot=200) == bootstrap_national(as_prob, w, n_boot=200)

    soft = pd.DataFrame({"canton": ["a", "a", "b"], "votes": True, "choice": ["no", "yes", "no"],
                         "p_yes": [0.3, 0.6, 0.1]})
    assert canton_yes_shares(soft)["a"] == pytest.approx(45.0)

    a = parse_answer('{"reason": "r", "yes_probability": 35}')
    assert a["p_yes"] == pytest.approx(0.35) and a["choice"] == "no" and a["votes"]
    assert parse_answer('{"reason": "r", "yes_probability": 50}')["choice"] == "yes"
    assert parse_answer('{"choice": "yes", "reason": "r"}')["p_yes"] == 1.0
    for bad in ['{"reason": "r", "yes_probability": 140}', '{"reason": "r"}', 'not json',
                '{"reason": "r", "yes_probability": true}']:
        with pytest.raises(ValueError):
            parse_answer(bad)


def test_respondent_pool_prefers_party_and_region_then_falls_back():
    ess = pd.DataFrame({"ess_idno": range(60), "weight": 1.0,
                        "party": ["svp"] * 30 + ["none"] * 25 + ["edu"] * 5,
                        "major_region": ["Zurich"] * 12 + ["Tessin"] * 18 + ["Zurich"] * 25 + ["Zurich"] * 5})
    pool, how = respondent_pool("svp", "Zurich", ess)
    assert how == "party and region" and len(pool) == 12
    pool, how = respondent_pool("svp", "Suisse centrale", ess)  # no SVP respondent there
    assert how == "party" and len(pool) == 30
    pool, how = respondent_pool("edu", "Zurich", ess)  # 5 EDU respondents: too few, use SVP
    assert how == "party and region via svp" and set(pool["party"]) == {"svp"}
    pool, how = respondent_pool("other", "Zurich", ess)
    assert how == "any party" and "none" not in set(pool["party"])
    personas = pd.DataFrame({"persona_id": ["a", "b"], "canton": ["zh", "ti"], "party": ["none", "svp"]})
    out = assign_attitudes(personas, ess, seed=1)
    assert out.loc[0, "ess_idno"] in set(range(30, 55))  # a no-party respondent from Zurich
    assert out.loc[1, "ess_idno"] in set(range(12, 30))  # an SVP respondent from Ticino
    assert out.equals(assign_attitudes(personas, ess, seed=1))


def test_attitude_text_uses_questionnaire_scales_and_skips_missing():
    from src.silicon import attitude_text

    text = attitude_text({"lrscale": 7.0, "euftf": float("nan"), "gincdif": 2.0, "religion": "none",
                          "rlgdgr": 0.0})
    assert "you place yourself at 7." in text
    assert "European unification" not in text
    assert "You agree that the government" in text
    assert "You do not belong to any religion" in text and "at 0 out of 10" in text
    assert attitude_text({}) == ""


def test_model_option_sets_model_and_thinking_and_price():
    """Sonnet 5.5 rejects thinking "disabled", so it must get "between_tools"; cost uses its own price."""
    from src import silicon

    cfg, texts, votes = silicon.load_config(), silicon.load_texts(), silicon.load_votes()
    persona = {"persona_id": "p1"}
    haiku = silicon.build_params(cfg, "689", texts["689"], votes.loc["689"], persona, prompt="no_persona")
    sonnet = silicon.build_params(cfg, "689", texts["689"], votes.loc["689"], persona, prompt="no_persona",
                                  model="claude-sonnet-5-5")
    assert haiku["model"] == "claude-haiku-5-5" and haiku["thinking"] == {"type": "disabled"}
    assert sonnet["model"] == "claude-sonnet-5-5" and sonnet["thinking"] == {"type": "between_tools"}
    assert sonnet["messages"] == haiku["messages"]
    with pytest.raises(ValueError):
        silicon.build_params(cfg, "689", texts["689"], votes.loc["689"], persona, model="claude-unknown")
    usage = {"input_tokens": 1_000_000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0,
             "output_tokens": 0}
    assert silicon.cost_usd(cfg, usage, batch=False, model="claude-sonnet-5-5") == pytest.approx(2.0)
    assert silicon.cost_usd(cfg, usage, batch=False) == pytest.approx(0.10)


def test_no_recs_removes_every_recommendation_and_nothing_else():
    """The post hoc check without recommendations must drop the Federal Council and Parliament
    block and the own party line, keep the rest of the v4 prompt, and leave the official prompt as is."""
    from src import silicon

    cfg, texts, votes = silicon.load_config(), silicon.load_texts(), silicon.load_votes()
    persona = {"persona_id": "p1", "sex": "female", "age_band": "45-64", "urban": "urban",
               "language_region": "German", "canton": "zh", "education": "tertiary", "party": "svp",
               "attachment": "close", "second_party": "", "lrscale": 8}

    def text(with_recs: bool) -> str:
        params = silicon.build_params(cfg, "691", texts["691"], votes.loc["691"], persona,
                                      with_recs=with_recs, prompt="v4", model="claude-sonnet-5-5")
        return "\n\n".join(b["text"] for b in params["messages"][0]["content"])

    with_recs, without = text(True), text(False)
    assert "### Official recommendations" in with_recs and "Your party (SVP) recommends No." in with_recs
    assert "### Official recommendations" not in without and "Your party (" not in without
    assert "You lean towards SVP" in without and "you place yourself at 8" in without
    removed = with_recs.replace("\n\n### Official recommendations\n" + silicon.recommendations_block(
        votes.loc["691"], with_parties=False), "").replace(" Your party (SVP) recommends No.", "")
    assert removed == without
    with pytest.raises(ValueError):
        silicon.build_params(cfg, "691", texts["691"], votes.loc["691"], persona, with_party=False, prompt="v4")


def test_baseline_run_names_keep_old_files_and_separate_new_setups():
    """A wrong name would silently reuse cached Haiku answers for another setup."""
    from src.silicon import baseline_run_name

    assert baseline_run_name(True) == "baseline_nopersona"
    assert baseline_run_name(False) == "baseline_nopersona_norecs"
    names = {baseline_run_name(True, "claude-sonnet-5-5"), baseline_run_name(False, "claude-sonnet-5-5"),
             baseline_run_name(False, "claude-sonnet-5-5", neutral_texts=True)}
    assert names == {"baseline_nopersona_sonnet", "baseline_nopersona_sonnet_norecs",
                     "baseline_nopersona_sonnet_norecs_neutral"}


def test_neutral_texts_drop_who_argues_and_keep_everything_else():
    """The post hoc neutral texts must remove every Federal Council, Parliament or committee
    attribution from the arguments of 29 November and change nothing else."""
    from src import silicon

    reviewed, neutral = silicon.load_texts(), silicon.load_texts(neutral=True)
    assert reviewed.keys() == neutral.keys()
    who = ("Federal Council", "Parliament", "committee")
    for anr in reviewed:
        if anr not in ("690", "691", "692", "693"):
            assert neutral[anr] == reviewed[anr]
            continue
        assert neutral[anr]["summary"] == reviewed[anr]["summary"]
        for side in ("arguments_for", "arguments_against"):
            changed = [i for i, (a, b) in enumerate(zip(reviewed[anr][side], neutral[anr][side])) if a != b]
            assert changed == [0]
            assert not any(w in line for line in neutral[anr][side] for w in who)
            assert neutral[anr][side][0].startswith("Supporters" if side == "arguments_for" else "Opponents")


def test_turnout_weights_change_the_share_and_equal_weights_do_not():
    a = _answers().assign(w=1.0)
    pd.testing.assert_series_equal(canton_yes_shares(a), canton_yes_shares(a, weight_col="w"))
    w = pd.Series({"a": 0.5, "b": 0.5})
    assert bootstrap_national(a, w, n_boot=200, weight_col="w") == bootstrap_national(a, w, n_boot=200)
    # canton a voters: yes (w 3), no (w 1), yes (w 1) -> 4 of 5 weighted
    a.loc[0, "w"] = 3.0
    assert canton_yes_shares(a, weight_col="w")["a"] == pytest.approx(80.0)
    assert silicon_national(a, w, weight_col="w") == pytest.approx(40.0)


def test_error_interval_is_196_times_rmse():
    from src.predict_silicon import error_half_width

    assert error_half_width(pd.Series([3.0, -4.0])) == pytest.approx(1.96 * np.sqrt(12.5))
    assert error_half_width(pd.Series([2.0, float("nan"), -2.0])) == pytest.approx(1.96 * 2.0)
    with pytest.raises(ValueError):
        error_half_width(pd.Series([], dtype=float))


def test_past_bias_shift_uses_only_earlier_dates():
    from src.statmodel import past_bias_shift
    res = pd.DataFrame({
        "date": pd.to_datetime(["2020-01-01", "2020-01-01", "2021-01-01", "2022-01-01"]),
        "pred": [50.0, 50.0, 50.0, 50.0],
        "actual": [52.0, 54.0, 40.0, 0.0],  # the last result must never reach an earlier shift
    })
    shift = past_bias_shift(res, min_past=2)
    assert list(shift[:2]) == [0.0, 0.0]  # no earlier dates, and the same date does not count
    assert shift[2] == pytest.approx(-3.0)  # mean of -2 and -4
    assert shift[3] == pytest.approx((-2 - 4 + 10) / 3)
    assert past_bias_shift(res, min_past=5).eq(0).all()


def test_coalition_flags_compare_parties_with_the_federal_council():
    from src.statmodel import COALITION_FLAGS, coalition_flags
    v = pd.DataFrame({
        "fc_pos":    ["yes", "yes", "no", "yes"],
        "rec_svp":   ["yes", "no", "no", "free"],
        "rec_sps":   ["yes", "yes", "yes", "yes"],
        "rec_fdp":   ["yes", "no", "no", "yes"],
        "rec_mitte": [None, None, "no", "no"],
        "rec_cvp":   ["yes", "yes", None, None],
    })
    f = coalition_flags(v)
    assert list(f.columns) == COALITION_FLAGS
    assert f["gov_united"].tolist() == [1.0, 0.0, 0.0, 0.0]  # row 4: Die Mitte against
    assert f["svp_against"].tolist() == [0.0, 1.0, 0.0, 0.0]  # free vote is not against
    assert f["sps_against"].tolist() == [0.0, 0.0, 1.0, 0.0]
    assert f["fdp_svp_against"].tolist() == [0.0, 1.0, 0.0, 0.0]


def test_logit_interval_stays_inside_0_100_and_contains_the_forecast():
    from src.statmodel import logit_interval
    lo, hi = logit_interval(50.0, -1.0, 1.0)
    assert lo < 50.0 < hi
    assert lo == pytest.approx(100 - hi)  # symmetric errors give a symmetric interval at 50
    lo, hi = logit_interval(95.0, -2.0, 2.0)
    assert 0.0 < lo < 95.0 < hi < 100.0
    assert hi - 95.0 < 95.0 - lo  # near the edge the interval is narrower on the edge side


def test_combined_forecast_is_the_weighted_average():
    from src.combined import W_SILICON, combine
    assert W_SILICON == 0.5
    assert combine(60.0, 40.0) == pytest.approx(50.0)
    assert combine(pd.Series([60.0, 30.0]), pd.Series([40.0, 50.0]), 0.25).tolist() == pytest.approx([45.0, 45.0])
    with pytest.raises(ValueError):
        combine(60.0, 40.0, 1.5)


def _posthoc_answers():
    """Two cantons, three voting personas each, as src.posthoc_norecs.voting_answers returns them."""
    return pd.DataFrame({
        "anr": ["690"] * 6,
        "canton": ["zh", "zh", "zh", "be", "be", "be"],
        "propensity": [1.0, 2.0, 1.0, 1.0, 1.0, 2.0],
        "p_yes": [1.0, 0.0, 0.5, 0.2, 0.4, 0.9],
        "choice": ["yes", "no", "yes", "no", "no", "yes"],
        "votes": [True] * 6,
        "sex": ["female", "male", "female", "male", "female", "male"],
    })


def test_posthoc_persona_weights_give_the_official_national_figure():
    from src.posthoc_groups import persona_weights
    a = _posthoc_answers()
    w = pd.Series({"zh": 0.7, "be": 0.3})
    pw = persona_weights(a, w)
    assert pw.sum() == pytest.approx(1.0)
    assert pw[a["canton"] == "zh"].sum() == pytest.approx(0.7)
    assert pw.iloc[1] == pytest.approx(2 * pw.iloc[0])  # double propensity, double weight
    mine = 100 * (pw * a["p_yes"]).sum()
    assert mine == pytest.approx(silicon_national(a, w, weight_col="propensity"))


def test_posthoc_group_gaps_are_a_minus_b_and_the_mean_uses_absolute_values():
    from src.posthoc_groups import GAP_PAIRS, group_gaps
    rows = []
    for anr, (f, m, lf, lm) in {"690": (60, 50, 70, 40), "691": (40, 45, 30, 50)}.items():
        for label, dim, a, b in GAP_PAIRS:
            ya, yb, la, lb = (f, m, lf, lm) if dim == "sex" else (50, 50, 50, 50)
            rows += [{"anr": anr, "dim": dim, "group": a, "silicon_yes": ya, "leewas_yes": la},
                     {"anr": anr, "dim": dim, "group": b, "silicon_yes": yb, "leewas_yes": lb}]
    gaps = group_gaps(pd.DataFrame(rows))
    sex = gaps[gaps["pair"] == "women minus men"].set_index("anr")
    assert sex.loc["690", "silicon_gap"] == pytest.approx(10)
    assert sex.loc["691", "leewas_gap"] == pytest.approx(-20)
    assert sex.loc["mean |gap|", "silicon_gap"] == pytest.approx(7.5)  # (10 + 5) / 2, not (10 - 5) / 2
    assert sex.loc["mean |gap|", "leewas_gap"] == pytest.approx(25)


def test_posthoc_theme_shares_split_by_side_at_50():
    from src.posthoc_groups import theme_shares
    reasons = pd.DataFrame({"anr": ["691"] * 4, "p": [80, 50, 20, 10],
                            "reason": ["Animals suffer.", "Pets and noise.", "Cantons already regulate it.",
                                       "Tradition matters."]})
    t = theme_shares(reasons, {"691": {"animals": r"animal|pet", "regulated": r"already|canton"}}).set_index("theme")
    assert t.loc["animals", "all"] == pytest.approx(50)
    assert t.loc["animals", "yes_side"] == pytest.approx(100)  # p = 50 counts as the yes side
    assert t.loc["animals", "no_side"] == pytest.approx(0)
    assert t.loc["regulated", "no_side"] == pytest.approx(50)


def test_posthoc_sg_voter_age_mix_groups_bands_and_drops_unknown_age():
    from src.posthoc_groups import sg_voter_age_mix
    sg = pd.DataFrame({
        "datum": ["2026-09-27"] * 5 + ["2026-06-14"],
        "altersklassen": ["18-24", "35-44", "55-64", "75+", "unbekannt", "18-24"],
        "teilgenommen": [10, 30, 40, 20, 99, 1000],
        "nicht_teilgenommen": [30, 30, 10, 0, 0, 0],
    })
    out = sg_voter_age_mix(sg, "2026-09-27").set_index("band")
    assert out.loc["18-44", "voted"] == 40  # other dates and unknown age left out
    assert out["voter_share"].sum() == pytest.approx(100)
    assert out.loc["18-44", "voter_share"] == pytest.approx(40)
    assert out.loc["18-44", "turnout"] == pytest.approx(40)  # 40 of 100
    assert out.loc["65+", "turnout"] == pytest.approx(100)
