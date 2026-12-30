from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Retail Big Data Analytics Dashboard",
    page_icon="📊",
    layout="wide",
)


def parse_results(text: str) -> pd.DataFrame:
    """Parse tab-separated MapReduce output (METRIC|Name\\tValue) into a DataFrame."""
    records = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or "\t" not in line:
            continue
        key, value = line.split("\t", 1)
        if "|" not in key:
            continue
        metric, name = key.split("|", 1)
        try:
            records.append((metric, name, int(value)))
        except ValueError:
            continue
    return pd.DataFrame(records, columns=["Metric", "Name", "Value"])


def make_chart(data: pd.DataFrame, title: str, ylabel: str, kind: str = "bar"):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    if kind == "line":
        ax.plot(data["Name"], data["Value"], marker="o", color="#176B87", linewidth=2)
    else:
        ax.bar(data["Name"], data["Value"], color="#176B87")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", rotation=45)
    plt.setp(ax.get_xticklabels(), ha="right")
    ax.ticklabel_format(style="plain", axis="y")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    fig.tight_layout()
    return fig


def load_results_text() -> str | None:
    default_path = Path(__file__).resolve().parent / "results.txt"
    if default_path.exists():
        return default_path.read_text(encoding="utf-8")
    return None


def main():
    st.title("Retail Big Data Analytics Dashboard")
    st.caption(
        "Apache Hadoop HDFS & MapReduce Batch Analytics · "
        "100,000 Retail Transactions (200 Stores, 7 Days)"
    )

    with st.sidebar:
        st.header("Data Source")
        uploaded = st.file_uploader(
            "Upload results.txt (optional)",
            type=["txt"],
            help="Overrides the bundled results.txt from the repository.",
        )

    if uploaded is not None:
        raw_text = uploaded.getvalue().decode("utf-8", errors="replace")
    else:
        raw_text = load_results_text()

    if raw_text is None:
        st.warning(
            "`results.txt` was not found in the repository root. "
            "Upload your MapReduce `results.txt` file in the sidebar or commit it next to `dashboard.py`."
        )
        st.stop()

    df = parse_results(raw_text)
    if df.empty:
        st.error("No valid MapReduce records found in `results.txt`. Expected format: `METRIC|Name<TAB>IntegerValue`.")
        st.stop()

    def get_metric(metric: str) -> pd.DataFrame:
        return df[df["Metric"] == metric].copy()

    stores = get_metric("STORE")
    products = get_metric("PRODUCT")
    product_revenue = get_metric("PRODUCT_REVENUE")
    categories = get_metric("CATEGORY").sort_values("Value", ascending=False)
    hourly = get_metric("HOUR").sort_values("Name")
    daily = get_metric("DAY").sort_values("Name")
    total = get_metric("TOTAL")

    total_map = dict(zip(total["Name"], total["Value"]))
    total_revenue = total_map.get("Revenue", 0)
    total_transactions = total_map.get("Transactions", 0)

    top_stores = stores.nlargest(10, "Value")
    bottom_stores = stores.nsmallest(10, "Value")
    top_products = products.nlargest(10, "Value")

    daily["Change_Percent"] = daily["Value"].pct_change() * 100
    alerts = daily[daily["Change_Percent"] <= -10]

    # KPI Row
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Revenue (INR)", f"{total_revenue:,}", f"INR {total_revenue / 1e7:.2f} Cr")
    col2.metric("Transactions", f"{total_transactions:,}")
    if not top_stores.empty:
        best_store = top_stores.iloc[0]
        col3.metric("Highest Revenue Store", best_store["Name"], f"INR {best_store['Value']:,}")
    if not top_products.empty:
        best_prod = top_products.iloc[0]
        col4.metric("Top Product (Units)", best_prod["Name"], f"{best_prod['Value']:,} units")

    # Sales-Drop Alert Banner
    if alerts.empty:
        st.success("Sales Drop Alert Check: No daily sales drop of 10% or more detected.")
    else:
        for _, row in alerts.iterrows():
            st.error(
                f"ALERT: {row['Name']} — sales declined by {abs(row['Change_Percent']):.2f}% vs. previous day."
            )

    st.divider()

    tab_stores, tab_products, tab_categories, tab_time, tab_raw = st.tabs(
        ["Stores", "Products", "Categories", "Hourly & Daily Trends", "Reports & Raw Data"]
    )

    with tab_stores:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Top 10 Stores by Revenue")
            fig = make_chart(top_stores, "Top 10 Stores by Revenue", "Revenue (INR)")
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)
            st.dataframe(
                top_stores[["Name", "Value"]].rename(columns={"Name": "Store", "Value": "Revenue (INR)"}),
                hide_index=True,
                use_container_width=True,
            )
        with c2:
            st.subheader("Bottom 10 Stores by Revenue")
            fig = make_chart(bottom_stores, "Bottom 10 Stores by Revenue", "Revenue (INR)")
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)
            st.dataframe(
                bottom_stores[["Name", "Value"]].rename(columns={"Name": "Store", "Value": "Revenue (INR)"}),
                hide_index=True,
                use_container_width=True,
            )

    with tab_products:
        st.subheader("Top 10 Best-Selling Products (Units Sold)")
        fig = make_chart(top_products, "Top 10 Best-Selling Products", "Units Sold")
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)

        prod_table = products[["Name", "Value"]].rename(columns={"Name": "Product", "Value": "Units Sold"})
        if not product_revenue.empty:
            rev_table = product_revenue[["Name", "Value"]].rename(
                columns={"Name": "Product", "Value": "Revenue (INR)"}
            )
            prod_table = prod_table.merge(rev_table, on="Product", how="left")
        st.dataframe(
            prod_table.sort_values("Units Sold", ascending=False),
            hide_index=True,
            use_container_width=True,
        )

    with tab_categories:
        st.subheader("Category-wise Revenue")
        fig = make_chart(categories, "Category-wise Revenue", "Revenue (INR)")
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)

        cat_table = categories[["Name", "Value"]].rename(columns={"Name": "Category", "Value": "Revenue (INR)"})
        if total_revenue > 0:
            cat_table["Share (%)"] = (cat_table["Revenue (INR)"] / total_revenue * 100).round(2)
        st.dataframe(cat_table, hide_index=True, use_container_width=True)

    with tab_time:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Revenue by Hour of Day")
            if not hourly.empty:
                peak_hr = hourly.nlargest(1, "Value").iloc[0]
                st.info(f"Peak sales hour: **{peak_hr['Name']}:00–{peak_hr['Name']}:59** (INR {peak_hr['Value']:,})")
            fig = make_chart(hourly, "Revenue by Hour of Day", "Revenue (INR)", kind="line")
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)
        with c2:
            st.subheader("Daily Sales Performance")
            fig = make_chart(daily, "Daily Sales Performance", "Revenue (INR)", kind="line")
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

        st.dataframe(
            daily[["Name", "Value", "Change_Percent"]].rename(
                columns={"Name": "Date", "Value": "Revenue (INR)", "Change_Percent": "Day-over-Day Change (%)"}
            ),
            hide_index=True,
            use_container_width=True,
        )

    with tab_raw:
        st.subheader("Download CSV Reports")
        dl_cols = st.columns(5)
        exports = [
            ("top_stores.csv", top_stores),
            ("bottom_stores.csv", bottom_stores),
            ("top_products.csv", top_products),
            ("daily_sales.csv", daily),
            ("sales_alerts.csv", alerts),
        ]
        for col, (filename, data) in zip(dl_cols, exports):
            col.download_button(
                label=filename,
                data=data.to_csv(index=False),
                file_name=filename,
                mime="text/csv",
                use_container_width=True,
            )

        st.subheader("All Aggregated MapReduce Records")
        metric_filter = st.multiselect(
            "Filter by metric",
            options=sorted(df["Metric"].unique().tolist()),
            default=sorted(df["Metric"].unique().tolist()),
        )
        st.dataframe(df[df["Metric"].isin(metric_filter)], hide_index=True, use_container_width=True)


if __name__ == "__main__":
    main()
