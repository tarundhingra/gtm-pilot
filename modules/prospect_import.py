"""Module 1: Prospect Import, Validation, Duplicate Detection, and Sample Data."""

from pathlib import Path
import pandas as pd
import streamlit as st

from config.settings import INDIA_BRANDS_CSV_PATH
from database.db import (
    create_prospect,
    delete_prospect,
    find_duplicate_prospect,
    get_all_prospects,
)
from utils.helpers import standardize_prospect_dataframe


def import_dataframe_to_db(df: pd.DataFrame, is_sample: bool = False) -> dict:
    """Import validated dataframe rows into SQLite, skipping duplicates."""
    inserted = 0
    duplicates = 0
    skipped = 0

    for _, row in df.iterrows():
        company_name = row.get("Company Name", "").strip()
        if not company_name:
            skipped += 1
            continue

        website_url = row.get("Website URL", "").strip()
        if find_duplicate_prospect(company_name, website_url):
            duplicates += 1
            continue

        prospect_id = create_prospect(
            {
                "company_name": company_name,
                "website_url": website_url,
                "industry": row.get("Industry", ""),
                "country": row.get("Country", ""),
                "contact_name": row.get("Contact Name", ""),
                "contact_email": row.get("Contact Email", ""),
                "linkedin_url": row.get("LinkedIn URL", ""),
                "additional_notes": row.get("Additional Notes", ""),
            },
            is_sample=is_sample,
        )
        if prospect_id:
            inserted += 1
        else:
            skipped += 1

    return {"inserted": inserted, "duplicates": duplicates, "skipped": skipped}


