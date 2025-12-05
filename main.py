#Streamlit App zur Visualisierung von Travis Scott Privatjetflügen

from __future__ import annotations

import time
from datetime import date
from typing import Tuple

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st


#Annahmen zur Berechnung von Vergleichen

CELEBRITY = "Travis Scott"
CO2_PRO_100 = 0.0012  
CO2_PRO_KOPF = 8.1 
KLEINSTADT_BEWOHNER = 20_000
CO2_AUTO_PRO_KM = 0.000171  
BERLIN_MUENCHEN = 585  


st.set_page_config(

    page_title = f"{CELEBRITY}'s Privatfluege",
    layout = "wide",
    page_icon = "✈️",
    
)


@st.cache_data(show_spinner=False)

def load_flights(path: str = "flights.csv") -> pd.DataFrame:

    df = pd.read_csv(path)

    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")

    for col in [

        "origin_lat",
        "origin_lon",
        "dest_lat",
        "dest_lon",
        "distance_km",
        "co2_tons",

    ]:
        
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")


    if "co2_tons" not in df.columns and "distance_km" in df.columns:
        df["co2_tons"] = df["distance_km"] * CO2_PRO_100

    return df


def required_columns(df: pd.DataFrame) -> Tuple[bool, list[str]]:

    required = [
        "date",
        "origin_airport",
        "destination_airport",
        "origin_lat",
        "origin_lon",
        "dest_lat",
        "dest_lon",
        "distance_km",
        "co2_tons",
    ]

    missing = [c for c in required if c not in df.columns]
    return len(missing) == 0, missing


