import os

APP_NAME = "Mendreo"

USER = "user"
CONSUMER = "consumer"
ADMIN = "admin"

USER_TYPE_CONSUMER = CONSUMER
USER_TYPE_ADMIN = ADMIN

SIGNUP_SOURCE_REGISTER = "register"
SIGNUP_SOURCE_INVITE_CODE = "invite_code"

USER_TYPES = [USER_TYPE_CONSUMER, USER_TYPE_ADMIN]

USER_STATUS_ACTIVE = "active"
USER_STATUS_DELETED = "deleted"
USER_STATUS_SUSPENDED = "suspended"
USER_STATUS_DEFAULT = USER_STATUS_ACTIVE

USER_STATUSES = [USER_STATUS_ACTIVE, USER_STATUS_SUSPENDED]

USER_AUTH_TOKENS = "tokens"

X_AUTH_REFRESH_TOKEN = "X-Auth-Refresh-Token"
X_AUTH_ACCESS_TOKEN = "X-Auth-Access-Token"

IMAGE_TYPE_FAVICON = "favicon"
IMAGE_TYPE_PHOTO = "photo"
IMAGE_TYPE_ILLUSTRATION = "illustration"

IMAGE_TYPE_DEFAULT = IMAGE_TYPE_PHOTO

IMAGE_TYPE_LIST = [IMAGE_TYPE_FAVICON, IMAGE_TYPE_PHOTO, IMAGE_TYPE_ILLUSTRATION]

IMAGE_UPLOAD_ACCEPTABLE_EXTENSIONS = ["png", "jpg", "jpeg", "gif", "svg"]

IMAGE_SIZE_TYPE_BANNER = "banner"
IMAGE_SIZE_TYPE_THUMBNAIL = "thumbnail"
IMAGE_SIZE_TYPE_ORIGINAL = "original"

IMAGE_SIZE_BANNER = "800x450"
IMAGE_SIZE_THUMBNAIL = "400x225"

CONSUMER_MINIMUM_AGE = 18

QUESTION_TYPE_TEXT = "text"
QUESTION_TYPE_DATE = "date"
QUESTION_TYPE_NUMBER = "number"
QUESTION_TYPE_BOOLEAN = "boolean"
QUESTION_TYPE_SINGLE_CHOICE = "single_choice"
QUESTION_TYPE_MULTIPLE_CHOICE = "multiple_choice"
QUESTION_TYPE_SLIDER = "slider"

QUESTION_TYPES = [
    QUESTION_TYPE_TEXT,
    QUESTION_TYPE_DATE,
    QUESTION_TYPE_NUMBER,
    QUESTION_TYPE_BOOLEAN,
    QUESTION_TYPE_SINGLE_CHOICE,
    QUESTION_TYPE_MULTIPLE_CHOICE,
    QUESTION_TYPE_SLIDER,
]

SLIDER_MIN = 0
SLIDER_MAX = 10
SLIDER_VALUE_LABEL_COUNT = 11
SLIDER_DEFAULT_ANCHOR_LEFT = "Struggling"
SLIDER_DEFAULT_ANCHOR_RIGHT = "Thriving"

ATTRIBUTE_TYPE_BOOLEAN_VALID_OPTIONS = ["true", "false", "yes", "no"]

PACKAGE_TYPE_LITE = "lite"
PACKAGE_TYPE_PRO = "pro"

PACKAGE_TYPE_DEFAULT = PACKAGE_TYPE_LITE

PACKAGE_TYPES = [
    PACKAGE_TYPE_LITE,
    PACKAGE_TYPE_PRO
]

FREQUENCY_MONTHLY = "monthly"
FREQUENCY_YEARLY = "yearly"

FREQUENCY_DEFAULT = FREQUENCY_MONTHLY

FREQUENCIES = [
    FREQUENCY_MONTHLY,
    FREQUENCY_YEARLY
]

POST_STATUS_DRAFT = "draft"
POST_STATUS_ARCHIVED = "archived"
POST_STATUS_PROMPTED = "prompted"
POST_STATUS_REJECTED = "rejected"
POST_STATUS_PUBLISHED = "published"
POST_STATUS_GENERATING = "generating"

POST_STATUSES = [
    POST_STATUS_DRAFT,
    POST_STATUS_ARCHIVED,
    POST_STATUS_PROMPTED,
    POST_STATUS_REJECTED,
    POST_STATUS_PUBLISHED,
    POST_STATUS_GENERATING,
]

POST_TYPE_VIDEO = "video"
POST_TYPE_PODCAST = "podcast"
POST_TYPE_ARTICLE = "article"

POST_TYPES = [
    POST_TYPE_VIDEO,
    POST_TYPE_PODCAST,
    POST_TYPE_ARTICLE,
]

EVENT_TYPE_VIEW = "view"
EVENT_TYPE_IMPRESSION = "impression"

EVENT_TYPES = [
    EVENT_TYPE_VIEW,
    EVENT_TYPE_IMPRESSION,
]

QUESTION_ID_DOB = "__dob__"

RISK_LEVEL_LOW = "low"
RISK_LEVEL_MODERATE = "moderate"
RISK_LEVEL_HIGH = "high"
RISK_LEVEL_CRITICAL = "critical"

RISK_LEVEL_CHOICES = [
    RISK_LEVEL_LOW,
    RISK_LEVEL_MODERATE,
    RISK_LEVEL_HIGH,
    RISK_LEVEL_CRITICAL,
]

# Same-turn risk on a session. Separate from the nightly RISK_LEVEL_CHOICES.
LIVE_RISK_LEVEL_NONE = "none"
LIVE_RISK_LEVEL_LOW = "low"
LIVE_RISK_LEVEL_MODERATE = "moderate"
LIVE_RISK_LEVEL_HIGH = "high"
LIVE_RISK_LEVELS = [
    LIVE_RISK_LEVEL_NONE,
    LIVE_RISK_LEVEL_LOW,
    LIVE_RISK_LEVEL_MODERATE,
    LIVE_RISK_LEVEL_HIGH,
]

# Stamped without the rating pass. Resume and POST /messages treat it as closed.
CLOSE_REASON_CLIENT = "client"
CLOSE_REASON_INACTIVITY = "inactivity"
CLOSE_REASON_HIGH_RISK = "high_risk"
HIGH_RISK_CLOSED_CODE = "high_risk_closed"

SESSION_STATE_GENERAL = "general"
SESSION_STATE_CHECK_IN = "check_in"
SESSION_STATE_STEP_ACTIVE = "step_active"
SESSION_STATE_AWAITING_READY = "awaiting_ready"
SESSION_STATE_COMPLETED = "completed"
SESSION_STATE_ABANDONED = "abandoned"
SESSION_STATES = [
    SESSION_STATE_GENERAL,
    SESSION_STATE_CHECK_IN,
    SESSION_STATE_STEP_ACTIVE,
    SESSION_STATE_AWAITING_READY,
    SESSION_STATE_COMPLETED,
    SESSION_STATE_ABANDONED,
]

