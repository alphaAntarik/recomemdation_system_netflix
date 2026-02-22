import os
import pickle
from typing import Optional, List, Dict
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from sqlalchemy import create_engine, text
from sklearn.metrics.pairwise import cosine_similarity
import requests
from functools import lru_cache

# ----------------------------
# Env & constants
# ----------------------------
load_dotenv()

DATABASE_URL    = os.getenv("sql_connection_string")          # mysql+mysqlconnector://user:pass@host:3306/DB
MOVIES_TABLE    = os.getenv("movie_clean_table", "movies_clean")
LINKS_TABLE     = os.getenv("links_table", "link")
EMBEDDINGS_PKL  = os.getenv("search_pool", "final_model/search_pool.pkl")
PORT            = int(os.getenv("PORT", 8000))
POSTER_FETCH_TIMEOUT = float(os.getenv("POSTER_TIMEOUT", "2.0"))  # seconds per HTTP call
UA = {"User-Agent": "MovieExplorer/1.0 (https://example.org)"}
# seconds per HTTP call

def _https(url: Optional[str]) -> Optional[str]:
    if not url:
        return url
    return url.replace("http://", "https://", 1)

def _filepath_url(filename: str, width: int = 500) -> str:
    # Build a Commons "Special:FilePath/…" URL from a raw P18 filename.
    # Replace spaces with underscores and URL-encode safely.
    safe = quote(filename.replace(" ", "_"), safe="()!$'*,:;@&=+[]-._~")
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{safe}?width={width}"

# Endpoints (free)
WIKIDATA_SEARCH_URL = "https://www.wikidata.org/w/api.php"
WIKIDATA_ENTITY_URL = "https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"
WIKIDATA_SPARQL     = "https://query.wikidata.org/sparql"
WIKIMEDIA_FILEPATH  = "https://commons.wikimedia.org/wiki/Special:FilePath/{filename}?width=500"
WIKIPEDIA_API_URL   = "https://en.wikipedia.org/w/api.php"

# Wikidata constants
Q_FILM = "Q11424"      # instance of "film"
P_INSTANCE_OF = "P31"
P_IMAGE = "P18"
P_PUBLICATION_DATE = "P577"

UA = {"User-Agent": "MovieExplorer/1.0 (https://example.org)"}

# ----------------------------
# App
# ----------------------------
app = Flask(__name__)
CORS(app)

# ----------------------------
# Globals
# ----------------------------
engine = None
df_movies = None
df_links = None
ALL_MOVIE_EMBEDDINGS = None


def load_object(path: str):
    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")
    with open(path, "rb") as f:
        return pickle.load(f)


def load_resources():
    """Load DB tables and embeddings (ordering must match training)."""
    global engine, df_movies, df_links, ALL_MOVIE_EMBEDDINGS

    if not DATABASE_URL:
        raise RuntimeError("sql_connection_string missing in .env")

    engine = create_engine(DATABASE_URL)

    df_movies = pd.read_sql(text(f"SELECT * FROM {MOVIES_TABLE}"), con=engine)
    missing = {"movieId", "movie_name"} - set(df_movies.columns)
    if missing:
        raise RuntimeError(f"Missing columns in {MOVIES_TABLE}: {missing}")

    # ensure numeric rating if present
    if "rating" in df_movies.columns:
        df_movies["rating"] = pd.to_numeric(df_movies["rating"], errors="coerce")

    df_links = pd.read_sql(text(f"SELECT * FROM {LINKS_TABLE}"), con=engine)

    ALL_MOVIE_EMBEDDINGS = load_object(EMBEDDINGS_PKL)
    if not isinstance(ALL_MOVIE_EMBEDDINGS, np.ndarray):
        ALL_MOVIE_EMBEDDINGS = np.asarray(ALL_MOVIE_EMBEDDINGS)

    if len(ALL_MOVIE_EMBEDDINGS) != len(df_movies):
        raise RuntimeError(
            f"Embeddings count ({len(ALL_MOVIE_EMBEDDINGS)}) != movies rows ({len(df_movies)}). "
            f"Ensure identical ordering used at training."
        )



