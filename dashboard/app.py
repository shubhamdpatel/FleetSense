
import os
from datetime import timedelta
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="FleetSense Dashboard",
    page_icon="🚕",
    layout="wide",
)


# --------------------------------------------------
# HOME PAGE - MAIN DASHBOARD
# --------------------------------------------------

def home():

    st.title("🚕 FleetSense – Operations Analytics")
    st.caption("NYC Yellow Taxi | 2025")

    # --------------------------------------------------
    # DATABASE CONFIGURATION
    # --------------------------------------------------

    project_root = Path(__file__).resolve().parents[1]

    # Default database for local development
    default_db_path = (
        project_root / "data" / "warehouse" / "fleetsense.duckdb"
    )

    # Read deployment database path from environment variable
    configured_db_path = os.getenv("FLEETSENSE_DB_PATH")

    # If environment variable is not available, check Streamlit secrets
    if not configured_db_path:
        try:
            configured_db_path = st.secrets["FLEETSENSE_DB_PATH"]
        except (KeyError, FileNotFoundError):
            configured_db_path = None

    # Use configured database or local default
    if configured_db_path:
        db_path = Path(configured_db_path)

        if not db_path.is_absolute():
            db_path = project_root / db_path
    else:
        db_path = default_db_path

    if not db_path.exists():
        st.error(f"Database not found: {db_path}")
        st.stop()

    temp_dir = project_root / "data" / "warehouse" / "duckdb_temp"
    temp_dir.mkdir(parents=True, exist_ok=True)

    def get_connection():
        return duckdb.connect(
            str(db_path),
            read_only=True,
            config={
                "threads": "1",
                "preserve_insertion_order": "false",
                "temp_directory": temp_dir.as_posix(),
                "memory_limit": "2GB",
            },
        )

    con = get_connection()

    # --------------------------------------------------
    # CACHED FILTER OPTIONS
    # --------------------------------------------------

    @st.cache_data
    def get_date_range():
        with get_connection() as connection:
            return connection.execute("""
                SELECT
                    MIN(trip_date),
                    MAX(trip_date)
                FROM dashboard_daily_zone_summary
            """).fetchone()

    @st.cache_data
    def get_zones():
        with get_connection() as connection:
            return connection.execute("""
                SELECT DISTINCT
                    z.LocationID AS zone_id,
                    z.Borough AS borough,
                    z.Zone AS zone
                FROM dim_zones z
                INNER JOIN dashboard_daily_zone_summary s
                    ON z.LocationID = s.zone_id
                ORDER BY z.Borough, z.Zone
            """).fetchdf()

    min_date, max_date = get_date_range()

    if min_date is None or max_date is None:
        st.error("No dashboard summary data available.")
        con.close()
        st.stop()

    zones = get_zones()

    zones["label"] = (
        zones["zone_id"].astype(str)
        + " - "
        + zones["zone"]
        + " ("
        + zones["borough"].fillna("Unknown")
        + ")"
    )

    zone_labels = zones["label"].tolist()
    zone_lookup = dict(zip(zones["label"], zones["zone_id"], strict=True))

    # --------------------------------------------------
    # SIDEBAR FILTERS
    # --------------------------------------------------

    st.sidebar.header("Dashboard Filters")

    selected_dates = st.sidebar.date_input(
        "Select date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    if not isinstance(selected_dates, (tuple, list)) or len(selected_dates) != 2:
        st.info("Please select a start date and an end date.")
        con.close()
        st.stop()

    start_date, end_date = selected_dates

    if start_date > end_date:
        st.error("Start date cannot be after end date.")
        con.close()
        st.stop()

    selected_zones = st.sidebar.multiselect(
        "Select pickup zones",
        options=zone_labels,
        default=zone_labels,
    )

    if not selected_zones:
        st.warning("Please select at least one pickup zone.")
        con.close()
        st.stop()

    selected_zone_ids = [
        zone_lookup[label] for label in selected_zones
    ]

    end_date_exclusive = end_date + timedelta(days=1)

    zone_placeholders = ", ".join(["?"] * len(selected_zone_ids))

    summary_filter = f"""
        trip_date >= ?
        AND trip_date < ?
        AND zone_id IN ({zone_placeholders})
    """

    query_params = [
        start_date,
        end_date_exclusive,
        *selected_zone_ids,
    ]

    # --------------------------------------------------
    # OVERVIEW KPI
    # --------------------------------------------------

    total_trips = con.execute(
        f"""
        SELECT COALESCE(SUM(total_trips), 0)
        FROM dashboard_daily_zone_summary
        WHERE {summary_filter}
        """,
        query_params,
    ).fetchone()[0]

    st.subheader("Overview")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Trips", f"{total_trips:,.0f}")

    with col2:
        st.metric("Selected Zones", f"{len(selected_zone_ids):,}")

    with col3:
        st.metric(
            "Selected Period",
            f"{(end_date - start_date).days + 1} days",
        )

    # --------------------------------------------------
    # ZONE DEMAND RANKING
    # --------------------------------------------------

    st.divider()
    st.subheader("Zone Demand Ranking")

    zone_ranking = con.execute(
        f"""
        SELECT
            zone_id,
            borough,
            zone,
            SUM(total_trips) AS total_trips
        FROM dashboard_daily_zone_summary
        WHERE {summary_filter}
        GROUP BY zone_id, borough, zone
        ORDER BY total_trips DESC
        """,
        query_params,
    ).fetchdf()

    if not zone_ranking.empty:
        zone_ranking.insert(
            0,
            "rank",
            range(1, len(zone_ranking) + 1),
        )

        # Each zone's share of all trips in the current selection,
        # calculated before the table is cut to the top 20.
        zone_ranking["share_of_trips_pct"] = (
            zone_ranking["total_trips"]
            / zone_ranking["total_trips"].sum()
            * 100
        ).round(2)

        st.caption(
            "Pickup zones ranked by trip volume for the selected filters. "
            "Share is the percentage of all trips in the selection."
        )

        st.dataframe(
            zone_ranking.head(20),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No zone demand data found for the selected filters.")

    # --------------------------------------------------
    # HOURLY DEMAND PROFILE
    # --------------------------------------------------

    st.divider()
    st.subheader("Hourly Demand Profile")

    hourly_filter = f"""
        trip_date >= ?
        AND trip_date < ?
        AND zone_id IN ({zone_placeholders})
    """

    hourly_demand = con.execute(
        f"""
        SELECT
            trip_hour,
            shift,
            SUM(total_trips) AS total_trips
        FROM hourly_demand
        WHERE {hourly_filter}
        GROUP BY trip_hour, shift
        ORDER BY trip_hour
        """,
        query_params,
    ).fetchdf()

    if not hourly_demand.empty:
        hourly_pivot = hourly_demand.pivot(
            index="trip_hour",
            columns="shift",
            values="total_trips",
        ).fillna(0)

        hourly_pivot = hourly_pivot.reindex(range(24), fill_value=0)
        hourly_pivot.index.name = "Hour"

        st.line_chart(
            hourly_pivot,
            use_container_width=True,
        )

        st.caption("Day: 06:00–21:59 | Night: 22:00–05:59")
    else:
        st.info("No hourly demand data found for the selected filters.")

    # --------------------------------------------------
    # CR-1 REVENUE COMPARISON
    # --------------------------------------------------

    st.divider()
    st.subheader("CR-1: Revenue Impact of Tolls and Surcharges")

    revenue = con.execute(
        f"""
        SELECT
            COALESCE(SUM(base_fare), 0)
                AS revenue_without_charges,

            COALESCE(SUM(revenue_with_charges), 0)
                AS revenue_with_charges,

            COALESCE(SUM(
                revenue_with_charges - base_fare
            ), 0) AS revenue_difference

        FROM dashboard_daily_zone_summary
        WHERE {summary_filter}
        """,
        query_params,
    ).fetchdf()

    revenue_without = revenue.iloc[0]["revenue_without_charges"]
    revenue_with = revenue.iloc[0]["revenue_with_charges"]
    revenue_difference = revenue.iloc[0]["revenue_difference"]

    rev1, rev2, rev3 = st.columns(3)

    with rev1:
        st.metric(
            "Revenue Without Charges",
            f"${revenue_without:,.2f}",
        )

    with rev2:
        st.metric(
            "Revenue With Charges",
            f"${revenue_with:,.2f}",
        )

    with rev3:
        st.metric(
            "Additional Revenue",
            f"${revenue_difference:,.2f}",
        )

    revenue_chart = pd.DataFrame({
        "Revenue Type": [
            "Without Charges",
            "With Charges",
        ],
        "Revenue": [
            revenue_without,
            revenue_with,
        ],
    })

    st.bar_chart(
        revenue_chart.set_index("Revenue Type"),
        use_container_width=True,
    )

    st.caption(
        "Includes tolls, extra, improvement surcharge, congestion surcharge, "
        "airport fee, and CBD congestion fee. MTA tax and tips are excluded."
    )

    # --------------------------------------------------
    # REVENUE BY ZONE
    # --------------------------------------------------

    st.subheader("Revenue Impact by Zone")

    revenue_by_zone = con.execute(
        f"""
        SELECT
            zone_id,
            borough,
            zone,
            SUM(total_trips) AS total_trips,
            ROUND(SUM(base_fare), 2)
                AS revenue_without_charges,
            ROUND(SUM(revenue_with_charges), 2)
                AS revenue_with_charges,
            ROUND(
                SUM(revenue_with_charges - base_fare), 2
            ) AS revenue_difference
        FROM dashboard_daily_zone_summary
        WHERE {summary_filter}
        GROUP BY zone_id, borough, zone
        ORDER BY revenue_difference DESC
        """,
        query_params,
    ).fetchdf()

    if not revenue_by_zone.empty:
        st.dataframe(
            revenue_by_zone.head(20),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No revenue data found for the selected filters.")

    con.close()


# --------------------------------------------------
# PAGE NAVIGATION
# --------------------------------------------------

PAGES_DIR = Path(__file__).resolve().parent / "pages"

pages = [
    st.Page(
        home,
        title="App",
        default=True,
    ),
    st.Page(
        str(PAGES_DIR / "Executive_Overview.py"),
        title="Executive Overview",
    ),
    st.Page(
        str(PAGES_DIR / "Demand_Analysis.py"),
        title="Demand Analysis",
    ),
    st.Page(
        str(PAGES_DIR / "Zone_Analysis.py"),
        title="Zone Analysis",
    ),
    st.Page(
        str(PAGES_DIR / "Revenue_Analysis.py"),
        title="Revenue Analysis",
    ),
    st.Page(
        str(PAGES_DIR / "Data_Quality.py"),
        title="Data Quality",
    ),
]

navigation = st.navigation(
    pages,
    position="sidebar",
)

navigation.run()
