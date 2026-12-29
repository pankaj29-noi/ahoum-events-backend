import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    dependencies = [("events", "0002_emailotp_notification_and_more")]
    operations = [
        migrations.RemoveConstraint(model_name="account", name="unique_account_email_ci"),
        migrations.RenameModel("Account", "UserProfile"),
        migrations.RenameField("userprofile", "email", "normalized_email"),
        migrations.AlterField(
            model_name="userprofile",
            name="user",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="account",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddConstraint(
            model_name="userprofile",
            constraint=models.UniqueConstraint(
                Lower("normalized_email"), name="unique_account_email_ci"
            ),
        ),
    ]
