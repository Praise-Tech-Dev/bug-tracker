from django.views import generic, View
from django.urls import reverse, reverse_lazy
from django.shortcuts import get_object_or_404, render, redirect
from django.db.models import Prefetch
from .forms import RegisterForm, LoginForm
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.paginator import Paginator
from .models import Comment, Project, Issue

def forbidden(request, exception=None):
    return render(request, "bug_tracker/403.html", status=403)

class ProjectIndexView(LoginRequiredMixin, generic.ListView):
    model = Project
    template_name = "bug_tracker/project_list.html"
    context_object_name = "latest_project_list"
    paginate_by = 5
    def get_queryset(self):
        return super().get_queryset().select_related(
            "creator",
        ).order_by("-created_at")

class IssueIndexView(LoginRequiredMixin, generic.ListView):
    model = Issue
    template_name = "bug_tracker/issue_list.html"
    context_object_name = "latest_issue_list"
    paginate_by = 5
    def get_queryset(self):
        return super().get_queryset().select_related(
            "project",
            "creator",
        ).order_by("-created_at")

class ProjectDetailView(LoginRequiredMixin, generic.DetailView):
    model = Project
    template_name = "bug_tracker/project_detail.html"

    def get_queryset(self):
        return super().get_queryset().select_related(
            "creator",
        )
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        issue_list = self.object.issues.select_related(
            "creator",
            "project__creator",
        ).order_by("-created_at", "-pk")

        paginator = Paginator(issue_list, 5)
        page_obj = paginator.get_page(self.request.GET.get("page"))

        context["issues"] = page_obj
        context["page_obj"] = page_obj
        context["paginator"] = paginator
        context["is_paginated"] = page_obj.has_other_pages()

        return context

