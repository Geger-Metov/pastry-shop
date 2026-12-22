from faststream.app import FastStream
from faststream.rabbit import RabbitBroker

from notifier.config import NotifierSettings
from notifier.notification.port import LeadNotifier
from notifier.topology import declare_topology


async def create_app(settings: NotifierSettings, notifier: LeadNotifier) -> FastStream:
    broker = RabbitBroker(settings.rabbitmq_url.get_secret_value())
    await declare_topology(broker)
