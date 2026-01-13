from __future__ import annotations

import streamlit as st

from blending.app.data.connection_creds import HOST, TOKEN
from blending.app.data.data_fetch import DataFetcher


data_fetcher = DataFetcher()
if TOKEN:
    data_fetcher.connect(HOST, TOKEN)


def fmt_country(o):
    if isinstance(o, dict):
        code = o.get("code") or ""
        name = o.get("name") or ""
        parts: list[str] = []
        if code:
            parts.append(str(code))
        if name:
            parts.append(str(name))
        display = " - ".join(parts) if parts else code or name or ""
        return display
    return str(o)


def fmt_refinery(o):
    if isinstance(o, dict):
        code = o.get("refineryCode") or o.get("code") or ""
        name = o.get("refineryName") or o.get("name") or ""
        parts: list[str] = []
        if code:
            parts.append(str(code))
        if name:
            parts.append(str(name))
        display = " - ".join(parts) if parts else code or name or ""
        return display
    return str(o)


def get_sensors(ontology, object_type, refinery_selected, datafetcher: DataFetcher):
    """Return downstream tags for a refinery.

    Note: our local `DataFetcher` wrapper only exposes `list_objects()`, so we
    filter client-side by the `refinery` field.
    """

    if not refinery_selected:
        return []

    def _extract_refinery_name(obj: dict) -> str:
        v = obj.get("refinery")
        if isinstance(v, str):
            return v
        if isinstance(v, dict):
            # common patterns: {name: ...} or {value: ...}
            for k in ("name", "value", "refineryName"):
                vv = v.get(k)
                if isinstance(vv, str) and vv.strip():
                    return vv
        # fallbacks seen in some datasets
        for k in ("refineryName", "refinery_code", "refineryCode"):
            vv = obj.get(k)
            if isinstance(vv, str) and vv.strip():
                return vv
        return ""

    all_tags = datafetcher.iterator_to_dicts(datafetcher.list_objects(ontology=ontology, object_type=object_type))

    out: list[dict] = []
    refinery_selected_str = str(refinery_selected).strip()
    for obj in all_tags:
        if not isinstance(obj, dict):
            continue
        ref = _extract_refinery_name(obj)
        if ref and ref == refinery_selected_str:
            out.append(obj)

    return out


st.title("dp_2")

if not TOKEN:
    st.warning("Foundry token not configured (tokens.txt).")
    st.stop()

# gets all refineries first then filters out countries. country selection then filters refineries
refineries_data = data_fetcher.iterator_to_dicts(
    data_fetcher.list_objects(ontology="default", object_type="Refinery")
)

refinery_labels: list[dict] = []
for refinery in refineries_data:
    if (
        isinstance(refinery, dict)
        and refinery.get("refineryCode")
        and refinery.get("refineryName")
        and (refinery.get("countryCode") or refinery.get("country"))
    ):
        refinery_labels.append(
            {
                "refineryCode": refinery.get("refineryCode"),
                "refineryName": refinery.get("refineryName"),
                "isActive": refinery.get("isActive"),
                "countryCode": refinery.get("countryCode"),
                "country": refinery.get("country"),
            }
        )

refinery_country_codes = {r.get("countryCode") for r in refinery_labels if r.get("countryCode")}
refinery_country_names = {r.get("country") for r in refinery_labels if r.get("country")}

country_data = data_fetcher.iterator_to_dicts(
    data_fetcher.list_objects(ontology="default", object_type="Country_2")
)

country_labels: list[dict] = []
for country in country_data:
    if not isinstance(country, dict):
        continue
    code = country.get("code")
    name = country.get("name")
    if not code or not name:
        continue
    if (code in refinery_country_codes) or (name in refinery_country_names):
        country_labels.append({"code": code, "name": name})

country_selected = st.selectbox(
    label="Country",
    options=country_labels,
    index=None,
    format_func=fmt_country,
)

if country_selected is not None:
    refineries = [
        refinery_label
        for refinery_label in refinery_labels
        if (
            refinery_label.get("countryCode") == country_selected.get("code")
            or refinery_label.get("country") == country_selected.get("name")
        )
    ]

    refinery_selected = st.selectbox(
        label="Refinery",
        options=refineries,
        index=None,
        format_func=fmt_refinery,
    )

    if refinery_selected is not None:
        refinery_name = refinery_selected.get("refineryName") or refinery_selected.get("name")
        sensors = get_sensors(
            ontology="default",
            object_type="DownstreamTag",
            refinery_selected=refinery_name,
            datafetcher=data_fetcher,
        )
        st.write(sensors)
