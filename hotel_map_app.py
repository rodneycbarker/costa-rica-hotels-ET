# hotel_map_app.py
import streamlit as st
import pandas as pd
import folium
from streamlit_folium import folium_static
import os

# Set page config
st.set_page_config(
    page_title="Costa Rica Hotels Manager",
    page_icon="🇨🇷",
    layout="wide"
)

# Initialize session state variables
if 'center_lat' not in st.session_state:
    st.session_state.center_lat = 9.7489  # Costa Rica center
    st.session_state.center_lon = -83.7534
    st.session_state.zoom_start = 8
    st.session_state.focused_hotel = None
    st.session_state.last_clicked = None
    st.session_state.editing_hotel_id = None  # Track which hotel is being edited

# Load data with proper column handling
@st.cache_data
def load_data():
    try:
        df = pd.read_csv('hotels_geocoded.csv')
        return df
    except FileNotFoundError:
        st.error("❌ hotels_geocoded.csv not found in current directory")
        return pd.DataFrame()
    except Exception as e:
        st.error(f"❌ Error loading CSV: {e}")
        return pd.DataFrame()

# Save data
def save_data(df):
    try:
        df.to_csv('hotels_geocoded.csv', index=False)
        return True
    except Exception as e:
        st.error(f"❌ Error saving CSV: {e}")
        return False

def focus_on_hotel(lat, lon, hotel_name):
    """Set the map to focus on a specific hotel"""
    st.session_state.center_lat = lat
    st.session_state.center_lon = lon
    st.session_state.zoom_start = 14  # Zoom in close
    st.session_state.focused_hotel = hotel_name
    st.session_state.last_clicked = hotel_name

def reset_map_view():
    """Reset map to default Costa Rica view"""
    st.session_state.center_lat = 9.7489
    st.session_state.center_lon = -83.7534
    st.session_state.zoom_start = 8
    st.session_state.focused_hotel = None
    st.session_state.last_clicked = None

def create_map(df, center_lat, center_lon, zoom, focused_hotel=None):
    """Create and return a Folium map"""
    # Filter for hotels with coordinates
    map_df = df[df['latitude'].notna() & df['longitude'].notna()]
    
    if len(map_df) == 0:
        return None
    
    # Create the map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom,
        tiles='OpenStreetMap',
        control_scale=True,
        width='100%',
        height=600
    )
    
    # Color coding by region
    regions = map_df['region_name'].unique()
    colors = [
        'red', 'blue', 'green', 'purple', 'orange', 'darkred',
        'lightred', 'beige', 'darkblue', 'darkgreen', 'cadetblue',
        'darkpurple', 'pink', 'lightblue', 'lightgreen',
        'gray', 'black', 'lightgray'
    ]
    color_map = {region: colors[i % len(colors)] for i, region in enumerate(regions)}
    
    # Create feature groups for layer control
    feature_groups = {}
    for region in regions:
        feature_groups[region] = folium.FeatureGroup(name=region, show=True)
        feature_groups[region].add_to(m)
    
    # Add markers for each hotel
    for _, row in map_df.iterrows():
        # Check if this is the focused hotel
        is_focused = focused_hotel and row['hotel_name'] == focused_hotel
        
        # Create popup content
        popup_content = f"""
        <div style="font-family: Arial, sans-serif; max-width: 300px;">
            <h4 style="margin: 0 0 10px 0; color: #2c3e50;">{row['hotel_name']}</h4>
            <p style="margin: 5px 0;"><strong>Region:</strong> {row['region_name']}</p>
            <p style="margin: 5px 0;"><strong>Location:</strong> {row['latitude']:.4f}, {row['longitude']:.4f}</p>
        """
        
        if pd.notna(row.get('geo_display_name')):
            # Truncate long addresses
            address = row['geo_display_name']
            if len(address) > 150:
                address = address[:147] + "..."
            popup_content += f'<p style="margin: 5px 0;"><strong>Address:</strong><br>{address}</p>'
        
        if pd.notna(row.get('geo_confidence')):
            confidence_color = {
                'high': '#28a745',
                'medium': '#ffc107',
                'low': '#dc3545',
                'none': '#6c757d'
            }.get(row['geo_confidence'].lower(), '#6c757d')
            popup_content += f'<p style="margin: 5px 0;"><strong>Confidence:</strong> <span style="color:{confidence_color}; font-weight:bold">{row["geo_confidence"]}</span></p>'
        
        popup_content += "</div>"
        
        # Choose icon based on whether it's focused
        if is_focused:
            icon = folium.Icon(
                color='red',
                icon='star',
                prefix='fa'
            )
            tooltip = f"⭐ {row['hotel_name']} (FOCUSED)"
        else:
            icon = folium.Icon(
                color=color_map.get(row['region_name'], 'blue'),
                icon='hotel',
                prefix='fa'
            )
            tooltip = f"🏨 {row['hotel_name']}"
        
        # Create marker
        marker = folium.Marker(
            location=[row['latitude'], row['longitude']],
            popup=folium.Popup(popup_content, max_width=350),
            tooltip=tooltip,
            icon=icon
        )
        
        # Add to the appropriate feature group
        marker.add_to(feature_groups[row['region_name']])
    
    # Add layer control
    folium.LayerControl(collapsed=False).add_to(m)
    
    return m

