from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.utils.utils import random_email


def test_health_check(client: TestClient) -> None:
    response = client.get(f"{settings.API_V1_STR}/utils/health-check/")
    assert response.status_code == 200
    assert response.json() is True


def test_send_test_email(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    email_to = random_email()

    with patch("app.api.routes.utils.send_email") as send_email:
        response = client.post(
            f"{settings.API_V1_STR}/utils/test-email/",
            headers=superuser_token_headers,
            params={"email_to": email_to},
        )

    assert response.status_code == 201
    assert response.json() == {"message": "Test email sent"}
    send_email.assert_called_once()
    call_kwargs = send_email.call_args.kwargs
    assert call_kwargs["email_to"] == email_to
    assert "Test email" in call_kwargs["subject"]
    assert email_to in call_kwargs["html_content"]


def test_send_test_email_requires_superuser(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    response = client.post(
        f"{settings.API_V1_STR}/utils/test-email/",
        headers=normal_user_token_headers,
        params={"email_to": random_email()},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "The user doesn't have enough privileges"}
