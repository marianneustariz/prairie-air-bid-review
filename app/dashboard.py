"""Prairie Air supplier bid review: the dashboard Dana opens after each run.

    streamlit run app/dashboard.py

Reads the latest run of each sourcing event from the MySQL database whose login is in
.streamlit/secrets.toml (on Streamlit Community Cloud: the app's Settings > Secrets).
"""
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bidreview import db  # noqa: E402

st.set_page_config(page_title="Prairie Air bid review", page_icon="✈️", layout="wide")

READY, NOT_READY, BENCH = "#257de0", "#b4b4b4", "#666666"
SEVERITY_LABEL = {"block": "⛔ Must resolve before award", "warn": "⚠️ Read before deciding", "info": "ℹ️ For information"}
FLAG_LABEL = {
    "COULD_NOT_READ": "Bid could not be read", "MISSING_FIELD": "Missing information", "INVALID_VALUE": "Impossible or blank value",
    "INSTRUCTION_IN_BID": "Bid tries to instruct the review system", "MISSING_CERT": "Missing document",
    "ITEM_NOT_QUOTED": "Item not quoted", "QTY_SHORT": "Quantity short", "PRICE_LOW": "Price suspiciously low",
    "PRICE_HIGH": "Price above benchmark", "HIDDEN_FEE": "Extra charge outside the price table", "ARITHMETIC": "Totals don't add up",
    "LATE_DELIVERY": "Delivery too late", "POOR_HISTORY": "Poor on-time record", "NO_HISTORY": "New supplier",
    "CURRENCY_CONVERTED": "Converted from another currency", "UNIT_CONVERTED": "Converted from cases or packs",
    "EXTRA_ITEM": "Item not requested", "OVERRIDE_REJECTED": "Agent correction refused",
}


@st.cache_resource
def engine():
    return db.get_engine()


@st.cache_data(ttl=60)
def load():
    e = engine()
    q = lambda s: pd.read_sql(s, e)
    runs = q("SELECT * FROM runs")
    latest = runs.sort_values("finished_at").groupby("event_id").tail(1)
    ids = tuple(latest["run_id"]) or ("none",)
    ph = ",".join(f"'{i}'" for i in ids)
    return (latest, q("SELECT * FROM events"), q(f"SELECT * FROM scores WHERE run_id IN ({ph})"),
            q(f"SELECT * FROM flags WHERE run_id IN ({ph})"), q(f"SELECT * FROM benchmarks WHERE run_id IN ({ph})"),
            q(f"SELECT * FROM fees WHERE run_id IN ({ph})"))


try:
    runs, events, scores, flags, bench, fees = load()
except db.NotConfigured:
    st.error("The database login is missing. Fill in .streamlit/secrets.toml (on Streamlit Cloud: Settings > Secrets) "
             "with the five DB_ values from the instructor's email.")
    st.stop()
except Exception as ex:
    if "OperationalError" in type(ex).__name__:
        st.error("Can't reach the cloud database. Check the five DB_ values in the app's Secrets (or .streamlit/secrets.toml), "
                 "and that the password is the new one.")
    else:
        st.error(f"No results yet. Run `/review-bids data/raw/events/<event>` first. ({type(ex).__name__})")
    st.stop()
if runs.empty:
    st.info("No results yet. Run `/review-bids data/raw/events/<event>` in Claude Code first.")
    st.stop()

ev_all = events.merge(runs, on="event_id")
ev_all = ev_all.assign(_test=ev_all.event_id.str.contains("TEST")).sort_values(["_test", "issued"], ascending=[True, False])
labels = {r.event_id: f"{r.event_id} · {r.title}" for r in ev_all.itertuples()}
with st.sidebar:
    st.markdown("### Sourcing event")
    event_id = st.selectbox("Choose the event", list(labels), format_func=labels.get, label_visibility="collapsed")
    st.caption(f"Data: {db.describe(engine())}")

ev = ev_all[ev_all.event_id == event_id].iloc[0]
run_id = ev["run_id"]
sc = scores[scores.run_id == run_id].sort_values("rank_no")
fl = flags[flags.run_id == run_id]
bm = bench[bench.run_id == run_id]
items = json.loads(ev["items"])

