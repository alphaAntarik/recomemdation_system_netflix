from datetime import datetime
import os

from recomendation_system.constants import training_pipeline
from recomendation_system.entity.artifact import DataIngestionArtifact, DataTransformationArtifact


class TrainingPipelineConfig:
    def __init__(self,timestamp=datetime.now()):
        timestamp=timestamp.strftime("%m_%d_%Y_%H_%M_%S")
        self.pipeline_name=training_pipeline.PIPELINE_NAME
        self.artifact_name=training_pipeline.ARTIFACT_DIR
        self.artifact_dir=os.path.join(self.artifact_name,timestamp)
        self.model_dir=os.path.join("final_model")
        self.timestamp: str=timestamp
        self.sql_url:str=training_pipeline.SQL_URL
        self.tables:str=training_pipeline.tables
        
       
        
class DataIngestionConfig:
    def __init__(self,training_pipeline_config:TrainingPipelineConfig):
        self.training_pipeline_config=training_pipeline_config
        
class DataTransformationConfig:
    def __init__(self,data_ingestion_artifact:DataIngestionArtifact,training_pipeline_config:TrainingPipelineConfig):
        self.df_movies=data_ingestion_artifact.df_movies
        self.df_rating=data_ingestion_artifact.df_rating
        self.sql_url:str=training_pipeline_config.sql_url
class ModelTrainerConfig:
    def __init__(self,data_transformation_artifact:DataTransformationArtifact):
        self.data_transformation_artifact=data_transformation_artifact
       
        # self.sql_url:str=training_pipeline_config.sql_url
       
      