def get_recommendations(target_movie_name: str,
                        df_movies: pd.DataFrame,
                        all_embeddings: np.ndarray,
                        top_n: int = 10) -> pd.DataFrame:
    mask_exact = df_movies["movie_name"] == target_movie_name
    if not mask_exact.any():
        mask_ci = df_movies["movie_name"].str.lower() == target_movie_name.lower()
        if not mask_ci.any():
            raise ValueError(f"'{target_movie_name}' not found.")
        target_idx = df_movies[mask_ci].index[0]
    else:
        target_idx = df_movies[mask_exact].index[0]

    target_embedding = all_embeddings[target_idx].reshape(1, -1)
    similarities = cosine_similarity(target_embedding, all_embeddings)[0]

    payload = {
        "movieId": df_movies["movieId"].values,
        "movie_name": df_movies["movie_name"].values,
        "similarity": similarities,
    }
    if "rating" in df_movies.columns:
        payload["rating"] = df_movies["rating"].values

    similarity_df = pd.DataFrame(payload)
    target_name = df_movies.loc[target_idx, "movie_name"]

    recs = (
        similarity_df.sort_values(by="similarity", ascending=False)
        .loc[lambda d: d["movie_name"] != target_name]
        .head(top_n)
        .reset_index(drop=True)
    )
    recs.insert(0, "rank", recs.index + 1)
    return recs


def df_to_json_records(df: pd.DataFrame):
    def _py(v):
        if isinstance(v, (np.integer, np.int64)): return int(v)
        if isinstance(v, (np.floating, np.float32, np.float64)): return float(v)
        if isinstance(v, (np.bool_,)): return bool(v)
        return v
    return [{k: _py(v) for k, v in rec.items()} for rec in df.to_dict("records")]

# ----------------------------
# Free poster fetching (IMDB → Wikidata SPARQL → P18 or enwiki → Wikipedia thumb)
# ----------------------------
def _safe_first(dat, default=None):
    return dat[0] if isinstance(dat, list) and dat else default

def _pad_imdb_id(imdb_numeric) -> Optional[str]:
    try:
        n = int(imdb_numeric)
        # MovieLens 'imdbId' is numeric (e.g., 114709). IMDB ids are tt + 7+ digits zero-padded.
        return "tt" + str(n).zfill(7)
    except Exception:
        return None

@lru_cache(maxsize=20000)
def wikidata_search_qids(title: str):
    try:
        r = requests.get(
            WIKIDATA_SEARCH_URL,
            params={
                "action": "wbsearchentities",
                "search": title,
                "language": "en",
                "type": "item",
                "format": "json",
                "limit": 5,
            },
            headers=UA,
            timeout=8,
        )
        r.raise_for_status()
        items = r.json().get("search", [])
        return [it["id"] for it in items if "id" in it]
    except Exception:
        return []

def _is_film(entity):
    try:
        claims = entity["claims"].get(P_INSTANCE_OF, [])
        for c in claims:
            mainsnak = c.get("mainsnak", {})
            datav = mainsnak.get("datavalue", {})
            val = datav.get("value", {})
            if val.get("id") == Q_FILM:
                return True
    except Exception:
        pass
    return False

def _entity_year(entity):
    try:
        claims = entity["claims"].get(P_PUBLICATION_DATE, [])
        c0 = _safe_first(claims)
        if not c0: return None
        v = c0["mainsnak"]["datavalue"]["value"]
        t = v.get("time", "")  # '+1995-11-22T00:00:00Z'
        if len(t) >= 5 and t[0] in "+-":
            return int(t[1:5])
    except Exception:
        return None
    return None

def _enwiki_title_from_entity(entity) -> Optional[str]:
    try:
        return entity.get("sitelinks", {}).get("enwiki", {}).get("title")
    except Exception:
        return None

def wikipedia_thumb_from_title(title: str) -> Optional[str]:
    """Try to get a thumbnail from the Wikipedia page."""
    if not title:
        return None
    try:
        r = requests.get(
            WIKIPEDIA_API_URL,
            params={
                "action": "query",
                "prop": "pageimages",
                "format": "json",
                "pithumbsize": 500,
                "piprop": "thumbnail|original",
                "titles": title,
            },
            headers=UA,
            timeout=8,
        )
        r.raise_for_status()
        data = r.json().get("query", {}).get("pages", {})
        for _, page in data.items():
            thumb = page.get("thumbnail", {}).get("source")
            if thumb:
                return thumb
            orig = page.get("original", {}).get("source")
            if orig:
                return orig
    except Exception:
        pass
    return None

