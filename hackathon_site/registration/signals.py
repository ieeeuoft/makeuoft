from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from registration.models import Application


@receiver(post_delete, sender=Application, dispatch_uid="application_delete_signal")
def delete_application(sender, instance, **kwargs):
    # Delete the resume with its application, or it stays on disk and anyone who
    # can review applications can still open it. Only once the deletion is
    # committed, so a rolled back deletion keeps its file.
    if instance.resume:
        storage, name = instance.resume.storage, instance.resume.name
        transaction.on_commit(lambda: storage.delete(name))

    team = instance.team
    if team.applications.count() == 0:
        team.delete()