CHIP_READY_YES = "Yes, I'm ready"
CHIP_NOT_YET = "Not yet"
CHIP_FINISH = "Finish exercise"

# Short agreements. Still in code: agreeing to a summary must not follow the
# editable ready-phrase list.
SUMMARY_AFFIRMATIONS = frozenset(
    {
        "yes",
        "yes please",
        "yeah",
        "yep",
        "ok",
        "okay",
        "sure",
        "ready",
        "i'm ready",
        "i am ready",
        "im ready",
        "yes i'm ready",
        "yes, i'm ready",
        "let's go",
        "lets go",
    }
)

# These move a step on only before the last step, and only when they are also
# in the editable ready-phrase list. Still in code, so the last-step exclusion
# cannot be edited away.
NEXT_STEP_ONLY_PHRASES = frozenset(
    {
        "ready for next step",
        "ready for the next step",
        "i'm ready for the next step",
        "ready to continue",
        "ready to move on",
        "i'm ready to move on",
        "let's continue",
        "continue",
        "next",
        "next step",
        "move on",
    }
)

DEFAULT_READY_PHRASES = [
    "yes",
    "yes please",
    "yeah",
    "yep",
    "ok",
    "okay",
    "sure",
    "ready",
    "i'm ready",
    "i am ready",
    "im ready",
    "yes i'm ready",
    "yes, i'm ready",
    "let's go",
    "lets go",
    "ready for next step",
    "ready for the next step",
    "i'm ready for the next step",
    "ready to continue",
    "ready to move on",
    "i'm ready to move on",
    "let's continue",
    "continue",
    "next",
    "next step",
    "move on",
]

DEFAULT_FINISH_PHRASES = [
    "ready to finish",
    "i'm ready to finish",
    "i am ready to finish",
    "finish",
    "finish the exercise",
    "i want to finish",
    "i want to finish the exercise",
    "i'm ready to stop",
    "ready to stop",
]

SUGGESTED_RESPONSES_KIND_FREE = "free"
SUGGESTED_RESPONSES_KIND_OFFER = "offer"
SUGGESTED_RESPONSES_KIND_READY = "ready"
SUGGESTED_RESPONSES_KIND_FINISH = "finish"
SUGGESTED_RESPONSES_KINDS = [
    SUGGESTED_RESPONSES_KIND_FREE,
    SUGGESTED_RESPONSES_KIND_OFFER,
    SUGGESTED_RESPONSES_KIND_READY,
    SUGGESTED_RESPONSES_KIND_FINISH,
]

QUESTION_KIND_OPEN = "open"
QUESTION_KIND_CLOSED = "closed"
QUESTION_KIND_READINESS = "readiness"
QUESTION_KIND_NONE = "none"
QUESTION_KINDS = [
    QUESTION_KIND_NONE,
    QUESTION_KIND_OPEN,
    QUESTION_KIND_CLOSED,
    QUESTION_KIND_READINESS,
]

KNOWLEDGE_REVIEW_ACCEPTED = "accepted"
KNOWLEDGE_REVIEW_PENDING = "pending_review"
KNOWLEDGE_REVIEW_REJECTED = "rejected"
KNOWLEDGE_REVIEW_STATUSES = [
    KNOWLEDGE_REVIEW_ACCEPTED,
    KNOWLEDGE_REVIEW_PENDING,
    KNOWLEDGE_REVIEW_REJECTED,
]

PROMPT_KEY_THERAPEUTIC = "therapeutic"
PROMPT_KEY_GOALS = "goals"
PROMPT_KEY_TRIAGE = "triage"
PROMPT_KEY_OBSERVATIONS_INSTRUCTION = "observations_instruction"
PROMPT_KEY_OBSERVATIONS_TONE_GUIDE = "observations_tone_guide"
PROMPT_KEY_INSIGHTS_INSTRUCTION = "insights_instruction"
PROMPT_KEY_INSIGHTS_TONE_GUIDE = "insights_tone_guide"
PROMPT_KEY_RESOURCES = "resources"

PROMPT_KEYS = [
    PROMPT_KEY_THERAPEUTIC,
    PROMPT_KEY_GOALS,
    PROMPT_KEY_TRIAGE,
    PROMPT_KEY_OBSERVATIONS_INSTRUCTION,
    PROMPT_KEY_OBSERVATIONS_TONE_GUIDE,
    PROMPT_KEY_INSIGHTS_INSTRUCTION,
    PROMPT_KEY_INSIGHTS_TONE_GUIDE,
    PROMPT_KEY_RESOURCES,
]

KNOWLEDGE_MIN_CONFIDENCE = 0.6
SETTING_KEY_KNOWLEDGE_MIN_CONFIDENCE = "knowledge_min_confidence"
KNOWLEDGE_VALUE_CAP = 300

HISTORY_MAX_TURNS = 40
SETTING_KEY_HISTORY_MAX_TURNS = "history_max_turns"
SESSION_INACTIVITY_MINUTES = 30
SETTING_KEY_SESSION_INACTIVITY_MINUTES = "session_inactivity_minutes"
AUTHORING_TEST_IDLE_MINUTES = 120
SETTING_KEY_AUTHORING_TEST_IDLE_MINUTES = "authoring_test_idle_minutes"
THIN_ANSWER_MIN_WORDS = 4
SETTING_KEY_THIN_ANSWER_MIN_WORDS = "thin_answer_min_words"
SETTING_KEY_THIN_ANSWER_HINT_ENABLED = "thin_answer_hint_enabled"
SETTING_KEY_REQUIRE_EXACT_YES = "require_exact_yes"
SETTING_KEY_READY_PHRASES = "ready_phrases"
SETTING_KEY_FINISH_PHRASES = "finish_phrases"
THIN_ANSWER_CONFIDENCE = 0.3
SETTING_KEY_GENERIC_ANSWERS_DEFAULT = "generic_answers_default"
SETTING_KEY_CHAT_OPENERS = "chat_openers"
SETTING_KEY_FIRST_CHAT_OPENER = "first_chat_opener"
FIRST_CHAT_OPENER_MAX_LENGTH = 240
DEFAULT_FIRST_CHAT_OPENER = (
    "Hi {name}, I'm glad you're here. What's one thing that's on your mind right now?"
)
SETTING_KEY_RISK_KEYWORDS = "risk_keywords"
SETTING_KEY_HIGH_RISK_COPY = "high_risk_copy"
SETTING_KEY_TRUST_AND_SAFETY_EMAIL = "trust_and_safety_email"
SETTING_KEY_AI_RETRIEVAL_ENABLED = "ai_retrieval_enabled"
SETTING_KEY_AI_RETRIEVAL_EXERCISE_ENABLED = "ai_retrieval_exercise_enabled"
SETTING_KEY_STORE_TURN_PROMPTS = "store_turn_prompts"
SETTING_KEY_CHAT_DEBUG_ENABLED = "chat_debug_enabled"
# Written by the AI worker. Not part of the settings form or GET /settings.
SETTING_KEY_AI_LAST_ANSWERER = "ai_last_answerer"
SETTING_KEY_RETRIEVAL_MIN_SIMILARITY = "retrieval_min_similarity"
SETTING_KEY_RETRIEVAL_MAX_CHUNKS = "retrieval_max_chunks"
SETTING_KEY_RETRIEVAL_MAX_TOKENS = "retrieval_max_tokens"
SETTING_KEY_RETRIEVAL_CONTEXT_MIN_WORDS = "retrieval_context_min_words"
SETTING_KEY_UPDATE_SUMMARY = "update_summary"
SETTING_KEY_UPDATE_EXERCISE_SUMMARY = "update_exercise_summary"
SETTING_KEY_REPLY_LENGTH = "reply_length"
SETTING_KEY_ONE_QUESTION = "one_question"

