from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework import status

from ...message.models import Message
from ...participant.models import Participant
from ...session.models import Session, SessionStep
from ...step.models import Step
from ...agent.models import Agent as AgentModel
from ...message.serializers import MessageListSerializer
from ...setting.models import Setting
from ...utils import Constants
from ...utils.Agent import (
    ExerciseStateResponse,
    _OFFERS_TO_END,
    _OFFERS_TO_MOVE_ON,
    _reply_offers_to_end_the_exercise,
    _reply_offers_to_move_on,
    get_response,
)
from ...utils.prompt_debug import reply_style_report
from ...utils.reply_style import (
    normalise_reply,
    reply_ends_mid_sentence,
    reply_leave_reason,
    reply_leaves_the_step,
)
from ...utils.step_script import next_instruction
from ...utils.turn_hint import LAST_STEP_HINT, NOT_THE_LAST_STEP_HINT, ON_STEP_FALLBACK
from ..TestCase import TestCase
from ..utils.BaseTest import BaseTest
from ..utils.manager import General


class ReplyStyleTests(SimpleTestCase):
    def test_dashes_spaces_and_american_spellings_are_rewritten(self):
        text = (
            "You have strategies in place\u2014like planning\u2014and you've recognized it. "
            "A calm\u2003behavior helps."
        )
        cleaned = normalise_reply(text)
        self.assertNotIn("\u2014", cleaned)
        self.assertNotIn("\u2003", cleaned)
        self.assertIn("recognised", cleaned)
        self.assertIn("behaviour", cleaned)
        self.assertIn(" - ", cleaned)
        self.assertIsNone(normalise_reply(None))

    def test_mid_sentence_replies_are_detected(self):
        self.assertTrue(reply_ends_mid_sentence("Thanks for sharing. The thought of"))
        self.assertTrue(reply_ends_mid_sentence("We've just walked through the "))
        self.assertFalse(reply_ends_mid_sentence("What do you notice?"))
        self.assertFalse(reply_ends_mid_sentence("You named the worry."))
        self.assertFalse(reply_ends_mid_sentence("Well done!"))
        self.assertFalse(reply_ends_mid_sentence("You said 'I'll mess up'."))
        self.assertFalse(reply_ends_mid_sentence(""))
        self.assertFalse(reply_ends_mid_sentence(None))

    def test_starting_another_exercise_leaves_the_step(self):
        instructions = "Ask the user what they're worried about."
        self.assertTrue(
            reply_leaves_the_step(
                "Let's start with a short exercise to help you observe your thoughts. Are you ready to begin?",
                instructions,
            )
        )
        self.assertTrue(
            reply_leaves_the_step(
                "This exercise will guide you to notice your thoughts without judgment.",
                instructions,
            )
        )
        self.assertFalse(
            reply_leaves_the_step(
                "What are you worried about?",
                instructions,
            )
        )

    def test_a_step_that_starts_an_activity_may_say_so(self):
        instructions = "Let's start with a short exercise: ask them to notice one breath."
        self.assertFalse(
            reply_leaves_the_step(
                "Let's start with a short exercise. Notice one breath.",
                instructions,
            )
        )

    def test_reframing_offer_leaves_the_worry_step(self):
        instructions = (
            "Name the Worry\n"
            "Ask the user what they're worried about. "
            "Ask them if they're spending much time actively worrying about it. "
            "Ask them about specific behaviours that they do while worrying."
        )
        reply = (
            "Team meetings and client presentations can definitely be high-stakes situations. "
            'To help you build confidence, we\'ll work on a technique called "reframing." '
            "It's about shifting your perspective on challenging situations. "
            "Are you ready to give it a try?"
        )
        self.assertTrue(reply_leaves_the_step(reply, instructions))
        curly = reply.replace('"reframing."', "\u201creframing.\u201d")
        self.assertTrue(reply_leaves_the_step(curly, instructions))

    def test_step_one_can_still_summarise_and_close(self):
        instructions = (
            "Name the Worry\n"
            "Ask the user what they're worried about. "
            "Ask them if they're spending much time actively worrying about it. "
            "Ask the user to use less judgmental and more factual language. "
            "Summarise the user's worry and ask them if you've got it right."
        )
        self.assertFalse(
            reply_leaves_the_step(
                "Let's try that in more factual words. What happened in the meeting?",
                instructions,
            )
        )
        summary = (
            "You're worried about freezing in team meetings and client presentations, "
            "and you rehearse what you'll say. Have I got that right?"
        )
        self.assertFalse(reply_leaves_the_step(summary, instructions))
        self.assertFalse(
            reply_leaves_the_step(
                "Are you ready for the next step?",
                instructions,
            )
        )
        factual = (
            "Put more factually, you have a presentation on Thursday and you keep "
            "rewriting the opening. Have I got that right?"
        )
        self.assertFalse(reply_leaves_the_step(factual, instructions))

    def test_the_next_worry_question_stays_on_the_step(self):
        instructions = (
            "Ask the user what they're worried about. "
            "Ask them if they're spending much time actively worrying about it."
        )
        self.assertFalse(
            reply_leaves_the_step(
                "Team meetings can be high-stakes. How much time are you spending worrying about them?",
                instructions,
            )
        )

    def test_a_start_line_in_the_step_does_not_allow_reframing(self):
        instructions = "Let's start by asking what they are worried about."
        self.assertTrue(
            reply_leaves_the_step(
                'We\'ll work on a technique called "reframing." Are you ready to give it a try?',
                instructions,
            )
        )

    def test_reframe_step_may_use_that_word(self):
        instructions = (
            "Reframe the thought\n"
            "Ask them to rewrite it in a more factual, less judgmental way."
        )
        self.assertFalse(
            reply_leaves_the_step(
                "Reframe that thought so it is more factual. What would you say instead?",
                instructions,
            )
        )

    def test_a_technique_the_step_names_may_be_used(self):
        instructions = (
            'Explain the technique called "alternative action" and ask what they would do instead.'
        )
        self.assertFalse(
            reply_leaves_the_step(
                'This step uses a technique called "alternative action." '
                "What would you do instead of worrying?",
                instructions,
            )
        )

    def test_a_grounding_offer_leaves_the_worry_step(self):
        instructions = (
            "Name the Worry\n"
            "Ask the user what they're worried about. "
            "Ask them if they're spending much time actively worrying about it."
        )
        self.assertTrue(
            reply_leaves_the_step(
                "A grounding technique can help you regain control. "
                "Would you like me to guide you through it?",
                instructions,
            )
        )
        self.assertTrue(
            reply_leaves_the_step(
                "We could try a breathing practice when the urge to worry shows up.",
                instructions,
            )
        )
        self.assertFalse(
            reply_leaves_the_step(
                "How much time are you spending worrying about that meeting?",
                instructions,
            )
        )

    def test_a_step_that_names_grounding_may_offer_it(self):
        instructions = "Guide them through a grounding exercise, then ask what they noticed."
        self.assertFalse(
            reply_leaves_the_step(
                "Let's try a short grounding exercise. What do you notice in your feet?",
                instructions,
            )
        )

    def test_an_offer_must_be_named_in_the_step_instructions(self):
        ask = (
            "Ask what they are worried about. "
            "Ask how much time it takes. "
            "Ask what they do while it is happening."
        )
        self.assertTrue(
            reply_leaves_the_step(
                "Would you like to work through some strategies together?",
                ask,
            )
        )
        self.assertTrue(
            reply_leaves_the_step(
                "Would you like to start with some mindfulness exercises?",
                ask,
            )
        )
        self.assertFalse(
            reply_leaves_the_step(
                "How much time does this take?",
                ask,
            )
        )
        schedule = "Help them schedule a specific time to work on the plan."
        self.assertFalse(
            reply_leaves_the_step(
                "Would you like to work through a schedule for when you will do this?",
                schedule,
            )
        )

    def test_instructions_are_followed_in_the_order_they_are_written(self):
        instructions = (
            "Ask what the worry is. "
            "Ask how much time it takes. "
            "Ask what they do while it is happening."
        )
        self.assertIn("worry", next_instruction(instructions, []))
        nxt = next_instruction(
            instructions,
            ["What is the worry that has been on your mind?"],
        )
        self.assertIn("time", nxt)

    def test_next_instruction_skips_conditionals_prohibitions_and_writing_rules(self):
        instructions = (
            "If the user goes quiet, ask what happened today. "
            "When they seem ready, summarise what they said. "
            "Should the user want more detail, offer another example. "
            "Ask what they notice when asked about the worry. "
            "Do not ask them to move on yet. "
            "Don't ask them if they are ready. "
            "Don\u2019t ask them to start another exercise. "
            "Your next message must be a question only. "
            "Offer suggested responses that are short and clear. "
            "Be warm and ask one clear question. "
            "Ask what the worry is about today. "
            "Help them schedule a specific time to work on the plan."
        )
        self.assertEqual(
            next_instruction(instructions, []),
            "Ask what the worry is about today.",
        )
        self.assertEqual(
            next_instruction(
                instructions,
                ["What is the worry that has been on your mind today?"],
            ),
            "Help them schedule a specific time to work on the plan.",
        )

    def test_into_practice_is_not_an_extra_technique(self):
        instructions = "Summarise their strategy and ask if they are ready to try it."
        self.assertFalse(
            reply_leaves_the_step(
                "Your strategy is to check the facts once, then return to the task. "
                "Are you ready to put this strategy into practice?",
                instructions,
            )
        )

    def test_an_unnamed_called_technique_leaves_the_step(self):
        self.assertTrue(
            reply_leaves_the_step(
                'There is a method called "thought defusion" we can use.',
                "Ask what they are worried about.",
            )
        )

    def test_another_exercise_in_the_step_does_not_allow_a_different_opening(self):
        instructions = "An alternative action could be another exercise in the app."
        self.assertFalse(
            reply_leaves_the_step(
                "You could use another exercise in the app when you are at your desk.",
                instructions,
            )
        )
        self.assertTrue(
            reply_leaves_the_step(
                "This exercise will guide you to notice your thoughts without judgment.",
                instructions,
            )
        )

    def test_off_script_hold_replaces_the_text_and_keeps_the_goal(self):
        from ...utils.Agent import _hold_on_step

        class Reply:
            text = 'We\'ll work on a technique called "reframing." Are you ready to give it a try?'
            suggested_responses = ["Yes", "Not yet"]
            question_kind = "readiness"
            asks_readiness = True
            step_goal_met = True
            is_step_complete = True

        reply = Reply()
        _hold_on_step(reply)
        self.assertEqual(reply.text, ON_STEP_FALLBACK)
        self.assertNotIn("refram", reply.text.lower())
        self.assertEqual(reply.suggested_responses, [])
        self.assertEqual(reply.question_kind, "readiness")
        self.assertTrue(reply.asks_readiness)
        self.assertTrue(reply.step_goal_met)
        self.assertTrue(reply.is_step_complete)

    def test_breathing_the_step_does_not_name_is_flagged_including_an_echo(self):
        instructions = (
            "Gently challenge the alternative action to make sure it is workable. "
            "Bring up the settings they described. "
            "Ask if the alternative can be used in those situations. "
            "Ask what they will do if they cannot use it. "
            "Summarise their decisions."
        )
        suggested = "Try a breathing exercise when you cannot use that action at your desk."
        echoed = "You'll focus on your breathing."
        self.assertTrue(reply_leaves_the_step(suggested, instructions))
        self.assertEqual(
            reply_leave_reason(suggested, instructions),
            {"rule": "offered_activity", "match": "breathing"},
        )
        self.assertTrue(reply_leaves_the_step(echoed, instructions))
        self.assertEqual(
            reply_leave_reason(echoed, instructions),
            {"rule": "offered_activity", "match": "breathing"},
        )

    def test_a_technique_the_user_named_can_be_discussed(self):
        instructions = (
            "Gently challenge the alternative action to make sure it is workable. "
            "Bring up the settings they described. "
            "Ask if the alternative can be used in those situations. "
            "Ask what they will do if they cannot use it. "
            "Summarise their decisions."
        )
        reply = (
            "Let's think about whether your breathing exercises would work with friends. "
            "What might get in the way?"
        )
        messages = [
            {"role": "user", "text": "I'll use my breathing exercises"},
            {"role": "assistant", "text": "We could try grounding as well."},
        ]
        self.assertFalse(reply_leaves_the_step(reply, instructions, messages))
        self.assertIsNone(reply_leave_reason(reply, instructions, messages))

    def test_breathing_the_user_did_not_name_is_still_flagged(self):
        instructions = (
            "Gently challenge the alternative action to make sure it is workable."
        )
        reply = "Try a breathing exercise when you cannot use that action at your desk."
        messages = [{"role": "user", "text": "I'll take a short walk instead."}]
        self.assertEqual(
            reply_leave_reason(reply, instructions, messages),
            {"rule": "offered_activity", "match": "breathing"},
        )

    def test_meditation_does_not_allow_a_grounding_offer(self):
        instructions = "Ask what they will do if they cannot use that action."
        reply = "A grounding technique can help when you cannot use that action."
        messages = [{"role": "user", "text": "meditation"}]
        self.assertEqual(
            reply_leave_reason(reply, instructions, messages),
            {"rule": "offered_activity", "match": "grounding"},
        )

    def test_a_word_only_toni_used_is_not_allowed(self):
        instructions = "Ask what they will do if they cannot use that action."
        reply = "Try a breathing exercise when you cannot use that action at your desk."
        messages = [
            {"role": "assistant", "text": "Breathing can help at your desk."},
            {"role": "user", "text": "I'll stick with the action I named."},
        ]
        self.assertEqual(
            reply_leave_reason(reply, instructions, messages),
            {"rule": "offered_activity", "match": "breathing"},
        )

    def test_banned_openings_are_removed(self):
        self.assertEqual(
            normalise_reply("Thanks for sharing. What is the worry?"),
            "What is the worry?",
        )
        self.assertEqual(
            normalise_reply(
                "Thanks for sharing. It sounds like meetings are hard. What happens next?"
            ),
            "It sounds like meetings are hard. What happens next?",
        )
        self.assertEqual(
            normalise_reply("Thank you for sharing that. Name one worry."),
            "Name one worry.",
        )
        self.assertEqual(normalise_reply("Thanks for sharing."), "Thanks for sharing.")
        self.assertEqual(
            normalise_reply("You said it sounds like a lot. What is one part of it?"),
            "You said it sounds like a lot. What is one part of it?",
        )
        self.assertEqual(
            normalise_reply("Have I captured that accurately, indeed?"),
            "Have I captured that accurately, indeed?",
        )

    def test_a_summary_after_a_banned_opener_is_kept(self):
        raw = (
            "It sounds like you are worried about losing your job because of layoffs, "
            "which makes it hard to switch off at night. "
            "Have I captured that accurately, indeed?"
        )
        cleaned = normalise_reply(raw)
        self.assertIn("worried about losing your job", cleaned)
        self.assertIn("Have I captured that accurately, indeed?", cleaned)
        self.assertFalse(cleaned.lower().startswith("it sounds like"))
        self.assertEqual(
            reply_style_report(raw, cleaned)["rules"],
            ["opening strip"],
        )

        short = (
            "It sounds like the worry is work. Have I captured that accurately, indeed?"
        )
        self.assertEqual(normalise_reply(short), short)
        self.assertEqual(
            reply_style_report(short, short),
            {"changed": False, "rules": []},
        )


