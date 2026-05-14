"""Celery 配置"""

from celery import Celery

# 创建 Celery 实例
app = Celery(
    "quant_tasks",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/1"
)

# 配置
app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1小时超时
    task_soft_time_limit=3000,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
)

# 自动发现任务
app.autodiscover_tasks(["backend.tasks"])
