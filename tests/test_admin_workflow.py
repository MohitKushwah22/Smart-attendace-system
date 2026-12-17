import re
import unittest
from unittest.mock import patch

from app import create_app
from extensions import db
from models.user import User


class AdminWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.logging_patch = patch('app._setup_logging')
        self.logging_patch.start()
        self.app = create_app('testing')
        self.client = self.app.test_client()
        with self.app.app_context():
            db.session.query(User).delete()
            db.session.commit()
            self.admin = User(
                name='Test Admin',
                email='old-admin@example.test',
                role='admin',
            )
            self.admin.set_password('ExistingAdminPass123')
            self.teacher = User(
                name='Test Teacher',
                email='teacher@example.test',
                role='teacher',
            )
            self.teacher.set_password('ExistingTeacherPass123')
            db.session.add_all([self.admin, self.teacher])
            db.session.commit()
            self.admin_id = self.admin.id
            self.password_hash = self.admin.password_hash

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
        self.logging_patch.stop()

    def test_admin_email_update_login_dashboard_features_and_logout(self):
        login_page = self.client.get('/admin-login')
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b'Admin Login', login_page.data)

        old_login = self.client.post('/admin-login', data={
            'email': 'old-admin@example.test',
            'password': 'ExistingAdminPass123',
        })
        self.assertEqual(old_login.status_code, 302)
        self.assertTrue(old_login.location.endswith('/dashboard'))
        self.assertEqual(self.client.get('/dashboard').status_code, 200)

        profile = self.client.get('/admin/profile')
        self.assertEqual(profile.status_code, 200)
        for path in ('/students', '/admin/', '/reports', '/timetable', '/admin/profile'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

        csrf_match = re.search(rb'name="csrf_token" value="([^"]+)"', profile.data)
        self.assertIsNotNone(csrf_match)
        update = self.client.post('/admin/profile', data={
            'name': 'Test Admin',
            'email': 'mohitkushwah221mk@gmail.com',
            'csrf_token': csrf_match.group(1).decode('ascii'),
        })
        self.assertEqual(update.status_code, 302)
        self.assertTrue(update.location.endswith('/admin/profile'))
        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            self.assertEqual(admin.email, 'mohitkushwah221mk@gmail.com')
            self.assertEqual(admin.password_hash, self.password_hash)
        self.assertEqual(self.client.get('/dashboard').status_code, 200)

        logout = self.client.get('/logout')
        self.assertEqual(logout.status_code, 302)
        self.assertTrue(logout.location.endswith('/admin-login'))
        self.assertEqual(self.client.get('/admin-login').status_code, 200)

        rejected_old_login = self.client.post('/admin-login', data={
            'email': 'old-admin@example.test',
            'password': 'ExistingAdminPass123',
        })
        self.assertEqual(rejected_old_login.status_code, 200)
        self.assertIn(b'Invalid email or password.', rejected_old_login.data)

        new_login = self.client.post('/admin-login', data={
            'email': 'mohitkushwah221mk@gmail.com',
            'password': 'ExistingAdminPass123',
        })
        self.assertEqual(new_login.status_code, 302)
        self.assertTrue(new_login.location.endswith('/dashboard'))
        self.assertEqual(self.client.get('/dashboard').status_code, 200)

        final_logout = self.client.get('/logout')
        self.assertEqual(final_logout.status_code, 302)
        self.assertTrue(final_logout.location.endswith('/admin-login'))

    def test_profile_rejects_email_used_by_another_account(self):
        self.client.post('/admin-login', data={
            'email': 'old-admin@example.test',
            'password': 'ExistingAdminPass123',
        })
        profile = self.client.get('/admin/profile')
        csrf_match = re.search(rb'name="csrf_token" value="([^"]+)"', profile.data)
        self.assertIsNotNone(csrf_match)
        response = self.client.post('/admin/profile', data={
            'name': 'Test Admin',
            'email': 'teacher@example.test',
            'csrf_token': csrf_match.group(1).decode('ascii'),
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'already assigned to another account', response.data)
        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            self.assertEqual(admin.email, 'old-admin@example.test')
            self.assertEqual(admin.password_hash, self.password_hash)

    def test_profile_rejects_missing_csrf_token(self):
        self.client.post('/admin-login', data={
            'email': 'old-admin@example.test',
            'password': 'ExistingAdminPass123',
        })
        response = self.client.post('/admin/profile', data={
            'name': 'Test Admin',
            'email': 'mohitkushwah221mk@gmail.com',
        })
        self.assertEqual(response.status_code, 400)
        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            self.assertEqual(admin.email, 'old-admin@example.test')
            self.assertEqual(admin.password_hash, self.password_hash)


if __name__ == '__main__':
    unittest.main()
