from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from .models import Comment, Issue, Project


class ActionVisibilityTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.project_owner = user_model.objects.create_user(username="project-owner")
        self.issue_creator = user_model.objects.create_user(username="issue-creator")
        self.assignee = user_model.objects.create_user(username="assignee")
        self.comment_author = user_model.objects.create_user(username="comment-author")
        self.other_user = user_model.objects.create_user(username="other-user")

        self.project = Project.objects.create(
            name="Project",
            description="Project description",
            creator=self.project_owner,
        )
        self.issue = Issue.objects.create(
            title="Issue",
            description="Issue description",
            project=self.project,
            creator=self.issue_creator,
            assignee=self.assignee,
        )
        self.comment = Comment.objects.create(
            issue=self.issue,
            author=self.comment_author,
            content="Comment content",
        )

    def test_project_and_issue_actions_are_hidden_from_unauthorized_users(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("bug_tracker:detail", args=[self.project.pk]))

        self.assertNotContains(response, reverse("bug_tracker:project_update", args=[self.project.pk]))
        self.assertNotContains(response, reverse("bug_tracker:project_delete", args=[self.project.pk]))
        self.assertNotContains(response, reverse("bug_tracker:issue_update", args=[self.issue.pk]))
        self.assertNotContains(response, reverse("bug_tracker:issue_delete", args=[self.issue.pk]))

        self.client.force_login(self.project_owner)
        response = self.client.get(reverse("bug_tracker:detail", args=[self.project.pk]))

        self.assertContains(response, reverse("bug_tracker:project_update", args=[self.project.pk]))
        self.assertContains(response, reverse("bug_tracker:project_delete", args=[self.project.pk]))
        self.assertContains(response, reverse("bug_tracker:issue_update", args=[self.issue.pk]))
        self.assertContains(response, reverse("bug_tracker:issue_delete", args=[self.issue.pk]))

    def test_status_control_is_visible_to_creator_owner_and_assignee(self):
        status_url = reverse("bug_tracker:issue_status_update", args=[self.issue.pk])
        issue_url = reverse("bug_tracker:issue_detail", args=[self.issue.pk])

        self.client.force_login(self.other_user)
        self.assertNotContains(self.client.get(issue_url), status_url)

        for user in (self.issue_creator, self.project_owner, self.assignee):
            self.client.force_login(user)
            self.assertContains(self.client.get(issue_url), status_url)

    def test_comment_actions_match_author_and_project_owner_permissions(self):
        update_url = reverse("bug_tracker:comment_update", args=[self.comment.pk])
        delete_url = reverse("bug_tracker:comment_delete", args=[self.comment.pk])
        issue_url = reverse("bug_tracker:issue_detail", args=[self.issue.pk])

        self.client.force_login(self.other_user)
        response = self.client.get(issue_url)
        self.assertNotContains(response, update_url)
        self.assertNotContains(response, delete_url)

        self.client.force_login(self.comment_author)
        response = self.client.get(issue_url)
        self.assertContains(response, update_url)
        self.assertContains(response, delete_url)

        self.client.force_login(self.project_owner)
        response = self.client.get(issue_url)
        self.assertNotContains(response, update_url)
        self.assertContains(response, delete_url)


class AuthenticationTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="test-user",
            email="test@example.com",
            password="test-password",
        )

    def test_registration_creates_user_and_redirects_to_login(self):
        response = self.client.post(
            reverse("bug_tracker:register"),
            {
                "username": "new-user",
                "email": "new@example.com",
                "password1": "strong-test-password",
                "password2": "strong-test-password",
            },
        )

        self.assertRedirects(response, reverse("bug_tracker:login"))
        self.assertTrue(
            get_user_model().objects.filter(
                username="new-user",
                email="new@example.com",
            ).exists()
        )

    def test_registration_rejects_duplicate_email(self):
        response = self.client.post(
            reverse("bug_tracker:register"),
            {
                "username": "another-user",
                "email": "test@example.com",
                "password1": "strong-test-password",
                "password2": "strong-test-password",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with this email already exists.")
        self.assertFalse(
            get_user_model().objects.filter(username="another-user").exists()
        )

    def test_login_supports_username_and_email(self):
        for identifier in ("test-user", "test@example.com"):
            with self.subTest(identifier=identifier):
                self.client.logout()
                response = self.client.post(
                    reverse("bug_tracker:login"),
                    {
                        "identifier": identifier,
                        "password": "test-password",
                    },
                )

                self.assertRedirects(response, reverse("bug_tracker:projects"))
                self.assertEqual(
                    int(self.client.session["_auth_user_id"]),
                    self.user.pk,
                )

    def test_logout_post_ends_session(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("bug_tracker:logout"))

        self.assertRedirects(response, reverse("bug_tracker:login"))
        self.assertNotIn("_auth_user_id", self.client.session)


class ProjectTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="test-user",
            password="test-password"
        )
        self.other_user = get_user_model().objects.create_user(
            username="other-user",
            password="test-password"
        )
        self.project = Project.objects.create(
            name="Existing Project",
            description="An existing project",
            creator=self.user
        )

    def test_project_index_paginates_five_results_and_uses_four_queries(self):
        for index in range(5):
            Project.objects.create(
                name=f"Additional Project {index}",
                description="Additional project for list test",
                creator=self.user,
            )
        self.client.force_login(self.user)

        with self.assertNumQueries(4):
            response = self.client.get(reverse("bug_tracker:projects"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["latest_project_list"]), 5)
        self.assertEqual(response.context["page_obj"].number, 1)
        self.assertEqual(response.context["paginator"].count, 6)

        with self.assertNumQueries(4):
            response = self.client.get(reverse("bug_tracker:projects"), {"page": 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["latest_project_list"]), 1)
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(response.context["paginator"].count, 6)

    def test_project_detail_displays_its_issues(self):
        issue = Issue.objects.create(
            title="Project issue",
            description="An issue belonging to this project",
            creator=self.user,
            project=self.project,
        )
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("bug_tracker:detail", args=[self.project.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["issues"]), [issue])
        self.assertContains(response, issue.title)

    def test_project_detail_paginates_only_its_issues(self):
        issues = [
            Issue.objects.create(
                title=f"Project issue {index}",
                description="Issue for pagination",
                creator=self.user,
                project=self.project,
            )
            for index in range(6)
        ]
        other_project = Project.objects.create(
            name="Other Project",
            description="A different project",
            creator=self.user,
        )
        Issue.objects.create(
            title="Issue on another project",
            description="Must not appear in this project's issue list",
            creator=self.user,
            project=other_project,
        )
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("bug_tracker:detail", args=[self.project.pk]),
            {"page": 2},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["issues"]), 1)
        self.assertEqual(response.context["issues"][0], issues[0])
        self.assertEqual(response.context["paginator"].count, 6)
        self.assertContains(response, "Showing 6 to 6")
        self.assertContains(response, "of 6 issues.")
        self.assertContains(response, "Page 2 of 2")
        self.assertNotContains(response, "Issue on another project")

    def test_project_creation(self):

        self.client.force_login(self.user)

        response = self.client.post(
            reverse("bug_tracker:project_create"),
            {
                "name": "Test Project",
                "description": "A project for testing",
            }
        )

        self.assertEqual(response.status_code, 302)

        project = Project.objects.get(name="Test Project", description="A project for testing",)

        self.assertEqual(project.description, "A project for testing")
        self.assertEqual(project.creator, self.user)
        self.assertRedirects(response, reverse("bug_tracker:projects"))

    def test_project_update(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("bug_tracker:project_update", args=[self.project.pk]),
            {
                "name": "Test Project",
                "description": "A project for testing 2",
            }
        )
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.description, "A project for testing 2")
        self.assertEqual(self.project.creator, self.user)
        self.assertRedirects(
            response,
            reverse("bug_tracker:detail", args=[self.project.pk])
        )

    def test_non_owner_cannot_update_project(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("bug_tracker:project_update", args=[self.project.pk]),
            {
                "name": "Hacked Project",
                "description": "Changed by another user",
            }
        )

        self.assertEqual(response.status_code, 403)

        self.project.refresh_from_db()

        self.assertEqual(self.project.name, "Existing Project")
        self.assertEqual(self.project.description, "An existing project")

    # two diff approach to test delete 
    def test_project_delete(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("bug_tracker:project_delete", args=[self.project.pk])
        )

        self.assertEqual(response.status_code, 302)

        with self.assertRaises(Project.DoesNotExist):
            Project.objects.get(pk=self.project.pk)

        self.assertRedirects(response, reverse("bug_tracker:projects"))

    def test_non_owner_cannot_delete_project(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("bug_tracker:project_delete", args=[self.project.pk])
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Project.objects.filter(pk=self.project.pk).exists()
        )

    def test_anonymous_user_cannot_create_project(self):
        response = self.client.get(
            reverse("bug_tracker:project_create")
        )

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"{reverse('bug_tracker:login')}?next={reverse('bug_tracker:project_create')}"
        )


