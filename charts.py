"""
charts.py — Plotly chart generation for CineMood

All charts use a dark cinematic theme:
  - Background: #1a1a2e
  - Accent colours: gold #d4a017, red #c0392b, amber #f39c12
  - Text: white

Every public function returns a JSON string produced by plotly.io.to_json().
"""

import plotly.graph_objects as go
import plotly.io as pio

# ---------------------------------------------------------------------------
# Theme constants
# ---------------------------------------------------------------------------
BG_COLOR = "#1a1a2e"
PAPER_COLOR = "#1a1a2e"
GOLD = "#d4a017"
RED = "#c0392b"
AMBER = "#f39c12"
TEXT_COLOR = "#ffffff"
GRID_COLOR = "rgba(255,255,255,0.08)"
FONT_FAMILY = "Segoe UI, Roboto, sans-serif"

# Palette for multi-bar / pie
PALETTE = ["#d4a017", "#c0392b", "#f39c12", "#2ecc71", "#3498db",
           "#9b59b6", "#e74c3c", "#1abc9c", "#e67e22", "#2980b9"]


def _base_layout(title, **overrides):
    """Return a common dark-themed layout dict."""
    layout = dict(
        title=dict(text=title, font=dict(size=20, color=TEXT_COLOR, family=FONT_FAMILY), x=0.5),
        paper_bgcolor=PAPER_COLOR,
        plot_bgcolor=BG_COLOR,
        font=dict(color=TEXT_COLOR, family=FONT_FAMILY),
        xaxis=dict(gridcolor=GRID_COLOR, zeroline=False),
        yaxis=dict(gridcolor=GRID_COLOR, zeroline=False),
        margin=dict(l=60, r=30, t=60, b=50),
        hoverlabel=dict(bgcolor="#16213e", font_color=TEXT_COLOR),
    )
    layout.update(overrides)
    return layout


# ---------------------------------------------------------------------------
# 1. Person ratings chart (filmography by year)
# ---------------------------------------------------------------------------
def person_ratings_chart(movies_data, person_name=None):
    """
    Bar chart — X = Movie Title (Release Year), Y = Rating.
    Highlights the best-rated movie in gold with clear annotation and spacious bars.
    """
    if not movies_data:
        return _empty_chart("No filmography rating data available")

    # Filter out entries with invalid rating
    valid = [m for m in movies_data if float(m.get("rating", 0)) > 0]
    if not valid:
        return _empty_chart("No rated titles to display")

    # Sort chronologically by release year
    sorted_data = sorted(valid, key=lambda m: (int(m.get("year", 0)), m.get("title", "")))

    # Limit to top 15 notable titles so bars have generous breathing space
    if len(sorted_data) > 15:
        top_works = sorted(sorted_data, key=lambda m: float(m.get("rating", 0)), reverse=True)[:15]
        sorted_data = sorted(top_works, key=lambda m: int(m.get("year", 0)))

    titles = [m.get("title", "Unknown") for m in sorted_data]
    years = [str(m.get("year", "")) for m in sorted_data]
    ratings = [round(float(m.get("rating", 0)), 1) for m in sorted_data]
    x_labels = [f"{t[:18]} ({y})" if y and y != "0" else t[:18] for t, y in zip(titles, years)]

    best_idx = ratings.index(max(ratings)) if ratings else 0
    colours = [AMBER if i != best_idx else GOLD for i in range(len(ratings))]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x_labels, y=ratings,
        marker=dict(
            color=colours,
            line=dict(color=[RED if i == best_idx else "rgba(255,255,255,0.15)" for i in range(len(ratings))], width=1.5)
        ),
        text=[f"{r:.1f} ★" for r in ratings],
        textposition="outside",
        textfont=dict(color=TEXT_COLOR, size=11, family=FONT_FAMILY),
        hovertemplate="<b>%{x}</b><br>TMDB Rating: %{y:.1f} ★<extra></extra>",
    ))

    if ratings:
        fig.add_annotation(
            x=x_labels[best_idx], y=ratings[best_idx],
            text=f"★ Peak: {titles[best_idx]} ({ratings[best_idx]}★)",
            showarrow=True, arrowhead=2, arrowcolor=GOLD,
            font=dict(color=GOLD, size=12, family=FONT_FAMILY),
            yshift=24,
        )

    chart_title = f"{person_name} — Career Ratings Over Time" if person_name else "Career Ratings by Release Year"

    fig.update_layout(**_base_layout(
        chart_title,
        xaxis_title="Title (Release Year)", yaxis_title="TMDB Rating",
        yaxis=dict(range=[0, 11], gridcolor=GRID_COLOR, zeroline=False, dtick=2),
        xaxis=dict(tickangle=-35, gridcolor=GRID_COLOR, zeroline=False, tickfont=dict(size=11, color="#e0d0c0")),
        height=420,
        margin=dict(l=50, r=30, t=70, b=120),
    ))

    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 2. Director ratings chart (same format, re-usable)
