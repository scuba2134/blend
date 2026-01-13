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
        parts = []
        if code:
            parts.append(str(code))
        if name:
            parts.append(str(name))
        display = " - ".join(parts) if parts else code or name or ""
        return display
    return str(o)


def fmt_refinery(o):
    if isinstance(o, dict):
        code = o.get("code") or o.get("refineryCode") or ""
        name = o.get("name") or o.get("refineryName") or ""
        parts = []
        if code:
            parts.append(str(code))
        if name:
            parts.append(str(name))
        display = " - ".join(parts) if parts else code or name or ""
        return display
    return str(o)


def fmt_sensor(o):
    if isinstance(o, dict):
        tag = o.get("tag") or ""
        parts = []
        if tag:
            parts.append(str(tag))
        display = " - ".join(parts) if parts else tag or ""
        return display
    return str(o)


def get_sensors(
    *,
    ontology: str,
    object_type: str,
    datafetcher: DataFetcher,
    property_name: str,
    property_value: str,
    select: list[str],
    queryType: str,
) -> list[dict]:
    """Fetch sensors for a refinery.

    This repo's `DataFetcher` includes a small compatibility helper
    `get_objects_by_property(...)` which lists + filters client-side.
    """

    if not property_value:
        return []

    try:
        objs = datafetcher.get_objects_by_property(
            ontology=ontology,
            object_type=object_type,
            property_name=property_name,
            property_value=property_value,
            select=select,
            queryType=queryType,
        )
        # our wrapper returns a list of dicts
        if isinstance(objs, list):
            return [o for o in objs if isinstance(o, dict)]
        return datafetcher.iterator_to_dicts(objs)
    except Exception as exc:
        st.error(f"Failed to fetch sensors: {exc}")
        return []


st.title("dp3")

if not TOKEN:
    st.warning("Foundry token not configured (tokens.txt).")
    st.stop()

# gets all refineries first then filters out countries. country selection then filters refineries
refineries_data = data_fetcher.iterator_to_dicts(
    data_fetcher.list_objects(ontology="default", object_type="Refinery")
)

refinery_labels = []
for refinery in refineries_data:
    if (
        isinstance(refinery, dict)
        and refinery.get("refineryCode")
        and refinery.get("refineryName")
        and refinery.get("country")
    ):
        refinery_labels.append(
            {
                "code": refinery.get("refineryCode"),
                "name": refinery.get("refineryName"),
                "isActive": refinery.get("isActive"),
                "countryCode": refinery.get("countryCode"),
                "country": refinery.get("country"),
            }
        )

refinery_country_codes = {r["countryCode"] for r in refinery_labels if r.get("countryCode")}
refinery_country_names = {r["country"] for r in refinery_labels if r.get("country")}

country_data = data_fetcher.iterator_to_dicts(
    data_fetcher.list_objects(ontology="default", object_type="Country_2")
)

country_labels = []
for country in country_data:
    if not isinstance(country, dict):
        continue
    if not country.get("code") or not country.get("name"):
        continue
    # keep same truthiness as the original script
    if (country.get("code") in refinery_country_codes) or (country.get("name") in refinery_country_names):
        country_labels.append({"code": country.get("code"), "name": country.get("name")})

country_selected = st.selectbox(label="Country", options=country_labels, index=None, format_func=fmt_country)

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
        sensors = get_sensors(
            ontology="default",
            object_type="DownstreamTag",
            datafetcher=data_fetcher,
            property_name="refinery",
            property_value=str(refinery_selected["name"]),
            select=["tag", "refinery", "units"],
            queryType="eq",
        )

        sensor_selected = st.selectbox(
            label="Sensor tag",
            options=sensors,
            index=None,
            format_func=fmt_sensor,
        )

        if sensor_selected is not None:
            st.write(sensor_selected)
