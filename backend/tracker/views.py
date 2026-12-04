from django.db.models import Q
from rest_framework import filters, viewsets

from .models import Application, Resume
from .serializers import ApplicationSerializer, ResumeSerializer
from django.db.models import Count
from rest_framework.decorators import action
from rest_framework.response import Response

class OwnedByUserMixin:
    """Every query is limited to the logged-in user, and new rows are owned by them."""

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ResumeViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = Resume.objects.all()
    serializer_class = ResumeSerializer

    def perform_destroy(self, instance):
        instance.file.delete(save=False)       # remove the file from disk too
        instance.delete()


class ApplicationViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = Application.objects.select_related("resume")
    serializer_class = ApplicationSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["created_at", "date_applied", "company_name", "status"]
    ordering = ["-created_at"]
    @action(detail=False, methods=["get"])
    def stats(self, request):
        rows = (Application.objects.filter(user=request.user)
                .values("status").annotate(n=Count("id")))
        by_status = {r["status"]: r["n"] for r in rows}
        return Response({"total": sum(by_status.values()), "by_status": by_status})
    
    
    def get_queryset(self):
        qs = super().get_queryset()
        status = self.request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(Q(company_name__icontains=q) | Q(job_title__icontains=q))
        return qs
# Create your views here.
