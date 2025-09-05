import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import plotly.express as px
from sqlalchemy import create_engine, text

# --- Page Setup ---
st.set_page_config(
    page_title="Interactive BI Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📊 Interactive BI Dashboard")
st.write("Connect to your data, apply filters, and generate advanced, interactive charts.")

# --- Data Loading ---

@st.cache_data
def load_data_from_csv(file):
    """Loads data from an uploaded CSV file and caches it."""
    return pd.read_csv(file)

@st.cache_data
def load_data_from_url(url):
    """Loads data from a URL and caches it."""
    return pd.read_csv(url)

@st.cache_resource
def get_sql_engine():
    """Creates and caches a sample in-memory SQLite database with geo-data."""
    # Create sample data with Latitude and Longitude
    data = {
        'Date': pd.to_datetime(['2025-07-01', '2025-07-01', '2025-07-02', '2025-07-02', '2025-07-03', '2025-07-04', '2025-07-05']),
        'Region': ['North', 'South', 'North', 'East', 'South', 'East', 'West'],
        'Product_Category': ['Electronics', 'Home Goods', 'Electronics', 'Apparel', 'Home Goods', 'Apparel', 'Electronics'],
        'Units_Sold': [10, 15, 8, 20, 12, 18, 5],
        'Sale_Amount': [12000, 300, 9600, 600, 240, 540, 6000],
        'Customer_Satisfaction': [4, 5, 4, 3, 5, 3, 4],
        'Latitude': [40.7128, 34.0522, 40.7128, 42.3601, 34.0522, 42.3601, 37.7749],
        'Longitude': [-74.0060, -118.2437, -74.0060, -71.0589, -118.2437, -71.0589, -122.4194]
    }
    sample_df = pd.DataFrame(data)
    
    engine = create_engine('sqlite:///:memory:')
    sample_df.to_sql('sales', engine, index=False, if_exists='replace')
    return engine

def find_geo_columns(df):
    """Finds the names of latitude and longitude columns in a DataFrame."""
    lat_col = None
    lon_col = None
    for col in df.columns:
        col_lower = col.lower()
        if 'lat' in col_lower:
            lat_col = col
        if 'lon' in col_lower:
            lon_col = col
    return lat_col, lon_col

df = None

# --- Data Source Selection ---
st.sidebar.header("1. Select Data Source")
source = st.sidebar.selectbox("Choose your data source", ["Connect to Sample SQL DB", "Upload CSV", "Enter CSV URL"])

if source == "Upload CSV":
    uploaded_file = st.sidebar.file_uploader("Choose a CSV file", type="csv")
    if uploaded_file:
        df = load_data_from_csv(uploaded_file)

elif source == "Enter CSV URL":
    url = st.sidebar.text_input("Enter CSV URL")
    if url:
        try:
            df = load_data_from_url(url)
        except Exception as e:
            st.sidebar.error(f"Error loading from URL: {e}")

elif source == "Connect to Sample SQL DB":
    st.sidebar.info("A sample 'sales' table with geo-data is available.")
    engine = get_sql_engine()
    query = st.sidebar.text_area("SQL Query", value="SELECT * FROM sales;")
    if st.sidebar.button("Run Query"):
        try:
            df = pd.read_sql(text(query), engine.connect())
        except Exception as e:
            st.sidebar.error(f"Error running query: {e}")