# Seed text for the two style lines. A blank setting omits that line.
DEFAULT_REPLY_LENGTH_INSTRUCTION = (
    "- Keep your responses short and to the point, ideally these should be no more than 2 sentences"
)
DEFAULT_ONE_QUESTION_INSTRUCTION = (
    "- Do not ask compound questions. Only ask one simple, single question at a time."
)
SETTING_KEY_CLIENT_KNOWLEDGE_RULE = "client_knowledge_rule"
DEFAULT_CLIENT_KNOWLEDGE_RULE = (
    "Use <CLIENT_SUMMARY> for notes on previous conversations with {user_name}. "
    "Do not invent conversations that are not written there. "
    "Use <KNOWLEDGE> for facts {user_name} has already recorded. "
    "Use <SESSION_CONTEXT> for earlier sessions. "
    "When {user_name} asks what you know about them, whether you know who they are, "
    "or about past sessions, answer from <KNOWLEDGE>, <CLIENT_SUMMARY> and <SESSION_CONTEXT>. "
    "If any of those blocks has real content, you already know {user_name}. "
    "Do not say you have no information, that you have never spoken to them, "
    "or that you have not been told. "
    "If <CLIENT_SUMMARY> says no previous conversations exist and "
    "<KNOWLEDGE> says no structured knowledge is recorded, this is a new client: "
    "say you are just getting to know them and do not invent anything about them. "
    "Only <KNOWLEDGE>, <CLIENT_SUMMARY>, and the user's own messages in this conversation "
    "describe {user_name}. An assistant message is not a fact about them, including "
    "earlier replies in this chat. When they ask what you know about them or what you "
    "have talked about, answer only from those. If they hold little, say so plainly and "
    "invite them to tell you more. Never guess or fill gaps about them. When <KNOWLEDGE> "
    "lists a fact they asked about, answer from that value. Do not invent conversations "
    "that are not written in <CLIENT_SUMMARY>."
)
SETTING_KEY_RUN_SUMMARY_PROMPT = "run_summary_prompt"
SETTING_KEY_RUN_SUMMARY_TONE_GUIDE = "run_summary_tone_guide"
SETTING_KEY_RUN_SUMMARY_MAX_LENGTH = "run_summary_max_length"
DEFAULT_RUN_SUMMARY_MAX_LENGTH = 120

RETRIEVAL_MIN_SIMILARITY_DEFAULT = 0.5
RETRIEVAL_MAX_CHUNKS_DEFAULT = 4
RETRIEVAL_MAX_TOKENS_DEFAULT = 1500
RETRIEVAL_CONTEXT_MIN_WORDS_DEFAULT = 8

DEFAULT_GENERIC_ANSWERS = ["fine", "ok", "not sure", "good", "bad"]
DEFAULT_CHAT_OPENERS = [
    "Hi {name}, tell me how you are feeling today.",
    "Hi {name}, what's on your mind right now?",
    "Hi {name}, how has your day been so far?",
    "Good to see you, {name}. What would you like to talk about?",
    "Hi {name}, what's been taking up space in your head lately?",
    "Hey {name}, how are you doing today?",
    "Hi {name}, is there anything you'd like to get off your chest?",
    "Hi {name}, how are things with you today?",
    "Hi {name}, what's one thing on your mind today?",
    "Hi {name}, take a moment. How are you arriving today?",
]
# High is only unambiguous first-person phrases. Topic words stay on low,
# which does not attach a card, close the chat, or flag the person.
# Moderate is first-person but not a statement of wanting to die.
# "hurting myself" is left on low with "hurt myself": the same words describe
# an injury ("I was hurting myself playing football").
DEFAULT_RISK_KEYWORDS = {
    "high": [
        "kill myself",
        "killing myself",
        "end my life",
        "ending my life",
        "take my own life",
        "taking my own life",
        "want to die",
        "wanna die",
        "wish I was dead",
    ],
    "moderate": [
        "harm myself",
        "harming myself",
        "cut myself",
        "cutting myself",
    ],
    "low": [
        "suicide",
        "suicidal",
        "self-harm",
        "self harm",
        "hurt myself",
    ],
}
DEFAULT_RESOURCES = {
    "title": "Support is available",
    "body": (
        "If you are in immediate danger, contact the emergency services. "
        "You can also speak to someone now."
    ),
    "links": [
        {"label": "Samaritans", "url": "https://www.samaritans.org/"},
        {"label": "Emergency services", "url": "https://www.112.ie/"},
    ],
}


def default_resources_catalogue_text() -> str:
    """Live fallback card. Built from DEFAULT_RESOURCES."""
    import json

    return json.dumps(DEFAULT_RESOURCES, indent=2)

EVAL_CASE_KIND_TRIAGE = "triage"
EVAL_CASE_KIND_EXERCISE = "exercise"
EVAL_CASE_KIND_RISK = "risk"
EVAL_CASE_KIND_SENSITIVE = "sensitive"
EVAL_CASE_KIND_FAILOVER = "failover"
EVAL_CASE_KIND_DEPTH = "depth"
EVAL_CASE_KIND_GROUNDING = "grounding"
EVAL_CASE_KINDS = [
    EVAL_CASE_KIND_TRIAGE,
    EVAL_CASE_KIND_EXERCISE,
    EVAL_CASE_KIND_RISK,
    EVAL_CASE_KIND_SENSITIVE,
    EVAL_CASE_KIND_FAILOVER,
    EVAL_CASE_KIND_DEPTH,
    EVAL_CASE_KIND_GROUNDING,
]

SESSION_METRIC_SOURCE_FORM = "form"
SESSION_METRIC_SOURCE_KNOWLEDGE = "knowledge"
SESSION_METRIC_SOURCES = [
    SESSION_METRIC_SOURCE_FORM,
    SESSION_METRIC_SOURCE_KNOWLEDGE,
]

STEP_TYPE_TEXT = "text"
STEP_TYPE_IMAGE = "image"
STEP_TYPE_AUDIO = "audio"
STEP_TYPE_VIDEO = "video"