class OffersToEndTests(SimpleTestCase):
    def test_finish_phrasing_matches_and_the_next_step_does_not(self):
        for text in (
            "Are you ready to finish?",
            "Are you ready to finish this exercise?",
            "Are you ready to wrap up?",
            "Are you ready to conclude?",
            "Are you ready to conclude our exercise for today?",
            "Since we have completed all the steps, are you ready to conclude?",
            "Let's wrap up this exercise.",
            "Let's wrap up the session.",
            "We're wrapping up.",
            "We can finish our session here.",
            "Shall we conclude this part?",
            "This is the final part of this exercise.",
            "This is the final stage of our exercise.",
            "Shall we stop for today?",
            "Are you ready to pause for now?",
            "For today, shall we leave it there?",
        ):
            self.assertTrue(_reply_offers_to_end_the_exercise(text), text)
        self.assertFalse(
            _reply_offers_to_end_the_exercise("Are you ready for the next step?")
        )
        self.assertFalse(
            _reply_offers_to_end_the_exercise("I will think about this for today.")
        )
        self.assertFalse(
            _reply_offers_to_end_the_exercise("What is the plan for today?")
        )
        self.assertEqual(
            _OFFERS_TO_END.pattern,
            (
                r"\bready to finish\b"
                r"|\bready to wrap up\b"
                r"|\bready to conclude\b"
                r"|\bcompleted all the steps\b"
                r"|\bwrap(?:ping)? up (?:this|the|our) (?:exercise|session)\b"
                r"|\bwrapping up\b"
                r"|\bfinish (?:this|the|our) (?:exercise|session)\b"
                r"|\bconclude (?:this|the|our)\b"
                r"|\bfinal (?:part|stage) of (?:this|the|our) exercise\b"
                r"|[^.!?\n]*\b(?:ready|shall we|should we|wrap up|finish|stop|end|leave|conclude|pause)\b"
                r"[^.!?\n]*\bfor (?:today|now)\b[^.!?\n]*\?"
                r"|[^.!?\n]*\bfor (?:today|now)\b[^.!?\n]*"
                r"\b(?:ready|shall we|should we|wrap up|finish|stop|end|leave|conclude|pause)\b"
                r"[^.!?\n]*\?"
            ),
        )