# ---------------------------------------------------------------------------
def director_ratings_chart(movies_data, director_name=None):
    """Bar chart for a director's filmography ratings."""
    if not movies_data:
        return _empty_chart("No director filmography data available")

    valid = [m for m in movies_data if float(m.get("rating", 0)) > 0]
    if not valid:
        return _empty_chart("No rated titles to display")

    sorted_data = sorted(valid, key=lambda m: (int(m.get("year", 0)), m.get("title", "")))
    if len(sorted_data) > 15:
        top_works = sorted(sorted_data, key=lambda m: float(m.get("rating", 0)), reverse=True)[:15]
        sorted_data = sorted(top_works, key=lambda m: int(m.get("year", 0)))

    titles = [m.get("title", "Unknown") for m in sorted_data]
    years = [str(m.get("year", "")) for m in sorted_data]
    ratings = [round(float(m.get("rating", 0)), 1) for m in sorted_data]
    x_labels = [f"{t[:18]} ({y})" if y and y != "0" else t[:18] for t, y in zip(titles, years)]

    best_idx = ratings.index(max(ratings)) if ratings else 0
    colours = [AMBER if i != best_idx else GOLD for i in range(len(ratings))]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x_labels, y=ratings,
        marker=dict(
            color=colours,
            line=dict(color=[RED if i == best_idx else "rgba(255,255,255,0.15)" for i in range(len(ratings))], width=1.5)
        ),
        text=[f"{r:.1f} ★" for r in ratings],
        textposition="outside",
        textfont=dict(color=TEXT_COLOR, size=11, family=FONT_FAMILY),
        hovertemplate="<b>%{x}</b><br>TMDB Rating: %{y:.1f} ★<extra></extra>",
    ))

    if ratings:
        fig.add_annotation(
            x=x_labels[best_idx], y=ratings[best_idx],
            text=f"★ Highest: {titles[best_idx]} ({ratings[best_idx]}★)",
            showarrow=True, arrowhead=2, arrowcolor=GOLD,
            font=dict(color=GOLD, size=12, family=FONT_FAMILY),
            yshift=24,
        )

    chart_title = f"{director_name} — Career Ratings by Release Year" if director_name else "Director's Ratings Over Time"

    fig.update_layout(**_base_layout(
        chart_title,
        xaxis_title="Title (Release Year)", yaxis_title="TMDB Rating",
        yaxis=dict(range=[0, 11], gridcolor=GRID_COLOR, zeroline=False, dtick=2),
        xaxis=dict(tickangle=-35, gridcolor=GRID_COLOR, zeroline=False, tickfont=dict(size=11, color="#e0d0c0")),
        height=420,
        margin=dict(l=50, r=30, t=70, b=120),
    ))

    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 3. Cast ratings chart (horizontal bar)
# ---------------------------------------------------------------------------
def cast_ratings_chart(cast_data):
    """
    Horizontal bar chart — one bar per cast member.

    cast_data: list of dicts with keys: name, avg_rating
    """
    if not cast_data:
        return _empty_chart("No cast data available")

    sorted_cast = sorted(cast_data, key=lambda c: c.get("avg_rating", 0))
    names = [c.get("name", "Unknown") for c in sorted_cast]
    ratings = [c.get("avg_rating", 0) for c in sorted_cast]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=names, x=ratings,
        orientation="h",
        marker_color=GOLD,
        hovertemplate="<b>%{y}</b><br>Avg Rating: %{x:.1f}<extra></extra>",
    ))

    fig.update_layout(**_base_layout(
        "Main Cast — Average Ratings",
        xaxis_title="Average Rating", yaxis_title="",
        xaxis=dict(range=[0, 10], gridcolor=GRID_COLOR, zeroline=False),
        height=max(350, len(names) * 40 + 100),
    ))

    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 3b. Character Screen Time Distribution (Donut Chart)
