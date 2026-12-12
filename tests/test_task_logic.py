from src.utils import (
    PEER_PROFILES,
    compute_round_outcome,
    contribution_from_response,
    make_block_plans,
    ordered_conditions,
    punishment_choice,
    summarize_rounds,
)


def test_all_condition_ids_are_deterministically_preserved():
    conditions = [f"condition_{idx}" for idx in range(8)]
    assert sorted(ordered_conditions(conditions, 122)) == conditions
    assert ordered_conditions(conditions, 122) == ordered_conditions(conditions, 122)


def test_block_plan_contains_factors_and_three_peers():
    profile = {
        "communication": True,
        "peer_summary_visible": False,
        "contribution_rule": "variable",
        "communication_label": "chat",
        "visibility_label": "hidden",
        "contribution_label": "graded",
    }
    plans = make_block_plans(
        condition_id="cell",
        profile=profile,
        block_idx=2,
        rounds=2,
        peer_names=["A", "B", "C"],
        seed=122,
    )
    assert len(plans) == 2
    assert all(len(plan.peer_contributions) == 3 for plan in plans)
    assert all(tuple(plan.peer_contributions) in PEER_PROFILES for plan in plans)
    assert plans[0].round_in_block == 1


def test_contribution_mappings_cover_variable_binary_and_timeout():
    variable = {"1": 0, "2": 5, "3": 10, "4": 15, "5": 20}
    binary = {"f": 0, "j": 20}
    assert contribution_from_response("4", rule="variable", variable_values=variable, binary_values=binary, default=0) == 15
    assert contribution_from_response("j", rule="binary", variable_values=variable, binary_values=binary, default=0) == 20
    assert contribution_from_response(None, rule="variable", variable_values=variable, binary_values=binary, default=0) == 0


def test_payoff_and_welfare_apply_public_share_and_punishment():
    outcome = compute_round_outcome(
        own_contribution=10,
        peer_contributions=[20, 10, 0],
        endowment=20,
        multiplier=1.6,
        punishment_target_index=2,
        punishment_units=2,
        punishment_cost=1,
        punishment_impact=3,
        available_balance=20,
    )
    assert outcome.total_contribution == 40
    assert outcome.multiplied_pool == 64
    assert outcome.pool_share == 16
    assert outcome.own_round_payoff == 24
    assert outcome.peer_round_payoffs == (16, 26, 30)
    assert outcome.group_welfare == 96


def test_punishment_choice_and_affordability():
    target, units = punishment_choice("k", "3", target_keys=["f", "j", "k"], amount_values={"1": 1, "2": 2, "3": 3})
    assert (target, units) == (2, 3)
    outcome = compute_round_outcome(
        own_contribution=0,
        peer_contributions=[0, 0, 0],
        endowment=20,
        multiplier=1.6,
        punishment_target_index=target,
        punishment_units=units,
        punishment_cost=1,
        punishment_impact=3,
        available_balance=1,
    )
    assert outcome.punishment_units == 1
    assert outcome.punishment_target_loss == 3


def test_summary_metrics():
    summary = summarize_rounds(
        [
            {"own_contribution": 10, "punishment_units": 2, "group_welfare": 100, "cumulative_balance": 44},
            {"own_contribution": 20, "punishment_units": 0, "group_welfare": 120, "cumulative_balance": 70},
        ]
    )
    assert summary == {
        "rounds": 2,
        "mean_contribution": 15.0,
        "total_punishment_units": 2,
        "mean_group_welfare": 110.0,
        "final_balance": 70.0,
    }
from pathlib import Path
import pytest
import yaml


def test_research_profile_and_mode_isolation():
    from src.utils import validate_protocol
    for path in (Path(__file__).resolve().parents[1] / 'config').glob('config*.yaml'):
        raw = yaml.safe_load(path.read_text('utf8'))
        mode = 'qa' if 'qa' in raw else 'sim' if 'sim' in raw else 'human'
        validate_protocol(raw, mode)
        with pytest.raises(ValueError):
            validate_protocol(raw, 'human' if mode != 'human' else 'sim')
        raw['task']['factor_profiles']['chat_visible_binary']['communication'] = False
        with pytest.raises(ValueError):
            validate_protocol(raw, mode)


def test_cancelled_punishment_cannot_charge_and_unknown_peer_rejected():
    kwargs = dict(own_contribution=5, peer_contributions=[20,12,4], endowment=20,
                  multiplier=1.6,punishment_units=0,punishment_cost=1,punishment_impact=3,available_balance=20)
    result = compute_round_outcome(punishment_target_index=1, **kwargs)
    assert result.punishment_target_index is None
    assert (result.multiplied_pool, result.pool_share, result.group_welfare) == (66,16,103)
    kwargs['punishment_units'] = 3
    with pytest.raises(ValueError):
        compute_round_outcome(punishment_target_index=3, **kwargs)


def test_real_seed_and_profile_cycle():
    from src.utils import subject_seed
    assert subject_seed('sim122s', 122122) == 122244
    assert subject_seed(999, 122122) == 123121
    for own in range(0,21,5):
        for peers in PEER_PROFILES:
            for units in range(4):
                out = compute_round_outcome(own_contribution=own,peer_contributions=peers,
                    endowment=20,multiplier=1.6,punishment_target_index=2,punishment_units=units,
                    punishment_cost=1,punishment_impact=3,available_balance=20)
                assert out.group_welfare == 80 - own - sum(peers) + 4 * out.pool_share - 4 * units