st.title(ev["title"])
st.caption(f"Event {event_id} · bids due {ev['bids_due']} · needed by {ev['required_by']} · "
           f"reviewed {str(ev['finished_at'])[:16].replace('T', ' ')} · run `{run_id}`")
st.markdown("Prairie Air asked suppliers to bid on this equipment. This page shows **who to award the order to**, "
            "what each bid really costs, and **what to check with a supplier first**.")

# ---- 1. The decision first
ready = sc[sc.ready_to_award == 1]
if not ready.empty:
    top = ready.iloc[0]
    second = ready.iloc[1] if len(ready) > 1 else None
    gap = f", **${second.landed_cost_usd - top.landed_cost_usd:,.0f} less** than the next ready bid ({second.supplier_name})" \
        if second is not None and second.landed_cost_usd > top.landed_cost_usd else ""
    cheapest = ready.sort_values("landed_cost_usd").iloc[0]
    if cheapest.bid_id != top.bid_id:  # the best score is not the lowest price: say so, and what the difference buys
        gap = (f". Note: **{cheapest.supplier_name}** is ${top.landed_cost_usd - cheapest.landed_cost_usd:,.0f} cheaper but scores lower "
               f"(delivery {int(cheapest.lead_time_days)} days, on time {cheapest.on_time_rate:.0%} of the time, against "
               f"{int(top.lead_time_days)} days and {top.on_time_rate:.0%})")
    st.success(f"### Recommended: {top.supplier_name}\nTotal cost **${top.landed_cost_usd:,.0f}** including extra charges, "
               f"delivery in {int(top.lead_time_days)} days{gap}. Score {top.total_score:.0f} of 100.")
else:
    st.error("### No supplier is ready to award yet\nEvery bid has at least one problem that must be resolved first. See the flags below.")

blocked = sc[sc.ready_to_award == 0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Bids received", len(sc))
c2.metric("Ready to award", len(ready))
c3.metric("Need follow-up first", len(blocked))
c4.metric("Extra charges found", f"${fees[fees.run_id == run_id].amount_usd.sum():,.0f}")
if int(ev["review_rounds"]) >= 3:
    st.warning("The reviewer stopped after 3 rounds. Some questions are still open for you: see the flags.")

# ---- 2. The shortlist
st.subheader("Shortlist")
table = pd.DataFrame({
    "Rank": sc.rank_no, "Supplier": sc.supplier_name,
    "Status": sc.ready_to_award.map({1: "✅ Ready to award", 0: "⛔ Follow up first"}),
    "Total cost incl. extra charges": sc.landed_cost_usd.map(lambda v: f"${v:,.0f}" if pd.notna(v) else "Can't price yet"),
    "Extra charges": sc.fees_usd,
    "Delivery (days)": sc.lead_time_days, "On-time record": sc.on_time_rate,
    "Documents": sc.certs_provided.astype(int).astype(str) + " of " + sc.certs_required.astype(int).astype(str),
    "Score (of 100)": sc.total_score, "Problems": sc.blocking_flags + sc.warning_flags,
})
# key per run: a fresh table for each event, so the old event's rows never linger after switching (seen by the MCP check, run EV-2026-04)
_w = json.loads((ROOT / "config" / "settings.json").read_text())["weights"]
st.caption(f"How the score works: price {_w['price']}%, delivery {_w['delivery']}% (days and on-time record), "
           f"risk {_w['risk']}% (flags and supplier history), documents {_w['compliance']}%. "
           "Hover over a column name for what it means.")
st.dataframe(table, key=f"shortlist-{run_id}", hide_index=True, width="stretch", column_config={
    "Status": st.column_config.TextColumn(help="Ready to award: nothing blocks this bid. Follow up first: something must be "
                                               "fixed or confirmed with the supplier before it can win (see the list below)."),
    "Total cost incl. extra charges": st.column_config.TextColumn(help="What Prairie Air would actually pay: the quoted prices "
                                                                       "plus any extra charges found in the bid, in US dollars."),
    "Extra charges": st.column_config.NumberColumn(format="$%,.0f", help="Costs on top of the quoted prices, such as freight, "
                                                                          "crating or handling, found in the bid's notes."),
    "Delivery (days)": st.column_config.NumberColumn(help="Days from order to delivery, as the supplier quoted."),
    "On-time record": st.column_config.NumberColumn(format="percent", help="Share of this supplier's past orders "
                                                                            "that arrived on time."),
    "Documents": st.column_config.TextColumn(help="Required documents provided, out of those the request asked for."),
    "Score (of 100)": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f",
                                                      help="Weighted score: see 'How the score works' above the table."),
})

