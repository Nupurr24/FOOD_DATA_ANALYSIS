import streamlit as st
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from sql_queries import QUERIES

DB_PATH = st.secrets.get("DB_PATH", "food.db")

@st.cache_data(show_spinner=False)
def load_df(query, params=None):
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(query, con, params=params or {})
    con.close()
    return df

@st.cache_data(show_spinner=False)
def get_options():
    cities = load_df("SELECT DISTINCT city FROM donation WHERE city IS NOT NULL ORDER BY city;")["city"].dropna().tolist()
    providers = load_df("SELECT provider_id, name FROM provider ORDER BY name;")
    food_types = load_df("SELECT DISTINCT food_type FROM donation ORDER BY food_type;")["food_type"].tolist()
    meal_types = load_df("SELECT DISTINCT meal_type FROM donation ORDER BY meal_type;")["meal_type"].tolist()
    return cities, providers, food_types, meal_types

def kpi():
    col1,col2,col3,col4 = st.columns(4)
    total = load_df("SELECT COUNT(*) n FROM donation;")["n"][0]
    available = load_df("SELECT COUNT(*) n FROM donation WHERE status='available';")["n"][0]
    claimed = load_df("SELECT COUNT(*) n FROM donation WHERE status='claimed';")["n"][0]
    expired = load_df("SELECT COUNT(*) n FROM donation WHERE status='expired';")["n"][0]
    col1.metric("Total Listings", total)
    col2.metric("Available", available)
    col3.metric("Claimed", claimed)
    col4.metric("Expired", expired)

def filter_block():
    st.subheader("Filters")
    cities, providers, food_types, meal_types = get_options()
    f_city = st.multiselect("City", cities)
    f_provider = st.selectbox("Provider", ["(All)"] + [f"{r.provider_id} — {r.name}" for r in load_df("SELECT provider_id, name FROM provider ORDER BY name;").itertuples()], index=0)
    f_food = st.multiselect("Food Type", food_types)
    f_meal = st.multiselect("Meal Type", meal_types)
    return f_city, f_provider, f_food, f_meal

def build_where(f_city, f_provider, f_food, f_meal):
    clauses = []
    params = {}
    if f_city:
        placeholders = ",".join(["?"]*len(f_city))
        clauses.append(f"city IN ({placeholders})")
        for i,v in enumerate(f_city): params[f"city{i}"] = v
    if f_provider and f_provider != "(All)":
        pid = int(f_provider.split("—")[0].strip())
        clauses.append("provider_id = ?")
        params["pid"] = pid
    if f_food:
        placeholders = ",".join(["?"]*len(f_food))
        clauses.append(f"food_type IN ({placeholders})")
        for i,v in enumerate(f_food): params[f"food{i}"] = v
    if f_meal:
        placeholders = ",".join(["?"]*len(f_meal))
        clauses.append(f"meal_type IN ({placeholders})")
        for i,v in enumerate(f_meal): params[f"meal{i}"] = v
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    # convert dict to ordered tuple for sqlite param style
    ordered = tuple(params[k] for k in sorted(params.keys(), key=lambda x: (x.rstrip("0123456789"), int(''.join(filter(str.isdigit,x)) or 0))))
    return where, ordered

def list_donations(f_city, f_provider, f_food, f_meal):
    where, params = build_where(f_city, f_provider, f_food, f_meal)
    q = f"""
    SELECT d.donation_id, d.food_type, d.meal_type, d.quantity, d.unit, d.status,
           d.city, d.expiry_at, p.name AS provider_name, p.phone AS provider_contact
    FROM donation d JOIN provider p ON d.provider_id=p.provider_id
    {where}
    ORDER BY d.expiry_at
    """
    df = load_df(q, params)
    st.subheader("Available Donations")
    st.dataframe(df, use_container_width=True)
    if not df.empty:
        st.caption("Tip: Click column headers to sort.")

def charts():
    st.subheader("Visualizations")
    by_city = load_df("SELECT city, COUNT(*) AS total FROM donation GROUP BY city ORDER BY total DESC LIMIT 10;")
    if not by_city.empty:
        fig, ax = plt.subplots()
        ax.bar(by_city["city"], by_city["total"])
        ax.set_title("Listings by City (Top 10)")
        ax.tick_params(axis='x', rotation=45)
        st.pyplot(fig)

    top_food = load_df("SELECT food_type, COUNT(*) AS total FROM donation GROUP BY food_type ORDER BY total DESC LIMIT 10;")
    if not top_food.empty:
        fig2, ax2 = plt.subplots()
        ax2.bar(top_food["food_type"], top_food["total"])
        ax2.set_title("Top Food Types")
        ax2.tick_params(axis='x', rotation=45)
        st.pyplot(fig2)

