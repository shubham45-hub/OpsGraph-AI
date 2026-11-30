
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from database.initialize import (
    initialize_database
)

from database import (
    incident_repository as repository
)


class TestIncidentDatabase(
    unittest.TestCase
):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        db_path = (
            Path(self.directory.name)
            / "test_incidents.db"
        )

        self.patcher = patch(
            "database.connection.DB_PATH",
            db_path
        )

        self.patcher.start()

        self.addCleanup(
            self.patcher.stop
        )

        initialize_database()


    def test_create_and_read(self):

        incident = repository.create_incident(
            "Payment Service",
            "ERROR: HTTP 503"
        )

        saved = repository.get_incident(
            incident["incident_id"]
        )

        self.assertEqual(
            saved["service_name"],
            "Payment Service"
        )

        self.assertEqual(
            saved["status"],
            "NEW"
        )


    def test_status_history(self):

        incident = repository.create_incident(
            "Auth Service",
            "ERROR: Authentication failed"
        )

        incident_id = incident["incident_id"]

        repository.update_status(
            incident_id,
            "INVESTIGATING",
            "Starting investigation"
        )

        history = repository.get_history(
            incident_id
        )

        self.assertEqual(
            len(history),
            2
        )

        self.assertEqual(
            history[-1]["new_status"],
            "INVESTIGATING"
        )


    def test_invalid_transition(self):

        incident = repository.create_incident(
            "Order Service",
            "ERROR: Request timeout"
        )

        with self.assertRaises(ValueError):

            repository.update_status(
                incident["incident_id"],
                "CLOSED",
                "Invalid direct closure"
            )


    def test_save_report(self):

        incident = repository.create_incident(
            "Database Service",
            "ERROR: Connection exhausted"
        )

        incident_id = incident["incident_id"]

        repository.update_status(
            incident_id,
            "INVESTIGATING",
            "Starting investigation"
        )

        repository.save_investigation(
            incident_id,
            "P2",
            "AWAITING_REVIEW",
            {"root_cause": "Pool saturation"}
        )

        reports = repository.get_investigations(
            incident_id
        )

        self.assertEqual(
            len(reports),
            1
        )

        self.assertEqual(
            reports[0]["report"]["root_cause"],
            "Pool saturation"
        )


    def test_reinvestigate_escalated_incident(self):
        incident_id = repository.create_incident(
            "Payment Service", "ERROR: Connection pool exhausted"
        )["incident_id"]
        repository.update_status(incident_id, "INVESTIGATING", "First investigation")
        first_report = {"reason": "Validation failed"}
        repository.save_investigation(incident_id, "P2", "ESCALATED", first_report)

        restarted = repository.update_status(incident_id, "INVESTIGATING", "Retry investigation")
        self.assertEqual(restarted["status"], "INVESTIGATING")
        self.assertEqual(repository.get_investigations(incident_id)[0]["report"], first_report)

        new_report = {"analysis": {"probable_root_cause": "Pool saturation"}}
        repository.save_investigation(incident_id, "P2", "AWAITING_REVIEW", new_report)

        history = repository.get_history(incident_id)
        self.assertEqual(history[-2]["old_status"], "ESCALATED")
        self.assertEqual(history[-2]["new_status"], "INVESTIGATING")
        self.assertEqual(history[-1]["new_status"], "AWAITING_REVIEW")
        self.assertEqual(len(repository.get_investigations(incident_id)), 2)


    def test_soft_delete(self):

        incident = repository.create_incident(
            "Payment Service",
            "INFO: Healthy"
        )

        incident_id = incident["incident_id"]

        for status in [
            "INVESTIGATING",
            "NO_INCIDENT",
            "CLOSED"
        ]:

            repository.update_status(
                incident_id,
                status,
                "Test transition"
            )

        repository.delete_incident(
            incident_id
        )

        self.assertIsNone(
            repository.get_incident(
                incident_id
            )
        )

        self.assertTrue(
            repository.get_audit_logs(
                incident_id
            )
        )


if __name__ == "__main__":

    unittest.main()
