import os

from django.utils import timezone
from rest_framework import serializers

from .models import Application, Resume

MAX_RESUME_SIZE = 5 * 1024 * 1024            # 5 MB
ALLOWED_RESUME_EXTENSIONS = {".pdf", ".doc", ".docx"}


class OwnResumeField(serializers.PrimaryKeyRelatedField):
    """ Only resumes that belong to the logged-in user can be chosen."""

    def get_queryset(self):
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return Resume.objects.none()
        return Resume.objects.filter(user=request.user)

# The first bytes of each real file type.
FILE_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".docx": (b"PK\x03\x04",),
    ".doc": (b"\xd0\xcf\x11\xe0",),
}
class ResumeSerializer(serializers.ModelSerializer):
    file_name = serializers.SerializerMethodField()

    class Meta:
        model = Resume
        fields = ["id", "label", "file", "file_name", "uploaded_at"]
        read_only_fields = ["id", "file_name", "uploaded_at"]
        extra_kwargs = {"file": {"write_only": True}}

    def get_file_name(self, obj):
        return os.path.basename(obj.file.name)

    def validate_file(self, f):
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ALLOWED_RESUME_EXTENSIONS:
            raise serializers.ValidationError("Only PDF, DOC and DOCX files are allowed.")
        if f.size > MAX_RESUME_SIZE:
            raise serializers.ValidationError("File is too large (maximum 5 MB).")
        head = f.read(8)
        f.seek(0)
        if not any(head.startswith(sig) for sig in FILE_SIGNATURES[ext]):
            raise serializers.ValidationError("The file content does not match its type.")
        return f

    def validate_label(self, value):
        qs = Resume.objects.filter(user=self.context["request"].user,
                                   label__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("You already have a resume with this label.")
        return value


class ApplicationSerializer(serializers.ModelSerializer):
    resume = OwnResumeField(required=False, allow_null=True)
    resume_label = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = [
            "id", "resume","resume_label",
            "company_name", "company_website", "company_linkedin",
            "job_title", "job_url", "job_description", "contact_email",
            "status", "date_applied", "follow_up_date", "notes",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id","resume_label", "followed_up_on", "created_at", "updated_at"]
        # "user" is deliberately not listed: the server sets it from the session.

    def get_resume_label(self, obj):
          return obj.resume.label if obj.resume else None


    def validate(self, attrs):
        applied = attrs.get("date_applied",
                            getattr(self.instance, "date_applied", timezone.localdate()))
        follow_up = attrs.get("follow_up_date",
                              getattr(self.instance, "follow_up_date", None))
        if follow_up and applied and follow_up < applied:
            raise serializers.ValidationError(
                {"follow_up_date": "Follow-up date cannot be before the application date."})
        return attrs