class IssueTest(TestCase):
    def setUp(self):
        user_model = get_user_model()

        self.project_owner = user_model.objects.create_user(
            username="project-owner",
            password="test-password"
        )
        self.issue_creator = user_model.objects.create_user(
            username="issue_creator",
            password="test-password"
        )
        self.assignee = user_model.objects.create_user(
            username="assignee",
            password="test-password"
        )
        self.other_user = get_user_model().objects.create_user(
            username="other-user",
            password="test-password"
        )

        self.project = Project.objects.create(
            name="Existing Project",
            description="An existing project",
            creator=self.project_owner
        )

        

        self.issue = Issue.objects.create(
            title="Test Existing Issue",
            description="Existing Issue",
            creator=self.issue_creator,
            project=self.project,
            assignee=self.assignee
        )

    def test_issue_index_paginates_five_results_and_uses_four_queries(self):
        for index in range(5):
            Issue.objects.create(
                title=f"Additional Issue {index}",
                description="Additional issue for list test",
                creator=self.issue_creator,
                project=self.project,
            )
        self.client.force_login(self.issue_creator)

        with self.assertNumQueries(4):
            response = self.client.get(reverse("bug_tracker:issues"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["latest_issue_list"]), 5)
        self.assertEqual(response.context["page_obj"].number, 1)
        self.assertEqual(response.context["paginator"].count, 6)

        with self.assertNumQueries(4):
            response = self.client.get(reverse("bug_tracker:issues"), {"page": 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["latest_issue_list"]), 1)
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(response.context["paginator"].count, 6)

    def test_issue_creation(self):

        self.client.force_login(self.issue_creator)

        response = self.client.post(
            reverse("bug_tracker:issue_create", args=[self.project.pk]),
            {
                "title": "Test Issue",
                "description": "An issue for testing",
                "status": "open",
                "priority": "medium",
                "assignee": self.assignee.pk,
            }
        )

        self.assertEqual(response.status_code, 302)
        
        issue = Issue.objects.get(title="Test Issue")
        
        self.assertEqual(issue.title, "Test Issue")
        self.assertEqual(issue.project, self.project)
        self.assertEqual(issue.creator, self.issue_creator)
        self.assertRedirects(response, reverse("bug_tracker:detail", args=[self.project.pk]))

    def test_issue_update(self):
        self.client.force_login(self.issue_creator)
        response = self.client.post(
            reverse("bug_tracker:issue_update", args=[self.issue.pk]),
                {
                    "title": "Test Issue",
                    "description": "An issue in progress for testing",
                    "status": "in_progress",
                    "priority": "medium",
                    "assignee": self.assignee.pk,
                }
        )

        self.assertEqual(response.status_code, 302)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.title, "Test Issue")
        self.assertEqual(self.issue.description, "An issue in progress for testing")
        self.assertEqual(self.issue.status, "in_progress")
        self.assertEqual(self.issue.creator, self.issue_creator)
        self.assertRedirects(
            response,
            reverse("bug_tracker:issue_detail", args=[self.issue.pk])
        )
    def test_project_owner_can_update_issue(self):
        self.client.force_login(self.project_owner)
        response = self.client.post(
            reverse("bug_tracker:issue_update", args=[self.issue.pk]),
                {
                    "title": "Test Issue",
                    "description": "Testing an issue for project owner.",
                    "status": "in_progress",
                    "priority": "medium",
                    "assignee": self.assignee.pk,
                }
        )

        self.assertEqual(response.status_code, 302)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.title, "Test Issue")
        self.assertEqual(self.issue.description, "Testing an issue for project owner.")
        self.assertEqual(self.issue.status, "in_progress")
        self.assertEqual(self.issue.creator, self.issue_creator)
        self.assertRedirects(
            response,
            reverse("bug_tracker:issue_detail", args=[self.issue.pk])
        )

    def test_non_owner_cannot_update_issue(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("bug_tracker:issue_update", args=[self.issue.pk]),
            {
                "title": "Hacked Issue",
                "description": "Changed by another user",
            }
        )

        self.assertEqual(response.status_code, 403)

        self.issue.refresh_from_db()

        self.assertEqual(self.issue.title, "Test Existing Issue")
        self.assertEqual(self.issue.description, "Existing Issue")

    def test_issue_delete(self):
        self.client.force_login(self.issue_creator)

        response = self.client.post(
            reverse("bug_tracker:issue_delete", args=[self.issue.pk])
        )

        self.assertEqual(response.status_code, 302)
        with self.assertRaises(Issue.DoesNotExist):
            Issue.objects.get(pk=self.issue.pk)

        self.assertRedirects(
            response,
            reverse("bug_tracker:detail", args=[self.project.pk])
        )

    def test_project_owner_can_delete_issue(self):
        self.client.force_login(self.project_owner)

        response = self.client.post(
            reverse("bug_tracker:issue_delete", args=[self.issue.pk])
        )

        self.assertEqual(response.status_code, 302)
        with self.assertRaises(Issue.DoesNotExist):
            Issue.objects.get(pk=self.issue.pk)
        self.assertTrue(
            Project.objects.filter(pk=self.project.pk).exists()
        )
        self.assertRedirects(
            response,
            reverse("bug_tracker:detail", args=[self.project.pk])
        )

    def test_non_owner_cannot_delete_issue(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("bug_tracker:issue_delete", args=[self.issue.pk])
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Issue.objects.filter(pk=self.issue.pk).exists()
        )

    def test_authorized_users_can_update_issue_status(self):
        for user in (self.issue_creator, self.project_owner, self.assignee):
            self.client.force_login(user)

            response = self.client.post(
                reverse("bug_tracker:issue_status_update", args=[self.issue.pk]),
                {
                    "status": "closed",
                }
            )

            self.assertEqual(response.status_code, 302)

            self.issue.refresh_from_db()

            self.assertEqual(self.issue.status, "closed")
            self.assertRedirects(
                response,
                reverse("bug_tracker:issue_detail", args=[self.issue.pk])
            )

    def test_other_user_cannot_update_issue_status(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("bug_tracker:issue_status_update", args=[self.issue.pk]),
            {
                "status": "closed",
            }
        )

        self.assertEqual(response.status_code, 403)
        
        self.issue.refresh_from_db()
        
        self.assertEqual(self.issue.status, "open")


