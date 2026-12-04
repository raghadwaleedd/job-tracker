from rest_framework.routers import SimpleRouter

from .views import ApplicationViewSet, ResumeViewSet

router = SimpleRouter()
router.register("applications", ApplicationViewSet, basename="application")
router.register("resumes", ResumeViewSet, basename="resume")

urlpatterns = router.urls