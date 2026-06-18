from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "simplifyedops",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks.server_actions",
        "app.workers.tasks.sync_servers",
        "app.workers.tasks.idle_monitor",
        "app.workers.tasks.cost_analysis",
        "app.workers.tasks.schedule_executor",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_max_retries=3,
    task_soft_time_limit=120,
    task_time_limit=300,
    beat_schedule={
        "sync-all-servers": {
            "task": "app.workers.tasks.sync_servers.sync_all_providers",
            "schedule": settings.SERVER_SYNC_INTERVAL,
        },
        "check-schedules": {
            "task": "app.workers.tasks.schedule_executor.check_and_execute_schedules",
            "schedule": settings.SCHEDULE_CHECK_INTERVAL,
        },
        "check-idle-servers": {
            "task": "app.workers.tasks.idle_monitor.check_idle_servers",
            "schedule": settings.IDLE_CHECK_INTERVAL,
        },
        "analyze-costs": {
            "task": "app.workers.tasks.cost_analysis.analyze_costs",
            "schedule": settings.COST_SYNC_INTERVAL,
        },
    },
)
