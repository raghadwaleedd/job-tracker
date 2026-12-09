from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


def resume_path(instance, filename):
    return f"resumes/{instance.user_id}/{filename}"


class ApplicationStatus(models.TextChoices):
    WISHLIST = "wishlist", "Wishlist"
    APPLIED = "applied", "Applied"
    INTERVIEW = "interview", "Interview"
    OFFER = "offer", "Offer"
    REJECTED = "rejected", "Rejected"
    NO_REPLY = "no_reply", "No reply"
    
OPEN_STATUSES = [
    ApplicationStatus.WISHLIST,
    ApplicationStatus.APPLIED,
    ApplicationStatus.INTERVIEW,
   ]

class Resume(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="resumes")
    label = models.CharField(max_length=80)
    file = models.FileField(upload_to=resume_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "label"],
                                    name="uniq_resume_label_per_user"),
            models.CheckConstraint(condition=~Q(label=""),
                                   name="resume_label_not_empty"),
        ]

    def __str__(self):
        return self.label


class Application(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="applications")
    resume = models.ForeignKey(Resume, on_delete=models.SET_NULL, null=True,
                               blank=True, related_name="applications")

    company_name = models.CharField(max_length=120)
    company_website = models.URLField(blank=True)
    company_linkedin = models.URLField(blank=True)
    followed_up_on = models.DateField(null=True, blank=True)

    job_title = models.CharField(max_length=150)
    job_url = models.URLField(blank=True)
    job_description = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)

    status = models.CharField(max_length=20, choices=ApplicationStatus.choices,
                              default=ApplicationStatus.APPLIED)
    date_applied = models.DateField(default=timezone.localdate)
    follow_up_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["user", "status"]),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(company_name=""),
                                   name="app_company_not_empty"),
            models.CheckConstraint(condition=~Q(job_title=""),
                                   name="app_job_title_not_empty"),
            models.CheckConstraint(
                condition=Q(status__in=ApplicationStatus.values),
                name="app_status_valid"),
            models.CheckConstraint(
                condition=Q(follow_up_date__isnull=True)
                          | Q(follow_up_date__gte=F("date_applied")),
                name="app_followup_after_applied"),
        ]

    def __str__(self):
        return f"{self.job_title} at {self.company_name}"