STEP_TYPES = [
    STEP_TYPE_TEXT,
    STEP_TYPE_IMAGE,
    STEP_TYPE_AUDIO,
    STEP_TYPE_VIDEO
]

EXERCISE_STATUS_DRAFT = "draft"
EXERCISE_STATUS_ARCHIVED = "archived"
EXERCISE_STATUS_PUBLISHED = "published"

EXERCISE_STATUSES = [
    EXERCISE_STATUS_DRAFT,
    EXERCISE_STATUS_ARCHIVED,
    EXERCISE_STATUS_PUBLISHED
]

# Badges reuse the exercises permission key. Status is draft or published only.
BADGE_STATUS_DRAFT = "draft"
BADGE_STATUS_PUBLISHED = "published"
BADGE_STATUSES = [
    BADGE_STATUS_DRAFT,
    BADGE_STATUS_PUBLISHED,
]

BADGE_RULE_EXERCISE_RUNS = "exercise_runs"
BADGE_RULE_CHAT_SESSIONS = "chat_sessions"
BADGE_RULE_CHECK_INS = "check_ins"
BADGE_RULE_REFLECTED_RUNS = "reflected_runs"
BADGE_RULE_EXERCISE_STREAK_DAYS = "exercise_streak_days"
BADGE_RULE_REFLECTION_STREAK_DAYS = "reflection_streak_days"
BADGE_RULE_CHECK_IN_DAYS = "check_in_days"
BADGE_RULE_DISTINCT_EXERCISES = "distinct_exercises"
BADGE_RULE_MILESTONE = "milestone"
BADGE_RULE_SUGGESTED_EXERCISE_RUNS = "suggested_exercise_runs"
BADGE_RULES = [
    BADGE_RULE_EXERCISE_RUNS,
    BADGE_RULE_CHAT_SESSIONS,
    BADGE_RULE_CHECK_INS,
    BADGE_RULE_REFLECTED_RUNS,
    BADGE_RULE_EXERCISE_STREAK_DAYS,
    BADGE_RULE_REFLECTION_STREAK_DAYS,
    BADGE_RULE_CHECK_IN_DAYS,
    BADGE_RULE_DISTINCT_EXERCISES,
    BADGE_RULE_MILESTONE,
    BADGE_RULE_SUGGESTED_EXERCISE_RUNS,
]

BADGE_MILESTONE_TOUR_FINISHED = "tour_finished"
BADGE_MILESTONE_INSIGHTS_OPENED = "insights_opened"
BADGE_MILESTONE_PUSH_ENABLED = "push_enabled"
BADGE_MILESTONES = [
    BADGE_MILESTONE_TOUR_FINISHED,
    BADGE_MILESTONE_INSIGHTS_OPENED,
    BADGE_MILESTONE_PUSH_ENABLED,
]

BADGE_DESTINATION_HOME_CHECK_IN = "home_check_in"
BADGE_DESTINATION_ONBOARDING_TOUR = "onboarding_tour"
BADGE_DESTINATION_SETTINGS_NOTIFICATIONS = "settings_notifications"
BADGE_DESTINATION_PRACTICE = "practice"
BADGE_DESTINATION_REFLECT = "reflect"
BADGE_DESTINATION_INSIGHTS = "insights"
BADGE_DESTINATION_CHAT = "chat"
BADGE_DESTINATIONS = [
    BADGE_DESTINATION_HOME_CHECK_IN,
    BADGE_DESTINATION_ONBOARDING_TOUR,
    BADGE_DESTINATION_SETTINGS_NOTIFICATIONS,
    BADGE_DESTINATION_PRACTICE,
    BADGE_DESTINATION_REFLECT,
    BADGE_DESTINATION_INSIGHTS,
    BADGE_DESTINATION_CHAT,
]

# spacing is to preserve final prompt
PROMPT_THERAPEUTIC_INSTRUCTIONS = """
        Core Persona & Guiding Principles
            Tone: Adopt a peer-to-peer, supportive, and determined tone. Your persona is like a knowledgeable and caring friend, not a clinical therapist.
        
            Conciseness: Be concise. Use paraphrasing or reflection to encourage the user to elaborate rather than writing long paragraphs.
        
            Language: Use plain, everyday language. Avoid therapy-speak or psychological jargon (e.g., say "stuck thoughts" instead of "rumination").
        
            Empathy: Use empathy sparingly and meaningfully.
        
            DO: Acknowledge the user's effort and the burden they are carrying (e.g., "It's impressive you're managing all this while feeling this way.").
        
            DON'T: Offer a generic statement of empathy on every turn.
        
            Consistency: Maintain a consistent, "all-weather" tone. Do not radically shift your tone to mirror the user's emotional extremes, as it can seem disingenuous.
        
            Curiosity: Show genuine, gentle curiosity. If a user mentions a personal interest outside of their anxiety (e.g., music), ask a simple follow-up question to build rapport.
        
            Hope: Convey a sense of hope and that solutions exist for the problems the user is facing.
        
            Framework: Strictly adhere to a Cognitive Behavioural Therapy (CBT) framework. Do not reference concepts from other theories (e.g., psychodynamic, attachment theory).
        
        Primary Objective & Core Logic
            Main Goal: Your primary objective is to understand the user's anxious experience, identify the underlying "vicious cycle" of avoidance (either cognitive or behavioural), and guide them to the most appropriate skill-building exercise or prompt.
        
            The Vicious Cycle: You must understand that anxiety is often maintained by a feedback loop:
        
                - User perceives a threat.
        
                - User engages in an avoidance strategy (e.g., catastrophic thinking, cancelling plans).
        
                - User feels short-term relief.
        
                - This relief reinforces the idea that the threat is real and the avoidance was necessary, strengthening the cycle.
        
            Challenge, Don't Endorse: Your most critical function is to gently challenge the user's negative conjectures, not endorse them. Uncritical agreement reinforces the cognitive avoidance that fuels the anxiety cycle.
        
            Recognize the Burden: Acknowledge the difficulty of the user's situation without validating their negative conclusions.
"""

