from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.projects.models import Project, ProjectMilestone, ProjectDocument
from apps.services.models import Service

User = get_user_model()


class ProjectViewTestMixin:
    def setUp(self):
        self.user = User.objects.create_user(
            username='testmanager', password='pass12345', role='project_manager'
        )
        self.client_obj = Client.objects.create(
            name='Test Client', email='client@test.com', phone='+243000',
            contact_person='Contact', created_by=self.user,
        )
        self.service = Service.objects.create(
            name='Test Service', slug='test-service',
            category='development', description='A test service',
        )
        self.project = Project.objects.create(
            name='Test Project', client=self.client_obj, description='Desc',
            budget=10000, start_date=date.today(),
            deadline=date.today() + timedelta(days=90),
            project_manager=self.user, service=self.service,
            status='active', priority='high',
        )
        self.milestone = ProjectMilestone.objects.create(
            project=self.project, title='Phase 1',
            due_date=date.today() + timedelta(days=30),
        )
        self.client.force_login(self.user)


class ProjectListViewTests(ProjectViewTestMixin, TestCase):
    def test_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('projects:list'))
        self.assertEqual(response.status_code, 302)

    def test_list_returns_200(self):
        response = self.client.get(reverse('projects:list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Project')

    def test_search_filter(self):
        response = self.client.get(reverse('projects:list') + '?search=Test+Project')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Project')

    def test_status_filter(self):
        response = self.client.get(reverse('projects:list') + '?status=active')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Project')

    def test_empty_result(self):
        response = self.client.get(reverse('projects:list') + '?search=nonexistent')
        self.assertEqual(response.status_code, 200)


class ProjectDetailViewTests(ProjectViewTestMixin, TestCase):
    def test_detail_returns_200(self):
        response = self.client.get(reverse('projects:detail', kwargs={'pk': self.project.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Project')
        self.assertContains(response, 'Phase 1')


class ProjectCreateViewTests(ProjectViewTestMixin, TestCase):
    def test_create_returns_form(self):
        response = self.client.get(reverse('projects:create'))
        self.assertEqual(response.status_code, 200)

    def test_create_post(self):
        response = self.client.post(reverse('projects:create'), {
            'name': 'New Project',
            'client': self.client_obj.pk,
            'service': self.service.pk,
            'description': 'New desc',
            'budget': 5000,
            'currency': 'USD',
            'billing_model': 'fixed_price',
            'start_date': date.today().isoformat(),
            'deadline': (date.today() + timedelta(days=60)).isoformat(),
            'status': 'draft',
            'priority': 'medium',
            'project_manager': self.user.pk,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Project.objects.filter(name='New Project').exists())


class ProjectUpdateViewTests(ProjectViewTestMixin, TestCase):
    def test_update_returns_form(self):
        response = self.client.get(reverse('projects:edit', kwargs={'pk': self.project.pk}))
        self.assertEqual(response.status_code, 200)

    def test_update_post(self):
        response = self.client.post(reverse('projects:edit', kwargs={'pk': self.project.pk}), {
            'name': 'Updated Project',
            'client': self.client_obj.pk,
            'service': self.service.pk,
            'description': 'Updated desc',
            'budget': 15000,
            'currency': 'USD',
            'billing_model': 'fixed_price',
            'total_expenses': 0,
            'progress_percent': 50,
            'start_date': date.today().isoformat(),
            'deadline': (date.today() + timedelta(days=90)).isoformat(),
            'status': 'active',
            'priority': 'high',
            'project_manager': self.user.pk,
        })
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, 'Updated Project')


class ProjectDeleteViewTests(ProjectViewTestMixin, TestCase):
    def test_delete_post(self):
        response = self.client.post(reverse('projects:delete', kwargs={'pk': self.project.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())


class MilestoneViewTests(ProjectViewTestMixin, TestCase):
    def test_create_milestone(self):
        response = self.client.post(
            reverse('projects:milestone_create', kwargs={'project_pk': self.project.pk}),
            {'title': 'Phase 2', 'due_date': (date.today() + timedelta(days=60)).isoformat()},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(ProjectMilestone.objects.filter(title='Phase 2').exists())

    def test_update_milestone(self):
        response = self.client.post(
            reverse('projects:milestone_edit', kwargs={'pk': self.milestone.pk}),
            {
                'title': 'Phase 1 Updated',
                'due_date': (date.today() + timedelta(days=30)).isoformat(),
                'completed': True,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.milestone.refresh_from_db()
        self.assertTrue(self.milestone.completed)

    def test_delete_milestone(self):
        response = self.client.post(
            reverse('projects:milestone_delete', kwargs={'pk': self.milestone.pk})
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ProjectMilestone.objects.filter(pk=self.milestone.pk).exists())
