import streamlit as st
from sparkproject import clean_data
from filter import get_cleaned_longdo_data
import plotly.express as px
from sklearn.cluster import DBSCAN
import matplotlib.pyplot as plt
import pydeck as pdk
import matplotlib.cm as cm
import numpy as np
import pandas as pd
import random

st.set_page_config(page_title="City Data Visualization", layout="wide")

@st.cache_data
def load_traffy_data():
    return clean_data()

@st.cache_data
def load_longdo_data():
    return get_cleaned_longdo_data()

def parse_types(type_str):
    if not isinstance(type_str, str):
        return []
    clean = type_str.strip("{}")
    parts = clean.split(",")
    return [p.strip() for p in parts if p.strip()]

# Load Datasets
df_traffy = load_traffy_data()
df_longdo = load_longdo_data()

st.sidebar.title("Configuration ⚙️")

# Shared Map Style
map_style = st.sidebar.selectbox(
    'Base Map Style',
    options=['Dark', 'Light', 'Road', 'Satellite'],
    index=0,
    key='global_map_style'
)

MAP_STYLES = {
    'Dark': 'mapbox://styles/mapbox/dark-v10',
    'Light': 'mapbox://styles/mapbox/light-v10',
    'Road': 'mapbox://styles/mapbox/streets-v11',
    'Satellite': 'mapbox://styles/mapbox/satellite-v9'
}

st.title("City Data Visualization 🚦")
tab1, tab2 = st.tabs(["📊 Traffy Fondue", "📍 Longdo Events"])