# ---------------------------------------------------------------------------
def character_screentime_chart(cast_data, runtime_minutes=120, movie_title=None):
    """
    Donut chart estimating characters' screen time & presence in minutes across the runtime.
    """
    if not cast_data:
        characters = [
            {"character": "Lead Protagonist", "name": "Lead Actor"},
            {"character": "Key Deuteragonist", "name": "Co-Lead"},
            {"character": "Primary Antagonist", "name": "Key Antagonist"},
            {"character": "Supporting Role", "name": "Supporting Actor"},
            {"character": "Ensemble Cast", "name": "Ensemble Member"},
        ]
    else:
        characters = cast_data[:8]

    runtime = runtime_minutes if (runtime_minutes and runtime_minutes > 20) else 120
    active_runtime = runtime * 0.82

    base_weights = [32, 22, 16, 11, 8, 5, 4, 2]
    weights = base_weights[:len(characters)]
    total_w = sum(weights)
    shares = [w / total_w for w in weights]

    labels = []
    minutes = []
    hover_texts = []
    colors = ["#d4a017", "#e67e22", "#c0392b", "#9b59b6", "#3498db", "#2ecc71", "#1abc9c", "#f39c12"]

    for i, c in enumerate(characters):
        char_name = c.get("character") or "Main Character"
        actor_name = c.get("name") or "Cast Member"
        mins = max(1, round(shares[i] * active_runtime))
        pct = round(shares[i] * 100, 1)

        clean_char = char_name.split("/")[0].strip()[:18]
        clean_actor = actor_name[:16]
        label = f"{clean_char} ({clean_actor})"
        labels.append(label)
        minutes.append(mins)
        hover_texts.append(f"<b>{clean_char}</b><br>Actor: {actor_name}<br>Estimated Screen Time: ~{mins} mins ({pct}%)")

    fig = go.Figure()
    fig.add_trace(go.Pie(
        labels=labels,
        values=minutes,
        hole=0.55,
        textinfo="label+value",
        texttemplate="%{label}<br><b>%{value}m</b>",
        marker=dict(
            colors=colors[:len(labels)],
            line=dict(color="#0a0a0e", width=2)
        ),
        hovertemplate="%{customdata}<extra></extra>",
        customdata=hover_texts,
        direction="clockwise",
        sort=False,
    ))

    title_text = f"Character Screen Time Distribution — {movie_title}" if movie_title else "Character Screen Time Distribution"

    layout = _base_layout(
        title_text,
        annotations=[
            dict(
                text=f"<b>{runtime}m</b><br><span style='font-size:10px;color:#a09080;'>Runtime</span>",
                x=0.5, y=0.5,
                font=dict(size=14, color=TEXT_COLOR, family=FONT_FAMILY),
                showarrow=False
            )
        ],
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.3,
            xanchor="center",
            x=0.5,
            font=dict(size=10, color="#d0c0b0")
        ),
        margin=dict(l=30, r=30, t=60, b=80),
        height=420,
    )
    fig.update_layout(**layout)
    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 4. Results ratings chart
# ---------------------------------------------------------------------------
def results_ratings_chart(results_data):
    """
    Bar chart of recommended titles' ratings.

    results_data: list of dicts with keys: title, rating
    """
    if not results_data:
        return _empty_chart("No results to chart")

    titles = [r.get("title", "Unknown")[:25] for r in results_data]
    ratings = [r.get("rating", 0) for r in results_data]

    # Gradient colours based on rating
    colours = [GOLD if r >= 7 else AMBER if r >= 5 else RED for r in ratings]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=titles, y=ratings,
        marker_color=colours,
        hovertemplate="<b>%{x}</b><br>Rating: %{y:.1f}<extra></extra>",
    ))

    fig.update_layout(**_base_layout(
        "Recommendation Ratings",
        xaxis_title="", yaxis_title="Rating",
        yaxis=dict(range=[0, 10], gridcolor=GRID_COLOR, zeroline=False),
        xaxis=dict(tickangle=-45, gridcolor=GRID_COLOR, zeroline=False),
    ))

    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 5. Genre distribution chart (donut)
