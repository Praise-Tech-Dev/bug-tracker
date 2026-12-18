from django.urls import path
from . import views

app_name = "bug_tracker"

urlpatterns = [
    path("projects/", views.ProjectIndexView.as_view(), name="projects"),
    path("projects/<int:pk>/", views.ProjectDetailView.as_view(), name="detail"),
    path("projects/<int:pk>/delete/", views.ProjectDeleteView.as_view(), name="project_delete"),
    path("projects/new/", views.ProjectCreateView.as_view(), name="project_create"),
    path("projects/<int:pk>/edit/", views.ProjectUpdateView.as_view(), name="project_update"),
    path("issues/", views.IssueIndexView.as_view(), name="issues"),
    path("issues/<int:pk>/edit/", views.IssueUpdateView.as_view(), name="issue_update"),
    path("issues/<int:pk>/status/", views.IssueStatusUpdateView.as_view(), name="issue_status_update"),
    path("issues/<int:pk>/delete/", views.IssueDeleteView.as_view(), name="issue_delete"),
    path("projects/<int:pk>/issues/new/", views.IssueCreateView.as_view(), name="issue_create"),
    path("issues/<int:pk>/comments/new/", views.CommentCreateView.as_view(), name="comment_create"),
    path("issues/<int:pk>/<slug:slug>/", views.IssueDetailView.as_view(), name="issue_detail"),
    path("comments/<int:pk>/edit/", views.CommentUpdateView.as_view(), name="comment_update"),
    path("comments/<int:pk>/delete/", views.CommentDeleteView.as_view(), name="comment_delete"),

    path("accounts/register/", views.RegisterView.as_view(), name="register"),
    path("accounts/login/", views.LoginView.as_view(), name="login"),
    path("accounts/logout/", views.LogoutView.as_view(), name="logout")
]