# ---- 3. The chart: total cost per supplier against the benchmark
st.subheader("Total cost per supplier, compared with the benchmark")
plot = sc.dropna(subset=["landed_cost_usd"]).sort_values("landed_cost_usd", ascending=False)
bench_total = sum(it["qty"] * float(bm[bm.item_code == it["item_code"]].median_usd.iloc[0])
                  for it in items if not bm[bm.item_code == it["item_code"]].empty and pd.notna(bm[bm.item_code == it["item_code"]].median_usd.iloc[0]))
fig = go.Figure(go.Bar(
    x=plot.landed_cost_usd, y=plot.supplier_name + plot.ready_to_award.map({1: "", 0: "  (follow up)"}), orientation="h",
    marker=dict(color=plot.ready_to_award.map({1: READY, 0: NOT_READY}), cornerradius=4),
    customdata=plot[["fees_usd", "total_score"]].fillna(0).values,
    hovertemplate="%{y}<br>Total cost $%{x:,.0f}<br>of which extra charges $%{customdata[0]:,.0f}<br>Score %{customdata[1]:.0f}<extra></extra>"))
if bench_total:
    fig.add_vline(x=bench_total, line=dict(color=BENCH, dash="dash", width=2),
                  annotation_text=f"Benchmark ${bench_total:,.0f}", annotation_position="top")
fig.update_layout(height=60 + 42 * len(plot), margin=dict(l=10, r=20, t=30, b=30), bargap=0.35, showlegend=False,
                  xaxis=dict(title="Total cost incl. extra charges (USD)", tickprefix="$", tickformat=",.0f", gridcolor="rgba(128,128,128,0.15)"),
                  yaxis=dict(title=None), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
st.plotly_chart(fig, width="stretch")
st.caption("Blue: ready to award. Grey: follow up first. Dashed line: what the order would cost at the benchmark middle price. "
           "Bids that could not be priced are not shown.")
src = str(ev["benchmark_source"])
if "PLACEHOLDER" in src:
    st.warning("The benchmark is a placeholder range, not public data yet. Treat the dashed line as illustrative.")

# ---- 4. Flags and why
st.subheader("What needs your attention, and why")
names = dict(zip(sc.bid_id, sc.supplier_name))
show = fl[fl.severity != "info"] if not st.toggle("Also show conversions (currency, packs)", value=False) else fl
order = {"block": 0, "warn": 1, "info": 2}
for sev in sorted(show.severity.unique(), key=order.get):
    part = show[show.severity == sev]
    st.markdown(f"**{SEVERITY_LABEL[sev]}** ({len(part)})")
    for bid_id, g in part.groupby("bid_id", sort=False):
        with st.expander(f"{names.get(bid_id, bid_id)}: " + ", ".join(FLAG_LABEL.get(c, c) for c in g.code)):
            for f in g.itertuples():
                who = "the reviewer agent" if f.raised_by != "rules" else "a rule check"
                st.markdown(f"- **{FLAG_LABEL.get(f.code, f.code)}.** {f.message}  \n  <small>Evidence: {f.evidence} · raised by {who}</small>",
                            unsafe_allow_html=True)

# ---- 5. Limits
st.divider()
st.markdown(
    f"**What this can't tell you.** Prices are compared on what the suppliers wrote; the system can't see equipment quality, "
    f"service after the sale, or terms that were agreed outside the bid. "
    + ("The benchmark is a typed placeholder range, because public federal contract awards had too few matching prices, "
       "so it is a rough range check, not a target price. " if "PLACEHOLDER" in str(src).upper() else
       f"The benchmark ({src}) comes from federal contract awards, a different buyer with different volumes, "
       "so it is a range check, not a target price. ")
    + f"Exchange rates are fixed at the rate in "
    f"the settings, not the rate on the day you pay. Every bid, supplier and figure here is generated for a course project.")
st.caption(f"Data date: bids due {ev['bids_due']}. Run log: work/runs/{run_id}/log.md")
