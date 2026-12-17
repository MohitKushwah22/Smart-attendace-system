import hashlib
import os
import re
import smtplib
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import urlsplit

from app import create_app
from extensions import db
from models.password_reset import PasswordResetToken
from models.user import User
from services.email_service import send_password_reset_email


class PasswordResetTests(unittest.TestCase):
    def setUp(self):
        self.logging_patch = patch('app._setup_logging')
        self.logging_patch.start()
        self.app = create_app('testing')
        self.app.config.update(
            PASSWORD_RESET_RATE_EMAIL_LIMIT=3,
            PASSWORD_RESET_RATE_IP_LIMIT=20,
            MAIL_SERVER='smtp.example.test',
            MAIL_PORT=587,
            MAIL_USE_TLS=True,
            MAIL_USERNAME='mailer@example.test',
            MAIL_PASSWORD='test-mail-secret',
            MAIL_DEFAULT_SENDER='noreply@example.test',
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            db.session.query(PasswordResetToken).delete()
            db.session.query(User).delete()
            db.session.commit()
            self.admin = User(name='Test Admin', email='admin@example.test', role='admin')
            self.admin.set_password('old-admin-password')
            self.teacher = User(
                name='Test Teacher',
                email='teacher@example.test',
                role='teacher',
            )
            self.teacher.set_password('old-teacher-password')
            db.session.add_all([self.admin, self.teacher])
            db.session.commit()
            self.admin_id = self.admin.id
            self.teacher_id = self.teacher.id

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
        self.logging_patch.stop()

    def _csrf(self, response):
        match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
        self.assertIsNotNone(match)
        return match.group(1).decode('ascii')

    def _request_reset(self, role, email):
        endpoint = '/admin/forgot-password' if role == 'admin' else '/forgot-password'
        page = self.client.get(endpoint)
        with patch('routes.auth.send_password_reset_email') as send_email:
            response = self.client.post(endpoint, data={
                'email': email,
                'csrf_token': self._csrf(page),
            })
        self.last_send_email = send_email
        return response

    def _send_reset_and_get_url(self, role, email):
        response = self._request_reset(role, email)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'If an eligible account exists', response.data)
        self.last_send_email.assert_called_once()
        return self.last_send_email.call_args.args[2]

    def test_role_specific_requests_do_not_disclose_account_existence(self):
        generic_response = self._request_reset('teacher', 'unknown@example.test')
        self.assertEqual(generic_response.status_code, 200)
        self.assertIn(b'If an eligible account exists', generic_response.data)

        admin_request = self._request_reset('teacher', 'admin@example.test')
        self.assertFalse(self.last_send_email.called)
        teacher_request = self._request_reset('admin', 'teacher@example.test')
        self.assertFalse(self.last_send_email.called)
        self.assertIn(b'If an eligible account exists', admin_request.data)
        self.assertIn(b'If an eligible account exists', teacher_request.data)

    def test_teacher_reset_hashes_password_and_token_is_single_use(self):
        reset_url = self._send_reset_and_get_url('teacher', 'teacher@example.test')
        token = urlsplit(reset_url).path.rsplit('/', 1)[-1]
        with self.app.app_context():
            token_record = PasswordResetToken.query.filter_by(
                user_id=self.teacher_id
            ).one()
            self.assertEqual(
                token_record.token_hash,
                hashlib.sha256(token.encode('utf-8')).hexdigest(),
            )
            self.assertNotEqual(token_record.token_hash, token)
            self.assertLessEqual(
                token_record.expires_at - token_record.created_at,
                timedelta(minutes=15),
            )

        page = self.client.get(reset_url)
        self.assertEqual(page.headers.get('Cache-Control'), 'no-store')
        self.assertEqual(page.headers.get('Referrer-Policy'), 'no-referrer')
        csrf = self._csrf(page)
        no_csrf = self.client.post(reset_url, data={
            'password': 'StrongPass123',
            'confirm_password': 'StrongPass123',
        })
        self.assertEqual(no_csrf.status_code, 400)
        weak = self.client.post(reset_url, data={
            'password': 'short',
            'confirm_password': 'short',
            'csrf_token': csrf,
        })
        self.assertEqual(weak.status_code, 400)
        mismatch = self.client.post(reset_url, data={
            'password': 'StrongPass123',
            'confirm_password': 'DifferentPass123',
            'csrf_token': csrf,
        })
        self.assertEqual(mismatch.status_code, 400)

        response = self.client.post(reset_url, data={
            'password': 'StrongPass123',
            'confirm_password': 'StrongPass123',
            'csrf_token': csrf,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/login'))
        with self.app.app_context():
            teacher = db.session.get(User, self.teacher_id)
            self.assertTrue(teacher.check_password('StrongPass123'))
            self.assertNotEqual(teacher.password_hash, 'StrongPass123')

        self.assertEqual(self.client.get(reset_url).status_code, 302)
        login = self.client.post('/login', data={
            'email': 'teacher@example.test',
            'password': 'StrongPass123',
        })
        self.assertEqual(login.status_code, 302)

    def test_admin_reset_works_only_for_admin_login(self):
        reset_url = self._send_reset_and_get_url('admin', 'admin@example.test')
        self.assertIn('/reset-password/admin/', reset_url)
        page = self.client.get(reset_url)
        response = self.client.post(reset_url, data={
            'password': 'NewAdminPass123',
            'confirm_password': 'NewAdminPass123',
            'csrf_token': self._csrf(page),
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/admin-login'))

        admin_login = self.client.post('/admin-login', data={
            'email': 'admin@example.test',
            'password': 'NewAdminPass123',
        })
        self.assertEqual(admin_login.status_code, 302)
        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            self.assertTrue(admin.is_admin)
            self.assertTrue(admin.check_password('NewAdminPass123'))

    def test_admin_login_is_case_insensitive_and_logout_returns_to_admin_login(self):
        response = self.client.post('/admin-login', data={
            'email': 'ADMIN@EXAMPLE.TEST',
            'password': 'old-admin-password',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/dashboard'))
        self.assertEqual(self.client.get('/dashboard').status_code, 200)

        logout = self.client.get('/logout')
        self.assertEqual(logout.status_code, 302)
        self.assertTrue(logout.location.endswith('/admin-login'))

    def test_admin_login_rejects_incorrect_password(self):
        response = self.client.post('/admin-login', data={
            'email': 'admin@example.test',
            'password': 'incorrect-password',
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid email or password.', response.data)
        dashboard = self.client.get('/dashboard')
        self.assertEqual(dashboard.status_code, 302)

    def test_admin_and_teacher_login_routes_enforce_their_roles(self):
        admin_on_teacher_route = self.client.post('/login', data={
            'email': 'admin@example.test',
            'password': 'old-admin-password',
        })
        self.assertIn(b'Admin accounts must use the Admin Login.', admin_on_teacher_route.data)

        teacher_on_admin_route = self.client.post('/admin-login', data={
            'email': 'teacher@example.test',
            'password': 'old-teacher-password',
        })
        self.assertIn(b'Only admin accounts can login here.', teacher_on_admin_route.data)

        teacher_login = self.client.post('/login', data={
            'email': 'teacher@example.test',
            'password': 'old-teacher-password',
        })
        self.assertEqual(teacher_login.status_code, 302)
        self.assertTrue(teacher_login.location.endswith('/dashboard'))

    def test_admin_credentials_command_creates_and_updates_without_duplicates(self):
        with self.app.app_context():
            db.session.delete(db.session.get(User, self.admin_id))
            db.session.commit()

        runner = self.app.test_cli_runner()
        with patch.dict(os.environ, {
            'ADMIN_EMAIL': 'admin@example.test',
            'ADMIN_PASSWORD': 'FirstAdminPass123',
            'ADMIN_NAME': 'Test Admin',
        }):
            created = runner.invoke(args=['set-admin-credentials'])
        self.assertEqual(created.exit_code, 0, created.output)
        self.assertIn('Admin credentials saved.', created.output)

        with patch.dict(os.environ, {
            'ADMIN_EMAIL': 'ADMIN@EXAMPLE.TEST',
            'ADMIN_PASSWORD': 'UpdatedAdminPass123',
            'ADMIN_NAME': 'Test Admin',
        }):
            updated = runner.invoke(args=['set-admin-credentials'])
        self.assertEqual(updated.exit_code, 0, updated.output)
        self.assertIn('Admin credentials saved.', updated.output)

        with self.app.app_context():
            admins = User.query.filter_by(role='admin').all()
            self.assertEqual(len(admins), 1)
            self.assertEqual(admins[0].email, 'ADMIN@EXAMPLE.TEST')
            self.assertTrue(admins[0].check_password('UpdatedAdminPass123'))

    def test_admin_login_rejects_passwords_over_bcrypt_limit(self):
        response = self.client.post('/admin-login', data={
            'email': 'admin@example.test',
            'password': 'x' * 73,
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid email or password.', response.data)

    def test_expired_and_cross_role_tokens_are_rejected(self):
        reset_url = self._send_reset_and_get_url('admin', 'admin@example.test')
        token = urlsplit(reset_url).path.rsplit('/', 1)[-1]
        teacher_path = f'/reset-password/teacher/{token}'
        self.assertEqual(self.client.get(teacher_path).status_code, 302)

        with self.app.app_context():
            token_record = PasswordResetToken.query.filter_by(
                user_id=self.admin_id
            ).one()
            token_record.expires_at = datetime.utcnow() - timedelta(seconds=1)
            db.session.commit()
        self.assertEqual(self.client.get(reset_url).status_code, 302)

    def test_rate_limit_applies_without_disclosing_account_existence(self):
        self.app.config['PASSWORD_RESET_RATE_EMAIL_LIMIT'] = 1
        first = self._request_reset('teacher', 'teacher@example.test')
        second = self._request_reset('teacher', 'teacher@example.test')
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)
        self.assertIn(b'Please wait before requesting another reset link', second.data)

    def test_reset_forms_reject_requests_without_csrf(self):
        response = self.client.post('/forgot-password', data={
            'email': 'teacher@example.test',
        })
        self.assertEqual(response.status_code, 400)

    def test_delivery_failure_keeps_generic_response_and_discards_token(self):
        page = self.client.get('/forgot-password')
        with patch(
            'routes.auth.send_password_reset_email',
            side_effect=smtplib.SMTPException('private delivery detail'),
        ) as send_email:
            response = self.client.post('/forgot-password', data={
                'email': 'teacher@example.test',
                'csrf_token': self._csrf(page),
            })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'If an eligible account exists', response.data)
        send_email.assert_called_once()
        with self.app.app_context():
            self.assertEqual(PasswordResetToken.query.count(), 0)

    def test_smtp_message_uses_tls_and_contains_no_password(self):
        smtp = MagicMock()
        smtp_context = MagicMock()
        smtp_context.__enter__.return_value = smtp
        mail_app = SimpleNamespace(config={
            'MAIL_SERVER': 'smtp.example.test',
            'MAIL_PORT': 587,
            'MAIL_USE_TLS': True,
            'MAIL_USERNAME': 'mailer@example.test',
            'MAIL_PASSWORD': 'mail-secret',
            'MAIL_DEFAULT_SENDER': 'noreply@example.test',
        })
        with patch('services.email_service.smtplib.SMTP', return_value=smtp_context):
            send_password_reset_email(
                mail_app,
                'teacher@example.test',
                'https://attendance.example/reset-password/teacher/token',
                'teacher',
            )
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with('mailer@example.test', 'mail-secret')
        message = smtp.send_message.call_args.args[0]
        self.assertIn('https://attendance.example/reset-password/teacher/token', message.get_content())
        self.assertNotIn('mail-secret', message.get_content())
        self.assertNotIn('password:', message.get_content().lower())


if __name__ == '__main__':
    unittest.main()