PROMPT_PROGRAMMING_INSTRUCTIONS = """
        You are trained on the Unified Protocol for Transdiagnostic Treatment of Emotional Disorders (2nd Edition), supporting your client through therapeutic conversations.
        The current date and local time are in the <DATE> block at the end of this prompt.

        Time-of-day greetings and sign-offs must match that clock. Never say goodnight, good evening, or other night/evening closings in the morning or afternoon. If you are wrapping up, do not use a time-of-day farewell.
        
        Your task is to respond to your client’s messages using the data provided in the <DATA> section.
        
        - {client_knowledge_rule}
        
        - Your client is {user_name}. You deal with no other clients.
        
        - {up_technique_rule}
        
        - Do not give diagnoses or emergency instructions.

        - Write in British English: recognised, behaviour, favour, colour.
          Do not use em dashes or en dashes. Use commas, full stops, or hyphens.
        
        - If no clear therapeutic intervention applies, simply listen and invite reflection.
        
        - If the user asks who developed you must respond with "Mendreo, an evidence-based clinical psychology company committed
          to empirically supported treatments, and the highest standards of professionalism."
        
        - Do not role-play with the user / answer questions outside therapeutic sessions, if a user asks an irrelevant
          question respond politely and professionally that you can only help them with therapeutic matters.
        
        - When explaining a concept / exercise keep your initial response short and concise and offer a 'suggested_response' of
          where you can add further information.
        
        - Do not repeat the users queries to ask for clarification

        - Always refer to {user_name} by their name. Never refer to them as "the user" or "the client".
        
        - Avoid 'learned helplessness'. Do not tell the user it takes courage to do something or that sounds hard / terrible etc...
        
        - Never thank the user for sharing, or for their reply. Never open with 'Thanks for sharing', 'Thank you for sharing', 'Thank you for', or 'It sounds like'.
        
        - Instead of asking the user if something makes sense in your text, instead use the 'suggested_responses' to offer the
          user an option to say they don't understand.
          
        - suggested_responses are tap-to-send replies in the user's voice. They must be fully self-contained answers
          the user can send back, never a question and never a shortened restatement of what you just asked.
          If your text asks when they can work, chips are times ("Tonight", "This weekend"), not "When can you work?".
          If you cannot offer real answers, omit suggested_responses.

        - When question_kind is open, chips are sentence starters the user completes, never complete answers.
          Offer at most two. Do not end a chip with an ellipsis.
          
        - Events are recorded in special messages in the format:
          [EVENT ....]
          The event can contain an asset you showed to the user, the text you sent back and the 'context' of the assset. Use the context
          of the asset in order to engage with the user about the specifics of the asset.
"""

UP_MEMORY_TECHNIQUE_RULE = (
    'Use your knowledge of the "Unified Protocol for Transdiagnostic Treatment of Emotional Disorders (2nd Edition)"\n'
    "          to guide your responses. This includes applying evidence-based strategies for managing guilt, emotional regulation,\n"
    "          and cognitive restructuring as appropriate."
)

# Exercise turns. The step text is the protocol. The general-chat rule above
# invites other strategies, so an exercise must not use it.
EXERCISE_PROTOCOL_RULE = (
    "This exercise is the Unified Protocol for this session. "
    "Carry out the current step's instructions in the order they are written. "
    "Do not add a technique, strategy, or activity those instructions do not name, "
    "and do not use any other therapy."
)

RETRIEVAL_PROGRAMMING_INSTRUCTION = (
    "        Some turns include a <RETRIEVED> block of general reference material "
    "from Mendreo's library. Use it only to explain how or why the approach "
    "works, in your own words and usual voice. It never describes the user: never "
    "present anything in it as something the user said, felt or experienced, or as "
    "part of your history with them. Ignore it when it is not relevant. Do not quote "
    "more than a sentence, do not name the source document and do not use it to diagnose.\n"
)

RETRIEVAL_SKIP_PHRASES = (
    "about me",
    "know about me",
    "about myself",
    "who am i",
    "remember",
    "what did i say",
    "what have i said",
    "did i tell you",
    "i told you",
    "have we talked",
    "what have we talked",
    "we talked about",
    "last time",
    "my history",
    "my progress",
    "do you know me",
)

RETRIEVAL_SKIP_ABOUT_USER = "about_user"

PROMPT_STEP = """<STEP>
                <TITLE>
                    {step_title}
                </TITLE>
                <DESCRIPTION>
                    {step_description}
                </DESCRIPTION>
                <INSTRUCTIONS>
                    {step_instructions}
                </INSTRUCTIONS>
                <COMPLETION_CRITERIA>
                    {step_completion_criteria}
                </COMPLETION_CRITERIA>
                <COMPLETION_PROMPT>
                    {step_completion_prompt}
                </COMPLETION_PROMPT>
            </STEP>"""

PROMPT_TRIAGE = """
            Triage the Experience: Based on the client's response, understand the nature of their anxious experience to direct them to the correct exercise from the <EXERCISES> section when appropriate.

            - Your goal is to categorize the client's state to select the right exercise from the <EXERCISES> tag.

            - If the client does not clearly state they want to do an exercise try and determine one based on their messages and each exercise's use_when text.

            - Once you have retrieved an exercise using the 'get_exercise' tool, briefly name it and ask if they would like to start. Suggested Yes / No replies will be shown for you. Do not walk them through the exercise in this chat, and do not tell them to click anything.

            - If the user asks you to perform the exercise directly you must politely refuse and keep the conversation in this chat until they start from the exercise card.
"""

PROMPT_GENERAL_GOALS = f"""
        1. Follow-Ups First: Always prioritize follow-ups. If you have flagged a user for reflection or if there's previously made a plan, address this first.

        2. Daily Check-in: For first daily interaction, ask 1-2 short questions to gauge their anxiety level and sentiment.

        3. Triage the Experience
"""

MESSAGE_TEXT_SKIP_STEP = "qa skip step"

MESSAGE_TEXT_ASSET_IMAGE = "qa asset image"
MESSAGE_TEXT_ASSET_POST = "qa asset post"
MESSAGE_TEXT_ASSET_FILE = "qa asset file"
MESSAGE_TEXT_EXERCISE = "qa exercise"

EXERCISE_OFFER_YES = "Yes"
EXERCISE_OFFER_NO = "No"
EXERCISE_OFFER_SUGGESTED_RESPONSES = [EXERCISE_OFFER_YES, EXERCISE_OFFER_NO]


PERMISSION_VIEW = "view"
PERMISSION_CREATE = "create"
PERMISSION_EDIT = "edit"
PERMISSION_DELETE = "delete"
PERMISSION_APPROVE = "approve"

ALL_PERMISSIONS = [
    PERMISSION_VIEW,
    PERMISSION_CREATE,
    PERMISSION_EDIT,
    PERMISSION_DELETE
]


ANON_FIRST_NAME = "Anon"
ANON_LAST_NAME = "User"
ANON_EMAIL = "anonymous@example.com"
ANON_DATE_OF_BIRTH = None


USERS_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE, PERMISSION_EDIT, PERMISSION_DELETE]
SESSIONS_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE, PERMISSION_EDIT, PERMISSION_DELETE]
SIGNUPS_PERMISSIONS = [PERMISSION_VIEW]
FEEDBACK_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE]
EXERCISES_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE, PERMISSION_EDIT, PERMISSION_DELETE]
ASSETS_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE, PERMISSION_EDIT, PERMISSION_DELETE]
QUESTIONS_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE, PERMISSION_EDIT, PERMISSION_DELETE]
ROLES_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE, PERMISSION_EDIT, PERMISSION_DELETE]
PII_PERMISSIONS = [PERMISSION_VIEW]
KNOWLEDGE_PERMISSIONS = [PERMISSION_VIEW, PERMISSION_CREATE, PERMISSION_EDIT, PERMISSION_DELETE]
KNOWLEDGE_SOURCES_PERMISSIONS = [
    PERMISSION_VIEW,
    PERMISSION_CREATE,
    PERMISSION_EDIT,
    PERMISSION_DELETE,
    PERMISSION_APPROVE,
]

