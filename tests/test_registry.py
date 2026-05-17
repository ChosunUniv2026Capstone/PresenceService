import httpx
import pytest

from app.registry import BackendRegistryClient, RegistryUnavailableError, parse_registry


def registry_payload() -> dict:
    return {
        "accessPoints": [
            {
                "collectorApId": "openwrt-a",
                "status": "active",
                "tokenHash": "hash-a",
                "tokenVersion": 3,
                "tokenRevokedAt": None,
                "interfaces": [
                    {
                        "interfaceId": "phy1-ap0",
                        "classroomId": "B101",
                        "classroomNetworkApId": "phy1-ap0",
                        "ssid": "SmartClass-Demo",
                    }
                ],
            }
        ]
    }


def test_parse_registry_accepts_raw_registry_payload() -> None:
    snapshot = parse_registry(registry_payload())

    assert [ap.collector_ap_id for ap in snapshot.access_points] == ["openwrt-a"]
    assert snapshot.access_points[0].interfaces[0].classroom_id == "B101"


def test_parse_registry_unwraps_success_data_envelope() -> None:
    snapshot = parse_registry({"success": True, "data": registry_payload(), "message": "ok", "meta": {}})

    assert [ap.collector_ap_id for ap in snapshot.access_points] == ["openwrt-a"]
    assert snapshot.get_access_point("openwrt-a") is not None


def test_backend_registry_client_maps_request_error_to_registry_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(*args, **kwargs):
        request = httpx.Request("GET", "http://backend/api/internal/presence/ap-registry")
        raise httpx.ReadTimeout("timed out", request=request)

    monkeypatch.setattr(httpx, "get", fake_get)

    with pytest.raises(RegistryUnavailableError):
        BackendRegistryClient("http://backend", "token").fetch_registry()


def test_backend_registry_client_maps_explicit_registry_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(*args, **kwargs):
        request = httpx.Request("GET", "http://backend/api/internal/presence/ap-registry")
        return httpx.Response(
            503,
            request=request,
            json={"success": False, "error": {"code": "COLLECTOR_REGISTRY_UNAVAILABLE", "message": "registry unavailable"}},
        )

    monkeypatch.setattr(httpx, "get", fake_get)

    with pytest.raises(RegistryUnavailableError):
        BackendRegistryClient("http://backend", "token").fetch_registry()


def test_backend_registry_client_does_not_mask_generic_registry_500(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(*args, **kwargs):
        request = httpx.Request("GET", "http://backend/api/internal/presence/ap-registry")
        return httpx.Response(500, request=request, json={"detail": "unexpected bug"})

    monkeypatch.setattr(httpx, "get", fake_get)

    with pytest.raises(httpx.HTTPStatusError):
        BackendRegistryClient("http://backend", "token").fetch_registry()
