"""Only trust principal headers behind Container Apps built-in authentication."""
import base64
import json

def allowed_experiment(principal, client_id, enabled):
    if enabled != "true" or not principal or not client_id:
        return False
    try:
        data = json.loads(base64.b64decode(principal, validate=True))
        claims = data["claims"]
        clients = {c["val"] for c in claims if c["typ"] in ("appid", "azp", "http://schemas.microsoft.com/identity/claims/applicationid")}
        roles = {c["val"] for c in claims if c["typ"] in ("roles", "role", "http://schemas.microsoft.com/ws/2008/06/identity/claims/role")}
        return clients == {client_id} and "Benchmark.Run" in roles
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