# --- Main Logic ---
if df is not None:
    st.sidebar.header("2. Filter Your Data")
    df_filtered = df.copy()

    for column in df_filtered.columns:
        if pd.api.types.is_object_dtype(df_filtered[column]) and df_filtered[column].nunique() < 20:
            selected_values = st.sidebar.multiselect(f"Filter by {column}", df_filtered[column].unique(), default=df_filtered[column].unique())
            df_filtered = df_filtered[df_filtered[column].isin(selected_values)]
        
        elif pd.api.types.is_numeric_dtype(df_filtered[column]) and not ('lat' in column.lower() or 'lon' in column.lower()):
            min_val, max_val = float(df_filtered[column].min()), float(df_filtered[column].max())
            if min_val == max_val: min_val -= 0.01; max_val += 0.01
            selected_range = st.sidebar.slider(f"Filter by {column}", min_val, max_val, (min_val, max_val))
            df_filtered = df_filtered[(df_filtered[column] >= selected_range[0]) & (df_filtered[column] <= selected_range[1])]

    st.header("Analyze and Visualize")
    
    categorical_cols = [col for col in df.columns if pd.api.types.is_object_dtype(df[col]) and df[col].nunique() < 20]
    numerical_cols = [col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])]
    lat_col, lon_col = find_geo_columns(df)

    chart_options = ['Bar Chart', 'Line Chart', 'Pie Chart', 'Scatter Plot (Plotly)', 'Histogram (Plotly)', 'Data Table']
    if lat_col and lon_col:
        chart_options.insert(5, 'Geo Map (Plotly)')

    chart_type = st.selectbox("Select Chart Type", options=chart_options)

    # --- Chart-Specific Controls ---
    if chart_type in ['Bar Chart', 'Line Chart', 'Pie Chart']:
        group_by_col = st.selectbox("Group By (Dimension)", options=categorical_cols)
        agg_col = st.selectbox("Aggregate (Metric)", options=numerical_cols)
        agg_func = st.selectbox("Aggregation Function", options=['sum', 'mean', 'count', 'nunique'])
    elif chart_type == 'Scatter Plot (Plotly)':
        x_axis = st.selectbox("X-Axis", options=numerical_cols)
        y_axis = st.selectbox("Y-Axis", options=numerical_cols)
        color_col_scatter = st.selectbox("Color by", options=[None] + categorical_cols)
    elif chart_type == 'Histogram (Plotly)':
        hist_col = st.selectbox("Column to Plot", options=numerical_cols)
        color_col_hist = st.selectbox("Color by", options=[None] + categorical_cols)
    elif chart_type == 'Geo Map (Plotly)':
        group_by_col = st.selectbox("Group By (Location)", options=categorical_cols)
        agg_col = st.selectbox("Aggregate (Metric)", options=numerical_cols)
        agg_func = st.selectbox("Aggregation Function", options=['sum', 'mean', 'count'])

    if st.button("Generate Analysis"):
        st.subheader("Generated Analysis")
        try:
            if chart_type in ['Bar Chart', 'Line Chart', 'Pie Chart', 'Data Table']:
                aggregated_data = df_filtered.groupby(group_by_col)[agg_col].agg(agg_func).reset_index()
                agg_col_name = f'{agg_func.capitalize()} of {agg_col}'
                aggregated_data = aggregated_data.rename(columns={agg_col: agg_col_name})
                
                if chart_type == 'Bar Chart': st.bar_chart(aggregated_data.set_index(group_by_col))
                elif chart_type == 'Line Chart': st.line_chart(aggregated_data.set_index(group_by_col))
                elif chart_type == 'Pie Chart':
                    fig = px.pie(aggregated_data, names=group_by_col, values=agg_col_name, title=f'{agg_col_name} by {group_by_col}')
                    st.plotly_chart(fig, use_container_width=True)
                elif chart_type == 'Data Table': st.dataframe(aggregated_data)
            
            elif chart_type == 'Scatter Plot (Plotly)':
                fig = px.scatter(df_filtered, x=x_axis, y=y_axis, color=color_col_scatter, title=f'{y_axis} vs. {x_axis}')
                st.plotly_chart(fig, use_container_width=True)

            elif chart_type == 'Histogram (Plotly)':
                fig = px.histogram(df_filtered, x=hist_col, color=color_col_hist, title=f'Distribution of {hist_col}')
                st.plotly_chart(fig, use_container_width=True)

            elif chart_type == 'Geo Map (Plotly)':
                agg_geo_data = df_filtered.groupby(group_by_col).agg({
                    agg_col: agg_func,
                    lat_col: 'mean',
                    lon_col: 'mean'
                }).reset_index()
                agg_col_name = f'{agg_func.capitalize()} of {agg_col}'
                agg_geo_data = agg_geo_data.rename(columns={agg_col: agg_col_name})

                fig = px.scatter_mapbox(agg_geo_data,
                                        lat=lat_col,
                                        lon=lon_col,
                                        size=agg_col_name,
                                        color=agg_col_name,
                                        hover_name=group_by_col,
                                        mapbox_style="open-street-map",
                                        zoom=1,
                                        title=f'{agg_col_name} by {group_by_col}')
                st.plotly_chart(fig, use_container_width=True)

        except Exception as e:
            st.error(f"An error occurred during analysis: {e}")

    st.subheader("Filtered Data Preview")
    st.dataframe(df_filtered)
else:
    st.info("Please select a data source from the sidebar to begin.")
