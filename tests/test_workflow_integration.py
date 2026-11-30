"""Integration tests covering RBAC, seed_demo, capture, linking, review, and dashboard APIs."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse

from apps.capture.models import ProgressEntry
from apps.schedule.models import Activity, Project


def test_login_only_displays_demo_credentials_when_enabled(client):
    with override_settings(DEMO_USERS_ENABLED=True, DEMO_ACCOUNT_PASSWORD="fieldlink123"):
        local_response = client.get(reverse("login"))
    assert b"Quick Workspace Accounts" in local_response.content
    assert b"admin123" in local_response.content

    with override_settings(DEMO_USERS_ENABLED=False, DEMO_ACCOUNT_PASSWORD="fieldlink123"):
        production_demo_response = client.get(reverse("login"))

    assert production_demo_response.status_code == 200
    assert b"Quick Workspace Accounts" in production_demo_response.content
    assert b"site_engineer" in production_demo_response.content
    assert b"planner" in production_demo_response.content
    assert b"admin123" not in production_demo_response.content

    with override_settings(DEMO_USERS_ENABLED=False, DEMO_ACCOUNT_PASSWORD=""):
        secure_response = client.get(reverse("login"))
    assert b"Quick Workspace Accounts" not in secure_response.content


@pytest.mark.django_db(transaction=True)
def test_production_seed_demo_does_not_create_shared_passwords():
    with override_settings(DEMO_USERS_ENABLED=False, DEMO_ACCOUNT_PASSWORD=""):
        call_command("seed_demo")

    User = get_user_model()
    assert not User.objects.filter(username="admin").exists()
    for username in ("site_engineer", "planner"):
        assert not User.objects.get(username=username).has_usable_password()


@pytest.mark.django_db(transaction=True)
def test_production_seed_demo_sets_configured_demo_password():
    with override_settings(DEMO_USERS_ENABLED=False, DEMO_ACCOUNT_PASSWORD="fieldlink123"):
        call_command("seed_demo")

    User = get_user_model()
    assert not User.objects.filter(username="admin").exists()
    for username in ("site_engineer", "planner"):
        assert User.objects.get(username=username).check_password("fieldlink123")


@pytest.mark.django_db(transaction=True)
def test_deployment_bootstrap_seeds_once_and_creates_admin(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "deploy-admin")
    monkeypatch.setenv("DJANGO_SUPERUSER_EMAIL", "deploy-admin@example.com")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "generated-test-password")

    with override_settings(DEMO_USERS_ENABLED=False, DEMO_ACCOUNT_PASSWORD="fieldlink123"):
        call_command("bootstrap_deployment")
        initial_entry_count = ProgressEntry.objects.count()
        administrator = get_user_model().objects.get(username="deploy-admin")
        administrator.set_password("stale-password")
        administrator.save(update_fields=["password"])
        demo_user = get_user_model().objects.get(username="site_engineer")
        demo_user.set_password("stale-demo-password")
        demo_user.save(update_fields=["password"])
        call_command("bootstrap_deployment")

    User = get_user_model()
    administrator = User.objects.get(username="deploy-admin")
    assert administrator.is_superuser
    assert administrator.check_password("generated-test-password")
    assert User.objects.get(username="site_engineer").check_password("fieldlink123")
    assert Project.objects.count() == 1
    assert ProgressEntry.objects.count() == initial_entry_count


@pytest.mark.django_db
def test_end_to_end_seed_capture_review_and_dashboard(client):
    call_command("seed_demo")
    project = Project.objects.first()
    assert project is not None
    assert Activity.objects.filter(project=project).count() == 35

    # Unauthenticated requests to operational routes redirect to login
    assert client.get(reverse("capture:entry_create")).status_code == 302
    assert "/accounts/login/" in client.get(reverse("capture:entry_create")).url
    assert client.get(reverse("capture:entry_list")).status_code == 302
    assert client.get(reverse("schedule:project_list")).status_code == 302

    # Sign in as Site Engineer: allowed to capture updates, blocked from Planner-only actions
    assert client.login(username="site_engineer", password="fieldlink123")
    assert client.get(reverse("schedule:import", args=[project.id])).status_code == 403
    assert client.post(reverse("analytics:simulate_day")).status_code == 403

    # Submit a clear auto-linkable update via POST
    resp = client.post(
        reverse("capture:entry_create"),
        data={
            "project": project.id,
            "report_date": "2026-08-15",
            "raw_text": "Laid 120m 300mm DI pipe near ch 2+400, dewatering ongoing",
        },
    )
    assert resp.status_code == 302
    latest = ProgressEntry.objects.order_by("-id").first()
    assert latest.link_status == ProgressEntry.LinkStatus.AUTO
    assert latest.activity.code == "PL-02-LAY"
    assert float(latest.quantity) == 120.0

    # Submit an ambiguous update -> lands in pending review queue
    client.post(
        reverse("capture:entry_create"),
        data={
            "project": project.id,
            "report_date": "2026-08-15",
            "raw_text": "Completed 95 near site",
        },
    )
    pending = ProgressEntry.objects.filter(link_status=ProgressEntry.LinkStatus.PENDING).first()
    assert pending is not None
    assert pending.candidates.count() >= 1

    # Site Engineer cannot confirm links (403)
    target_act = Activity.objects.get(project=project, code="PL-02-LAY")
    assert (
        client.post(
            reverse("capture:entry_link", args=[pending.id]),
            data={"activity_id": target_act.id, "quantity": "95", "unit": "m"},
        ).status_code
        == 403
    )

    # Switch to Planner role: can confirm links, import schedules, and simulate day
    client.logout()
    assert client.login(username="planner", password="fieldlink123")

    link_resp = client.post(
        reverse("capture:entry_link", args=[pending.id]),
        data={"activity_id": target_act.id, "quantity": "95", "unit": "m"},
    )
    assert link_resp.status_code == 302
    pending.refresh_from_db()
    assert pending.link_status == ProgressEntry.LinkStatus.CONFIRMED
    assert pending.activity_id == target_act.id

    # Verify Dashboard (including AyurVarta-inspired hero & domain selector) & JSON endpoints
    dash_resp = client.get(reverse("analytics:dashboard"))
    assert dash_resp.status_code == 200
    body = dash_resp.content.decode("utf-8")
    assert "Water Pipeline" in body
    assert "Roads" in body
    assert "Buildings" in body
    assert "Bridges" in body
    assert "Metro" in body
    assert "Urban Utilities" in body
    assert "foggy-glass-canvas" in body
    assert "scene-waterpipeline.png" in body
    assert "scene-road.png" in body
    assert "scene-buildings.png" in body

    # Verify subpages share unified theme & scenery banners
    for url in (
        reverse("capture:entry_create"),
        reverse("capture:entry_list"),
        reverse("schedule:project_list"),
        reverse("schedule:activity_list", args=[project.id]),
        reverse("schedule:import", args=[project.id]),
    ):
        page_resp = client.get(url)
        assert page_resp.status_code == 200
        assert "fl-scenery-banner" in page_resp.content.decode("utf-8")

    scurve = client.get(reverse("analytics:s_curve_json"), {"project": project.id})
    assert scurve.status_code == 200
    assert len(scurve.json()["labels"]) > 100

    gantt = client.get(reverse("analytics:gantt_json"), {"project": project.id})
    assert gantt.status_code == 200
    assert len(gantt.json()["tasks"]) == 35

    delays = client.get(reverse("analytics:delays"), {"project": project.id})
    assert delays.status_code == 200
    assert "alerts" in delays.json()

    detail = client.get(reverse("analytics:activity_detail", args=[target_act.id]))
    assert detail.status_code == 200
    assert detail.json()["code"] == "PL-02-LAY"

    # Simulate Day endpoint (Planner allowed)
    sim_resp = client.post(reverse("analytics:simulate_day"))
    assert sim_resp.status_code == 302
