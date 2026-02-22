import os
import sys
from recomendation_system.constants.training_pipeline import LATENT_DIM
from recomendation_system.entity.config_entity import ModelTrainerConfig
from recomendation_system.exception.exception import RecomendationException
from recomendation_system.utils.utils import save_object
import tensorflow as tf
from tensorflow.keras.models import Model
from tensorflow.keras.layers import Input, Dense
# from sqlalchemy import create_engine, text
# import pandas as pd
# import numpy as np
# from sklearn.metrics.pairwise import cosine_similarity


class ModelTrainer:
    def __init__(self, modeltrainerconfig=ModelTrainerConfig):
        self.modeltrainerconfig = modeltrainerconfig
    def model_architecture(self,X):
        try:
            INPUT_DIM = X.shape[1] 
            

            input_layer = Input(shape=(INPUT_DIM,), name='input_features')

            encoded = Dense(32, activation='relu', name='encoder_h1')(input_layer) 

            latent_vector = Dense(LATENT_DIM, activation='relu', name='bottleneck')(encoded)   
    
            encoder_model = Model(inputs=input_layer, outputs=latent_vector, name='Movie_Encoder')
            return encoder_model
        except Exception as e:
            raise RecomendationException(e,sys)
        
    # def retrieving_the_data_point_from_database(self, user_input):
    #     # user_input = input("Enter movie name: ").strip().lower()
    #     # user_input = input("Enter movie name: ").strip().lower()
    #     try:
    #         movie_clean_table=os.getenv('movie_clean_table')
    #         engine = create_engine(self.modeltrainerconfig.training_pipeline_config.sql_url, pool_pre_ping=True, pool_recycle=3600)
        
    #         res=dict()

    #         query = text(f"""
    #             SELECT * 
    #             FROM {movie_clean_table}
    #             WHERE LOWER(movie_name) = :movie_name
    #         """)

    #         with engine.connect() as conn:

    #             result = conn.execute(query, {"movie_name": user_input}).fetchall()

    #         if result:
    #             for row in result:
    #                 print(dict(row._mapping))
    #                 res=dict(row._mapping)
    #             return res
    #         else:
    #             print("No movie found with that name.")
    #     except Exception as e:
    #         raise RecomendationException(e,sys)
        
    def get_search_pool(self, encoder_model,X):
        try:
            ALL_MOVIE_EMBEDDINGS = encoder_model.predict(X) 
            save_object( "final_model/search_pool.pkl", ALL_MOVIE_EMBEDDINGS,)
            # return ALL_MOVIE_EMBEDDINGS
        except Exception as e:
            raise RecomendationException(e,sys)    
        
    def initiate_model_training(self):
        try:
           X=self.modeltrainerconfig.data_transformation_artifact.X
           encoder_model= self.model_architecture(X=X)
           self.get_search_pool(encoder_model=encoder_model,X=X)
            
        except Exception as e:
            raise RecomendationException(e,sys)      
    # end def  
    

    
         