from django.contrib.auth import get_user_model
from django.test import TestCase


class AuthenticationFlowTests(TestCase):
    def test_login_dashboard_and_logout_flow(self):
        get_user_model().objects.create_user(
            username="hostel-admin",
            password="test-password",
        )

        homepage = self.client.get("/")
        self.assertEqual(homepage.status_code, 200)

        dashboard = self.client.get("/dashboard/")
        self.assertRedirects(
            dashboard,
            "/login/?next=/dashboard/",
            fetch_redirect_response=False,
        )

        login = self.client.post(
            "/login/",
            {"username": "hostel-admin", "password": "test-password"},
        )
        self.assertRedirects(login, "/dashboard/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)

        logout = self.client.post("/logout/")
        self.assertRedirects(logout, "/", fetch_redirect_response=False)
