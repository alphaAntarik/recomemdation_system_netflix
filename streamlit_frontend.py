# streamlit_app.py
import os
import math
import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
REQUEST_TIMEOUT = 25  # seconds for frontend -> backend calls

st.set_page_config(page_title="Movie Explorer", layout="wide")

# --- handle ?close_panel=1 (no JS, no deprecated API) ---
try:
    if st.query_params.get("close_panel") == "1":
        st.session_state.panel_open = False
        st.session_state.panel_items = []
        st.session_state.panel_for = ""
        # clear the query param to clean the URL
        del st.query_params["close_panel"]
except Exception:
    pass

# -----------------------------
# Styles (cards + animated slide-in panel + X button)
# -----------------------------
CSS = """
<style>
:root { --bg:#0f1116; --fg:#e6e6e6; --muted:#bdbdbd; --chip:#1a1d24; --chipbd:#2a2f3a; --panel:#0f1116; }
.stApp { background: var(--bg); color: var(--fg); }

/* grid card (unchanged)… */
.card{border-radius:16px;padding:0;overflow:hidden;box-shadow:0 6px 24px rgba(0,0,0,0.35);background:#111;border:1px solid rgba(255,255,255,0.06)}
.card img{width:100%;display:block;aspect-ratio:2/3;object-fit:cover;background:#1a1a1a}
.card-body{padding:12px 14px 14px 14px}
.title{font-weight:700;font-size:1rem;margin-bottom:6px;color:#fff;line-height:1.25}
.meta{display:flex;gap:12px;font-size:.9rem;color:#d0d0d0;margin-bottom:8px}
.badges{display:flex;flex-wrap:wrap;gap:6px;min-height:26px}
.badge{font-size:.75rem;padding:4px 8px;background:var(--chip);border:1px solid var(--chipbd);border-radius:999px;color:#ddd}
hr.soft{border:none;height:1px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.08),transparent);margin:8px 0 0 0}
.small-muted{color:var(--muted);font-size:.85rem}

/* slide-in panel — shifted down so it doesn't sit under Streamlit's top bar */
.panel{
  position:fixed; right:0;
  top:60px;                           /* <- push below Deploy / ⋮ bar */
  height:calc(100vh - 60px);          /* keep full height below toolbar */
  width:430px;
  background:var(--panel);
  border-left:1px solid rgba(255,255,255,.08);
  transform:translateX(100%);
  z-index:1000; overflow-y:auto; padding:16px;
  box-shadow:-8px 0 24px rgba(0,0,0,.4);
  border-top-left-radius:12px;        /* small rounding since it starts below */
}
.panel.show{animation:slideIn .35s ease forwards}
.panel.hide{animation:slideOut .35s ease forwards}
@keyframes slideIn{from{transform:translateX(100%)}to{transform:translateX(0)}}
@keyframes slideOut{from{transform:translateX(0)}to{transform:translateX(100%)}}

.panel-header{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}
.panel-header h3{margin:0;font-size:1.05rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:360px}
.panel-section{margin-bottom:8px}

/* header close button INSIDE panel (always visible) */
.close-link{
  display:inline-flex; align-items:center; justify-content:center;
  padding:6px 10px;
  background:#1a1d24; border:1px solid var(--chipbd); color:#ddd;
  border-radius:8px; text-decoration:none; font-weight:700;
}
.close-link:hover{ background:#232735; color:#fff; }

/* mini cards inside panel */
.mini{display:grid;grid-template-columns:72px 1fr;gap:12px;border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:10px;margin-bottom:10px;background:#12151c}
.mini img{width:72px;height:108px;object-fit:cover;border-radius:8px;background:#1a1a1a}
.mini .name{font-weight:700}
.mini .meta{display:flex;gap:12px;margin:4px 0 2px 0;color:#d0d0d0;font-size:.9rem}
.mini .g{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.mini .badge{background:var(--chip);border:1px solid var(--chipbd);color:#ddd;border-radius:999px;font-size:.72rem;padding:2px 7px}
</style>
"""


st.markdown(CSS, unsafe_allow_html=True)

