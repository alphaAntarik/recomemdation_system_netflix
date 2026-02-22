import os


from dotenv import load_dotenv
load_dotenv()
SQL_URL = os.getenv("sql_connection_string")
tables = {
    "tag_by_users":      os.getenv("tag_by_users_table"),
    "tag_descriptions":  os.getenv("tag_descriptions_table"),
    "movie":             os.getenv("movie_table"),
    "rating":            os.getenv("rating_table"),
    "tag_scores":        os.getenv("tag_scores_table"),
    "links":             os.getenv("links_table"),
}


ARTIFACT_DIR: str = "Artifacts"
PIPELINE_NAME: str = "RecomendationSystem"

SCHEMA_FILE_PATH = os.path.join("data_schema", "schema.yaml")

SAVED_MODEL_DIR =os.path.join("saved_models")
MODEL_FILE_NAME = "model.pkl"
LATENT_DIM = 10 