class CommentTest(TestCase):

    def setUp(self):
        user_model = get_user_model()
    
        self.project_owner = user_model.objects.create_user(
            username="project-owner",
            password="test-password"
        )
        self.issue_creator = user_model.objects.create_user(
            username="issue_creator",
            password="test-password"
        )
        self.comment_author = user_model.objects.create_user(
            username="comment_author",
            password="test-password"
        )
        self.other_user = get_user_model().objects.create_user(
            username="other-user",
            password="test-password"
        )
    
        self.project = Project.objects.create(
            name="Existing Project",
            description="An existing project",
            creator=self.project_owner
        )
    
        self.issue = Issue.objects.create(
            title="Test Existing Issue",
            description="Existing Issue",
            creator=self.issue_creator,
            project=self.project,
        )

        self.comment = Comment.objects.create(
            issue= self.issue,
            author = self.comment_author,
            content = "A comment on an issue.",
        )

    def test_issue_detail_collapses_replies_and_counts_them_separately(self):
        self.client.force_login(self.issue_creator)
        url = reverse("bug_tracker:issue_detail", args=[self.issue.pk])

        response = self.client.get(url)
        self.assertEqual(response.context["root_comment_count"], 1)
        self.assertNotContains(response, '<details class="comment-replies">')

        Comment.objects.create(
            issue=self.issue,
            author=self.other_user,
            parent=self.comment,
            content="A reply to the comment.",
        )
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["root_comment_count"], 1)
        self.assertContains(response, '<details class="comment-replies">')
        self.assertContains(
            response,
            '<summary class="comment-replies-summary">1 reply</summary>',
            html=True,
        )
        self.assertNotContains(response, '<details class="comment-replies" open>')

    def test_issue_detail_shows_comment_count_footer_without_page_controls(self):
        Comment.objects.create(
            issue=self.issue,
            author=self.other_user,
            content="Another top-level comment.",
        )
        self.client.force_login(self.issue_creator)

        response = self.client.get(
            reverse("bug_tracker:issue_detail", args=[self.issue.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Showing 1 to 2")
        self.assertContains(response, "of 2 comments.")
        self.assertNotContains(response, 'aria-label="Issue comment pagination"')

    def test_reply_actions_follow_comment_permissions(self):
        reply = Comment.objects.create(
            issue=self.issue,
            author=self.other_user,
            parent=self.comment,
            content="A reply to the comment.",
        )
        issue_detail_url = reverse(
            "bug_tracker:issue_detail",
            args=[self.issue.pk],
        )
        edit_url = reverse("bug_tracker:comment_update", args=[reply.pk])
        delete_url = reverse("bug_tracker:comment_delete", args=[reply.pk])

        self.client.force_login(self.other_user)
        response = self.client.get(issue_detail_url)
        self.assertContains(response, edit_url)
        self.assertContains(response, delete_url)

        self.client.force_login(self.project_owner)
        response = self.client.get(issue_detail_url)
        self.assertNotContains(response, edit_url)
        self.assertContains(response, delete_url)

        self.client.force_login(self.issue_creator)
        response = self.client.get(issue_detail_url)
        self.assertNotContains(response, edit_url)
        self.assertNotContains(response, delete_url)

    def test_reply_edit_and_delete_pages_use_reply_labels(self):
        reply = Comment.objects.create(
            issue=self.issue,
            author=self.comment_author,
            parent=self.comment,
            content="A reply to the comment.",
        )
        self.client.force_login(self.comment_author)

        edit_response = self.client.get(
            reverse("bug_tracker:comment_update", args=[reply.pk])
        )
        self.assertContains(edit_response, "Edit reply")
        self.assertContains(edit_response, "Save Reply")

        delete_response = self.client.get(
            reverse("bug_tracker:comment_delete", args=[reply.pk])
        )
        self.assertContains(delete_response, "Delete Reply")
        self.assertContains(delete_response, "delete this reply")
        self.assertNotContains(
            delete_response,
            "delete all its related replies",
        )

    def test_reply_creation_sets_parent(self):
        self.client.force_login(self.other_user)
        create_url = (
            f"{reverse('bug_tracker:comment_create', args=[self.issue.pk])}"
            f"?parent_id={self.comment.pk}"
        )

        response = self.client.post(
            create_url,
            {"content": "A new reply."},
        )

        self.assertRedirects(
            response,
            reverse("bug_tracker:issue_detail", args=[self.issue.pk]),
        )
        reply = Comment.objects.get(content="A new reply.")
        self.assertEqual(reply.issue, self.issue)
        self.assertEqual(reply.author, self.other_user)
        self.assertEqual(reply.parent, self.comment)

    def test_reply_creation_rejects_parent_from_another_issue(self):
        other_issue = Issue.objects.create(
            title="Another Issue",
            description="A different issue",
            creator=self.issue_creator,
            project=self.project,
        )
        other_issue_comment = Comment.objects.create(
            issue=other_issue,
            author=self.comment_author,
            content="Comment on another issue.",
        )
        self.client.force_login(self.other_user)
        create_url = (
            f"{reverse('bug_tracker:comment_create', args=[self.issue.pk])}"
            f"?parent_id={other_issue_comment.pk}"
        )

        response = self.client.post(
            create_url,
            {"content": "Invalid cross-issue reply."},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            Comment.objects.filter(content="Invalid cross-issue reply.").exists()
        )

    def test_reply_creation_rejects_reply_as_parent(self):
        existing_reply = Comment.objects.create(
            issue=self.issue,
            author=self.comment_author,
            parent=self.comment,
            content="An existing reply.",
        )
        self.client.force_login(self.other_user)
        create_url = (
            f"{reverse('bug_tracker:comment_create', args=[self.issue.pk])}"
            f"?parent_id={existing_reply.pk}"
        )

        response = self.client.post(
            create_url,
            {"content": "A nested reply."},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            Comment.objects.filter(content="A nested reply.").exists()
        )

    def test_anonymous_user_cannot_create_reply(self):
        create_url = (
            f"{reverse('bug_tracker:comment_create', args=[self.issue.pk])}"
            f"?parent_id={self.comment.pk}"
        )

        response = self.client.post(
            create_url,
            {"content": "Anonymous reply."},
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("bug_tracker:login"), response["Location"])
        self.assertFalse(
            Comment.objects.filter(content="Anonymous reply.").exists()
        )

    def test_deleting_parent_comment_cascades_to_replies(self):
        reply = Comment.objects.create(
            issue=self.issue,
            author=self.other_user,
            parent=self.comment,
            content="A reply to be deleted with its parent.",
        )
        self.client.force_login(self.comment_author)

        response = self.client.post(
            reverse("bug_tracker:comment_delete", args=[self.comment.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            Comment.objects.filter(pk__in=[self.comment.pk, reply.pk]).exists()
        )

    def test_comment_creation(self):
        for user in (self.project_owner, self.issue_creator, self.comment_author):
            self.client.force_login(user)

            response = self.client.post(
                reverse("bug_tracker:comment_create", args=[self.issue.pk]),
                {
                    "content": "Test Comment",
                }
            )

            self.assertEqual(response.status_code, 302)
            
            self.assertTrue(
                Comment.objects.filter(
                    content="Test Comment",
                    author=user,
                    issue=self.issue
                ).exists()
            )
            
            self.assertRedirects(response, reverse("bug_tracker:issue_detail", args=[self.issue.pk]))

    def test_comment_update(self):
        self.client.force_login(self.comment_author)
        response = self.client.post(
            reverse("bug_tracker:comment_update", args=[self.comment.pk]),
                {
                    "content": "Updating comment test.",
                }
        )
        
        self.assertEqual(response.status_code, 302)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.content, "Updating comment test.")
        self.assertEqual(self.comment.author, self.comment_author)
        self.assertRedirects(
            response,
            reverse("bug_tracker:issue_detail", args=[self.issue.pk])
        )

    def test_non_owner_cannot_update_comment(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("bug_tracker:comment_update", args=[self.comment.pk]),
            {
                "content": "Hacked Comment",
            }
        )

        self.assertEqual(response.status_code, 403)

        self.comment.refresh_from_db()

        self.assertEqual(self.comment.content, "A comment on an issue.")

    def test_project_owner_cannot_update_comment(self):
        self.client.force_login(self.project_owner)

        response = self.client.post(
            reverse("bug_tracker:comment_update", args=[self.comment.pk]),
            {
                "content": "Project owner updating comment test.",
            }
        )

        self.assertEqual(response.status_code, 403)
        self.comment.refresh_from_db()

        self.assertEqual(self.comment.content, "A comment on an issue.")
    def test_comment_delete(self):
        for user in (self.comment_author, self.project_owner):
            comment = Comment.objects.create(
                issue=self.issue,
                author=self.comment_author,
                content="A comment on an issue."
            )
            self.client.force_login(user)

            response = self.client.post(
                reverse("bug_tracker:comment_delete", args=[comment.pk])
            )
            self.assertEqual(response.status_code, 302)
            with self.assertRaises(Comment.DoesNotExist):
                Comment.objects.get(pk=comment.pk)

            self.assertRedirects(
                response,
                reverse("bug_tracker:issue_detail", args=[self.issue.pk])
            )

    def test_non_owner_cannot_delete_comment(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("bug_tracker:comment_delete", args=[self.comment.pk])
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Comment.objects.filter(pk=self.comment.pk).exists()
        )

    def test_anonymous_user_cannot_create_comment(self):
        response = self.client.post(
            reverse("bug_tracker:comment_create", args=[self.issue.pk]),
            {
                "content": "Anonymous comment test.",
            }
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            Comment.objects.filter(
                content="Anonymous comment test."
            ).exists()
        )