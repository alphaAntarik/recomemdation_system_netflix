
# import recomendation_system.constants
# from recomendation_system.entity.artifact_entity import DataIngestionArtifact
from recomendation_system.exception.exception import RecomendationException
from recomendation_system.logging.logger import logging
from recomendation_system.utils.utils import load_table


##configuration of the data ingestion config
from recomendation_system .entity.config_entity import DataIngestionConfig
import os
import sys
import pandas as pd
from sqlalchemy import create_engine
from recomendation_system.entity.artifact import DataIngestionArtifact



class DataIngestion:
    def __init__(self,data_ingestion_config:DataIngestionConfig):
        self.data_ingestion_config=data_ingestion_config
        
    def initiate_data_ingestion(self):
        try:
            engine = create_engine(self.data_ingestion_config.training_pipeline_config.sql_url, pool_pre_ping=True, pool_recycle=3600)
            dataframe_movie= load_table(self.data_ingestion_config.training_pipeline_config. tables['movie'],engine=engine)
            dataframe_rating=load_table(self.data_ingestion_config.training_pipeline_config. tables['rating'],engine=engine)
          
            dataingestionartifact=DataIngestionArtifact(df_movies=dataframe_movie,df_rating=dataframe_rating)
            print('got data successfully')

            # dataingestionartifact=DataIngestionArtifact(trained_file_path=self.data_ingestion_config.training_file_path,
            #                                             test_file_path=self.data_ingestion_config.testing_file_path)
            return dataingestionartifact

        except Exception as e:
            raise RecomendationException(e,sys)

  
    



