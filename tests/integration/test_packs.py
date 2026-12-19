"""Needs Neo4j running with the graph loaded. It only reads."""

import json

import numpy as np
import pytest

from fraudai.db import connect_neo4j
from fraudai.evidence.pack import INPUTS, build, lock, lock_all
from fraudai.ingest.load import MOTOR
from fraudai.ranking.model import read_s2, review
from fraudai.ranking.split import read_answers
from fraudai.settings import load_settings


@pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")
def test_real_packs_are_complete_repeatable_and_hold_no_answer():
    settings = load_settings()
    with connect_neo4j() as driver, driver.session() as session:
        s2 = read_s2(session, settings)
        for kind in ("network", "no_network"):
            result = review(session, kind, s2, settings)
            again = review(session, kind, s2, settings)
            packs = lock_all(result)
            assert len(packs) == 147
            assert set(result.pushes) == set(INPUTS)  # every input has a name a reader can follow

            # The parts of each score add up to the score: the log-odds differ by one fixed amount.
            scores = result.ranked.set_index("ClaimID")["score"][result.pushes.index]
            fixed = np.log(scores / (1 - scores)) - result.pushes.sum(axis=1)
            assert np.allclose(fixed, fixed.iloc[0], atol=1e-9)

            answers = read_answers(
                settings.development_seed, kind, result.claims["ClaimID"], settings
            )
            for pack in packs:
                claim = pack.pack_id.split("/")[1]
                assert lock(pack.pack_id, build(again, claim), pack) is pack
                facts = pack.read()
                for word in ("fraud", "guilty", "gender"):
                    assert word not in pack.content.lower()
                # Only checked claims are ever named as confirmed, and never the claim itself.
                named = {c["claim"] for c in facts["signals"][0]["evidence"]["confirmed"]}
                assert claim not in named
                assert named <= set(result.checked)
                assert answers[list(named)].all()
                assert json.loads(pack.content) == facts
