from __future__ import annotations

import streamlit as st

from blending.app.data.connection_creds import HOST, TOKEN
from blending.app.data.data_fetch import DataFetcher


def _fmt_country(o):
    if isinstance(o, dict):
        code = o.get("code") or ""
        name = o.get("name") or ""
        parts = []
        if code:
            parts.append(str(code))
        if name:
            parts.append(str(name))
        return " - ".join(parts) if parts else code or name or ""
    return str(o)


def _fmt_refinery(o):
    if isinstance(o, dict):
        code = o.get("refineryCode") or o.get("code") or ""
        name = o.get("refineryName") or o.get("name") or ""
        parts = []
        if code:
            parts.append(str(code))
        if name:
            parts.append(str(name))
        return " - ".join(parts) if parts else code or name or ""
    return str(o)


@st.cache_data(ttl=600, show_spinner=False)
def _load_refineries_and_countries() -> tuple[list[dict], list[dict]]:
    """Fetch refineries and the list of countries that have refineries."""

    if not TOKEN:
        return [], []

    fetcher = DataFetcher()
    fetcher.connect(HOST, TOKEN)

    refineries_raw = fetcher.iterator_to_dicts(fetcher.list_objects(ontology="default", object_type="Refinery"))

    # Keep whole refinery dict so we can format and match on either code or name.
    refinery_labels: list[dict] = []
    refinery_country_codes: set[str] = set()
    refinery_country_names: set[str] = set()

    for refinery in refineries_raw:
        if not isinstance(refinery, dict):
            continue
        if refinery.get("refineryCode") and refinery.get("refineryName") and refinery.get("country"):
            refinery_labels.append(refinery)
            if refinery.get("countryCode"):
                refinery_country_codes.add(str(refinery.get("countryCode")))
            if refinery.get("country"):
                refinery_country_names.add(str(refinery.get("country")))

    countries_raw = fetcher.iterator_to_dicts(fetcher.list_objects(ontology="default", object_type="Country_2"))
    country_labels: list[dict] = []
    for country in countries_raw:
        if not isinstance(country, dict):
            continue
        code = country.get("code")
        name = country.get("name")
        if not code or not name:
            continue
        if (str(code) in refinery_country_codes) or (str(name) in refinery_country_names):
            country_labels.append({"code": str(code), "name": str(name)})

    return refinery_labels, country_labels


def render_country_refinery_dropdowns() -> tuple[dict | None, dict | None]:
    """Render Country + Refinery dropdowns.

    Returns: (country_selected, refinery_selected)
    """

    if not TOKEN:
        st.warning("Foundry token not configured (tokens.txt). Country/Refinery dropdowns disabled.")
        return None, None

    try:
        refineries, countries = _load_refineries_and_countries()
    except Exception as exc:
        msg = str(exc)
        if "UNAUTHORIZED" in msg or "Unauthorized" in msg:
            st.error(
                "Failed to load refineries from Foundry (UNAUTHORIZED). "
                "Check your Foundry token permissions and hostname. "
                f"Current HOST: {HOST}. "
                "You can set HOST in tokens.txt (HOST=<url>) and ensure the token can access "
                "ontology='default' with object types 'Refinery' and 'Country_2'."
            )
        else:
            st.error(f"Failed to load refineries from Foundry: {exc}")
        return None, None

    if not countries:
        st.info("No countries available.")
        return None, None

    country_selected = st.selectbox(
        label="Country",
        options=countries,
        index=None,
        format_func=_fmt_country,
        key="selected_country",
    )

    refinery_selected = None
    if country_selected is not None:
        refineries_filtered = [
            r
            for r in refineries
            if (
                r.get("countryCode") == country_selected.get("code")
                or r.get("country") == country_selected.get("name")
            )
        ]
        refinery_selected = st.selectbox(
            label="Refinery",
            options=refineries_filtered,
            index=None,
            format_func=_fmt_refinery,
            key="selected_refinery",
        )

    return country_selected, refinery_selected
