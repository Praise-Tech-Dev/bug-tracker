from django.db import migrations
from django.utils.text import slugify


def populate_issue_slugs(apps, schema_editor):
    Issue = apps.get_model("bug_tracker", "Issue")
    database = schema_editor.connection.alias

    for issue in Issue.objects.using(database).filter(slug="").iterator():
        issue.slug = slugify(issue.title) or "issue"
        issue.save(using=database, update_fields=["slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("bug_tracker", "0003_issue_slug"),
    ]

    operations = [
        migrations.RunPython(
            populate_issue_slugs,
            migrations.RunPython.noop,
        ),
    ]
