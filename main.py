import sys
from recomendation_system.exception.exception import RecomendationException
from recomendation_system.logging.logger import logging
from recomendation_system.entity.config_entity import (DataIngestionConfig,
    DataTransformationConfig, ModelTrainerConfig, TrainingPipelineConfig)
from recomendation_system.components.data_ingestion import DataIngestion
from recomendation_system.components.data_transformation import DataTransformation
from recomendation_system.components.model_trainer import ModelTrainer

if __name__=='__main__':
    try:
        training_pipeline_config=TrainingPipelineConfig()
        logging.info('initiating data ingestion')
        data_ingestion_config=DataIngestionConfig(training_pipeline_config=training_pipeline_config)
        data_ingestion=DataIngestion(data_ingestion_config=data_ingestion_config)
        dataingestionartifact=data_ingestion.initiate_data_ingestion()
        logging.info('data ingestion completed')
        logging.info('initiating data transformation')
        data_transformation_confing=DataTransformationConfig(data_ingestion_artifact=dataingestionartifact,training_pipeline_config=training_pipeline_config)
        datatransformation=DataTransformation(datatransformationconfig=data_transformation_confing)
        
        datatransformationartifact=datatransformation.initiate_data_transformation()
        logging.info('data transformation completed')
        print('got data for training')
        logging.info('initiating model training')
        modeltrainerconfig=ModelTrainerConfig(data_transformation_artifact=datatransformationartifact)
        modeltrainer=ModelTrainer(modeltrainerconfig=modeltrainerconfig) 
        modeltrainer.initiate_model_training()
        logging.info('model training completed')
        print('model training completed')
    except Exception as e:
        raise RecomendationException(e,sys)