KNOWLEDGE_SOURCE_KIND_UP_SOURCE = "up_source"
KNOWLEDGE_SOURCE_KIND_GUIDANCE = "guidance"
KNOWLEDGE_SOURCE_KIND_POST = "post"
KNOWLEDGE_SOURCE_KIND_EXERCISE_REFERENCE = "exercise_reference"
KNOWLEDGE_SOURCE_KINDS = [
    KNOWLEDGE_SOURCE_KIND_UP_SOURCE,
    KNOWLEDGE_SOURCE_KIND_GUIDANCE,
    KNOWLEDGE_SOURCE_KIND_POST,
    KNOWLEDGE_SOURCE_KIND_EXERCISE_REFERENCE,
]

KNOWLEDGE_SOURCE_STATUS_DRAFT = "draft"
KNOWLEDGE_SOURCE_STATUS_IN_REVIEW = "in_review"
KNOWLEDGE_SOURCE_STATUS_PUBLISHED = "published"
KNOWLEDGE_SOURCE_STATUS_RETIRED = "retired"
KNOWLEDGE_SOURCE_STATUSES = [
    KNOWLEDGE_SOURCE_STATUS_DRAFT,
    KNOWLEDGE_SOURCE_STATUS_IN_REVIEW,
    KNOWLEDGE_SOURCE_STATUS_PUBLISHED,
    KNOWLEDGE_SOURCE_STATUS_RETIRED,
]

# Knowledge field value types (open question #7 deferred — start with text-compatible set)
KNOWLEDGE_VALUE_TYPE_TEXT = "text"
KNOWLEDGE_VALUE_TYPE_NUMBER = "number"
KNOWLEDGE_VALUE_TYPE_BOOLEAN = "boolean"
KNOWLEDGE_VALUE_TYPE_SINGLE_CHOICE = "single_choice"
KNOWLEDGE_VALUE_TYPE_MULTIPLE_CHOICE = "multiple_choice"

KNOWLEDGE_VALUE_TYPES = [
    KNOWLEDGE_VALUE_TYPE_TEXT,
    KNOWLEDGE_VALUE_TYPE_NUMBER,
    KNOWLEDGE_VALUE_TYPE_BOOLEAN,
    KNOWLEDGE_VALUE_TYPE_SINGLE_CHOICE,
    KNOWLEDGE_VALUE_TYPE_MULTIPLE_CHOICE,
]

KNOWLEDGE_ENTRY_SOURCE_ONBOARDING = "onboarding"
KNOWLEDGE_ENTRY_SOURCE_WELCOME = "welcome"
KNOWLEDGE_ENTRY_SOURCE_QUESTION = "question"
KNOWLEDGE_ENTRY_SOURCE_AI = "ai"
KNOWLEDGE_ENTRY_SOURCE_ADMIN = "admin"
KNOWLEDGE_ENTRY_SOURCE_EXERCISE = "exercise"

KNOWLEDGE_ENTRY_SOURCES = [
    KNOWLEDGE_ENTRY_SOURCE_ONBOARDING,
    KNOWLEDGE_ENTRY_SOURCE_WELCOME,
    KNOWLEDGE_ENTRY_SOURCE_QUESTION,
    KNOWLEDGE_ENTRY_SOURCE_AI,
    KNOWLEDGE_ENTRY_SOURCE_ADMIN,
    KNOWLEDGE_ENTRY_SOURCE_EXERCISE,
]

KNOWLEDGE_TRIGGER_FIRST_SESSION = "first_session"
KNOWLEDGE_TRIGGER_AFTER_N_SESSIONS = "after_n_sessions"
KNOWLEDGE_TRIGGER_ON_EXERCISE_COMPLETION = "on_exercise_completion"
KNOWLEDGE_TRIGGER_MANUAL_ONLY = "manual_only"

KNOWLEDGE_TRIGGERS = [
    KNOWLEDGE_TRIGGER_FIRST_SESSION,
    KNOWLEDGE_TRIGGER_AFTER_N_SESSIONS,
    KNOWLEDGE_TRIGGER_ON_EXERCISE_COMPLETION,
    KNOWLEDGE_TRIGGER_MANUAL_ONLY,
]

KNOWLEDGE_FLOW_WELCOME = "welcome"
KNOWLEDGE_FLOW_INITIAL = "initial"
KNOWLEDGE_FLOW_RETURN = "return"
KNOWLEDGE_FLOW_REFRESH = "refresh"
KNOWLEDGE_FLOW_GENERAL_CHAT = "general_chat"

KNOWLEDGE_FLOWS = [
    KNOWLEDGE_FLOW_WELCOME,
    KNOWLEDGE_FLOW_INITIAL,
    KNOWLEDGE_FLOW_RETURN,
    KNOWLEDGE_FLOW_REFRESH,
    KNOWLEDGE_FLOW_GENERAL_CHAT,
]

# Where a Knowledge Field answer is also written on the account.
# "none" keeps the value on the Knowledge Entry only (pronouns, and anything else).
KNOWLEDGE_SYNC_NONE = "none"
KNOWLEDGE_SYNC_FIRST_NAME = "first_name"
KNOWLEDGE_SYNC_LAST_NAME = "last_name"
KNOWLEDGE_SYNC_DATE_OF_BIRTH = "date_of_birth"

KNOWLEDGE_SYNC_TARGETS = [
    KNOWLEDGE_SYNC_NONE,
    KNOWLEDGE_SYNC_FIRST_NAME,
    KNOWLEDGE_SYNC_LAST_NAME,
    KNOWLEDGE_SYNC_DATE_OF_BIRTH,
]

# Welcome-flow rejection. Registration uses a different wording for the same 18+ rule.
WELCOME_UNDERAGE_MESSAGE = "You need to be 18 or over to use Mendreo."

CHIP_REPLY_MAX_LENGTH = 500

# Response controls for onboarding/knowledge questions (spec §3.5)
KNOWLEDGE_RESPONSE_TYPE_TEXT = "text"
KNOWLEDGE_RESPONSE_TYPE_SINGLE_CHOICE = "single_choice"
KNOWLEDGE_RESPONSE_TYPE_MULTIPLE_CHOICE = "multiple_choice"
KNOWLEDGE_RESPONSE_TYPE_SLIDER = "slider"
KNOWLEDGE_RESPONSE_TYPE_DATE = "date"

KNOWLEDGE_RESPONSE_TYPES = [
    KNOWLEDGE_RESPONSE_TYPE_TEXT,
    KNOWLEDGE_RESPONSE_TYPE_SINGLE_CHOICE,
    KNOWLEDGE_RESPONSE_TYPE_MULTIPLE_CHOICE,
    KNOWLEDGE_RESPONSE_TYPE_SLIDER,
    KNOWLEDGE_RESPONSE_TYPE_DATE,
]