# Tab 1
with tab1:
    st.markdown("### Traffy Fondue Analysis")
    
    st.sidebar.markdown("---")
    st.sidebar.header("🚦 Traffy Filters")
    
    types_set = set()
    for item in df_traffy['type']:
        clean = item.strip("{}")
        parts = clean.split(",")
        for p in parts:
            t = p.strip()
            if t: types_set.add(t)
    types_list = sorted(list(types_set))

    selected_types = st.sidebar.multiselect(
        "Traffy Type",
        types_list,
        default=['คลอง'],
        key='traffy_type_select'
    )

    range_star = st.sidebar.slider(
        "Range Star",
        min_value=1, max_value=5, value=(1,5),
        key='traffy_star_slider'
    )
    
    min_star, max_star = range_star
    selected_set = set(selected_types)
    mask = df_traffy['type'].apply(lambda s: len(selected_set.intersection(set(parse_types(s)))) > 0)
    df_filter = df_traffy[mask]

    cmap = cm.get_cmap("Reds_r", 6)
    df_filter["color"] = df_filter["starI"].apply(lambda s: [int(v * 255) for v in cmap(int(s))[:3]])
    df_filter = df_filter[(df_filter['starI'] >= min_star) & (df_filter['starI'] <= max_star)]

    col1, col2 = st.columns(2)
    with col1: st.metric("Total Listings", len(df_filter))
    with col2: st.metric("Average Star★", f"{df_filter['starI'].mean():.2f}")

    star_hist = px.histogram(
        df_filter, x='starI', nbins=6, 
        title='Distribution of Listing Stars★', 
        labels={'star':'Star★' , 'count':'Number of Listing'}
    )
    st.plotly_chart(star_hist, use_container_width=True)

    st.subheader("Issue Rating Map")
    star_layer = pdk.Layer(
        "ScatterplotLayer",
        df_filter,
        get_position=['lon', 'lat'],
        get_color='color',
        get_radius=50,
        pickable=True
    )
    st.pydeck_chart(pdk.Deck(
        layers=[star_layer],
        initial_view_state=pdk.ViewState(latitude=float(df_filter['lat'].mean()), longitude=float(df_filter['lon'].mean()), zoom=11),
        map_style=MAP_STYLES[map_style],
        tooltip={"html":"<b>Star:</b> ★{star}<br/><b>Type:</b> {type}<br/><b>Address:</b> {address}"}
    ))

    st.sidebar.subheader("🔥 Traffy DBSCAN")
    eps_degrees = st.sidebar.slider("eps (degree)", 0.001, 0.005, 0.002, 0.001, format="%0.3f", key='traffy_eps')
    min_samples = st.sidebar.slider("min_samples", 2, 10, 3, key='traffy_min_samples')
    num_top_clusters = st.sidebar.slider("Top Clusters", 1, 10, 5, key='traffy_top_clusters')

    st.header("Hotspot Analysis")
    if len(df_filter) > 0:
        coords = df_filter[['lat','lon']]
        db = DBSCAN(eps=eps_degrees, min_samples=min_samples).fit(coords)
        df_filter['cluster'] = db.labels_

        cluster_count = df_filter['cluster'].value_counts()
        cluster_count = cluster_count[cluster_count.index != -1]
        top_clusters = cluster_count.head(num_top_clusters)

        if not top_clusters.empty:
            unique_cluster = df_filter[df_filter['cluster'].isin(top_clusters.index)]['cluster'].unique()
            colormap = plt.get_cmap('hsv')
            cluster_colors = {cluster: [int(x*255) for x in colormap(i/len(unique_cluster))[:3]] + [160] 
                              for i, cluster in enumerate(unique_cluster)}

            viz_data = df_filter[df_filter['cluster'].isin(top_clusters.index)].copy()
            viz_data['color'] = viz_data['cluster'].map(cluster_colors)

            cluster_layer = pdk.Layer(
                "ScatterplotLayer",
                viz_data,
                get_position=['lon', 'lat'],
                get_color='color',
                get_radius=60,
                pickable=True
            )
            st.pydeck_chart(pdk.Deck(
                layers=[cluster_layer],
                initial_view_state=pdk.ViewState(latitude=float(df_filter['lat'].mean()), longitude=float(df_filter['lon'].mean()), zoom=11),
                map_style=MAP_STYLES[map_style],
                tooltip={"html": "<b>Cluster:</b> {cluster}<br/><b>Star:</b> ★{star} <br/><b>Address:</b> {address}"}
            ))
            
            st.subheader('Cluster Statistics')
            with st.expander("View Traffy Cluster Details", expanded=True):
                for cluster_id in top_clusters.index:
                    cluster_data = viz_data[viz_data['cluster'] == cluster_id]
                    avg_stars = cluster_data['starI'].mean()
                    st.markdown(f"**Cluster {cluster_id}** ({len(cluster_data)} listings)")
                    c1, c2 = st.columns(2)
                    c1.metric("Avg Stars", f"{avg_stars:.0f}")
                    c2.metric("Neighborhoods", cluster_data['district'].nunique())
                    st.write("**Areas:**", ', '.join(cluster_data['district'].unique()[:10]))
                    st.dataframe(cluster_data[['star', 'type', 'address']].head(5), use_container_width=True)
                    st.divider()
        else:
            st.info("No clusters found with current parameters.")