def edit_hotel_form(hotel_data, df):
    """Create a form to edit a hotel"""
    st.subheader(f"✏️ Editing: {hotel_data['hotel_name']}")
    
    with st.form(f"edit_form_{hotel_data['hotel_id']}", clear_on_submit=False):
        col1, col2 = st.columns(2)
        
        with col1:
            # Basic info
            new_hotel_name = st.text_input(
                "Hotel Name*", 
                value=hotel_data['hotel_name'],
                help="Enter the hotel name"
            )
            
            new_region = st.selectbox(
                "Region*", 
                options=sorted(df['region_name'].unique()),
                index=list(df['region_name'].unique()).index(hotel_data['region_name']) 
                if hotel_data['region_name'] in df['region_name'].unique() else 0
            )
            
            # Geo confidence
            confidence_options = ['high', 'medium', 'low', 'none', 'manual']
            current_confidence = hotel_data.get('geo_confidence', 'medium')
            new_confidence = st.selectbox(
                "Geo Confidence",
                options=confidence_options,
                index=confidence_options.index(current_confidence) if current_confidence in confidence_options else 1
            )
        
        with col2:
            # Location info
            current_lat = hotel_data.get('latitude', 9.7489)
            current_lon = hotel_data.get('longitude', -83.7534)
            
            new_lat = st.number_input(
                "Latitude*", 
                format="%.6f", 
                value=float(current_lat) if pd.notna(current_lat) else 9.7489,
                min_value=-90.0, 
                max_value=90.0,
                help="Latitude coordinate"
            )
            
            new_lon = st.number_input(
                "Longitude*", 
                format="%.6f", 
                value=float(current_lon) if pd.notna(current_lon) else -83.7534,
                min_value=-180.0, 
                max_value=180.0,
                help="Longitude coordinate"
            )
            
            # Address
            current_address = hotel_data.get('geo_display_name', '')
            new_address = st.text_area(
                "Address", 
                value=current_address if pd.notna(current_address) else '',
                placeholder="Full address from geocoding",
                height=100
            )
        
        # Form buttons
        col_save, col_cancel, col_focus = st.columns([2, 1, 1])
        
        with col_save:
            save_changes = st.form_submit_button("💾 Save Changes", use_container_width=True)
        
        with col_cancel:
            cancel_edit = st.form_submit_button("❌ Cancel", use_container_width=True)
        
        with col_focus:
            focus_after_save = st.checkbox("Focus on map", value=True)
        
        if save_changes:
            if not new_hotel_name or not new_region:
                st.error("Hotel name and region are required!")
            else:
                # Update the hotel data
                hotel_data['hotel_name'] = new_hotel_name
                hotel_data['hotel_name_ascii'] = new_hotel_name
                hotel_data['region_name'] = new_region
                hotel_data['region_name_ascii'] = new_region
                hotel_data['latitude'] = new_lat
                hotel_data['longitude'] = new_lon
                hotel_data['geo_display_name'] = new_address if new_address else None
                hotel_data['geo_confidence'] = new_confidence
                hotel_data['geo_source'] = 'manual_edit'
                
                # Find and update the hotel in the dataframe
                hotel_idx = df[df['hotel_id'] == hotel_data['hotel_id']].index[0]
                for key, value in hotel_data.items():
                    if key in df.columns:
                        df.at[hotel_idx, key] = value
                
                if save_data(df):
                    st.success(f"✅ Updated '{new_hotel_name}' successfully!")
                    
                    # Focus on the updated hotel if requested
                    if focus_after_save:
                        focus_on_hotel(new_lat, new_lon, new_hotel_name)
                    
                    # Clear editing state
                    st.session_state.editing_hotel_id = None
                    st.cache_data.clear()
                    st.rerun()
        
        if cancel_edit:
            st.session_state.editing_hotel_id = None
            st.rerun()
    
    return False

