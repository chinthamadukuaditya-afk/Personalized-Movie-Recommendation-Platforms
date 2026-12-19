# 🎬 CineWood — Mood-Based Movie & Web Series Recommendations

A full-stack web application that recommends movies and web series based on your mood. Built as a college project combining **Advanced Data Structures (C)** and **Data Visualization (Python)**.

![CineMood Banner](https://image.tmdb.org/t/p/original/placeholder.jpg)

## ✨ Features

### 🎭 Mood Quiz
Answer three questions about your current mood, personality, and movie preference to get personalized recommendations across six cinema industries.

### 🌍 Cinema Selection
- **Hollywood** (English, US)
- **Bollywood** (Hindi, India)
- **Mollywood** (Malayalam, India)
- **Tollywood** (Telugu, India)
- **Sandalwood** (Kannada, India)
- **Japanese** (Japanese, Japan)

### 🎬 Movie & TV Show Details
- Full cast with photos, director and crew
- Runtime, genres, release date, age certification
- IMDb rating + TMDB rating
- Overview and trailer (YouTube embed)
- Similar titles
- **Where to Watch** in India (Netflix, Prime Video, Hotstar, etc.) with platform logos

### 🔍 Smart Search
- Autocomplete powered by a **C Trie data structure**
- Search movies, TV shows, directors, and actors
- Every search result shows real posters and detailed info

### 🏆 Top Lists
- **Top 25 Directors** — ranked by average movie rating
- **Top 25 Heroes** — lead actors ranked by average rating
- **Top IMDb Movies of the Year** — with year selection dropdown

### 📊 Data Visualization (Python + Plotly)
- **Director/Hero pages**: Rating-by-year bar chart with best movie highlighted
- **Movie pages**: Director's ratings over time, cast average ratings
- **Results page**: Recommendation ratings chart, genre distribution donut
- **Stats page**: Ratings by cinema industry, mood-genre heatmap

### ⚙️ C Data Structures (Powered by C)
Every search shows a "Powered by C" panel displaying:
- Which C data structure handled the operation
- Time complexity notation
- Actual execution time
- Operation details

---

## 🏗️ Architecture

```
Project 2/
├── backend/
│   ├── app.py              # Flask application (routes, API)
│   ├── tmdb_client.py      # TMDB API client with caching
│   ├── omdb_client.py      # OMDb API client (IMDb ratings)
│   ├── charts.py           # Plotly chart generation
│   ├── c_bridge.py         # Python ctypes wrapper for C library
│   └── __init__.py
├── c_structs/
│   ├── common.h            # Shared types and macros
│   ├── hashtable.h/.c      # Hash table (separate chaining)
│   ├── trie.h/.c           # Trie for autocomplete
│   ├── heap.h/.c           # Max-heap / priority queue
│   ├── graph.h/.c          # Graph with BFS
│   ├── build.bat           # Windows build script
│   ├── build.sh            # Linux/Mac build script
│   ├── Makefile             # Cross-platform Makefile
│   └── tests/
│       └── test_all.c      # Unit tests for all structures
├── frontend/
│   ├── index.html          # SPA shell
│   ├── css/style.css       # Complete styles (~2000 lines)
│   ├── js/app.js           # SPA JavaScript (~1500 lines)
│   ├── js/intro.js         # Cinematic intro animation
│   └── img/placeholder.svg # Missing poster placeholder
├── .env                    # API keys (create from .env.example)
├── .env.example            # Template for API keys
├── requirements.txt        # Python dependencies
├── run.py                  # Entry point
└── README.md               # This file
```

---

## 🚀 Setup Guide

### Prerequisites
- **Python 3.10+** (3.14 tested)
- **GCC** (for compiling C data structures)
- **TMDB API key** (free)
- **OMDb API key** (free)

### Step 1: Get API Keys

#### TMDB API Key
1. Go to [TMDB](https://www.themoviedb.org/) and create an account
2. Go to **Settings → API** (https://www.themoviedb.org/settings/api)
3. Request an API key (choose "Developer")
4. Copy the **API Key (v3 auth)**

#### OMDb API Key
1. Go to [OMDb API](https://www.omdbapi.com/apikey.aspx)
2. Choose the free plan (1,000 daily limit)
3. Enter your email, and they'll send the key

### Step 2: Clone & Configure

```bash
cd "Project 2"

# Create .env from template
cp .env.example .env

# Edit .env and add your keys
# TMDB_API_KEY=your_key_here
# OMDB_API_KEY=your_key_here
```

### Step 3: Install Python Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Compile C Data Structures

#### Windows (MinGW GCC)

If you don't have GCC installed:
1. Download MinGW-w64 from https://github.com/niXman/mingw-builds-binaries/releases
2. Extract to `C:\mingw64`
3. Add `C:\mingw64\bin` to your system PATH
4. Restart terminal

Then compile:
```bat
cd c_structs
build.bat
```

#### Linux (Ubuntu/Debian)
```bash
sudo apt-get install gcc
cd c_structs
chmod +x build.sh
./build.sh
```

#### macOS
```bash
xcode-select --install
cd c_structs
chmod +x build.sh
./build.sh
```

#### Using Makefile (any OS)
```bash
cd c_structs
make
make test   # Run unit tests
```

### Step 5: Run the Application

```bash
# From project root
python run.py
```

Open your browser to **http://localhost:5000**

> **Note**: If the C library is not compiled, the app will still run using Python fallback implementations. The "Powered by C" panel will show "engine: python" instead of "engine: c".

---

## 📐 Data Structures (C)

### Hash Table (Separate Chaining)
- **Purpose**: Fast O(1) average lookup of movies and people by ID
- **Implementation**: Array of linked-list buckets, djb2 hash function
- **Files**: `hashtable.h`, `hashtable.c`

### Trie (Prefix Tree)
- **Purpose**: Autocomplete search with O(P + K) time
- **Implementation**: Case-insensitive, supports a-z, 0-9, space, punctuation
- **Files**: `trie.h`, `trie.c`

### Max-Heap (Priority Queue)
- **Purpose**: Ranking movies by score, finding Top 25 directors/heroes
- **Implementation**: Binary max-heap with O(log n) insert and extract
- **Files**: `heap.h`, `heap.c`

### Graph (Adjacency List + BFS)
- **Purpose**: "Similar Movies" — movies sharing cast, director, or genre
- **Implementation**: Adjacency list with BFS traversal, O(V+E)
- **Files**: `graph.h`, `graph.c`

---

## 📊 Data Visualization (Python)

All charts use a dark cinematic theme (matching the Scorsese-inspired UI) and are generated server-side using Plotly, sent as JSON, and rendered client-side with Plotly.js.

| Chart | Location | Type |
|-------|----------|------|
| Person ratings by year | Director/Hero page | Bar chart with best movie highlighted |
| Director ratings by year | Movie detail page | Bar chart |
| Cast average ratings | Movie detail page | Horizontal bar chart |
| Recommendation ratings | Results page | Bar chart |
| Genre distribution | Results page | Donut chart |
| Cinema ratings comparison | Stats page | Grouped bar chart |
| Mood-genre heatmap | Stats page | Heatmap |

---

## 🎨 Design

Inspired by **Martin Scorsese's cinematography**:
- Dark, warm color palette: deep reds, amber, gold
- Film grain overlay effect
- Bold serif titles (Playfair Display) + clean body text (Inter)
- GSAP animations with `prefers-reduced-motion` respect
- Responsive for mobile and desktop

---

## 🔧 Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python 3, Flask |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Animations | GSAP 3.12 |
| Charts | Plotly.js (frontend) + Plotly Python (backend) |
| Data Structures | C (compiled to shared library) |
| Python-C Bridge | ctypes |
| Movie Data | TMDB API v3 |
| IMDb Ratings | OMDb API |
| Fonts | Google Fonts (Playfair Display, Inter) |

---

## 📜 License

This is a college project. Movie data provided by TMDB.

This product uses the TMDB API but is not endorsed or certified by TMDB.
