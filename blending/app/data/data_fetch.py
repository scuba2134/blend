from __future__ import annotations

from typing import Any


class DataFetcher:
    """Lightweight wrapper around Foundry client for fetching objects/time series.

    This module intentionally avoids making network requests at import time.
    """

    def __init__(self) -> None:
        self.client: Any | None = None
        self.sensors: dict[str, Any] = {}

    def connect(self, hostname: str, token: str) -> None:
        if not token:
            raise RuntimeError("Missing Foundry token")

        try:
            from foundry_sdk import FoundryClient, UserTokenAuth  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                "Missing dependency: foundry_sdk. Install the Foundry SDK package in this environment."
            ) from exc

        auth = UserTokenAuth(token=token)
        self.client = FoundryClient(auth=auth, hostname=hostname)

    def disconnect(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            finally:
                self.client = None

    def list_objects(self, ontology: str, object_type: str):
        if self.client is None:
            raise RuntimeError("DataFetcher not connected. Call connect() first.")
        return self.client.ontologies.OntologyObject.list(
            ontology=ontology,
            object_type=object_type,
        )

    def get_objects_by_property(
        self,
        *,
        ontology: str,
        object_type: str,
        property_name: str,
        property_value: Any,
        queryType: str = "eq",
        **_: Any,
    ) -> list[dict[str, Any]]:
        """Compatibility helper.

        The Foundry SDK supports server-side filtering/search, but this workspace's
        `DataFetcher` wrapper intentionally keeps a tiny API surface.

        This method provides a pragmatic fallback by listing objects and filtering
        client-side. It supports `queryType='eq'`.
        """

        if queryType != "eq":
            raise ValueError(f"Unsupported queryType: {queryType!r} (only 'eq' is supported)")

        items = self.iterator_to_dicts(self.list_objects(ontology=ontology, object_type=object_type))
        want = str(property_value)

        out: list[dict[str, Any]] = []
        for obj in items:
            if not isinstance(obj, dict):
                continue
            v = obj.get(property_name)
            if isinstance(v, dict):
                # common patterns: {value: ...} or {name: ...}
                v = v.get("value") or v.get("name")
            if v is None:
                continue
            if str(v) == want:
                out.append(obj)
        return out

    def iterator_to_dicts(self, iterator):
        if iterator is None:
            return []
        items = list(iterator)
        dicts: list[dict[str, Any]] = []
        for it in items:
            if isinstance(it, dict):
                dicts.append(it)
            elif hasattr(it, "to_dict") and callable(getattr(it, "to_dict")):
                dicts.append(it.to_dict())
            elif hasattr(it, "dict") and callable(getattr(it, "dict")):
                dicts.append(it.dict())
            elif hasattr(it, "__dict__"):
                dicts.append(vars(it))
            else:
                dicts.append({"value": it})
        return dicts