# -----------------------------
# API helpers
# -----------------------------
def get_movies(page=1, page_size=24, q="", order_by="rating"):
    # posters=0 → fast list
    params = {"page": page, "page_size": page_size, "q": q, "order_by": order_by, "posters": "0"}
    r = requests.get(f"{BACKEND_URL}/movies", params=params, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return r.json()

def post_recommend(movie_name, top_n=10):
    payload = {"movie_name": movie_name, "top_n": top_n}
    r = requests.post(f"{BACKEND_URL}/recommend", json=payload, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return r.json().get("results", [])

def post_details_by_ids(movie_ids, want_posters=True):
    payload = {"movieIds": movie_ids, "posters": bool(want_posters)}
    r = requests.post(f"{BACKEND_URL}/movie_details", json=payload, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return r.json().get("results", [])

# -----------------------------
# Sidebar controls
# -----------------------------
st.sidebar.header("Browse")
search = st.sidebar.text_input("Search title", value="", placeholder="Type a movie name…")
page_size = st.sidebar.selectbox("Page size", [12, 24, 36, 48], index=1)
order_by = st.sidebar.selectbox("Order by", ["rating", "movie_name"], index=0)
topn = st.sidebar.slider("Recommendations (Top-N)", 5, 20, 10, 1)

if "page" not in st.session_state: st.session_state.page = 1
if "panel_open" not in st.session_state: st.session_state.panel_open = False
if "panel_items" not in st.session_state: st.session_state.panel_items = []
if "panel_for" not in st.session_state: st.session_state.panel_for = ""

cprev, cpage, cnext = st.sidebar.columns([1,2,1])
with cprev:
    if st.button("◀"):
        st.session_state.page = max(1, st.session_state.page - 1)
with cpage:
    st.write(f"Page **{st.session_state.page}**")
with cnext:
    if st.button("▶"):
        st.session_state.page += 1

# -----------------------------
# Header (backup close in header)
# -----------------------------
h1, h2 = st.columns([6,1])
with h1:
    st.markdown("## 🎬 Movie Explorer")
    st.caption("Browse movies, see posters and genres, and get instant recommendations.")
with h2:
    if st.session_state.panel_open:
        if st.button("✕ Close", key="close_panel_header"):
            st.session_state.panel_open = False
            st.session_state.panel_items = []
            st.session_state.panel_for = ""

# -----------------------------
# Main grid
# -----------------------------
try:
    data = get_movies(page=st.session_state.page, page_size=page_size, q=search, order_by=order_by)
    total = int(data.get("total", 0))
    results = data.get("results", [])
    total_pages = max(1, math.ceil(total / page_size))

    st.caption(f"Showing {len(results)} of {total} — Page {st.session_state.page} / {total_pages}")

    cols_per_row = 4
    rows = [results[i:i+cols_per_row] for i in range(0, len(results), cols_per_row)]

    for row in rows:
        cols = st.columns(cols_per_row)
        for i, item in enumerate(row):
            with cols[i]:
                poster = item.get("poster_url") or "https://placehold.co/500x750?text=No+Image"
                movie_name = item.get("movie_name", "Unknown")
                year = item.get("year")
                rating = item.get("rating")
                genres = item.get("genres", [])

                rating_txt = f"{rating:.2f}" if isinstance(rating, (int, float)) else "-"
                year_txt   = str(year) if year not in (None, "", "nan") else "-"
                chips = ''.join([f'<span class="badge">{g}</span>' for g in genres[:8]])

                st.markdown(
                    f"<div class='card'><img src='{poster}' alt='{movie_name} poster'/>"
                    f"<div class='card-body'><div class='title'>{movie_name}</div>"
                    f"<div class='meta'><div>⭐ {rating_txt}</div><div>📅 {year_txt}</div></div>"
                    f"<div class='badges'>{chips}</div>"
                    f"<hr class='soft'/><div class='small-muted'>Click Recommend to fetch similar movies.</div>"
                    f"</div></div>",
                    unsafe_allow_html=True
                )

                if st.button("Recommend", key=f"rec_{item['movieId']}", use_container_width=True):
                    try:
                        recs = post_recommend(movie_name, top_n=topn)
                        ids = [r["movieId"] for r in recs if "movieId" in r]
                        details = post_details_by_ids(ids, want_posters=True) if ids else []
                        st.session_state.panel_items = details
                        st.session_state.panel_for = movie_name
                        st.session_state.panel_open = True
                    except Exception as e:
                        st.error(f"Failed to fetch recommendations: {e}")

    st.divider()
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("⬅ Previous"):
            st.session_state.page = max(1, st.session_state.page - 1); st.rerun()
    with b2:
        st.write(f"Page **{st.session_state.page} / {total_pages}**")
    with b3:
        if st.button("Next ➡"):
            st.session_state.page = min(total_pages, st.session_state.page + 1); st.rerun()

except requests.HTTPError as http_err:
    st.error(f"Failed to load movies: {http_err.response.text}")
except Exception as e:
    st.error(f"Unexpected error: {e}")

# -----------------------------
# Slide-in panel (with top-right ✕ inside)
# -----------------------------
panel_class = "panel " + ("show" if st.session_state.panel_open else "hide")
items = st.session_state.panel_items
title_for = st.session_state.panel_for

def mini_card_html(itm):
    p = itm.get("poster_url") or "https://placehold.co/200x300?text=No+Image"
    n = itm.get("movie_name", "Unknown")
    r = itm.get("rating"); rtxt = f"{r:.2f}" if isinstance(r, (int, float)) else "-"
    y = itm.get("year") or "-"
    g = itm.get("genres", []); ghtml = ''.join(f"<span class='badge'>{x}</span>" for x in g[:8])
    return (
        "<div class='mini'>"
        f"<img src='{p}' alt='{n}'/>"
        "<div>"
        f"<div class='name'>{n}</div>"
        f"<div class='meta'><div>⭐ {rtxt}</div><div>📅 {y}</div></div>"
        f"<div class='g'>{ghtml}</div>"
        "</div>"
        "</div>"
    )

inner = "".join(mini_card_html(it) for it in items) or "<div class='small-muted'>No recommendations found.</div>"

panel_html = (
    f"<div class='{panel_class}'>"
    # force same-tab
    "<a class='close-link' href='?close_panel=1' target='_self' rel='nofollow'>✕ Close</a>"
    "<div class='panel-header'><h3>Recommended for: "
    f"{title_for}</h3></div>"
    f"<div class='panel-section'>{inner}</div>"
    "<div style='height:12px;'></div>"
    "</div>"
)

st.markdown(panel_html, unsafe_allow_html=True)
inner = "".join(mini_card_html(it) for it in items) or "<div class='small-muted'>No recommendations found.</div>"
panel_html = (
    f"<div class='{panel_class}'>"
    # real close button inside the panel (top-right). No JS: just sets ?close_panel=1
    "<a class='panel-x' href='?close_panel=1' title='Close'>✕</a>"
    "<div class='panel-header'><h3>Recommended for: "
    f"{title_for}</h3></div>"
    f"<div class='panel-section'>{inner}</div>"
    "<div style='height:12px;'></div>"
    "</div>"
)
st.markdown(panel_html, unsafe_allow_html=True)
