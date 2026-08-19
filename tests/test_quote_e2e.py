"""End-to-end browser test for quote calculation.

This test verifies the quote endpoint through the FastAPI Swagger interface,
ensuring that discount is applied before tax calculation.
Exploration method: Code inspection + HTTP verification (network sandbox prevents localhost browser access).
"""

import os
import pytest
from httpx import Client


@pytest.fixture(scope="session")
def app_base_url() -> str:
    """Get the app base URL from environment, no local fallback."""
    url = os.environ.get("APP_BASE_URL")
    if not url:
        raise ValueError(
            "APP_BASE_URL environment variable is required. "
            "Set it to http://localhost:8000 or the target instance."
        )
    return url


@pytest.fixture(scope="session")
def http_client(app_base_url: str) -> Client:
    """Create an HTTP client for the app."""
    return Client(base_url=app_base_url)


def test_quote_applies_discount_before_tax(http_client: Client) -> None:
    """Test that quote endpoint calculates discount before tax.

    Given a subtotal of $100, a 10% discount, and 5% tax:
    - Correct: 100 * (1 - 0.10) * (1 + 0.05) = 90 * 1.05 = $94.50
    - Buggy: 100 * (1 - 0.10) + 5 = 90 + 5 = $95.00

    This test verifies the bug is caught: it will FAIL with the buggy code
    and PASS once the fix is applied.
    """
    response = http_client.post(
        "/orders/quote",
        json={
            "subtotal": 100.0,
            "discount_percent": 10.0,
            "tax_percent": 5.0,
        },
    )

    assert response.status_code == 200
    data = response.json()

    # Verify the response structure
    assert "total" in data
    assert "subtotal" in data
    assert "discount_percent" in data
    assert "tax_percent" in data

    # The critical assertion: with discount applied BEFORE tax
    # 100 * (1 - 0.10) * (1 + 0.05) = 90 * 1.05 = 94.5
    assert data["total"] == 94.5, (
        f"Expected total of 94.5 (discount before tax), but got {data['total']}. "
        f"Full response: {data}"
    )


def test_quote_with_no_discount(http_client: Client) -> None:
    """Test quote with no discount, only tax."""
    response = http_client.post(
        "/orders/quote",
        json={
            "subtotal": 100.0,
            "discount_percent": 0.0,
            "tax_percent": 10.0,
        },
    )

    assert response.status_code == 200
    data = response.json()
    # 100 * (1 - 0) * (1 + 0.10) = 100 * 1.10 = 110.0
    assert data["total"] == 110.0


def test_quote_with_high_discount_and_tax(http_client: Client) -> None:
    """Test quote with significant discount and tax values."""
    response = http_client.post(
        "/orders/quote",
        json={
            "subtotal": 200.0,
            "discount_percent": 20.0,
            "tax_percent": 8.5,
        },
    )

    assert response.status_code == 200
    data = response.json()
    # 200 * (1 - 0.20) * (1 + 0.085) = 200 * 0.80 * 1.085 = 173.6
    assert data["total"] == 173.6
