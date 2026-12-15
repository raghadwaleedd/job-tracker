from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

User = get_user_model()

PASSWORD = "pass-12345-xyz"
# Django hashes passwords slowly on purpose. A fast hasher makes the tests quicker,
# and it only applies while the tests run.
FAST_HASHER = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class UserModelTests(APITestCase):
    def test_email_is_stored_lowercase(self):
        user = User.objects.create_user("Ali@Example.com", PASSWORD)
        self.assertEqual(user.email, "ali@example.com")

    def test_email_is_required(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", PASSWORD)

    def test_password_is_hashed(self):
        user = User.objects.create_user("a@example.com", PASSWORD)
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_superuser_flags(self):
        admin = User.objects.create_superuser("root@example.com", PASSWORD)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_email_unique_regardless_of_case_in_database(self):
        User.objects.create_user("a@example.com", PASSWORD)
        # bulk_create skips create_user, so this tests the database constraint itself
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([User(email="A@EXAMPLE.COM")])


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class AuthApiTests(APITestCase):
    def setUp(self):
        cache.clear()

    def login(self, email="u@example.com", password=PASSWORD):
        return self.client.post("/api/auth/login/",
                                {"email": email, "password": password}, format="json")

    # ---------- register ----------

    def test_register_logs_in_and_me_works(self):
        res = self.client.post("/api/auth/register/",
                               {"email": "new@example.com", "password": PASSWORD},
                               format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(self.client.get("/api/auth/me/").data["email"], "new@example.com")

    def test_register_response_contains_only_email(self):
        res = self.client.post("/api/auth/register/",
                               {"email": "new@example.com", "password": PASSWORD},
                               format="json")
        self.assertEqual(set(res.data), {"email"})

    def test_register_stores_lowercase_email(self):
        self.client.post("/api/auth/register/",
                         {"email": "New@Example.com", "password": PASSWORD}, format="json")
        self.assertTrue(User.objects.filter(email="new@example.com").exists())

    def test_register_duplicate_email_different_case(self):
        User.objects.create_user("dup@example.com", PASSWORD)
        res = self.client.post("/api/auth/register/",
                               {"email": "DUP@example.com", "password": PASSWORD},
                               format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(User.objects.filter(email__iexact="dup@example.com").count(), 1)

    def test_weak_password_rejected(self):
        res = self.client.post("/api/auth/register/",
                               {"email": "weak@example.com", "password": "123"},
                               format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.data)

    def test_invalid_email_rejected(self):
        res = self.client.post("/api/auth/register/",
                               {"email": "not-an-email", "password": PASSWORD},
                               format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.data)

    # ---------- login ----------

    def test_login_ok(self):
        User.objects.create_user("u@example.com", PASSWORD)
        res = self.login()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["email"], "u@example.com")

    def test_login_wrong_password(self):
        User.objects.create_user("u@example.com", PASSWORD)
        self.assertEqual(self.login(password="wrong").status_code, 400)

    def test_login_does_not_reveal_whether_email_exists(self):
        User.objects.create_user("u@example.com", PASSWORD)
        wrong_password = self.login(password="wrong")
        unknown_email = self.login(email="nobody@example.com")
        self.assertEqual(wrong_password.status_code, 400)
        self.assertEqual(unknown_email.status_code, 400)
        self.assertEqual(wrong_password.data, unknown_email.data)

    def test_login_is_case_insensitive_on_email(self):
        User.objects.create_user("u@example.com", PASSWORD)
        self.assertEqual(self.login(email="U@Example.com").status_code, 200)

    def test_inactive_user_cannot_log_in(self):
        User.objects.create_user("u@example.com", PASSWORD, is_active=False)
        self.assertEqual(self.login().status_code, 400)

    # ---------- me and logout ----------

    def test_me_requires_login(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)

    def test_logout(self):
        User.objects.create_user("u@example.com", PASSWORD)
        self.login()
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)

    def test_logout_requires_login(self):
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 403)

    # ---------- csrf endpoint ----------

    def test_csrf_endpoint_sets_cookie(self):
        res = self.client.get("/api/auth/csrf/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("csrftoken", res.cookies)


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class ThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_login_is_throttled(self):
        body = {"email": "u@example.com", "password": "wrong"}
        for _ in range(10):
            res = self.client.post("/api/auth/login/", body, format="json")
            self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.post("/api/auth/login/", body, format="json").status_code, 429)

    def test_register_is_throttled(self):
        for i in range(10):
            client = APIClient()
            res = client.post("/api/auth/register/",
                              {"email": f"user{i}@example.com", "password": PASSWORD},
                              format="json")
            self.assertEqual(res.status_code, 201)
        res = APIClient().post("/api/auth/register/",
                               {"email": "user99@example.com", "password": PASSWORD},
                               format="json")
        self.assertEqual(res.status_code, 429)

    def test_login_throttle_does_not_block_register(self):
        body = {"email": "u@example.com", "password": "wrong"}
        for _ in range(11):
            self.client.post("/api/auth/login/", body, format="json")
        res = self.client.post("/api/auth/register/",
                               {"email": "fresh@example.com", "password": PASSWORD},
                               format="json")
        self.assertEqual(res.status_code, 201)


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class CsrfTests(APITestCase):
    """The default test client skips CSRF checks, so these tests turn them on."""

    def setUp(self):
        cache.clear()

    def test_login_needs_csrf_token(self):
        User.objects.create_user("u@example.com", PASSWORD)
        client = APIClient(enforce_csrf_checks=True)
        body = {"email": "u@example.com", "password": PASSWORD}

        self.assertEqual(client.post("/api/auth/login/", body, format="json").status_code, 403)

        client.get("/api/auth/csrf/")
        token = client.cookies["csrftoken"].value
        res = client.post("/api/auth/login/", body, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(res.status_code, 200)

    def test_register_needs_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)
        body = {"email": "new@example.com", "password": PASSWORD}

        self.assertEqual(client.post("/api/auth/register/", body, format="json").status_code, 403)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

        client.get("/api/auth/csrf/")
        token = client.cookies["csrftoken"].value
        res = client.post("/api/auth/register/", body, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(res.status_code, 201)

    def test_wrong_csrf_token_is_rejected(self):
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/auth/csrf/")
        res = client.post("/api/auth/login/",
                          {"email": "u@example.com", "password": PASSWORD},
                          format="json", HTTP_X_CSRFTOKEN="not-the-real-token")
        self.assertEqual(res.status_code, 403)