# Tab 2
with tab2:
    st.markdown("### Longdo Traffic & Events Analysis")

    if df_longdo is None or df_longdo.empty:
        st.error("No data available from Longdo API.")
    else:
        st.sidebar.markdown("---")
        st.sidebar.header("📍 Longdo Filters")
        
        longdo_types = sorted(df_longdo['Type'].dropna().unique().tolist())
        selected_longdo_types = st.sidebar.multiselect(
            "Longdo Event Type",
            longdo_types,
            default=longdo_types[:3] if len(longdo_types) > 0 else [],
            key='longdo_type_select'
        )

        if selected_longdo_types:
            df_l_filter = df_longdo[df_longdo['Type'].isin(selected_longdo_types)].copy()
        else:
            df_l_filter = df_longdo.copy()

        def get_type_color(type_name):
            if not type_name: return [200, 200, 200]
            hash_val = hash(type_name)
            r = (hash_val & 0xFF0000) >> 16
            g = (hash_val & 0x00FF00) >> 8
            b = (hash_val & 0x0000FF)
            return [r, g, b]

        df_l_filter['color'] = df_l_filter['Type'].apply(get_type_color)

        m1, m2 = st.columns(2)
        with m1: st.metric("Total Events", len(df_l_filter))
        with m2: st.metric("Event Types", df_l_filter['Type'].nunique())

        type_counts = df_l_filter['Type'].value_counts().reset_index()
        type_counts.columns = ['Type', 'Count']
        fig_bar = px.bar(type_counts, x='Type', y='Count', title="Event Count by Type", color='Type')
        st.plotly_chart(fig_bar, use_container_width=True)

        st.subheader("Event Map")
        
        longdo_layer = pdk.Layer(
            "ScatterplotLayer",
            df_l_filter,
            get_position=['long', 'lat'],  
            get_color='color',
            get_radius=80,
            pickable=True
        )

        st.pydeck_chart(pdk.Deck(
            layers=[longdo_layer],
            initial_view_state=pdk.ViewState(latitude=df_l_filter['lat'].mean(), longitude=df_l_filter['long'].mean(), zoom=10),
            map_style=MAP_STYLES[map_style],
            tooltip={"html": "<b>Type:</b> {Type}<br/><b>Title:</b> {title}<br/><b>District:</b> {district}"}
        ))

        
        st.sidebar.subheader("🔥 Longdo DBSCAN")
        l_eps = st.sidebar.slider("eps (degree)", 0.001, 0.010, 0.003, 0.001, format="%0.3f", key='longdo_eps')
        l_min_samples = st.sidebar.slider("min_samples", 2, 20, 5, key='longdo_min_samples')
        l_top_clusters = st.sidebar.slider("Top Clusters", 1, 10, 5, key='longdo_top_clusters')

        st.header("Longdo Hotspot Analysis")
        
        
        if len(df_l_filter) > 0:
            coords_l = df_l_filter[['lat', 'long']]
            db_l = DBSCAN(eps=l_eps, min_samples=l_min_samples).fit(coords_l)
            df_l_filter['cluster'] = db_l.labels_

            l_cluster_counts = df_l_filter['cluster'].value_counts()
            l_cluster_counts = l_cluster_counts[l_cluster_counts.index != -1]
            l_top_list = l_cluster_counts.head(l_top_clusters)

            if not l_top_list.empty:
                
                unique_l_clusters = l_top_list.index
                colormap_l = plt.get_cmap('tab10')
                
                l_cluster_colors = {
                    cluster: [int(x*255) for x in colormap_l(i/len(unique_l_clusters))[:3]] + [160] 
                    for i, cluster in enumerate(unique_l_clusters)
                }

                viz_data_l = df_l_filter[df_l_filter['cluster'].isin(l_top_list.index)].copy()
                viz_data_l['cluster_color'] = viz_data_l['cluster'].map(l_cluster_colors)

                l_cluster_layer = pdk.Layer(
                    "ScatterplotLayer",
                    viz_data_l,
                    get_position=['long', 'lat'],
                    get_color='cluster_color',
                    get_radius=100,
                    pickable=True
                )

                st.pydeck_chart(pdk.Deck(
                    layers=[l_cluster_layer],
                    initial_view_state=pdk.ViewState(latitude=df_l_filter['lat'].mean(), longitude=df_l_filter['long'].mean(), zoom=10),
                    map_style=MAP_STYLES[map_style],
                    tooltip={"html": "<b>Cluster ID:</b> {cluster}<br/><b>Type:</b> {Type}"}
                ))

                st.subheader('Cluster Statistics (Longdo)')
                with st.expander("View Longdo Cluster Details", expanded=True):
                    for cid in l_top_list.index:
                        c_data = viz_data_l[viz_data_l['cluster'] == cid]
                        st.markdown(f"**Cluster {cid}** ({len(c_data)} events)")
                        
                        col_a, col_b = st.columns(2)
                        col_a.metric("Dominant Type", c_data['Type'].mode()[0])
                        col_b.metric("Districts Involved", c_data['district'].nunique())
                        
                        st.write("**Districts:**", ', '.join([str(d) for d in c_data['district'].unique() if d]))
                        st.dataframe(c_data[['time', 'Type', 'title', 'district']].head(5), use_container_width=True)
                        st.divider()
            else:
                st.info("No clusters found. Try increasing 'eps' or decreasing 'min_samples'.")