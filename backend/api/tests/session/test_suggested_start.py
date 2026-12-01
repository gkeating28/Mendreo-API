from unittest import mock

from rest_framework import status

from ...session.models import Session
from ...tests.TestCase import TestCase
from ..utils.manager import Auth, General


def _chat(consumer, exercise, outcome="accepted"):
    return Session.objects.create(
        consumer=consumer,
        exercise=None,
        cached_prompt_meta={
            "exercise_offers": [
                {
                    "exercise_id": exercise.id,
                    "title": exercise.title,
                    "outcome": outcome,
                    "at_consumer_messages_no": 1,
                }
            ]
        },
    )


class SuggestedStartTests(TestCase):
    def setUp(self):
        self.consumer = Auth.create_consumer()
        self.access_token = Auth.get_access_token(self.consumer.user)
        self.exercise = General.create_exercise()

    def _start(self, **params):
        params.setdefault("exercise_id", self.exercise.id)
        return self._get(
            "/sessions/start",
            query_params_dict=params,
            access_token=self.access_token,
        )

    def _abandon_open_runs(self):
        Session.objects.filter(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
            abandoned=False,
        ).update(abandoned=True)

    @mock.patch("api.utils.AIWorkerClient._run_session_greeting", return_value=None)
    def test_accepted_offer_links_a_new_run_only(self, _greeting):
        chat = _chat(self.consumer, self.exercise)

        started = self._start(suggestion_session_id=chat.id)
        self.assertEqual(started.status_code, status.HTTP_200_OK, started.json)
        self.assertNotIn("suggested_by_session", started.json)
        run = Session.objects.get(id=started.json["id"])
        self.assertEqual(run.suggested_by_session_id, chat.id)

        resumed = self._start(suggestion_session_id=chat.id)
        self.assertEqual(resumed.status_code, status.HTTP_200_OK, resumed.json)
        self.assertEqual(resumed.json["id"], run.id)
        run.refresh_from_db()
        self.assertEqual(run.suggested_by_session_id, chat.id)

        restarted = self._start(suggestion_session_id=chat.id, restart="true")
        self.assertEqual(restarted.status_code, status.HTTP_200_OK, restarted.json)
        self.assertNotEqual(restarted.json["id"], run.id)
        fresh = Session.objects.get(id=restarted.json["id"])
        self.assertIsNone(fresh.suggested_by_session_id)
        run.refresh_from_db()
        self.assertTrue(run.abandoned)
        self.assertEqual(run.suggested_by_session_id, chat.id)

        resumed_fresh = self._start(suggestion_session_id=chat.id)
        self.assertEqual(resumed_fresh.json["id"], fresh.id)
        fresh.refresh_from_db()
        self.assertIsNone(fresh.suggested_by_session_id)

    @mock.patch("api.utils.AIWorkerClient._run_session_greeting", return_value=None)
    def test_unmatched_suggestion_is_ignored(self, _greeting):
        other = Auth.create_consumer()
        theirs = _chat(other, self.exercise)
        foreign = self._start(suggestion_session_id=theirs.pk)
        self.assertEqual(foreign.status_code, status.HTTP_200_OK, foreign.json)
        self.assertIsNone(
            Session.objects.get(id=foreign.json["id"]).suggested_by_session_id
        )

        self._abandon_open_runs()
        offered = _chat(self.consumer, self.exercise, outcome="offered")
        pending = self._start(suggestion_session_id=offered.id)
        self.assertEqual(pending.status_code, status.HTTP_200_OK, pending.json)
        self.assertIsNone(
            Session.objects.get(id=pending.json["id"]).suggested_by_session_id
        )

        self._abandon_open_runs()
        other_exercise = General.create_exercise()
        wrong = _chat(self.consumer, other_exercise)
        mismatched = self._start(suggestion_session_id=wrong.id)
        self.assertEqual(mismatched.status_code, status.HTTP_200_OK, mismatched.json)
        self.assertIsNone(
            Session.objects.get(id=mismatched.json["id"]).suggested_by_session_id
        )

        self._abandon_open_runs()
        decoy = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=True,
            abandoned=True,
            cached_prompt_meta={
                "exercise_offers": [
                    {
                        "exercise_id": self.exercise.id,
                        "title": self.exercise.title,
                        "outcome": "accepted",
                        "at_consumer_messages_no": 1,
                    }
                ]
            },
        )
        from_run = self._start(suggestion_session_id=decoy.id)
        self.assertEqual(from_run.status_code, status.HTTP_200_OK, from_run.json)
        self.assertIsNone(
            Session.objects.get(id=from_run.json["id"]).suggested_by_session_id
        )

        self._abandon_open_runs()
        garbage = self._start(suggestion_session_id="ssn_missing")
        self.assertEqual(garbage.status_code, status.HTTP_200_OK, garbage.json)
        self.assertIsNone(
            Session.objects.get(id=garbage.json["id"]).suggested_by_session_id
        )