def render_prospect_import() -> None:
    """Render the Import Prospects page."""
    st.header("Import Prospects")
    st.caption(
        "Upload brand prospect lists via CSV, add prospects manually, or load the fictional demo dataset."
    )

    tab_csv, tab_manual, tab_india = st.tabs(
        ["Upload Your Own CSV", "Add Prospect Manually", "Indian Brands CSV (15 Real Brands)"]
    )

    with tab_csv:
        st.subheader("Upload Prospect CSV")
        st.markdown(
            "Required columns: `Company Name`, `Website URL`, `Industry`, `Country`. "
            "Optional: `Contact Name`, `Contact Email`, `LinkedIn URL`, `Additional Notes`."
        )

        uploaded_file = st.file_uploader("Choose a CSV file", type=["csv"])
        if uploaded_file is not None:
            try:
                raw_df = pd.read_csv(uploaded_file)
                cleaned_df, errors = standardize_prospect_dataframe(raw_df)
                if errors:
                    for err in errors:
                        st.error(err)
                else:
                    st.success(f"Validated {len(cleaned_df)} rows from `{uploaded_file.name}`.")
                    st.dataframe(cleaned_df.head(20), use_container_width=True, hide_index=True)
                    if st.button("Import Validated Prospects", type="primary"):
                        summary = import_dataframe_to_db(cleaned_df, is_sample=False)
                        st.success(
                            f"Imported **{summary['inserted']}** new prospects "
                            f"(skipped **{summary['duplicates']}** duplicates)."
                        )
                        st.rerun()
            except Exception as exc:
                st.error(f"Could not parse CSV file: {exc}")

    with tab_manual:
        st.subheader("Add a Single Prospect")
        with st.form("manual_prospect_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                company_name = st.text_input("Company Name *")
                website_url = st.text_input("Website URL", placeholder="https://brand.com")
                industry = st.text_input("Industry", placeholder="Beauty & Skincare")
                country = st.text_input("Country", placeholder="United Kingdom")
            with col2:
                contact_name = st.text_input("Contact Name")
                contact_email = st.text_input("Contact Email")
                linkedin_url = st.text_input("LinkedIn URL")
                additional_notes = st.text_area("Additional Notes", height=80)

            submitted = st.form_submit_button("Add Prospect", type="primary")
            if submitted:
                if not company_name.strip():
                    st.error("Company Name is required.")
                elif find_duplicate_prospect(company_name, website_url):
                    st.warning(f"`{company_name}` (or its domain) already exists in the database.")
                else:
                    new_id = create_prospect(
                        {
                            "company_name": company_name,
                            "website_url": website_url,
                            "industry": industry,
                            "country": country,
                            "contact_name": contact_name,
                            "contact_email": contact_email,
                            "linkedin_url": linkedin_url,
                            "additional_notes": additional_notes,
                        }
                    )
                    if new_id:
                        st.success(f"Added **{company_name}** (ID #{new_id}).")
                        st.rerun()

    with tab_india:
        st.subheader("Real Indian Brands Dataset (15 Brands)")
        st.info(
            "15 real Indian fashion, beauty, and lifestyle brands with public website URLs "
            "for testing live website extraction and Faym creator-commerce outreach."
        )
        selected_path = Path(INDIA_BRANDS_CSV_PATH)
        if selected_path.exists():
            sample_csv_bytes = selected_path.read_bytes()
            sample_df = pd.read_csv(selected_path)
            st.dataframe(sample_df, use_container_width=True, hide_index=True)

            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("Load Indian Brands into Database", type="primary"):
                    cleaned_df, errors = standardize_prospect_dataframe(sample_df)
                    if errors:
                        st.error("; ".join(errors))
                    else:
                        summary = import_dataframe_to_db(cleaned_df, is_sample=True)
                        st.success(
                            f"Loaded **{summary['inserted']}** Indian brands "
                            f"(skipped **{summary['duplicates']}** duplicates)."
                        )
                        st.rerun()
            with col_b:
                st.download_button(
                    label="Download Indian Brands CSV",
                    data=sample_csv_bytes,
                    file_name="gtm_pilot_india_brands.csv",
                    mime="text/csv",
                )
        else:
            st.warning(f"Indian brands CSV file not found at `{selected_path}`.")

    st.divider()
    st.subheader("Imported Prospects Directory")
    prospects = get_all_prospects()
    if not prospects:
        st.info("No prospects imported yet. Upload a CSV or load the demo dataset above.")
        return

    df_all = pd.DataFrame(prospects)
    col_f1, col_f2, col_f3 = st.columns([2, 1, 1])
    with col_f1:
        search = st.text_input("Search by company, industry, or contact", key="import_search")
    with col_f2:
        countries = ["All"] + sorted([c for c in df_all["country"].unique() if c])
        country_filter = st.selectbox("Country", countries, key="import_country")
    with col_f3:
        statuses = ["All"] + sorted(df_all["status"].unique().tolist())
        status_filter = st.selectbox("Status", statuses, key="import_status")

    filtered = df_all.copy()
    if search:
        q = search.lower()
        mask = (
            filtered["company_name"].str.lower().str.contains(q, na=False)
            | filtered["industry"].str.lower().str.contains(q, na=False)
            | filtered["contact_name"].str.lower().str.contains(q, na=False)
        )
        filtered = filtered[mask]
    if country_filter != "All":
        filtered = filtered[filtered["country"] == country_filter]
    if status_filter != "All":
        filtered = filtered[filtered["status"] == status_filter]

    display_cols = [
        "id",
        "company_name",
        "industry",
        "country",
        "website_url",
        "contact_name",
        "status",
        "overall_score",
    ]
    st.dataframe(
        filtered[display_cols].rename(
            columns={
                "id": "ID",
                "company_name": "Company",
                "industry": "Industry",
                "country": "Country",
                "website_url": "Website",
                "contact_name": "Contact",
                "status": "Pipeline Stage",
                "overall_score": "Lead Score",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    col_exp, col_del = st.columns([1, 2])
    with col_exp:
        export_csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Export Filtered CSV",
            data=export_csv,
            file_name="gtm_pilot_prospects_export.csv",
            mime="text/csv",
        )
    with col_del:
        with st.expander("Delete a Prospect"):
            del_options = {f"#{p['id']} - {p['company_name']}": p["id"] for p in prospects}
            selected_del = st.selectbox("Select prospect to remove", list(del_options.keys()))
            if st.button("Delete Selected Prospect"):
                delete_prospect(del_options[selected_del])
                st.success("Prospect deleted.")
                st.rerun()
