import os
import pickle
import sys
import numpy as np
import pandas as pd
from recomendation_system.logging.logger import logging
from recomendation_system.exception.exception import RecomendationException

def load_table(table_name,engine, chunksize=None, where=None, dtype=None,):
        
        tbl =table_name
        # tbl =self.data_ingestion_config.training_pipeline. tables[table_name]
        query = f"SELECT * FROM `{tbl}`"
        if where:
            query += f" WHERE {where}"

        if chunksize:
            # chunked read → concatenate to one DataFrame
            chunks = pd.read_sql(query, engine, chunksize=chunksize)
            df = pd.concat(
                (c.astype(dtype) if dtype else c for c in chunks),
                ignore_index=True
            )
            return df
        else:
            df = pd.read_sql(query, engine)
            if dtype:
                df = df.astype(dtype)
            return df
        
        
def save_object(file_path: str, obj: object) -> None:
    try:
        logging.info("Entered the save_object method of MainUtils class")
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "wb") as file_obj:
            pickle.dump(obj, file_obj)
        logging.info("Exited the save_object method of MainUtils class")
    except Exception as e:
        raise RecomendationException(e, sys) from e
    
def load_object(file_path: str, ) -> object:
    try:
        if not os.path.exists(file_path):
            raise Exception(f"The file: {file_path} is not exists")
        with open(file_path, "rb") as file_obj:
            print(file_obj)
            return pickle.load(file_obj)
    except Exception as e:
        raise RecomendationException(e, sys) from e
    