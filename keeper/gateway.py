"""Find a connector's address on this Sprite. The gateway adds the key, so no key is ever kept here."""
import httpx

LIST = "http://sprite.internal/v1/gateway/list"


class GatewayError(RuntimeError):
    pass


def base(provider):
    try:
        reply = httpx.get(LIST, params={"provider": provider}, timeout=20)
        reply.raise_for_status()
    except httpx.HTTPError as e:
        raise GatewayError(f"The keeper could not list its connectors: {e}") from e
    for c in reply.json().get("connections", []):
        if c.get("provider") == provider and c.get("gateway_base_url"):
            return c["gateway_base_url"]
    raise GatewayError(f"The {provider.title()} connector is not connected to this Sprite.")
