from dataclasses import dataclass
import pandas as pd
import numpy as np
@dataclass
class DataIngestionArtifact:
    df_movies:pd.DataFrame
    df_rating:pd.DataFrame
@dataclass
class DataTransformationArtifact:
    df_movies:pd.DataFrame
    X:np.ndarray