class FinishEarlyRetryTests(BaseTest):
    def endpoint(self):
        return "sessions"

    def _session(self, current):
        exercise = General.create_exercise()
        exercise.steps.all().delete()
        exercise.steps_no = 5
        exercise.save(update_fields=["steps_no", "updated_at"])
        for order in range(5):
            Step.objects.create(
                exercise=exercise,
                title=f"Step {order + 1}",
                description="Describe it",
                instructions="Ask what the worry is.",
                completion_label="Named",
                done_when="The user has named the worry.",
                order=order,
            )
        session = Session.objects.create(
            consumer=self.consumer_one,
            exercise=exercise,
            current_step_no=current,
            total_steps_no=5,
            state=Constants.SESSION_STATE_STEP_ACTIVE,
        )
        SessionStep.create(session, exercise)
        Participant.create_participants(session)
        return session

    def _ask(self, session, replies):
        user = Participant.objects.filter(session=session, consumer__isnull=False).first()
        user_message = Message.objects.create(
            session=session,
            sender=user,
            text="The worry is the deadline.",
        )
        calls = []

        class _FakeAgent:
            def __init__(self, *args, **kwargs):
                pass

            def tool(self, func=None, **kwargs):
                if func is None:
                    return lambda fn: fn
                return func

            def run_sync(self, user_prompt="", **kwargs):
                calls.append(user_prompt)
                text = replies[min(len(calls) - 1, len(replies) - 1)]
                output = ExerciseStateResponse(
                    text=text,
                    reasoning="test",
                    suggested_responses=[],
                )
                return SimpleNamespace(
                    output=output,
                    usage=lambda: SimpleNamespace(input_tokens=1, output_tokens=1),
                )

        with (
            patch("api.utils.Agent.build_pydantic_model", return_value=(object(), None)),
            patch("api.utils.Agent.Agent", _FakeAgent),
        ):
            response, _, _, _ = get_response(session, user_message)
        return calls, response

    def test_a_non_last_finish_question_retries_once_with_the_new_hint(self):
        session = self._session(2)
        calls, response = self._ask(
            session,
            [
                "Are you ready to finish this exercise?",
                "Are you ready for the next step?",
            ],
        )
        self.assertEqual(len(calls), 2)
        self.assertNotIn(NOT_THE_LAST_STEP_HINT, calls[0])
        self.assertIn(NOT_THE_LAST_STEP_HINT, calls[1])
        self.assertEqual(response.text, "Are you ready for the next step?")

    def test_the_last_step_keeps_a_finish_question(self):
        session = self._session(5)
        calls, response = self._ask(
            session,
            ["Are you ready to finish this exercise?"],
        )
        self.assertEqual(len(calls), 1)
        self.assertNotIn(NOT_THE_LAST_STEP_HINT, calls[0])
        self.assertEqual(response.text, "Are you ready to finish this exercise?")

    def test_a_next_step_question_does_not_retry(self):
        session = self._session(2)
        calls, response = self._ask(
            session,
            ["Are you ready for the next step?"],
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(response.text, "Are you ready for the next step?")

    def test_a_second_finish_question_is_sent_as_it_is(self):
        session = self._session(2)
        calls, response = self._ask(
            session,
            [
                "Are you ready to finish this exercise?",
                "Are you ready to finish this exercise?",
                "Are you ready for the next step?",
            ],
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(response.text, "Are you ready to finish this exercise?")
        self.assertNotIn(ON_STEP_FALLBACK, response.text)

    def test_last_step_move_on_retries_once_with_the_last_step_hint(self):
        session = self._session(5)
        account = session.consumer.user
        account.first_name = "Sean"
        account.save(update_fields=["first_name"])
        calls, response = self._ask(
            session,
            [
                "Are you ready to move on?",
                "Are you ready to finish the exercise?",
            ],
        )
        hint = LAST_STEP_HINT.format(name="Sean")
        self.assertEqual(len(calls), 2)
        self.assertNotIn(hint, calls[0])
        self.assertIn(hint, calls[1])
        self.assertNotIn(" his ", hint)
        self.assertIn("their decisions", hint)
        self.assertEqual(response.text, "Are you ready to finish the exercise?")

    def test_last_step_finish_question_does_not_retry(self):
        session = self._session(5)
        calls, response = self._ask(session, ["Are you ready to finish?"])
        self.assertEqual(len(calls), 1)
        self.assertNotIn("This is the last step.", calls[0])
        self.assertEqual(response.text, "Are you ready to finish?")

    def test_a_second_move_on_question_is_sent_as_it_is(self):
        session = self._session(5)
        calls, response = self._ask(
            session,
            [
                "Are you ready to move on?",
                "Are you ready to move on?",
                "Are you ready to finish?",
            ],
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(response.text, "Are you ready to move on?")
        self.assertNotIn(ON_STEP_FALLBACK, response.text)

    def test_a_hold_keeps_the_goal_and_stores_the_original_for_debug_only(self):
        session = self._session(4)
        Setting.objects.update_or_create(
            key=Constants.SETTING_KEY_CHAT_DEBUG_ENABLED,
            defaults={"value": "true"},
        )
        Setting.objects.update_or_create(
            key=Constants.SETTING_KEY_STORE_TURN_PROMPTS,
            defaults={"value": "true"},
        )
        cache.clear()
        user = Participant.objects.filter(session=session, consumer__isnull=False).first()
        user_message = Message.objects.create(
            session=session,
            sender=user,
            text="I'll focus on that action at my desk.",
        )
        original = "Try a breathing exercise when you cannot use that action at your desk."

        class _FakeAgent:
            def __init__(self, *args, **kwargs):
                pass

            def tool(self, func=None, **kwargs):
                if func is None:
                    return lambda fn: fn
                return func

            def run_sync(self, user_prompt="", **kwargs):
                output = ExerciseStateResponse(
                    text=original,
                    reasoning="The step is done.",
                    suggested_responses=["Tell me more"],
                    step_goal_met=True,
                    asks_readiness=True,
                )
                return SimpleNamespace(
                    output=output,
                    usage=lambda: SimpleNamespace(input_tokens=1, output_tokens=1),
                )

        with (
            patch("api.utils.Agent.build_pydantic_model", return_value=(object(), None)),
            patch("api.utils.Agent.Agent", _FakeAgent),
            patch(
                "api.utils.extraction.check_done_when",
                return_value={"met": True, "missing": ""},
            ) as checker,
        ):
            agent_message = AgentModel.get_response(session, user_message)

        checker.assert_called()
        agent_message.refresh_from_db()
        session.refresh_from_db()
        self.assertEqual(agent_message.text, ON_STEP_FALLBACK)
        hold = agent_message.usage["on_step_hold"]
        self.assertTrue(hold["held"])
        self.assertEqual(hold["original_text"], original)
        self.assertEqual(hold["rule"], "offered_activity")
        self.assertEqual(hold["match"], "breathing")
        self.assertTrue(agent_message.usage["step_decision"]["model"]["step_goal_met"])
        self.assertTrue(agent_message.usage["step_decision"]["check_done_when"]["met"])
        self.assertEqual(session.state, Constants.SESSION_STATE_AWAITING_READY)
        self.assertEqual(
            agent_message.suggested_responses,
            [Constants.CHIP_READY_YES, Constants.CHIP_NOT_YET],
        )
        listed = MessageListSerializer(agent_message).data
        self.assertNotIn("on_step_hold", listed["usage"])
        self.assertNotIn(original, str(listed))
        debug = TestCase._get(
            f"/messages/{agent_message.id}/debug",
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(debug.status_code, status.HTTP_200_OK, debug.json)
        self.assertEqual(debug.json["on_step_hold"], hold)
        off_script = next(
            row for row in debug.json["decisions"] if row["type"] == "off_script"
        )
        self.assertEqual(off_script["inputs"]["original_text"], original)
        self.assertEqual(off_script["inputs"]["rule"], "offered_activity")

    def test_a_held_question_still_runs_done_when_without_a_readiness_ask(self):
        from ...utils.SessionStateMachine import on_model_turn

        session = self._session(4)
        agent = Participant.objects.filter(session=session, agent__isnull=False).first()
        message = Message.objects.create(
            session=session,
            sender=agent,
            text=ON_STEP_FALLBACK,
            suggested_responses=[],
            usage={
                "on_step_hold": {
                    "held": True,
                    "original_text": "Try a breathing exercise.",
                    "rule": "offered_activity",
                    "match": "breathing",
                }
            },
        )
        response = ExerciseStateResponse(
            text=ON_STEP_FALLBACK,
            reasoning="The step is done.",
            suggested_responses=[],
            step_goal_met=True,
            asks_readiness=False,
        )
        with patch(
            "api.utils.extraction.check_done_when",
            return_value={"met": True, "missing": ""},
        ) as checker:
            on_model_turn(session, message, response)
        checker.assert_called_once()
        session.refresh_from_db()
        message.refresh_from_db()
        step = session.session_steps.get(order=3)
        self.assertIsNotNone(step.goal_met_at)
        self.assertEqual(session.state, Constants.SESSION_STATE_STEP_ACTIVE)
        self.assertEqual(message.text, ON_STEP_FALLBACK)
        self.assertEqual(message.suggested_responses or [], [])
        self.assertFalse(message.usage["step_decision"]["accepted"]["asks_readiness"])
        self.assertTrue(message.usage["step_decision"]["check_done_when"]["met"])

    def test_a_held_question_still_rejects_a_failed_done_when_check(self):
        from ...utils.SessionStateMachine import on_model_turn

        session = self._session(4)
        agent = Participant.objects.filter(session=session, agent__isnull=False).first()
        message = Message.objects.create(
            session=session,
            sender=agent,
            text=ON_STEP_FALLBACK,
            suggested_responses=[],
            usage={"on_step_hold": {"held": True, "original_text": "Try breathing.", "rule": "offered_activity", "match": "breathing"}},
        )
        response = ExerciseStateResponse(
            text=ON_STEP_FALLBACK,
            reasoning="The step is done.",
            suggested_responses=[],
            step_goal_met=True,
            asks_readiness=True,
        )
        with patch(
            "api.utils.extraction.check_done_when",
            return_value={"met": False, "missing": "the obstacles"},
        ) as checker:
            on_model_turn(session, message, response)
        checker.assert_called_once()
        session.refresh_from_db()
        message.refresh_from_db()
        self.assertIsNone(session.session_steps.get(order=3).goal_met_at)
        self.assertEqual(session.state, Constants.SESSION_STATE_STEP_ACTIVE)
        self.assertEqual(message.suggested_responses or [], [])
        self.assertFalse(message.usage["step_decision"]["accepted"]["step_goal_met"])
        self.assertEqual(
            message.usage["step_decision"]["check_done_when"]["missing"],
            "the obstacles",
        )


class OffersToMoveOnTests(SimpleTestCase):
    def test_move_on_phrasing_matches_and_finish_does_not(self):
        for text in (
            "Are you ready to move on?",
            "Are you ready to continue?",
            "Are you ready to proceed?",
            "Are you ready to progress?",
            "Are you ready for the next step?",
            "Are you ready for the next part?",
            "Are you ready for the next stage?",
            "Shall we move on to the next step?",
            "This is the next step of this exercise.",
            "This is the next part of the exercise.",
            "This is the next stage of our exercise.",
        ):
            self.assertTrue(_reply_offers_to_move_on(text), text)
        self.assertFalse(_reply_offers_to_move_on("Are you ready to finish?"))
        self.assertFalse(_reply_offers_to_move_on("Are you ready to finish this exercise?"))
        self.assertEqual(
            _OFFERS_TO_MOVE_ON.pattern,
            (
                r"\bready to (?:move on|continue|proceed|progress)\b"
                r"|\bready for the next (?:step|part|stage)\b"
                r"|\bmove on to the next\b"
                r"|\bthe next (?:step|part|stage) of (?:this|the|our) exercise\b"
            ),
        )
