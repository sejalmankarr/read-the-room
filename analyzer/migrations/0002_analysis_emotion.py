from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("analyzer", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="analysis",
            name="emotion",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
    ]
