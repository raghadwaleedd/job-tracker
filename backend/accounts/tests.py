from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework.test import APITestCase

User = get_user_model()


class UserModelTests(APITestCase):
    def test_email_is_stored_lowercase(self):
        user = User.objects.create_user("Ali@Example.com", "pass-12345-xyz")
        self.assertEqual(user.email, "ali@example.com")

    def test_email_unique_regardless_of_case_in_database(self):
        User.objects.create_user("a@example.com", "pass-12345-xyz")
        User(email="A@EXAMPLE.COM").set_password("x")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([User(email="A@EXAMPLE.COM")])


class AuthApiTests(APITestCase):
    def test_register_logs_in_and_me_works(self):
        res = self.client.post("/api/auth/register/",
                               {"email": "new@example.com", "password": "pass-12345-xyz"},
                               format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(self.client.get("/api/auth/me/").data["email"], "new@example.com")

    def test_register_duplicate_email_different_case(self):
        User.objects.create_user("dup@example.com", "pass-12345-xyz")
        res = self.client.post("/api/auth/register/",
                               {"email": "DUP@example.com", "password": "pass-12345-xyz"},
                               format="json")
        self.assertEqual(res.status_code, 400)

    def test_weak_password_rejected(self):
        res = self.client.post("/api/auth/register/",
                               {"email": "weak@example.com", "password": "123"},
                               format="json")
        self.assertEqual(res.status_code, 400)

    def test_login_wrong_password(self):
        User.objects.create_user("u@example.com", "pass-12345-xyz")
        res = self.client.post("/api/auth/login/",
                               {"email": "u@example.com", "password": "wrong"},
                               format="json")
        self.assertEqual(res.status_code, 400)

    def test_login_is_case_insensitive_on_email(self):
        User.objects.create_user("u@example.com", "pass-12345-xyz")
        res = self.client.post("/api/auth/login/",
                               {"email": "U@Example.com", "password": "pass-12345-xyz"},
                               format="json")
        self.assertEqual(res.status_code, 200)

    def test_me_requires_login(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)

    def test_logout(self):
        User.objects.create_user("u@example.com", "pass-12345-xyz")
        self.client.post("/api/auth/login/",
                         {"email": "u@example.com", "password": "pass-12345-xyz"},
                         format="json")
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)
