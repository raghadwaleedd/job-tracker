import os
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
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


def make_app(user, **extra):
    data = {"company_name": "Acme", "job_title": "Dev"}
    data.update(extra)
    return Application.objects.create(user=user, **data)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice@example.com", "pass-12345-xyz")
        cls.bob = User.objects.create_user("bob@example.com", "pass-12345-xyz")


class ApplicationApiTests(BaseAPITest):
    url = "/api/applications/"

    # ---------- access and ownership ----------

    def test_anonymous_cannot_list(self):
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_create_sets_owner_from_session(self):
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(user=self.bob.id), format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(Application.objects.get(pk=res.data["id"]).user, self.alice)

    def test_list_returns_only_own(self):
        make_app(self.alice, company_name="A")
        make_app(self.bob, company_name="B")
        self.client.force_authenticate(self.alice)
        res = self.client.get(self.url)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["company_name"], "A")

    def test_other_users_application_is_404(self):
        theirs = make_app(self.bob, company_name="B")
        self.client.force_authenticate(self.alice)
        detail = f"{self.url}{theirs.pk}/"
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(
            self.client.patch(detail, {"status": "offer"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        theirs.refresh_from_db()
        self.assertEqual(theirs.status, "applied")

    # ---------- resume link ----------

    def test_cannot_attach_someone_elses_resume(self):
        bobs = Resume.objects.create(user=self.bob, label="Bob CV", file="resumes/x.pdf")
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(resume=bobs.pk), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("resume", res.data)

    def test_can_attach_own_resume_and_label_is_returned(self):
        mine = Resume.objects.create(user=self.alice, label="My CV", file="resumes/y.pdf")
        self.client.force_authenticate(self.alice)
        res = self.client.post(self.url, app_payload(resume=mine.pk), format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["resume"], mine.pk)
        self.assertEqual(res.data["resume_label"], "My CV")

    # ---------- validation ----------

    def test_follow_up_before_applied_is_rejected(self):
        self.client.force_authenticate(self.alice)
        res = self.client.post(
            self.url,
            app_payload(date_applied="2026-12-10", follow_up_date="2026-12-01"),
            format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("follow_up_date", res.data)

    def test_patch_follow_up_checked_against_saved_applied_date(self):
        app = make_app(self.alice, date_applied="2026-12-10")
        self.client.force_authenticate(self.alice)
        res = self.client.patch(f"{self.url}{app.pk}/",
                                {"follow_up_date": "2026-12-01"}, format="json")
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

    def test_followed_up_on_cannot_be_set_by_client(self):
        app = make_app(self.alice)
        self.client.force_authenticate(self.alice)
        self.client.patch(f"{self.url}{app.pk}/",
                          {"followed_up_on": "2020-01-01"}, format="json")
        app.refresh_from_db()
        self.assertIsNone(app.followed_up_on)

    # ---------- filters, search, ordering ----------

    def test_filter_by_status_and_search(self):
        make_app(self.alice, company_name="Acme Corp", job_title="Dev", status="applied")
        make_app(self.alice, company_name="Globex", job_title="Data Engineer",
                 status="interview")
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.get(self.url, {"status": "interview"}).data["count"], 1)
        self.assertEqual(self.client.get(self.url, {"q": "acme"}).data["count"], 1)
        self.assertEqual(self.client.get(self.url, {"q": "engineer"}).data["count"], 1)

    def test_ordering_ignores_unsafe_fields(self):
        make_app(self.alice, company_name="B")
        make_app(self.alice, company_name="A")
        self.client.force_authenticate(self.alice)
        res = self.client.get(self.url, {"ordering": "company_name"})
        self.assertEqual([r["company_name"] for r in res.data["results"]], ["A", "B"])
        self.assertEqual(
            self.client.get(self.url, {"ordering": "user__password"}).status_code, 200)

    def test_patch_status(self):
        app = make_app(self.alice)
        self.client.force_authenticate(self.alice)
        res = self.client.patch(f"{self.url}{app.pk}/", {"status": "interview"},
                                format="json")
        self.assertEqual(res.status_code, 200)
        app.refresh_from_db()
        self.assertEqual(app.status, "interview")

    # ---------- stats ----------

    def test_stats_counts_only_own(self):
        make_app(self.alice, company_name="A", status="applied")
        make_app(self.alice, company_name="B", status="offer")
        make_app(self.bob, company_name="C", status="offer")
        self.client.force_authenticate(self.alice)
        res = self.client.get("/api/applications/stats/")
        self.assertEqual(res.data["total"], 2)
        self.assertEqual(res.data["by_status"], {"applied": 1, "offer": 1})
        self.assertEqual(res.data["overdue"], 0)

    def test_stats_requires_login(self):
        self.assertEqual(self.client.get("/api/applications/stats/").status_code, 403)

    # ---------- follow-ups ----------

    def test_overdue_filter_and_stats(self):
        today = timezone.localdate()
        old = today - timedelta(days=30)
        make_app(self.alice, company_name="Late", status="applied", date_applied=old,
                 follow_up_date=today - timedelta(days=1))
        make_app(self.alice, company_name="Soon", status="applied", date_applied=today,
                 follow_up_date=today + timedelta(days=5))
        make_app(self.alice, company_name="Closed", status="rejected", date_applied=old,
                 follow_up_date=today - timedelta(days=1))
        self.client.force_authenticate(self.alice)
        res = self.client.get(self.url, {"follow_up": "overdue"})
        self.assertEqual([r["company_name"] for r in res.data["results"]], ["Late"])
        self.assertEqual(self.client.get("/api/applications/stats/").data["overdue"], 1)

    def test_mark_followed_up_sets_dates(self):
        today = timezone.localdate()
        app = make_app(self.alice, date_applied=today - timedelta(days=10),
                       follow_up_date=today - timedelta(days=1))
        self.client.force_authenticate(self.alice)
        res = self.client.post(f"{self.url}{app.pk}/followed-up/",
                               {"next_in_days": 7}, format="json")
        self.assertEqual(res.status_code, 200)
        app.refresh_from_db()
        self.assertEqual(app.followed_up_on, today)
        self.assertEqual(app.follow_up_date, today + timedelta(days=7))

    def test_followed_up_with_zero_days_clears_reminder(self):
        today = timezone.localdate()
        app = make_app(self.alice, date_applied=today - timedelta(days=10),
                       follow_up_date=today - timedelta(days=1))
        self.client.force_authenticate(self.alice)
        res = self.client.post(f"{self.url}{app.pk}/followed-up/",
                               {"next_in_days": 0}, format="json")
        self.assertEqual(res.status_code, 200)
        app.refresh_from_db()
        self.assertIsNone(app.follow_up_date)
        self.assertEqual(app.followed_up_on, today)

    def test_followed_up_with_future_applied_date_keeps_constraint(self):
        future = timezone.localdate() + timedelta(days=30)
        app = make_app(self.alice, date_applied=future)
        self.client.force_authenticate(self.alice)
        res = self.client.post(f"{self.url}{app.pk}/followed-up/",
                               {"next_in_days": 7}, format="json")
        self.assertEqual(res.status_code, 200)
        app.refresh_from_db()
        self.assertEqual(app.follow_up_date, future)

    def test_followed_up_rejects_bad_days(self):
        app = make_app(self.alice)
        self.client.force_authenticate(self.alice)
        for bad in ("abc", 500, -1):
            res = self.client.post(f"{self.url}{app.pk}/followed-up/",
                                   {"next_in_days": bad}, format="json")
            self.assertEqual(res.status_code, 400, msg=f"value {bad!r}")

    def test_cannot_mark_others_followed_up(self):
        theirs = make_app(self.bob, company_name="B")
        self.client.force_authenticate(self.alice)
        res = self.client.post(f"{self.url}{theirs.pk}/followed-up/", {}, format="json")
        self.assertEqual(res.status_code, 404)
        theirs.refresh_from_db()
        self.assertIsNone(theirs.followed_up_on)

    # ---------- calendar file ----------

    def test_calendar_file(self):
        app = make_app(self.alice, company_name="Acme, Inc.",
                       follow_up_date=timezone.localdate())
        self.client.force_authenticate(self.alice)
        res = self.client.get(f"{self.url}{app.pk}/calendar/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res["Content-Type"].startswith("text/calendar"))
        self.assertIn(b"BEGIN:VCALENDAR", res.content)
        self.assertIn(b"Acme\\, Inc.", res.content)       # the comma is escaped

    def test_calendar_needs_date_and_owner(self):
        no_date = make_app(self.alice)
        theirs = make_app(self.bob, follow_up_date=timezone.localdate())
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.get(f"{self.url}{no_date.pk}/calendar/").status_code, 404)
        self.assertEqual(self.client.get(f"{self.url}{theirs.pk}/calendar/").status_code, 404)


class ResumeApiTests(BaseAPITest):
    url = "/api/resumes/"

    def pdf(self, name="cv.pdf", size=100):
        return SimpleUploadedFile(name, b"%PDF-1.4 " + b"x" * size,
                                  content_type="application/pdf")

    def upload(self, label="Backend v1", **file_kwargs):
        return self.client.post(self.url, {"label": label, "file": self.pdf(**file_kwargs)},
                                format="multipart")

    # ---------- upload rules ----------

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

    def test_content_must_match_extension(self):
        self.client.force_authenticate(self.alice)
        fake = SimpleUploadedFile("cv.pdf", b"MZ this is not a pdf",
                                  content_type="application/pdf")
        res = self.client.post(self.url, {"label": "Fake", "file": fake}, format="multipart")
        self.assertEqual(res.status_code, 400)
        self.assertIn("file", res.data)

    def test_docx_signature_accepted(self):
        self.client.force_authenticate(self.alice)
        docx = SimpleUploadedFile("cv.docx", b"PK\x03\x04" + b"x" * 50)
        res = self.client.post(self.url, {"label": "Word CV", "file": docx},
                               format="multipart")
        self.assertEqual(res.status_code, 201)

    def test_duplicate_label_same_user_rejected(self):
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.upload("CV").status_code, 201)
        self.assertEqual(self.upload("cv").status_code, 400)

    def test_same_label_different_user_allowed(self):
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.upload("CV").status_code, 201)
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.upload("CV").status_code, 201)

    # ---------- isolation ----------

    def test_cannot_see_others_resumes(self):
        theirs = Resume.objects.create(user=self.bob, label="B", file="resumes/b.pdf")
        self.client.force_authenticate(self.alice)
        # the resume list is not paginated, so the response is a plain list
        self.assertEqual(len(self.client.get(self.url).data), 0)
        self.assertEqual(self.client.get(f"{self.url}{theirs.pk}/").status_code, 404)

    def test_cannot_delete_others_resume(self):
        theirs = Resume.objects.create(user=self.bob, label="B", file="resumes/b.pdf")
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.delete(f"{self.url}{theirs.pk}/").status_code, 404)
        self.assertTrue(Resume.objects.filter(pk=theirs.pk).exists())

    # ---------- download ----------

    def test_owner_can_download(self):
        self.client.force_authenticate(self.alice)
        rid = self.upload().data["id"]
        res = self.client.get(f"{self.url}{rid}/download/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("attachment", res["Content-Disposition"])
        # reading the stream to the end makes the test client close the response itself
        content = b"".join(res.streaming_content)
        self.assertTrue(content.startswith(b"%PDF-"))

    def test_cannot_download_others_resume(self):
        self.client.force_authenticate(self.bob)
        rid = self.upload().data["id"]
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.get(f"{self.url}{rid}/download/").status_code, 404)

    def test_anonymous_cannot_download(self):
        self.client.force_authenticate(self.alice)
        rid = self.upload().data["id"]
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f"{self.url}{rid}/download/").status_code, 403)

    # ---------- delete ----------

    def test_delete_removes_file_and_keeps_application(self):
        self.client.force_authenticate(self.alice)
        rid = self.upload().data["id"]
        resume = Resume.objects.get(pk=rid)
        path = resume.file.path
        self.assertTrue(os.path.exists(path))
        app = make_app(self.alice, resume=resume)
        self.assertEqual(self.client.delete(f"{self.url}{rid}/").status_code, 204)
        self.assertFalse(os.path.exists(path))
        app.refresh_from_db()
        self.assertIsNone(app.resume)