"""Exercise process liveness and database readiness endpoints.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""


def test_health_endpoints_report_process_and_database_readiness(api_client) -> None:
    """Check both process and database readiness contracts and their browser security
    headers.
    """
    process_response = api_client.get("/health")
    database_response = api_client.get("/health/db")

    assert process_response.status_code == 200
    assert process_response.headers["x-content-type-options"] == "nosniff"
    assert process_response.headers["referrer-policy"] == "no-referrer"
    assert process_response.headers["strict-transport-security"] == (
        "max-age=63072000; includeSubDomains"
    )
    assert process_response.json() == {"status": "ok"}
    assert database_response.status_code == 200
    assert database_response.json() == {"status": "ok"}