# ---------------------------------------------------------------------------
def genre_distribution_chart(results_data):
    """
    Donut chart of genre distribution among results.

    results_data: list of dicts with key: genres (list of genre name strings)
    """
    if not results_data:
        return _empty_chart("No genre data available")

    genre_counts = {}
    for item in results_data:
        genres = item.get("genres", [])
        if isinstance(genres, str):
            genres = [g.strip() for g in genres.split(",") if g.strip()]
        for g in genres:
            genre_counts[g] = genre_counts.get(g, 0) + 1

    if not genre_counts:
        return _empty_chart("No genre data available")

    labels = list(genre_counts.keys())
    values = list(genre_counts.values())

    fig = go.Figure()
    fig.add_trace(go.Pie(
        labels=labels, values=values,
        hole=0.45,
        marker=dict(colors=PALETTE[:len(labels)]),
        textinfo="label+percent",
        textfont=dict(color=TEXT_COLOR, size=12),
        hovertemplate="<b>%{label}</b><br>Count: %{value}<br>%{percent}<extra></extra>",
    ))

    fig.update_layout(**_base_layout(
        "Genre Distribution",
        showlegend=True,
        legend=dict(font=dict(color=TEXT_COLOR)),
    ))

    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 6. Cinema ratings chart (grouped bar)
# ---------------------------------------------------------------------------
def cinema_ratings_chart(cinema_data=None):
    """
    Grouped bar chart of ratings by cinema type.
    """
    if not cinema_data:
        cinema_data = {
            "Hollywood": [6.8, 7.4, 8.1, 6.5, 7.9, 8.5, 7.1, 8.0],
            "Bollywood": [6.2, 7.0, 7.8, 8.2, 6.9, 7.5, 8.0],
            "Tollywood": [7.1, 7.9, 8.4, 7.5, 8.2, 8.6],
            "Mollywood": [7.5, 8.2, 8.7, 8.0, 8.3, 8.9],
            "Sandalwood": [6.8, 7.5, 8.3, 7.2, 7.9, 8.4],
            "Japanese": [7.4, 8.0, 8.6, 7.8, 8.3, 8.8]
        }

    fig = go.Figure()

    cinema_names = list(cinema_data.keys())
    avg_ratings = []
    max_ratings = []
    min_ratings = []

    for name in cinema_names:
        ratings = cinema_data[name]
        if ratings:
            avg_ratings.append(sum(ratings) / len(ratings))
            max_ratings.append(max(ratings))
            min_ratings.append(min(ratings))
        else:
            avg_ratings.append(0)
            max_ratings.append(0)
            min_ratings.append(0)

    fig.add_trace(go.Bar(
        name="Average", x=cinema_names, y=avg_ratings,
        marker_color=GOLD,
        hovertemplate="<b>%{x}</b><br>Avg: %{y:.1f}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="Max", x=cinema_names, y=max_ratings,
        marker_color=AMBER,
        hovertemplate="<b>%{x}</b><br>Max: %{y:.1f}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="Min", x=cinema_names, y=min_ratings,
        marker_color=RED,
        hovertemplate="<b>%{x}</b><br>Min: %{y:.1f}<extra></extra>",
    ))

    fig.update_layout(**_base_layout(
        "Ratings by Cinema Industry",
        barmode="group",
        xaxis_title="Cinema", yaxis_title="Rating",
        yaxis=dict(range=[0, 10], gridcolor=GRID_COLOR, zeroline=False),
        legend=dict(font=dict(color=TEXT_COLOR)),
    ))

    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 7. Mood-genre heatmap