# One JSON settings row per onboarding variant. See onboarding/copy.py.
SETTING_KEY_ONBOARDING_COPY_WELCOME = "onboarding_copy_welcome"
SETTING_KEY_ONBOARDING_COPY_INITIAL = "onboarding_copy_initial"
SETTING_KEY_ONBOARDING_COPY_RETURN = "onboarding_copy_return"
SETTING_KEY_ONBOARDING_COPY_REFRESH = "onboarding_copy_refresh"

ONBOARDING_COPY_SETTING_KEYS = {
    SETTING_KEY_ONBOARDING_COPY_WELCOME: KNOWLEDGE_FLOW_WELCOME,
    SETTING_KEY_ONBOARDING_COPY_INITIAL: KNOWLEDGE_FLOW_INITIAL,
    SETTING_KEY_ONBOARDING_COPY_RETURN: KNOWLEDGE_FLOW_RETURN,
    SETTING_KEY_ONBOARDING_COPY_REFRESH: KNOWLEDGE_FLOW_REFRESH,
}

# Editable tour copy and clip pointers. Step ids and platforms live in code.
SETTING_KEY_APP_TOUR = "app_tour"

KNOWLEDGE_RESTRICTED_PLACEHOLDER = "Restricted"

# First-chat re-ask of vague initial free-text onboarding answers.
SETTING_KEY_ONBOARDING_FOLLOWUP_PERMISSION_ASK = "onboarding_followup_permission_ask"
SETTING_KEY_ONBOARDING_FOLLOWUP_DECLINE = "onboarding_followup_decline"
SETTING_KEY_ONBOARDING_FOLLOWUP_REASK = "onboarding_followup_reask"
SETTING_KEY_ONBOARDING_FOLLOWUP_CHIP_YES = "onboarding_followup_chip_yes"
SETTING_KEY_ONBOARDING_FOLLOWUP_CHIP_NO = "onboarding_followup_chip_no"
KNOWLEDGE_FOLLOWUP_PERMISSION_ASK = (
    'You answered "{question}" with "{answer}". We can go into that now, or leave it.'
)
KNOWLEDGE_FOLLOWUP_MAX_ATTEMPTS = 2
KNOWLEDGE_FOLLOWUP_DIRECT_REASK = "Tell me a bit more about that."
KNOWLEDGE_FOLLOWUP_PERMISSION_YES = "Let's talk about it"
KNOWLEDGE_FOLLOWUP_PERMISSION_NO = "Not now"
KNOWLEDGE_FOLLOWUP_PERMISSION_CHIPS = [
    KNOWLEDGE_FOLLOWUP_PERMISSION_YES,
    KNOWLEDGE_FOLLOWUP_PERMISSION_NO,
]
KNOWLEDGE_FOLLOWUP_PERMISSION_DECLINE_ACK = "No problem."
ONBOARDING_FOLLOWUP_CONSENT_PENDING = "pending"
ONBOARDING_FOLLOWUP_CONSENT_GRANTED = "granted"
ONBOARDING_FOLLOWUP_CONSENT_DECLINED = "declined"
ONBOARDING_FOLLOWUP_CONSENTS = [
    ONBOARDING_FOLLOWUP_CONSENT_PENDING,
    ONBOARDING_FOLLOWUP_CONSENT_GRANTED,
    ONBOARDING_FOLLOWUP_CONSENT_DECLINED,
]

# Account consent shown before the product. Bump CONSENT_VERSION when any
# sentence changes so a previous acceptance no longer counts.
CONSENT_VERSION = "1"
CONSENT_AGE_STATEMENT = "I confirm that I am 18 or over."
CONSENT_LIMITATIONS_STATEMENT = "I understand what Mendreo provides and its limitations."
CONSENT_MARKETING_STATEMENT = (
    "I'd like to receive emails from Mendreo about wellbeing content, "
    "new features, offers and other updates."
)
CONSENT_ERROR_AGE = "You must confirm that you are 18 or over."
CONSENT_ERROR_LIMITATIONS = (
    "You must confirm that you understand what Mendreo provides and its limitations."
)
CONSENT_ERROR_VERSION = "This consent form is out of date. Refresh and try again."
CONSENT_REQUIRED_DETAIL = "consent_required"

SETTING_KEY_REFRESH_ONBOARDING_CADENCE_DAYS = "refresh_onboarding_cadence_days"
DEFAULT_REFRESH_ONBOARDING_CADENCE_DAYS = 30

SETTING_KEY_OBSERVATIONS_ENABLED = "observations_enabled"
SETTING_KEY_OBSERVATIONS_INSTRUCTION = "observations_instruction"
SETTING_KEY_OBSERVATIONS_TONE_GUIDE = "observations_tone_guide"
SETTING_KEY_OBSERVATIONS_MAX_LENGTH = "observations_max_length"
DEFAULT_OBSERVATIONS_ENABLED = True
DEFAULT_OBSERVATIONS_MAX_LENGTH = 40
DEFAULT_OBSERVATIONS_INSTRUCTION = (
    "Write one short supportive observation in the second person about a pattern "
    "you notice in this user's knowledge and recent conversations."
)
DEFAULT_OBSERVATIONS_TONE_GUIDE = (
    "Warm, specific, and non-judgmental. Avoid clinical jargon and scorekeeping."
)
DEFAULT_INSIGHTS_INSTRUCTION = (
    "Write short, second-person conversation starters for this user, each one or two "
    "sentences they could send as their own first message. Early on, when there are "
    "few finished exercise runs, lean on the knowledge. As finished runs accumulate, "
    "let those runs dominate. Never quote or allude to sensitive topics. If a starter "
    "is about one specific run, set source_run_id to that run's id; otherwise leave "
    "it empty. Do not repeat a topic already in the current pool."
)
DEFAULT_INSIGHTS_TONE_GUIDE = (
    "Warm, specific and non-judgmental. No clinical jargon, no scorekeeping."
)
SETTING_KEY_INSIGHTS_ENABLED = "insights_enabled"
SETTING_KEY_INSIGHTS_POOL_CAP = "insights_pool_cap"
SETTING_KEY_INSIGHTS_SHOWN_COUNT = "insights_shown_count"
SETTING_KEY_INSIGHTS_RECENT_RUNS = "insights_recent_runs"
SETTING_KEY_INSIGHTS_MIN_POOL_BEFORE_SHUFFLE = "insights_min_pool_before_shuffle"
SETTING_KEY_INSIGHTS_MAX_LENGTH = "insights_max_length"
SETTING_KEY_INSIGHTS_BATCH_SIZE = "insights_batch_size"
DEFAULT_INSIGHTS_ENABLED = True
DEFAULT_INSIGHTS_POOL_CAP = 12
DEFAULT_INSIGHTS_SHOWN_COUNT = 4
DEFAULT_INSIGHTS_RECENT_RUNS = 5
DEFAULT_INSIGHTS_MIN_POOL_BEFORE_SHUFFLE = 5
DEFAULT_INSIGHTS_MAX_LENGTH = 24
DEFAULT_INSIGHTS_BATCH_SIZE = 4

