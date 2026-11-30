
import unittest

from agents.supervisor_agent import (
    supervisor_agent
)

from agents.validation_agent import (
    validation_agent
)


class TestAdvancedRules(unittest.TestCase):

    def test_initial_monitoring(self):

        result = supervisor_agent({
            "investigation_attempt": 0,
            "monitoring_round": 0,
            "max_attempts": 2
        })

        self.assertEqual(
            result["next_action"],
            "monitor"
        )


    def test_analysis_route(self):

        result = supervisor_agent({
            "investigation_attempt": 0,
            "monitoring_round": 1,
            "max_attempts": 2
        })

        self.assertEqual(
            result["next_action"],
            "analyze"
        )


    def test_escalation(self):

        result = supervisor_agent({
            "investigation_attempt": 2,
            "max_attempts": 2,
            "validation_passed": False
        })

        self.assertEqual(
            result["next_action"],
            "escalate"
        )


    def test_validated_report(self):

        result = supervisor_agent({
            "investigation_attempt": 2,
            "max_attempts": 2,
            "validation_passed": True
        })

        self.assertEqual(
            result["next_action"],
            "report"
        )


    def test_unknown_evidence(self):

        result = validation_agent({
            "evidence": [
                {
                    "evidence_id": "LOG-1",
                    "source": "log",
                    "description": "HTTP 503"
                }
            ],

            "structured_rca": {
                "probable_root_cause":
                    "Possible backend failure",

                "evidence_ids": ["LOG-99"],

                "confidence": 0.8,

                "diagnostic_steps": [
                    "Inspect backend health"
                ]
            }
        })

        self.assertFalse(
            result["validation_passed"]
        )


if __name__ == "__main__":

    unittest.main()