@lru_cache(maxsize=20000)
def fetch_poster_via_imdb(imdb_numeric: int) -> Optional[str]:
    """Use IMDB ID to find a Wikidata item and get P18 or Wikipedia thumb."""
    tt = _pad_imdb_id(imdb_numeric)
    if not tt:
        return None
    try:
        query = f"""
        SELECT ?image ?article WHERE {{
          ?item wdt:P345 "{tt}" .
          OPTIONAL {{ ?item wdt:P18 ?image. }}
          OPTIONAL {{
            ?articleIRI schema:about ?item ;
                        schema:inLanguage "en" ;
                        schema:isPartOf <https://en.wikipedia.org/> .
            BIND(STR(?articleIRI) AS ?article)
          }}
        }} LIMIT 1
        """
        r = requests.get(
            WIKIDATA_SPARQL,
            params={"query": query, "format": "json"},
            headers={**UA, "Accept": "application/sparql-results+json"},
            timeout=8,
        )
        r.raise_for_status()
        bindings = r.json().get("results", {}).get("bindings", [])
        if not bindings:
            return None
        b = bindings[0]
        if "image" in b:
            url = b["image"]["value"]  # often already a Special:FilePath URL
            return url if "width=" in url else (url + ("&" if "?" in url else "?") + "width=500")
        if "article" in b:
            # extract title from enwiki URL
            article_url = b["article"]["value"]
            title = article_url.split("/")[-1].replace("_", " ")
            return wikipedia_thumb_from_title(title)
    except Exception:
        pass
    return None

@lru_cache(maxsize=20000)
def fetch_poster_via_title(title: str, year: Optional[int]) -> Optional[str]:
    """Fallback: search by title/year → entity → P18 or enwiki thumb."""
    qids = wikidata_search_qids(title)
    if not qids:
        return None

    best = None
    best_year_score = -1

    for qid in qids:
        try:
            ej = requests.get(WIKIDATA_ENTITY_URL.format(qid=qid), headers=UA, timeout=8).json()
            entity = ej["entities"][qid]
            if not _is_film(entity):
                continue

            claims = entity.get("claims", {})
            # direct P18
            imgs = claims.get(P_IMAGE, [])
            if imgs:
                img_name = imgs[0]["mainsnak"]["datavalue"]["value"]
                img_url = WIKIMEDIA_FILEPATH.format(filename=img_name)
            else:
                # wikipedia fallback
                en_title = _enwiki_title_from_entity(entity)
                img_url = wikipedia_thumb_from_title(en_title) if en_title else None

            if not img_url:
                continue

            this_year = _entity_year(entity)
            score = 1 if (year and this_year == year) else 0
            if score > best_year_score:
                best_year_score = score
                best = img_url
                if score == 1:
                    break
        except Exception:
            continue

    return best

def fetch_poster_url_for_row(row: pd.Series) -> Optional[str]:
    """Unified poster fetch: try IMDB ID first (best), then title/year."""
    imdb_id = row.get("imdbId")
    if pd.notna(imdb_id):
        img = fetch_poster_via_imdb(int(imdb_id))
        if img:
            return img
    title = row["movie_name"]
    year  = int(row["year"]) if "year" in row and pd.notna(row["year"]) else None
    return fetch_poster_via_title(title, year)

def build_genre_list(row: pd.Series):
    known_cols = {"movieId", "movie_name", "year", "rating", "imdbId", "tmdbId"}
    genres = []
    for c in row.index:
        if c in known_cols:
            continue
        v = row[c]
        try:
            if int(v) == 1:
                genres.append(c)
        except Exception:
            pass
    return genres

def rows_to_card_dicts(df: pd.DataFrame) -> List[Dict]:
    out = []
    for _, row in df.iterrows():
        genres = build_genre_list(row)
        poster_url = fetch_poster_url_for_row(row)
        item = {
            "movieId": int(row["movieId"]),
            "movie_name": row["movie_name"],
            "year": int(row["year"]) if "year" in row and pd.notna(row["year"]) else None,
            "rating": float(row["rating"]) if "rating" in row and pd.notna(row["rating"]) else None,
            "genres": genres,
            "imdbId": int(row["imdbId"]) if pd.notna(row.get("imdbId")) else None,
            "tmdbId": int(row["tmdbId"]) if pd.notna(row.get("tmdbId")) else None,
            "poster_url": poster_url,
        }
        out.append(item)
    return out

# ----------------------------
# Routes
# ----------------------------
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/recommend", methods=["POST"])
def recommend():
    try:
        data = request.get_json(silent=True) or {}
        movie_name = data.get("movie_name")
        top_n = int(data.get("top_n", 10))

        if not movie_name or not isinstance(movie_name, str):
            return jsonify({"error": "movie_name (string) is required"}), 400
        if top_n <= 0 or top_n > 1000:
            return jsonify({"error": "top_n must be between 1 and 1000"}), 400

        recs_df = get_recommendations(
            target_movie_name=movie_name,
            df_movies=df_movies,
            all_embeddings=ALL_MOVIE_EMBEDDINGS,
            top_n=top_n,
        )

        return jsonify({
            "query": movie_name,
            "count": len(recs_df),
            "results": df_to_json_records(recs_df)
        }), 200

    except ValueError as ve:
        return jsonify({"error": str(ve)}), 404
    except Exception as e:
        return jsonify({"error": f"internal_error: {str(e)}"}), 500