def crud():
    st.subheader("CRUD")
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Create Provider", "Create Donation", "Claim Donation", "Update Status", "Delete Donation"])

    with tab1:
        st.write("Add a new provider")
        name = st.text_input("Name")
        ptype = st.selectbox("Type", ["Restaurant","Supermarket","Grocery Store","Bakery","Caterer","Other"])
        phone = st.text_input("Contact (phone)")
        city = st.text_input("City")
        address = st.text_area("Address")
        if st.button("Create Provider"):
            con = sqlite3.connect(DB_PATH); cur = con.cursor()
            cur.execute("INSERT INTO provider(name, provider_type, phone, city, address) VALUES (?,?,?,?,?)", (name, ptype, phone, city, address))
            con.commit(); con.close()
            st.success("Provider created.")

    with tab2:
        st.write("Add a new donation")
        con = sqlite3.connect(DB_PATH)
        providers = pd.read_sql_query("SELECT provider_id, name FROM provider ORDER BY name;", con)
        con.close()
        pid = st.selectbox("Provider", providers["provider_id"].astype(str)+" — "+providers["name"])
        food_type = st.text_input("Food Type")
        meal_type = st.selectbox("Meal Type", ["Breakfast","Lunch","Dinner","Snack","Other"])
        quantity = st.number_input("Quantity", min_value=0.0, step=1.0)
        unit = st.text_input("Unit", value="portions")
        city = st.text_input("City")
        expiry = st.text_input("Expiry (YYYY-MM-DD HH:MM)")
        if st.button("Create Donation"):
            con = sqlite3.connect(DB_PATH); cur = con.cursor()
            provider_id = int(pid.split("—")[0].strip())
            cur.execute("""INSERT INTO donation(provider_id, food_type, meal_type, quantity, unit, expiry_at, city, status)
                           VALUES (?,?,?,?,?,?,?, 'available')""",
                        (provider_id, food_type, meal_type, quantity, unit, expiry, city))
            con.commit(); con.close()
            st.success("Donation created.")

    with tab3:
        st.write("Claim an available donation")
        con = sqlite3.connect(DB_PATH)
        avail = pd.read_sql_query("SELECT donation_id, food_type, city FROM donation WHERE status='available' ORDER BY expiry_at LIMIT 200;", con)
        receivers = pd.read_sql_query("SELECT receiver_id, name, receiver_type, contact FROM receiver ORDER BY name;", con)
        con.close()
        if avail.empty:
            st.info("No available donations.")
        else:
            did = st.selectbox("Donation", avail["donation_id"].astype(str)+" — "+avail["food_type"]+" ("+avail["city"].fillna('')+")")
            rid = st.selectbox("Receiver", receivers["receiver_id"].astype(str)+" — "+receivers["name"]+" ("+receivers["receiver_type"]+")")
            if st.button("Create Claim & Mark Claimed"):
                con = sqlite3.connect(DB_PATH); cur = con.cursor()
                donation_id = int(did.split("—")[0].strip())
                receiver_id = int(rid.split("—")[0].strip())
                r = receivers[receivers["receiver_id"]==receiver_id].iloc[0]
                cur.execute("""INSERT INTO claim(donation_id, receiver_id, claimer_name, claimer_type, phone, status, claimed_at)
                               VALUES (?,?,?,?,?, 'completed', CURRENT_TIMESTAMP)""",
                            (donation_id, receiver_id, r["name"], r["receiver_type"], r["contact"]))
                cur.execute("UPDATE donation SET status='claimed' WHERE donation_id=?", (donation_id,))
                con.commit(); con.close()
                st.success("Claim recorded and donation marked as claimed.")

    with tab4:
        st.write("Update a donation status")
        did = st.text_input("Donation ID")
        new_status = st.selectbox("New Status", ["available","claimed","expired","cancelled"])
        if st.button("Update Status"):
            con = sqlite3.connect(DB_PATH); cur = con.cursor()
            cur.execute("UPDATE donation SET status=? WHERE donation_id=?", (new_status, did))
            con.commit(); con.close()
            st.success("Status updated.")

    with tab5:
        st.write("Delete a donation")
        did = st.text_input("Donation ID to delete")
        if st.button("Delete Donation"):
            con = sqlite3.connect(DB_PATH); cur = con.cursor()
            cur.execute("DELETE FROM claim WHERE donation_id=?", (did,))
            cur.execute("DELETE FROM donation WHERE donation_id=?", (did,))
            con.commit(); con.close()
            st.success("Donation (and related claims) deleted.")

def analytics_queries():
    st.subheader("Analytics: 15 SQL Queries")
    for title, q in QUERIES:
        st.markdown(f"**{title}**")
        df = load_df(q)
        st.dataframe(df, use_container_width=True)
        # simple auto-bar if 2 columns and 1st is categorical-ish
        if df.shape[1]==2 and df[df.columns[1]].apply(lambda x: isinstance(x,(int,float)) and pd.notna(x)).all():
            fig, ax = plt.subplots()
            ax.bar(df.iloc[:,0].astype(str), df.iloc[:,1])
            ax.set_title(title)
            ax.tick_params(axis='x', rotation=45)
            st.pyplot(fig)

def main():
    st.title("Local Food Wastage Management System")
    st.caption("Connect surplus food providers with receivers. Filter, CRUD, claims, and analytics.")
    kpi()
    f_city, f_provider, f_food, f_meal = filter_block()
    list_donations(f_city, f_provider, f_food, f_meal)
    charts()
    st.divider()
    crud()
    st.divider()
    analytics_queries()

if __name__ == "__main__":
    main()