class IssueDetailView(LoginRequiredMixin, generic.DetailView):
    model = Issue
    template_name = "bug_tracker/issue_detail.html"
    
    def get_queryset(self):
        return super().get_queryset().select_related(
            "project__creator",
            "creator",
            "assignee",
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        replies = Comment.objects.select_related(
            "author",
            "issue__project__creator",
        )
        root_comments = self.object.comments.filter(
            parent__isnull=True
        ).select_related(
            "author",
            "issue__project__creator",
        ).prefetch_related(
            Prefetch("replies", queryset=replies)
        ).order_by("-created_at", "-pk")

        paginator = Paginator(root_comments, 5)
        page_obj = paginator.get_page(self.request.GET.get("page"))
        
        context["root_comments"] = page_obj
        context["page_obj"] = page_obj
        context["paginator"] = paginator
        context["is_paginated"] = page_obj.has_other_pages()
        context["root_comment_count"] = paginator.count

        return context


class ProjectCreateView(LoginRequiredMixin, generic.CreateView):
    model = Project 
    template_name = "bug_tracker/project_form.html"
    fields = ["name", "description"]
    success_url = reverse_lazy("bug_tracker:projects")
    def form_valid(self, form):
        form.instance.creator = self.request.user
        return super().form_valid(form)

class ProjectUpdateView(LoginRequiredMixin, UserPassesTestMixin, generic.UpdateView):
    model = Project
    template_name = "bug_tracker/project_form.html"
    fields = ["name", "description"]
    def test_func(self):
        project = self.get_object()
        return self.request.user == project.creator
    
    def get_success_url(self):
        return reverse("bug_tracker:detail", kwargs={"pk": self.object.pk})

class ProjectDeleteView(LoginRequiredMixin, UserPassesTestMixin, generic.DeleteView):
    model = Project
    template_name = "bug_tracker/project_confirm_delete.html"
    success_url = reverse_lazy("bug_tracker:projects")

    def test_func(self):
        project = self.get_object()
        return self.request.user == project.creator


class IssueCreateView(LoginRequiredMixin, generic.CreateView):
    model = Issue
    template_name = "bug_tracker/issue_form.html"
    fields = ["title", "description", "status", "priority", "assignee"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["project"] = get_object_or_404(
            Project,
            pk=self.kwargs["pk"]
        )
        return context

    def form_valid(self, form):
        form.instance.creator = self.request.user
        form.instance.project = get_object_or_404(
            Project,
            pk=self.kwargs["pk"]
        )
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            "bug_tracker:detail",
            kwargs={"pk": self.object.project.pk}
        )

class IssueUpdateView(LoginRequiredMixin, UserPassesTestMixin, generic.UpdateView):
    model = Issue
    template_name = "bug_tracker/issue_form.html"
    fields = ["title", "description", "status", "priority", "assignee"]
    def get_success_url(self):
        return reverse("bug_tracker:issue_detail", kwargs={"pk": self.object.pk})

    def test_func(self):
        issue = self.get_object()
        user = self.request.user
        return user== issue.creator or user == issue.project.creator

class IssueStatusUpdateView(LoginRequiredMixin, UserPassesTestMixin, generic.UpdateView):
    model = Issue
    template_name = "bug_tracker/issue_status_form.html"
    fields = ["status"]

    def test_func(self):
        issue = self.get_object()
        user = self.request.user

        return (
            user == issue.creator
            or user == issue.project.creator
            or user == issue.assignee
        )

    def get_success_url(self):
        return reverse(
            "bug_tracker:issue_detail",
            kwargs={"pk": self.object.pk}
        )

class IssueDeleteView(LoginRequiredMixin, UserPassesTestMixin, generic.DeleteView):
    model = Issue
    template_name = "bug_tracker/issue_confirm_delete.html"

    def test_func(self):
        issue = self.get_object()
        user = self.request.user
        return user == issue.creator or user == issue.project.creator

    def get_success_url(self):
        return reverse(
            "bug_tracker:detail",
            kwargs={"pk": self.object.project.pk}
        )

class CommentCreateView(LoginRequiredMixin, generic.CreateView):
    model = Comment
    template_name = "bug_tracker/comment_form.html"
    fields = ["content"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        issue = get_object_or_404(
            Issue,
            pk=self.kwargs["pk"]
        )
        context["issue"] = issue
        parent_id = self.request.GET.get("parent_id")
        context["parent_comment"] = None

        if parent_id:
            context["parent_comment"] = get_object_or_404(
                Comment,
                pk=parent_id,
                issue = issue,
                parent__isnull=True
                )
        return context

    def form_valid(self, form):
        form.instance.author = self.request.user
        form.instance.issue = get_object_or_404(
            Issue,
            pk=self.kwargs["pk"]
        )
        issue = form.instance.issue
        parent_id = self.request.GET.get("parent_id")
        if parent_id:
            form.instance.parent = get_object_or_404(
                Comment,
                pk=parent_id,
                issue=issue,
                parent__isnull=True
            )
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            "bug_tracker:issue_detail",
            kwargs={"pk": self.object.issue.pk}
        )


class CommentUpdateView(LoginRequiredMixin, UserPassesTestMixin, generic.UpdateView):
    model = Comment
    template_name = "bug_tracker/comment_form.html"
    fields = ["content"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["issue"] = self.object.issue
        return context

    def test_func(self):
        comment = self.get_object()

        return self.request.user == comment.author
    
    def get_success_url(self):
        return reverse("bug_tracker:issue_detail", kwargs={"pk": self.object.issue.pk})

class CommentDeleteView(LoginRequiredMixin, UserPassesTestMixin, generic.DeleteView):
    model = Comment
    template_name = "bug_tracker/comment_confirm_delete.html"
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["issue"] = self.object.issue
        return context

    def test_func(self):
        comment = self.get_object()

        return self.request.user == comment.author or self.request.user == comment.issue.project.creator
    
    def get_success_url(self):
        return reverse(
            "bug_tracker:issue_detail",
            kwargs={"pk": self.object.issue_id}
        )


class RegisterView(View):
    def get(self, request, *args, **kwargs):
        form = RegisterForm()

        return render(request, "bug_tracker/register_form.html", { "form": form } )
    
    def post(self, request, *args, **kwargs):
        form = RegisterForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("bug_tracker:login")

        print(form.errors)

        return render(request, "bug_tracker/register_form.html", {
            "form": form
        })
    
class LoginView(View):
    def get(self, request, *args, **kwargs):
        form = LoginForm(request)

        return render(request, "bug_tracker/login_form.html", { "form": form } )
    
    def post(self, request, *args, **kwargs):
        form = LoginForm(request, data=request.POST)

        if form.is_valid():
            auth_login(request, form.get_user())
            return redirect("bug_tracker:projects")


        return render(request, "bug_tracker/login_form.html", {
            "form": form
        })

class LogoutView(View):
    def post(self, request, *args, **kwargs):
        auth_logout(request)

        return redirect("bug_tracker:login")