@app.route("/movies", methods=["GET"])
def list_movies():
    """
    Returns a paginated list of movies with rating, genres, and optionally poster_url.
    Query params:
      - page (1-based), page_size (default 24)
      - q: optional search (case-insensitive)
      - order_by: 'rating' or 'movie_name' (default rating desc)
      - posters: '0' (default) to skip remote poster lookups; '1' to try fetching
    """
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = min(100, max(1, int(request.args.get("page_size", 24))))
        q = (request.args.get("q") or "").strip().lower()
        order_by = (request.args.get("order_by") or "rating").lower()
        posters = (request.args.get("posters", "0") == "1")

        df = df_movies.merge(df_links, on="movieId", how="left").copy()

        if q:
            df = df[df["movie_name"].str.lower().str.contains(q)]

        if order_by == "movie_name":
            df = df.sort_values(by=["movie_name", "movieId"])
        else:
            if "rating" in df.columns:
                df = df.sort_values(by=["rating", "movie_name"], ascending=[False, True])
            else:
                df = df.sort_values(by=["movie_name"])

        total = len(df)
        start = (page - 1) * page_size
        end = start + page_size
        df_page = df.iloc[start:end].copy()

        results = []
        for _, row in df_page.iterrows():
            genres = build_genre_list(row)
            poster_url = None
            if posters:
                # Try to fetch but fail fast
                try:
                    poster_url = fetch_poster_url_for_row(row)
                except Exception:
                    poster_url = None

            item = {
                "movieId": int(row["movieId"]),
                "movie_name": row["movie_name"],
                "year": int(row["year"]) if "year" in row and pd.notna(row["year"]) else None,
                "rating": float(row["rating"]) if "rating" in row and pd.notna(row["rating"]) else None,
                "genres": genres,
                "imdbId": int(row["imdbId"]) if pd.notna(row.get("imdbId")) else None,
                "tmdbId": int(row["tmdbId"]) if pd.notna(row.get("tmdbId")) else None,
                "poster_url": poster_url,
            }
            results.append(item)

        return jsonify({
            "page": page,
            "page_size": page_size,
            "total": total,
            "results": results
        }), 200

    except Exception as e:
        return jsonify({"error": f"internal_error: {str(e)}"}), 500


@app.route("/movie_details", methods=["POST"])
def movie_details():
    """
    Body:
    { "movieIds": [1,2,3], "posters": true }  OR  { "movie_names": ["Toy Story"], "posters": false }
    """
    try:
        data = request.get_json(silent=True) or {}
        ids = data.get("movieIds") or []
        names = data.get("movie_names") or []
        posters = bool(data.get("posters", True))

        df = df_movies.merge(df_links, on="movieId", how="left").copy()

        if ids:
            df = df[df["movieId"].isin(ids)]
        elif names:
            names_lower = [n.lower() for n in names]
            df = df[df["movie_name"].str.lower().isin(names_lower)]
        else:
            return jsonify({"results": []}), 200

        results = []
        for _, row in df.iterrows():
            genres = build_genre_list(row)
            poster_url = None
            if posters:
                try:
                    poster_url = fetch_poster_url_for_row(row)
                except Exception:
                    poster_url = None

            results.append({
                "movieId": int(row["movieId"]),
                "movie_name": row["movie_name"],
                "year": int(row["year"]) if "year" in row and pd.notna(row["year"]) else None,
                "rating": float(row["rating"]) if "rating" in row and pd.notna(row["rating"]) else None,
                "genres": genres,
                "imdbId": int(row["imdbId"]) if pd.notna(row.get("imdbId")) else None,
                "tmdbId": int(row["tmdbId"]) if pd.notna(row.get("tmdbId")) else None,
                "poster_url": poster_url,
            })

        return jsonify({"results": results}), 200

    except Exception as e:
        return jsonify({"error": f"internal_error: {str(e)}"}), 500


# ----------------------------
# Entry
# ----------------------------
if __name__ == "__main__":
    load_resources()
    app.run(host="0.0.0.0", port=PORT)