def main():
    st.title("🇨🇷 Costa Rica Hotels Manager")
    st.markdown("---")
    
    # Load existing data
    df = load_data()
    
    if df.empty:
        st.error("No data loaded. Please check if hotels_geocoded.csv exists in the correct location.")
        return
    
    # Check if we're in edit mode
    if st.session_state.editing_hotel_id:
        # Find the hotel being edited
        hotel_to_edit = df[df['hotel_id'] == st.session_state.editing_hotel_id]
        if not hotel_to_edit.empty:
            hotel_data = hotel_to_edit.iloc[0].to_dict()
            edit_hotel_form(hotel_data, df)
            st.markdown("---")
        else:
            st.session_state.editing_hotel_id = None
    
    # Display hotel count and stats in sidebar
    with st.sidebar:
        st.header("📊 Statistics")
        total_hotels = len(df)
        hotels_with_coords = df[df['latitude'].notna() & df['longitude'].notna()].shape[0]
        hotels_without_coords = total_hotels - hotels_with_coords
        coverage = (hotels_with_coords / total_hotels * 100) if total_hotels > 0 else 0
        
        st.metric("Total Hotels", total_hotels)
        st.metric("With Coordinates", hotels_with_coords)
        st.metric("Missing Coordinates", hotels_without_coords)
        st.metric("Coverage", f"{coverage:.1f}%")
        
        st.markdown("---")
        
        # Map controls
        st.header("🗺️ Map Controls")
        if st.button("📍 Reset to Costa Rica View", use_container_width=True):
            reset_map_view()
            st.rerun()
        
        if st.session_state.focused_hotel:
            st.info(f"**Currently focused on:**\n{st.session_state.focused_hotel}")
            if st.button("❌ Clear Focus", use_container_width=True):
                reset_map_view()
                st.rerun()
        
        # Region filter
        st.header("📍 Filter by Region")
        all_regions = sorted(df['region_name'].dropna().unique())
        selected_regions = st.multiselect(
            "Select regions to display:",
            all_regions,
            default=all_regions,
            key="region_filter"
        )
    
    # Create two main columns
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.header("📋 Hotel Management")
        
        # Search functionality
        search_term = st.text_input("🔍 Search hotels", placeholder="Type hotel name or region...", key="search")
        
        # Filter dataframe based on selected regions from sidebar
        if 'selected_regions' in locals() and selected_regions:
            df_filtered = df[df['region_name'].isin(selected_regions)]
        else:
            df_filtered = df
        
        if search_term:
            filtered_df = df_filtered[
                df_filtered['hotel_name'].str.contains(search_term, case=False, na=False) |
                df_filtered['region_name'].str.contains(search_term, case=False, na=False) |
                df_filtered['geo_display_name'].str.contains(search_term, case=False, na=False)
            ]
        else:
            filtered_df = df_filtered
        
        # Display hotel list
        st.subheader(f"Hotels ({len(filtered_df)})")
        
        # Use a container with max height and scroll
        hotel_list = st.container()
        
        with hotel_list:
            for idx, row in filtered_df.iterrows():
                # Get the original index from the full dataframe
                original_idx = df[df['hotel_id'] == row['hotel_id']].index[0]
                
                # Create an expander for each hotel
                with st.expander(f"🏨 {row['hotel_name']}", expanded=False):
                    col_info, col_actions = st.columns([3, 1])
                    
                    with col_info:
                        st.write(f"**Region:** {row['region_name']}")
                        st.write(f"**ID:** `{row['hotel_id']}`")
                        
                        if pd.notna(row['latitude']) and pd.notna(row['longitude']):
                            st.write(f"**Location:** {row['latitude']:.6f}, {row['longitude']:.6f}")
                            confidence = row.get('geo_confidence', 'N/A')
                            if confidence == 'high':
                                st.success(f"Confidence: {confidence}")
                            elif confidence == 'medium':
                                st.warning(f"Confidence: {confidence}")
                            elif confidence == 'low':
                                st.error(f"Confidence: {confidence}")
                            else:
                                st.write(f"**Confidence:** {confidence}")
                        else:
                            st.error("⚠️ Missing coordinates")
                        
                        # Show address if available
                        if pd.notna(row.get('geo_display_name')):
                            with st.expander("View Address"):
                                st.write(row['geo_display_name'])
                    
                    with col_actions:
                        # View on map button
                        if pd.notna(row['latitude']) and pd.notna(row['longitude']):
                            if st.button("📍", key=f"view_{original_idx}", help="View on map", use_container_width=True):
                                focus_on_hotel(row['latitude'], row['longitude'], row['hotel_name'])
                                st.rerun()
                        
                        # Edit button
                        if st.button("✏️", key=f"edit_{original_idx}", help="Edit hotel", use_container_width=True):
                            st.session_state.editing_hotel_id = row['hotel_id']
                            st.rerun()
                        
                        # Delete button
                        if st.button("🗑️", key=f"delete_{original_idx}", help="Delete hotel", use_container_width=True):
                            # Create a copy without the deleted row
                            df_deleted = df.drop(index=original_idx).reset_index(drop=True)
                            if save_data(df_deleted):
                                st.success(f"Deleted {row['hotel_name']}")
                                st.cache_data.clear()  # Clear cache to reload data
                                st.rerun()
    
    with col2:
        st.header("🗺️ Hotel Map")
        
        # Create the map
        map_obj = create_map(
            df, 
            st.session_state.center_lat, 
            st.session_state.center_lon, 
            st.session_state.zoom_start,
            st.session_state.focused_hotel
        )
        
        if map_obj:
            # Display the map using folium_static (more stable than st_folium)
            folium_static(map_obj, width=800, height=600)
            
            # Map info
            if st.session_state.focused_hotel:
                st.success(f"📍 **Focused on:** {st.session_state.focused_hotel}")
            else:
                st.info("🌎 **View:** Costa Rica overview")
            
            # Quick actions under the map
            col_actions1, col_actions2, col_actions3 = st.columns(3)
            with col_actions1:
                if st.button("📍 Reset View", use_container_width=True):
                    reset_map_view()
                    st.rerun()
            with col_actions2:
                if st.button("🔄 Refresh", use_container_width=True):
                    st.rerun()
            with col_actions3:
                if st.button("📥 Export Map", use_container_width=True):
                    map_obj.save('costa_rica_hotels_map.html')
                    st.success("Map exported as 'costa_rica_hotels_map.html'")
        else:
            st.warning("No hotels with coordinates to display on the map.")
            
            # Show which hotels are missing coordinates
            missing_df = df[df['latitude'].isna() | df['longitude'].isna()]
            if len(missing_df) > 0:
                with st.expander("Show hotels missing coordinates"):
                    for _, row in missing_df.head(10).iterrows():
                        st.write(f"- {row['hotel_name']} ({row['region_name']})")
    
    # Only show add hotel form if not in edit mode
    if not st.session_state.editing_hotel_id:
        st.markdown("---")
        st.header("➕ Add New Hotel")
        
        with st.form("add_hotel_form", clear_on_submit=True):
            col_form1, col_form2 = st.columns(2)
            
            with col_form1:
                new_hotel_name = st.text_input("Hotel Name*", placeholder="Enter hotel name")
                new_region = st.selectbox("Region*", sorted(df['region_name'].unique()), key="add_region")
                new_brand = st.text_input("Brand Name (optional)", placeholder="Brand name if any")
            
            with col_form2:
                new_lat = st.number_input("Latitude*", format="%.6f", value=9.7489, 
                                         min_value=-90.0, max_value=90.0, key="add_lat")
                new_lon = st.number_input("Longitude*", format="%.6f", value=-83.7534,
                                         min_value=-180.0, max_value=180.0, key="add_lon")
                new_address = st.text_area("Address", placeholder="Full address", height=100, key="add_address")
            
            col_submit, col_focus = st.columns([3, 1])
            with col_submit:
                submitted = st.form_submit_button("✅ Add Hotel", use_container_width=True)
            
            with col_focus:
                focus_new = st.checkbox("Focus on map", value=True, key="add_focus")
            
            if submitted:
                if not new_hotel_name or not new_region:
                    st.error("Hotel name and region are required!")
                else:
                    # Generate a simple hotel ID
                    region_rows = df[df['region_name'] == new_region]
                    if len(region_rows) > 0:
                        region_code = region_rows['region_code'].iloc[0]
                    else:
                        # Fallback if region not found
                        region_code = 'NEW'
                    
                    timestamp = pd.Timestamp.now().strftime('%H%M%S')
                    new_hotel_id = f"HTL_{region_code}_{timestamp}"
                    
                    new_row = pd.DataFrame([{
                        'hotel_id': new_hotel_id,
                        'hotel_name': new_hotel_name,
                        'hotel_name_ascii': new_hotel_name,
                        'brand_name': new_brand,
                        'region_code': region_code,
                        'region_name': new_region,
                        'region_name_ascii': new_region,
                        'country': 'Costa Rica',
                        'source': 'manual',
                        'notes': '',
                        'latitude': new_lat,
                        'longitude': new_lon,
                        'geo_source': 'manual',
                        'geo_confidence': 'high',
                        'geo_score': 1.0,
                        'geo_osm_place_id': '',
                        'geo_osm_osm_type': '',
                        'geo_osm_osm_id': '',
                        'geo_display_name': new_address,
                        'geo_class': 'hotel',
                        'geo_type': 'hotel',
                        'geo_importance': 0.0001,
                        'geo_query_used': f"{new_hotel_name}, Costa Rica",
                        'geo_query_strategy': 'manual'
                    }])
                    
                    # Append new hotel and save
                    df = pd.concat([df, new_row], ignore_index=True)
                    if save_data(df):
                        st.success(f"✅ Added '{new_hotel_name}' successfully!")
                        st.cache_data.clear()  # Clear cache to reload data
                        
                        # Focus on the new hotel if requested
                        if focus_new:
                            focus_on_hotel(new_lat, new_lon, new_hotel_name)
                        
                        st.rerun()

if __name__ == "__main__":
    main()