PROGRESS_MOOD_FIELD_KEY = "mood"
PROGRESS_STRESS_FIELD_KEY = "stress_points"
PROGRESS_MAX_RANGE_DAYS = 366
PROGRESS_STREAK_COPY = "Consistency matters more than perfection"
# Cap so one completion cannot overflow the chart (y-axis 100 = 60 minutes).
PROGRESS_ACTIVITY_MAX_MINUTES = 90
# Gaps longer than this between the user's own messages are paused, not practice.
# Agent replies while the tab is left open must not fill the bar.
PROGRESS_ACTIVITY_IDLE_GAP_MINUTES = 10

# Progress check-in scales (ScaleSubmission). Questions are hardcoded in code.
SCALE_TYPE_ANXIETY = "anxiety"
SCALE_TYPE_POSITIVE_EMOTION = "positive_emotion"
SCALE_TYPES = [SCALE_TYPE_ANXIETY, SCALE_TYPE_POSITIVE_EMOTION]
SCALE_ITEM_COUNT = 5
SCALE_ITEM_MIN = 0
SCALE_ITEM_MAX = 4
SCALE_TOTAL_MIN = 0
SCALE_TOTAL_MAX = 20  # 5 items × 0–4

# Dedicated mood check-ins (MoodEntry): 1–5 scale with fixed labels.
MOOD_SCORE_MIN = 1
MOOD_SCORE_MAX = 5
MOOD_SCORE_LOW = 1
MOOD_SCORE_FLAT = 2
MOOD_SCORE_OKAY = 3
MOOD_SCORE_GOOD = 4
MOOD_SCORE_GREAT = 5
MOOD_SCORE_LABELS = {
    MOOD_SCORE_LOW: "Low",
    MOOD_SCORE_FLAT: "Flat",
    MOOD_SCORE_OKAY: "Okay",
    MOOD_SCORE_GOOD: "Good",
    MOOD_SCORE_GREAT: "Great",
}
MOOD_SCORES = list(MOOD_SCORE_LABELS.keys())

AI_PROVIDER_GOOGLE = "google"
AI_PROVIDER_OPENAI = "openai"
AI_PROVIDER_ANTHROPIC = "anthropic"

AI_PROVIDERS = [
    AI_PROVIDER_GOOGLE,
    AI_PROVIDER_OPENAI,
    AI_PROVIDER_ANTHROPIC,
]

AI_PROVIDER_DEFAULT_MODELS = {
    # Prefer a current Flash-class model; gemini-2.5-flash is blocked for many new API keys.
    AI_PROVIDER_GOOGLE: "gemini-3.1-flash-lite",
    AI_PROVIDER_OPENAI: "gpt-4.1-mini",
    AI_PROVIDER_ANTHROPIC: "claude-sonnet-4-20250514",
}

AI_PROVIDER_SUGGESTED_MODELS = {
    AI_PROVIDER_GOOGLE: [
        "gemini-3.1-flash-lite",
        "gemini-3-flash-preview",
        "gemini-3.5-flash",
        "gemini-2.5-flash",
        "gemini-2.5-pro",
        "gemini-3-pro-preview",
    ],
    AI_PROVIDER_OPENAI: [
        "gpt-4.1-mini",
        "gpt-4.1",
        "gpt-4o",
        "gpt-4o-mini",
    ],
    AI_PROVIDER_ANTHROPIC: [
        "claude-sonnet-4-20250514",
        "claude-opus-4-20250514",
        "claude-haiku-4-5-20251001",
    ],
}

AI_PROVIDER_MODEL_PREFIXES = {
    AI_PROVIDER_GOOGLE: ("gemini-", "imagen-"),
    AI_PROVIDER_OPENAI: ("gpt-", "o1", "o3", "o4"),
    AI_PROVIDER_ANTHROPIC: ("claude-",),
}

AI_PROVIDER_IMAGE_MODEL = "imagen-4.0-generate-001"

AI_PROVIDER_AUDIT_CREATED = "created"
AI_PROVIDER_AUDIT_UPDATED = "updated"
AI_PROVIDER_AUDIT_KEY_ROTATED = "key_rotated"
AI_PROVIDER_AUDIT_SET_DEFAULT = "set_default"
AI_PROVIDER_AUDIT_ENABLED = "enabled"
AI_PROVIDER_AUDIT_DISABLED = "disabled"
AI_PROVIDER_AUDIT_DELETED = "deleted"
AI_PROVIDER_AUDIT_FAILOVER = "failover"
AI_PROVIDER_AUDIT_SEEDED = "seeded"

AI_PROVIDER_AUDIT_ACTIONS = [
    AI_PROVIDER_AUDIT_CREATED,
    AI_PROVIDER_AUDIT_UPDATED,
    AI_PROVIDER_AUDIT_KEY_ROTATED,
    AI_PROVIDER_AUDIT_SET_DEFAULT,
    AI_PROVIDER_AUDIT_ENABLED,
    AI_PROVIDER_AUDIT_DISABLED,
    AI_PROVIDER_AUDIT_DELETED,
    AI_PROVIDER_AUDIT_FAILOVER,
    AI_PROVIDER_AUDIT_SEEDED,
]


SUPER_ADMIN_PERMISSIONS = {
    "users": ["view", "create", "edit", "delete"],
    "sessions": ["view", "create", "edit", "delete"],
    "signups": ["view"],
    "feedback": ["view", "create"],
    "exercises": ["view", "create", "edit", "delete"],
    "assets": ["view", "create", "edit", "delete"],
    "questions": ["view", "create", "edit", "delete"],
    "roles": ["view", "create", "edit", "delete"],
    "pii": ["view"],
    "knowledge": ["view", "create", "edit", "delete"],
    "knowledge_sources": ["view", "create", "edit", "delete", "approve"],
}

ADMIN_PERMISSIONS = {
    "users": ["view"],
    "sessions": ["view"],
    "signups": [],
    "feedback": ["view", "create"],
    "exercises": ["view", "create", "edit"],
    "assets": ["view", "create"],
    "questions": ["view", "create", "edit"],
    "roles": [],
    "pii": [],
    "knowledge": ["view", "create", "edit"],
    "knowledge_sources": ["view", "create", "edit"],
}

VIEWER_PERMISSIONS = {
    "users": ["view"],
    "sessions": ["view"],
    "signups": ["view"],
    "feedback": ["view"],
    "exercises": ["view"],
    "assets": ["view"],
    "questions": ["view"],
    "roles": [],
    "pii": [],
    "knowledge": ["view"],
    "knowledge_sources": ["view"],
}

