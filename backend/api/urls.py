from django.conf import settings
from django.conf.urls import include
from django.urls import path

urlpatterns = [
    path('user', include('api.user.urls')),

    path('agents', include('api.agent.urls')),
    path('admins', include('api.admin.urls')),
    path('consumers', include('api.consumer.urls')),
    path('roles', include('api.role.urls')),

    path('images', include('api.image.urls')),
    path('files', include('api.file.urls')),

    path('posts', include('api.post.urls')),

    path('questions', include('api.question.urls')),

    path('packages', include('api.package.urls')),
    path('subscriptions', include('api.subscription.urls')),

    path('onboarding', include('api.onboarding.urls')),
    path('invite-codes', include('api.invite.urls')),
    path('survey', include('api.survey.urls')),
    
    path('sessions', include('api.session.urls')),
    path('metrics', include('api.session.metrics_urls')),
    path('messages', include('api.message.urls')),
    path('summaries', include('api.summary.urls')),

    path('exercises', include('api.exercise.urls')),
    path('badges', include('api.badge.urls')),
    path('badge-groups', include('api.badge.group_urls')),
    path('exercise-summaries', include('api.exercise_summary.urls')),

    path('tags', include('api.tag.urls')),
    path('assets', include('api.asset.urls')),
    path('feedback', include('api.feedback.urls')), 
    path('settings', include('api.setting.urls')),
    path('prompts', include('api.prompt.urls')),
    path('eval', include('api.eval.urls')),

    path('ai-providers', include('api.ai_provider.urls')),
    path('ai', include('api.ai.urls')),

    path('knowledge-fields', include('api.knowledge.field_urls')),
    path('knowledge-questions', include('api.knowledge.question_urls')),
    path('knowledge-entries', include('api.knowledge.entry_urls')),
    path('knowledge/', include('api.grounding.urls')),

    path('progress', include('api.progress.urls')),
    path('runs', include('api.run.urls')),

    path('mood-entries', include('api.mood.urls')),

    path('voice', include('api.voice.urls')),
    path('tour', include('api.tour.urls')),
]


if settings.DEBUG:
    import debug_toolbar
    urlpatterns = [
        path('__debug__/', include(debug_toolbar.urls)),
    ] + urlpatterns


