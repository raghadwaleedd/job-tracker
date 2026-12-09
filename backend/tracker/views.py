import os
from datetime import timedelta

from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.utils import timezone
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import OPEN_STATUSES, Application, Resume
from .serializers import ApplicationSerializer, ResumeSerializer


def _ics_text(value):
    """Escape text for an iCalendar field."""
    return (value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
                 .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", ""))


class OwnedByUserMixin:
    """Every query is limited to the logged-in user, and new rows are owned by them."""

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ResumeViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = Resume.objects.all()
    serializer_class = ResumeSerializer
    pagination_class = None

    def perform_destroy(self, instance):
        instance.file.delete(save=False)
        instance.delete()

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        resume = self.get_object()
        return FileResponse(
            resume.file.open("rb"),
            as_attachment=True,
            filename=os.path.basename(resume.file.name),
        )


class ApplicationViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = Application.objects.select_related("resume")
    serializer_class = ApplicationSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["created_at", "date_applied", "company_name", "status"]
    ordering = ["-created_at"]
    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        q = params.get("q")
        if q:
            qs = qs.filter(Q(company_name__icontains=q) | Q(job_title__icontains=q))
        if params.get("follow_up") == "overdue":
            qs = qs.filter(status__in=OPEN_STATUSES,
                           follow_up_date__lt=timezone.localdate())
        return qs

    @action(detail=False, methods=["get"])
    def stats(self, request):
        mine = Application.objects.filter(user=request.user)
        rows = mine.values("status").annotate(n=Count("id"))
        by_status = {r["status"]: r["n"] for r in rows}
        overdue = mine.filter(status__in=OPEN_STATUSES,
                              follow_up_date__lt=timezone.localdate()).count()
        return Response({"total": sum(by_status.values()),
                         "by_status": by_status,
                         "overdue": overdue})

    @action(detail=True, methods=["post"], url_path="followed-up")
    def followed_up(self, request, pk=None):
        app = self.get_object()          # only this user's rows, otherwise 404
        raw = request.data.get("next_in_days", 7)
        try:
            days = int(raw)
        except (TypeError, ValueError):
            raise ValidationError({"next_in_days": "Must be a whole number."})
        if not 0 <= days <= 90:
            raise ValidationError({"next_in_days": "Must be between 0 and 90."})

        today = timezone.localdate()
        app.followed_up_on = today
        # never earlier than the applied date, or the database constraint would fail
        app.follow_up_date = max(today + timedelta(days=days), app.date_applied) if days else None
        app.save(update_fields=["followed_up_on", "follow_up_date", "updated_at"])
        return Response(self.get_serializer(app).data)

    @action(detail=True, methods=["get"], url_path="calendar")
    def calendar(self, request, pk=None):
        app = self.get_object()
        if not app.follow_up_date:
            raise Http404

        start = app.follow_up_date
        end = start + timedelta(days=1)              # all-day event: end date is exclusive
        stamp = timezone.now().strftime("%Y%m%dT%H%M%SZ")
        summary = f"Follow up: {app.job_title} at {app.company_name}"
        description = f"Application status: {app.get_status_display()}"
        if app.job_url:
            description += f"\nJob posting: {app.job_url}"
        if app.contact_email:
            description += f"\nContact: {app.contact_email}"

        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//JobTracker//EN",
            "BEGIN:VEVENT",
            f"UID:application-{app.pk}-followup@jobtracker",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
            f"DTEND;VALUE=DATE:{end:%Y%m%d}",
            f"SUMMARY:{_ics_text(summary)}",
            f"DESCRIPTION:{_ics_text(description)}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        response = HttpResponse("\r\n".join(lines) + "\r\n",
                                content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="followup-{app.pk}.ics"'
        return response
