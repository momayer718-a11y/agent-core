from collections import Counter
from dataclasses import replace
from unittest import TestCase

from .study import (
    DOMAIN,
    HOT,
    Runner,
    closed,
    compile_rule,
    fit,
    proposal,
    reference,
    study,
)


class SpecializationTests(TestCase):
    def test_historical_perfection_is_not_proof(self):
        for version, expected in (("v1", 3), ("v2", 7)):

            def judge(t, v=version):
                return reference(v, t)

            examples = {t: judge(t) for t in HOT}
            proposal_mask = fit(examples)
            self.assertEqual(proposal_mask, 1)
            self.assertTrue(any(proposal(proposal_mask, t) != judge(t) for t in DOMAIN))
            verified = compile_rule(judge, examples, Counter())
            self.assertEqual(verified, expected)
            self.assertTrue(all(proposal(verified, t) == judge(t) for t in DOMAIN))

    def test_guards_and_fallback(self):
        host = Runner("verified")
        for t in HOT:
            host.decide(t, "v1", "v1")
        self.assertIsNotNone(host.program)
        for t in [
            replace(HOT[0], note="special"),
            replace(HOT[0], wet=0),
            replace(HOT[0], action="new"),
        ]:
            self.assertFalse(closed(t))
            self.assertTrue(host.decide(t, "v1", "v1"))
        self.assertEqual(host.stats["fast"], 0)
        with self.assertRaises(ValueError):
            host.decide(HOT[0], "", "v1")
        for t in HOT:
            host.decide(t, "v3", "v3")
        self.assertTrue(host.retired)
        self.assertIsNone(host.program)

    def test_accounting(self):
        result = study()
        steady = result["steady"]
        self.assertEqual(steady["historical"]["wrong"], 160)
        self.assertEqual(steady["verified"]["wrong"], 0)
        self.assertEqual(
            steady["verified"]["reference_calls"], steady["cache"]["reference_calls"]
        )
        self.assertGreater(
            result["cold"]["verified"]["reference_calls"],
            result["cold"]["all"]["reference_calls"],
        )
        self.assertEqual(result["unsupported"]["wrong"], 0)

    def test_drift_and_periodic_aliasing(self):
        result = study()
        self.assertEqual(
            [result["unannounced_drift"][i]["wrong"] for i in ("0", "8", "1")],
            [32, 7, 0],
        )
        self.assertEqual(result["periodic_blind_spot"]["wrong"], 28)
        self.assertNotIn("trips", result["periodic_blind_spot"])
