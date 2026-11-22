"""Score a silicon run on past votes and compare it with the statistical model.

Run: uv run python -m src.backtest_silicon --run backtest --personas data/processed/personas_backtest.csv
     add --turnout-weights to weight each persona by its chance of voting (src.ess)

Writes outputs/silicon_backtest.csv. Votes are labelled by their relation to the persona
model's knowledge cutoff (June 2026): contaminated, possibly contaminated, clean.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.aggregate import bootstrap_national, canton_weights, canton_yes_shares, silicon_national
from src.silicon import load_answers, load_votes
from src.statmodel import actual_national

P = Path("data/processed")


def group(date: pd.Timestamp) -> str:
    if date < pd.Timestamp("2026-06-01"):
        return "contaminated"
    if date < pd.Timestamp("2026-07-01"):
        return "possibly contaminated"
    return "clean"


def follows_party(answers: pd.DataFrame, votes: pd.DataFrame) -> pd.Series:
    """Whether each answer matches the national recommendation of the persona's party.

    The party is read from the persona file, so this also works for a run in which the
    party was hidden from the model (--no-party).

    Args:
        answers: One row per answer with columns anr, party and choice.
        votes: Votes indexed by anr with one column rec_<party> per party.

    Returns:
        One value per answer: 1.0 if it follows the recommendation, 0.0 if not, NaN if the
        party gave no yes or no recommendation (free vote, unknown, or no column).
    """
    rec = pd.Series(
        [votes.at[anr, f"rec_{party}"] if f"rec_{party}" in votes.columns else None
         for anr, party in zip(answers["anr"], answers["party"])],
        index=answers.index,
    )
    follows = (answers["choice"] == rec).astype(float)
    return follows.where(rec.isin(["yes", "no"]))


def party_minority_share(answers: pd.DataFrame, min_size: int = 20) -> pd.Series:
    """Per vote, the share of personas who vote against the majority of their own party.

    Each party with at least `min_size` personas counts once, whatever its size. It does
    not need a recommendation, so it also covers parties that left the vote free. Personas
    without a party (party "none", prompt v2) are left out.

    Args:
        answers: One row per answer with columns anr, party and choice.
        min_size: Smallest number of personas a party needs in a vote to be counted.

    Returns:
        Percent per vote, indexed by anr. 0 means every party votes as one block.
    """
    by_party = answers[answers["party"] != "none"].groupby(["anr", "party"])["choice"]
    yes = by_party.apply(lambda s: (s == "yes").mean())
    size = by_party.size()
    minority = np.minimum(yes, 1 - yes)[size >= min_size]
    return 100.0 * minority.groupby(level="anr").mean()


def party_gap(answers: pd.DataFrame, votes: pd.DataFrame, a: str = "svp", b: str = "sps",
              use_probability: bool = False) -> pd.Series:
    """Per vote, how far apart the personas of two parties vote, on votes where the two
    parties recommend opposite sides.

    The party is read from the persona file, so for a --no-party run this shows how much of
    the party difference the other persona attributes reproduce on their own.

    Args:
        answers: One row per answer with columns anr, party and choice.
        votes: Votes indexed by anr with columns rec_<a> and rec_<b>.
        a: Code of the first party.
        b: Code of the second party.
        use_probability: Average the stated probabilities (column p_yes, prompts v3 and v4)
            instead of counting yes answers. For yes or no answers both give the same gap.

    Returns:
        Percentage points per vote, indexed by anr: yes share of the party that recommends
        yes minus yes share of the party that recommends no. Votes without opposite
        recommendations are left out. 100 means both groups follow their party fully,
        0 means they vote alike, a negative value means they vote against their party.
    """
    gaps = {}
    for anr, g in answers.groupby("anr"):
        rec_a, rec_b = votes.at[anr, f"rec_{a}"], votes.at[anr, f"rec_{b}"]
        if {rec_a, rec_b} != {"yes", "no"}:
            continue
        if use_probability:
            yes_a = g.loc[g["party"] == a, "p_yes"].mean()
            yes_b = g.loc[g["party"] == b, "p_yes"].mean()
        else:
            yes_a = (g.loc[g["party"] == a, "choice"] == "yes").mean()
            yes_b = (g.loc[g["party"] == b, "choice"] == "yes").mean()
        gaps[anr] = 100.0 * (yes_a - yes_b if rec_a == "yes" else yes_b - yes_a)
    return pd.Series(gaps, dtype=float)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--personas", required=True)
    ap.add_argument("--out", default="outputs/silicon_backtest.csv")
    ap.add_argument("--turnout-weights", action="store_true",
                    help="weight each persona by its chance of voting (age band x education, ESS)")
    a = ap.parse_args()

    personas = pd.read_csv(a.personas)
    ans = load_answers(a.run, personas)
    wcol = None
    if a.turnout_weights:
        from src.ess import load_turnout_propensity

        ans = ans.merge(load_turnout_propensity()[["age_band", "education", "propensity"]],
                        on=["age_band", "education"], how="left", validate="many_to_one")
        if ans["propensity"].isna().any():
            raise ValueError("some personas have no turnout propensity (age band or education unknown)")
        wcol = "propensity"
    votes = load_votes()
    vc = pd.read_csv(P / "vote_canton.csv", dtype={"anr": str}, parse_dates=["date"])
    truth = actual_national(vc)
    stat = pd.read_csv("outputs/statmodel_forward.csv", dtype={"anr": str}).set_index("anr")
    ans["follows_party"] = follows_party(ans, votes)
    minority = party_minority_share(ans)
    gap = party_gap(ans, votes)
    gap_prob = party_gap(ans, votes, use_probability=True)

    rows = []
    canton_pairs = []
    for anr, g in ans.groupby("anr"):
        v = votes.loc[anr]
        w = canton_weights(vc, before=v["date"])
        lo, hi = bootstrap_national(g, w, weight_col=wcol)
        kt_pred = canton_yes_shares(g, weight_col=wcol)
        kt_true = vc[vc["anr"] == anr].set_index("canton")["yes_share"].reindex(kt_pred.index)
        canton_pairs.append(pd.DataFrame({"pred": kt_pred, "true": kt_true}))
        rows.append({
            "anr": anr, "date": v["date"].date(), "title": v["title_en"], "group": group(v["date"]),
            "n_answers": len(g), "share_voting": g["votes"].mean(),
            "actual": truth[anr],
            "silicon": silicon_national(g, w, weight_col=wcol), "silicon_lo": lo, "silicon_hi": hi,
            "silicon_everyone_votes": silicon_national(g, w, everyone_votes=True, weight_col=wcol),
            "statmodel": stat["pred"].get(anr), "baseline_legal_form": stat["baseline_legal_form"].get(anr),
            "silicon_canton_mae": float((kt_pred - kt_true).abs().mean()),
            "statmodel_canton_mae": stat["canton_mae"].get(anr),
            "party_following": 100.0 * g["follows_party"].mean(),
            "party_minority": minority.get(anr),
            "svp_sp_gap": gap.get(anr),
            "svp_sp_gap_prob": gap_prob.get(anr),
            "canton_r": kt_pred.corr(kt_true),
        })
    r = pd.DataFrame(rows).sort_values("date")
    r["silicon_err"] = r["silicon"] - r["actual"]
    r["statmodel_err"] = r["statmodel"] - r["actual"]
    r.to_csv(a.out, index=False)

    pd.set_option("display.width", 220)
    print(r[["anr", "date", "group", "actual", "silicon", "silicon_lo", "silicon_hi", "silicon_everyone_votes",
             "statmodel", "share_voting", "silicon_canton_mae", "statmodel_canton_mae"]].round(1).to_string(index=False))
    summary = r.groupby("group").agg(
        n=("anr", "size"),
        silicon_mae=("silicon_err", lambda e: e.abs().mean()),
        statmodel_mae=("statmodel_err", lambda e: e.abs().mean()),
        silicon_bias=("silicon_err", "mean"),
        silicon_outcome_hit=("silicon", lambda s: ((s > 50) == (r.loc[s.index, "actual"] > 50)).mean()),
        statmodel_outcome_hit=("statmodel", lambda s: ((s > 50) == (r.loc[s.index, "actual"] > 50)).mean()),
    )
    print(summary.round(2).to_string())
    print("Small samples. Contaminated votes are not evidence of predictive skill.")

    followed = ans["follows_party"].dropna()
    pairs = pd.concat(canton_pairs)
    print("\nDiagnostics, all votes pooled (these use thousands of answers, unlike the error above)")
    print(f"  answers that follow their party's recommendation: {100 * followed.mean():.1f}% of {len(followed)}")
    print(f"  personas against their own party's majority (mean over vote and party): {minority.mean():.1f}%")
    print(f"  SVP minus SP personas, in the direction of their recommendations (mean over {len(gap)} votes "
          f"with opposite recommendations): {gap.mean():.1f} points")
    print(f"  same gap in average stated probability (equal to the above for yes or no answers): "
          f"{gap_prob.mean():.1f} points")
    print(f"  canton pattern, correlation within a vote (mean over {len(r)} votes): {r['canton_r'].mean():.2f}")
    print(f"  canton pattern, correlation over all {len(pairs)} canton results: {pairs['pred'].corr(pairs['true']):.2f}")
    print(r[["anr", "group", "party_following", "party_minority", "svp_sp_gap", "svp_sp_gap_prob", "canton_r"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