def filter_by_date(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:

    mask = (df["date"].dt.date >= start) & (df["date"].dt.date <= end)
    return df.loc[mask].sort_values("date").reset_index(drop=True)


def calculate_stats(df: pd.DataFrame) -> dict:

    fluege = len(df)
    distanz_kummulativ = df["distance_km"].sum()
    distanz_avg = df["distance_km"].mean() if fluege else 0
    co2_kummulativ = df["co2_tons"].sum()
    co2_avg = df["co2_tons"].mean() if fluege else 0
    start_top = df["origin_airport"].mode().iat[0] if fluege else "N/A"
    ziel_top = df["destination_airport"].mode().iat[0] if fluege else "N/A"

    return {

        "flights": fluege,
        "total_distance": distanz_kummulativ,
        "avg_distance": distanz_avg,
        "total_co2": co2_kummulativ,
        "avg_co2": co2_avg,
        "top_origin": start_top,
        "top_dest": ziel_top,

    }


def comparison(co2_kummulativ: float) -> dict:
 
    if co2_kummulativ <= 0:

        return {

            "people": 0, 
            "towns": 0, 
            "car_trips": 0

            }

    menschen = co2_kummulativ / CO2_PRO_KOPF
    kleinstaedte = co2_kummulativ / (CO2_PRO_KOPF * KLEINSTADT_BEWOHNER)
    berlin_muenchen_co2 = BERLIN_MUENCHEN * CO2_AUTO_PRO_KM
    berlin_muenchen_fahrten = co2_kummulativ / berlin_muenchen_co2 if berlin_muenchen_co2 else 0

    return {

        "people": menschen,
        "towns": kleinstaedte,
        "car_trips": berlin_muenchen_fahrten,

    }


def build_deck(df: pd.DataFrame, cumulative: bool) -> pdk.Deck | None:

    if df.empty:
        return None

    map_df = df.dropna(

        subset = [ 

                "origin_lat", 
                "origin_lon", 
                "dest_lat", 
                "dest_lon" 

                ]

    ).copy()

    if map_df.empty:

        return None

    if cumulative and len(map_df) > 1:

        recency = np.linspace(50, 255, len(map_df)).astype(int)
        map_df["color_intensity"] = recency

    else:

        map_df["color_intensity"] = 220


    origin_points = map_df[

        [

         "origin_airport", 
         "origin_lat", 
         "origin_lon"

         ]

    ].rename(

        columns = {

            "origin_airport": "airport",
            "origin_lat": "lat",
            "origin_lon": "lon",

        }
    )
    dest_points = map_df[

        [

            "destination_airport", 
            "dest_lat", 
            "dest_lon"

        ]

    ].rename(

        columns = {

            "destination_airport": "airport",
            "dest_lat": "lat",
            "dest_lon": "lon",

        }
    )


    all_points = pd.concat([origin_points, dest_points], ignore_index=True)

    arc_layer = pdk.Layer(

        "ArcLayer",
        data = map_df,
        get_source_position = "[origin_lon, origin_lat]",
        get_target_position = "[dest_lon, dest_lat]",
        get_width = 3,
        get_tilt = 15,
        get_source_color = "[color_intensity, 120, 40]",
        get_target_color = "[40, 150, color_intensity]",
        auto_highlight = True,
        pickable = True,

    )

    point_layer = pdk.Layer(

        "ScatterplotLayer",
        data = all_points,
        get_position = "[lon, lat]",
        get_radius = 70_000,
        get_fill_color = "[200, 200, 200, 180]",
        pickable = True,

    )

    view_state = pdk.ViewState(

        latitude = map_df[["origin_lat", "dest_lat"]].mean().mean(),
        longitude = map_df[["origin_lon", "dest_lon"]].mean().mean(),
        zoom = 1.4,
        min_zoom = 1,
        max_zoom = 10,

    )

    tooltip = {

        "html": "<b>{origin_airport}</b> → <b>{destination_airport}</b><br/>"
        "Distanz: {distance_km} km<br/>CO2: {co2_tons} t",
        "style": {"backgroundColor": "steelblue", "color": "white"},

    }

    return pdk.Deck(

        layers = [arc_layer, point_layer],
        initial_view_state = view_state,
        tooltip = tooltip,
        map_provider = "carto",
        map_style = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",

    )


def make_map(df: pd.DataFrame, cumulative: bool) -> None:


    deck = build_deck(df, cumulative)

    if deck is None:

        st.info("FEHLER: Keine Fluege verfügbar!")
        return
    
    st.pydeck_chart(deck)


def kpi_layout(stats: dict) -> None:


    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Fluege", f"{stats['flights']:,}")
    c2.metric("Gesamtstrecke (in km)", f"{stats['total_distance']:,.0f}")
    c3.metric("Gesamt-CO2 (in t)", f"{stats['total_co2']:,.1f}")
    c4.metric("durchschnittlicher CO2 pro Flug (in t)", f"{stats['avg_co2']:,.2f}")


    c5, c6, c7 = st.columns(3)

    c5.metric("durchschnittliche Distanz (in km)", f"{stats['avg_distance']:,.0f}")
    c6.metric("Haeufigster Start", stats["top_origin"])
    c7.metric("Haeufigstes Ziel", stats["top_dest"])


def top_airports_charts(df: pd.DataFrame) -> None:

  
    col1, col2 = st.columns(2)
    origin_counts = df["origin_airport"].value_counts().head(10)
    dest_counts = df["destination_airport"].value_counts().head(10)

    col1.subheader("Top Start")
    col1.bar_chart(origin_counts)

    col2.subheader("Top Ziel")
    col2.bar_chart(dest_counts)


def main() -> None:

    st.title(f"{CELEBRITY}'s Privatjetfluege")

    st.caption(

        "Eine Visualisierung basierend auf Daten"

    )

    try:

        flights = load_flights()

    except FileNotFoundError:

        st.error("`flights.csv` fehlt im Ordner! Bitte Datei hinzufuegen!")
        return
    
    except Exception as exc:  

        st.error(f"Fehler beim Laden der Flugdaten: {exc}")
        return

    ok, missing = required_columns(flights)

    if not ok:

        st.error(f"Benoetigte Spalten fehlen: {', '.join(missing)} !")
        st.stop()

    flights = flights.dropna(subset=["date", "distance_km", "co2_tons"])

    if flights.empty:

        st.warning("Die Datenbereinigung hat nicht funktioniert!")
        st.stop()

    min_date, max_date = flights["date"].min().date(), flights["date"].max().date()

    st.info(

        f"Datenstand: Fluege von {CELEBRITY} bis **{max_date}** "
        "(keine Live-Aktualisierung)."

    )

    with st.sidebar:

        st.header("Filter")
        date_range = st.date_input(
            "Zeitraum",
            (min_date, max_date),
            min_value=min_date,
            max_value=max_date,

        )

        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:

            start_date, end_date = date_range

        else:

            start_date, end_date = min_date, max_date

        if start_date > end_date:

            start_date, end_date = end_date, start_date

        filtered = filter_by_date(flights, start_date, end_date)

        total_flights = len(filtered)

        st.markdown(f"**Fluege im Zeitraum:** {total_flights}")

        if total_flights:

            idx = st.slider(

                "Durch die Fluege wandern",
                1,
                total_flights,
                total_flights,
                help = "Zeigt Fluege der Reihe nach an.",

            )

        else:

            idx = 0

        mode = st.radio(

            "Darstellung",
            (

             "Kumuliert bis Auswahl", 
             "Nur ausgewaehlter Flug"

             ),

            index=0,
        )

        cumulative = mode == "Kumuliert bis Auswahl"

    if filtered.empty:

        st.warning("Keine Fluege im gewaehlten Zeitraum!")
        return

    visible = filtered.iloc[:idx] if cumulative else filtered.iloc[idx - 1 : idx]

    stats = calculate_stats(visible)
    kpi_layout(stats)

    st.subheader("Flugrouten")

    make_map(visible, cumulative=cumulative)

    if total_flights:

        st.subheader("Animation")

        play_col1, play_col2 = st.columns([1, 4])
        play_speed = play_col1.slider(

            "Animations-Geschwindigkeit (Sek/Flug)", 
            0.05, 
            1.0, 
            0.25, 
            0.05

        )

        play_button = play_col2.button(

            "▶ Fluege abspielen", 
            type="primary"
            
            )
        
        if play_button:

            placeholder = st.empty()
            for step in range(1, total_flights + 1):
                anim_slice = filtered.iloc[:step]
                deck = build_deck(anim_slice, cumulative=True)
                if deck:
                    placeholder.pydeck_chart(deck)
                time.sleep(play_speed)
            placeholder.empty()

    st.subheader("Flughafen-Hotspots")
    top_airports_charts(visible)

    equivalents = comparison(stats["total_co2"])
    st.subheader("CO2 im Vergleich")

    st.write(

        f"Diese Fluege entsprechen dem Jahres-CO2 Verbrauch von rund **{equivalents['people']:.0f}** Menschen in Deutschland."

    )
    st.write(

        f"Das entspricht etwa **{equivalents['towns']:.2f}** deutschen Kleinstaedten mit je {KLEINSTADT_BEWOHNER:,} Einwohnern."

    )
    st.write(

        f"Oder etwa **{equivalents['car_trips']:.0f}** Autofahrten Berlin nach Muenchen (one-way)."

    )

    with st.expander("Annahmen & Datenhandling"):

        st.markdown(

            f"""

- Datenstand bis **{max_date}**, keine automatische Aktualisierung.
- Falls `co2_tons` fehlt, Schaetzung mit {CO2_PRO_100*1000:.2f} Tonnen pro 1000 km.
- Durchschnitts-CO2 pro Person in Deutschland: {CO2_PRO_KOPF} Tonnen/Jahr.
- Auto-Vergleich: {CO2_AUTO_PRO_KM*1_000_000:.0f} g CO2 pro km, Strecke {BERLIN_MUENCHEN} km.
- Eintraege ohne Datum, Distanz oder CO2 werden verworfen, um Ausreisser zu vermeiden.
- Quellen: [celebrityprivatejettracker.com/travis-scott-n713ts](https://celebrityprivatejettracker.com/travis-scott-n713ts/) und bereinigte Datei `flights.csv` (aus `travis_scott.csv`, Koordinaten via `airportsdata`).
"""

        )


if __name__ == "__main__":
    main()
