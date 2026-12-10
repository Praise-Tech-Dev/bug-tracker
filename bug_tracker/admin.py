from django.contrib import admin
# from . import models
from .models import Project, Issue, Comment

admin.site.register(Project)
admin.site.register(Comment)

@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "project",
        "status",
        "priority",
        "assignee",
        "created_at",
    )

    list_filter = ("status", "priority")
    search_fields = ("title", "description")

# admin.site.register(Issue)

