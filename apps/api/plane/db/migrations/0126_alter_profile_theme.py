from django.db import migrations, models
import plane.db.models.user


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [
        migrations.AlterField(
            model_name="profile",
            name="theme",
            field=models.JSONField(default=plane.db.models.user.get_default_theme),
        ),
    ]