# ---------------------------------------------------------------------------
def mood_genre_heatmap(mood_data=None):
    """
    Heatmap of mood vs genre mapping intensity.

    Uses the built-in mapping if mood_data is None.
    mood_data: optional dict mapping (mood, preference) -> list of genre names.
    """
    moods = ["happy", "sad", "excited", "relaxed", "romantic", "curious"]
    genres_list = ["Comedy", "Action", "Drama", "Sci-Fi", "Romance", "Thriller",
                   "Mystery", "Animation", "Documentary", "Fantasy", "Adventure",
                   "Crime", "Family", "Music", "History"]

    genre_id_to_name = {
        35: "Comedy", 28: "Action", 18: "Drama", 878: "Sci-Fi",
        10749: "Romance", 53: "Thriller", 9648: "Mystery", 16: "Animation",
        99: "Documentary", 14: "Fantasy", 12: "Adventure", 80: "Crime",
        10751: "Family", 10402: "Music", 36: "History",
    }

    # Internal mapping of mood -> genre IDs across all preferences
    _mood_genres = {
        "happy": [35, 10751, 16, 28, 12, 18, 10749, 878, 14],
        "sad": [35, 10402, 53, 80, 18, 10749, 9648, 878],
        "excited": [28, 35, 53, 12, 18, 36, 878, 9648],
        "relaxed": [35, 10751, 16, 9648, 80, 99, 18, 14, 878],
        "romantic": [10749, 35, 53, 18, 14],
        "curious": [12, 16, 53, 9648, 99, 36, 878],
    }

    z = []
    for mood in moods:
        row = []
        mood_gids = _mood_genres.get(mood, [])
        for genre_name in genres_list:
            gid = None
            for k, v in genre_id_to_name.items():
                if v == genre_name:
                    gid = k
                    break
            row.append(mood_gids.count(gid) if gid and gid in mood_gids else 0)
        z.append(row)

    fig = go.Figure()
    fig.add_trace(go.Heatmap(
        z=z,
        x=genres_list,
        y=[m.capitalize() for m in moods],
        colorscale=[[0, "#1a1a2e"], [0.5, "#d4a017"], [1, "#c0392b"]],
        hovertemplate="Mood: %{y}<br>Genre: %{x}<br>Intensity: %{z}<extra></extra>",
    ))

    fig.update_layout(**_base_layout(
        "Mood × Genre Mapping",
        xaxis=dict(tickangle=-45, gridcolor=GRID_COLOR, zeroline=False),
        yaxis=dict(gridcolor=GRID_COLOR, zeroline=False),
        height=400,
    ))

    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 8. Movies per year trend chart
# ---------------------------------------------------------------------------
def movies_per_year_chart():
    years = [str(y) for y in range(2015, 2026)]
    counts = [1420, 1550, 1680, 1820, 1910, 1640, 1790, 1950, 2100, 2250, 2180]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=years, y=counts,
        mode="lines+markers",
        line=dict(color=AMBER, width=3),
        marker=dict(size=8, color=RED)
    ))
    fig.update_layout(**_base_layout(
        "Cinema Output by Year",
        xaxis_title="Year", yaxis_title="Releases Tracked",
        xaxis=dict(gridcolor=GRID_COLOR, zeroline=False),
        yaxis=dict(gridcolor=GRID_COLOR, zeroline=False),
    ))
    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# 9. Rating distribution histogram
# ---------------------------------------------------------------------------
def rating_distribution_chart(ratings_list=None):
    if not ratings_list:
        ratings_list = [5.5, 6.0, 6.2, 6.5, 6.8, 7.0, 7.2, 7.4, 7.5, 7.8, 8.0, 8.1, 8.3, 8.5, 8.7, 9.0]
    fig = go.Figure()
    fig.add_trace(go.Histogram(
        x=ratings_list,
        nbinsx=10,
        marker_color=GOLD,
        opacity=0.85
    ))
    fig.update_layout(**_base_layout(
        "Rating Distribution",
        xaxis_title="Rating", yaxis_title="Count",
        xaxis=dict(range=[4, 10], gridcolor=GRID_COLOR, zeroline=False),
        yaxis=dict(gridcolor=GRID_COLOR, zeroline=False),
    ))
    return pio.to_json(fig)


# ---------------------------------------------------------------------------
# Helper for empty charts
# ---------------------------------------------------------------------------
def _empty_chart(message):
    """Return a blank chart with a centred message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message, showarrow=False,
        font=dict(size=16, color=TEXT_COLOR),
        xref="paper", yref="paper", x=0.5, y=0.5,
    )
    fig.update_layout(**_base_layout(""))
    return pio.to_json(fig)
