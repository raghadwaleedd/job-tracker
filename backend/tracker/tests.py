import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Application, Resume

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(TEMP_MEDIA, ignore_errors=True)


def app_payload(**extra):
    data = {"company_name": "Acme", "job_title": "Backend Developer"}
    data.update(extra)
    return data


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice@example.com", "pass-12345-xyz")
        cls.bob = User.objects.create_user("bob@example.com", "pass-12345-xyz")


class ApplicationApiTests(BaseAPITest):
    url = "/api/applications/"

    def test_anonymous_cannot_list(self):
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_create_sets_owner_from_session(self):
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(user=self.bob.id), format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Application.objects.get(pk=res.data["id"]).user, self.alice)

    def test_list_returns_only_own(self):
        Application.objects.create(user=self.alice, company_name="A", job_title="x")
        Application.objects.create(user=self.bob, company_name="B", job_title="y")
        self.client.force_authenticate(self.alice)
        res = self.client.get(self.url)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["company_name"], "A")

    def test_other_users_application_is_404(self):
        theirs = Application.objects.create(user=self.bob, company_name="B", job_title="y")
        self.client.force_authenticate(self.alice)
        detail = f"{self.url}{theirs.pk}/"
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(
            self.client.patch(detail, {"status": "offer"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        theirs.refresh_from_db()
        self.assertEqual(theirs.status, "applied")

    def test_cannot_attach_someone_elses_resume(self):
        bobs = Resume.objects.create(user=self.bob, label="Bob CV", file="resumes/x.pdf")
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(resume=bobs.pk), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("resume", res.data)

    def test_can_attach_own_resume(self):
        mine = Resume.objects.create(user=self.alice, label="My CV", file="resumes/y.pdf")
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(resume=mine.pk), format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["resume"], mine.pk)

    def test_follow_up_before_applied_is_rejected(self):
        self.client.force_authenticate(self.alice)
        res = self.client.post(
            self.url,
            app_payload(date_applied="2026-12-10", follow_up_date="2026-12-01"),
            format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("follow_up_date", res.data)

    def test_blank_company_rejected(self):
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(company_name="   "), format="json")
        self.assertEqual(res.status_code, 400)

    def test_invalid_status_rejected(self):
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(status="hired!!"), format="json")
        self.assertEqual(res.status_code, 400)

    def test_filter_by_status_and_search(self):
        Application.objects.create(user=self.alice, company_name="Acme Corp",
                                   job_title="Dev", status="applied")
        Application.objects.create(user=self.alice, company_name="Globex",
                                   job_title="Data Engineer", status="interview")
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.get(self.url, {"status": "interview"}).data["count"], 1)
        self.assertEqual(self.client.get(self.url, {"q": "acme"}).data["count"], 1)
        self.assertEqual(self.client.get(self.url, {"q": "engineer"}).data["count"], 1)

    def test_ordering_ignores_unsafe_fields(self):
        Application.objects.create(user=self.alice, company_name="B", job_title="x")
        Application.objects.create(user=self.alice, company_name="A", job_title="y")
        self.client.force_authenticate(self.alice)
        res = self.client.get(self.url, {"ordering": "company_name"})
        self.assertEqual([r["company_name"] for r in res.data["results"]], ["A", "B"])
        self.assertEqual(self.client.get(self.url, {"ordering": "user__password"}).status_code, 200)

    def test_patch_status(self):
        app = Application.objects.create(user=self.alice, company_name="A", job_title="x")
        self.client.force_authenticate(self.alice)
        res = self.client.patch(f"{self.url}{app.pk}/", {"status": "interview"}, format="json")
        self.assertEqual(res.status_code, 200)
        app.refresh_from_db()
        self.assertEqual(app.status, "interview")


class ResumeApiTests(BaseAPITest):
    url = "/api/resumes/"

    def pdf(self, name="cv.pdf", size=100):
        return SimpleUploadedFile(name, b"%PDF-1.4 " + b"x" * size,
                                  content_type="application/pdf")

    def upload(self, label="Backend v1", **file_kwargs):
        return self.client.post(self.url, {"label": label, "file": self.pdf(**file_kwargs)},
                                format="multipart")

    def test_upload_ok(self):
        self.client.force_authenticate(self.alice)
        res = self.upload()
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Resume.objects.get(pk=res.data["id"]).user, self.alice)
        self.assertNotIn("file", res.data)           # the path is never exposed

    def test_bad_extension_rejected(self):
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.upload(name="cv.exe").status_code, 400)

    def test_too_large_rejected(self):
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.upload(size=5 * 1024 * 1024 + 1).status_code, 400)

    def test_duplicate_label_same_user_rejected(self):
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.upload("CV").status_code, 201)
        self.assertEqual(self.upload("cv").status_code, 400)

    def test_same_label_different_user_allowed(self):
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.upload("CV").status_code, 201)
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.upload("CV").status_code, 201)

    def test_cannot_see_others_resumes(self):
        theirs = Resume.objects.create(user=self.bob, label="B", file="resumes/b.pdf")
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.get(self.url).data["count"], 0)
        self.assertEqual(self.client.get(f"{self.url}{theirs.pk}/").status_code, 404)

    def test_delete_removes_file_and_keeps_application(self):
        self.client.force_authenticate(self.alice)
        rid = self.upload().data["id"]
        resume = Resume.objects.get(pk=rid)
        path = resume.file.path
        self.assertTrue(os.path.exists(path))
        app = Application.objects.create(user=self.alice, company_name="A",
                                         job_title="x", resume=resume)
        self.assertEqual(self.client.delete(f"{self.url}{rid}/").status_code, 204)
        self.assertFalse(os.path.exists(path))
        app.refresh_from_db()
        self.assertIsNone(app.resume)