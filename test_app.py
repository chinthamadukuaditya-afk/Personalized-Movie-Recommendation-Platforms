"""Quick test of the CineMood Flask app."""
import sys, os, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from backend.app import app

with app.test_client() as client:
    # Test index page
    resp = client.get('/')
    print(f'GET /          -> {resp.status_code} ({len(resp.data)} bytes)')
    assert resp.status_code == 200, "Index page failed"

    # Test frontend static files
    resp = client.get('/frontend/css/style.css')
    print(f'GET /style.css -> {resp.status_code} ({len(resp.data)} bytes)')
    assert resp.status_code == 200, "Style CSS failed"

    resp = client.get('/frontend/js/app.js')
    print(f'GET /app.js    -> {resp.status_code} ({len(resp.data)} bytes)')
    assert resp.status_code == 200, "App JS failed"

    # Test C stats endpoint
    resp = client.get('/api/c-stats')
    print(f'GET /api/c-stats -> {resp.status_code}')
    assert resp.status_code == 200, "C stats failed"
    stats = json.loads(resp.data)
    print(f'  C loaded: {stats["c_loaded"]}')
    print(f'  Hash table: {stats["hash_table"]}')

    # Test heatmap chart
    resp = client.get('/api/chart/stats-heatmap')
    print(f'GET /api/chart/stats-heatmap -> {resp.status_code} ({len(resp.data)} bytes)')
    assert resp.status_code == 200, "Heatmap chart failed"

    # Test C search
    resp = client.get('/api/c-search?q=test')
    print(f'GET /api/c-search -> {resp.status_code}')
    assert resp.status_code == 200, "C search failed"
    cdata = json.loads(resp.data)
    print(f'  C stats: {cdata.get("c_stats", {})}')

    # Test chart POST endpoints
    resp = client.post('/api/chart/results-ratings',
                       json=[{"title": "Test Movie", "rating": 8.5}],
                       content_type='application/json')
    print(f'POST /api/chart/results-ratings -> {resp.status_code}')
    assert resp.status_code == 200, "Results ratings chart failed"

    resp = client.post('/api/chart/results-genres',
                       json=[{"genres": ["Action", "Drama"]}],
                       content_type='application/json')
    print(f'POST /api/chart/results-genres -> {resp.status_code}')
    assert resp.status_code == 200, "Genre chart failed"

    # Test mood recommend (will return empty without API key but shouldn't error)
    resp = client.get('/api/mood-recommend?mood=happy&personality=adventurous&preference=fun&cinema=hollywood')
    print(f'GET /api/mood-recommend -> {resp.status_code}')

print('\n✅ All endpoint tests passed!')
