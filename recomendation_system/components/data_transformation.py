import os
import sys
import pandas as pd
from recomendation_system.entity.config_entity import DataTransformationConfig
from sqlalchemy import create_engine
from sklearn.preprocessing import StandardScaler
from recomendation_system.entity.artifact import DataTransformationArtifact
from recomendation_system.exception.exception import RecomendationException
from recomendation_system.utils.utils import save_object
class DataTransformation:
    def __init__(self, datatransformationconfig:DataTransformationConfig):
        self.datatransformationconfig = datatransformationconfig
    
    
    def add_rating_feature(self, df_movie,df_ratings):
        avg_rating = (
        df_ratings.groupby('movieId', as_index=False)['rating']
                .mean()
                .rename(columns={'rating': 'rating'})
             )


        df_movie = df_movie.merge(avg_rating, on='movieId', how='left')

        df_movie['rating'] = df_movie['rating'].round(2)
        return df_movie
        
    def genre_separation(self, df_movie):
        all_genres = set()
       
        df_movie['genres']=df_movie['genres'].str.split('|',regex=False).apply(lambda x: [x_.strip() for x_ in x])
        for genre_list in df_movie['genres']:
            
            all_genres.update(genre_list)
        
        all_genres.remove('(no genres listed)')
        for genre in all_genres:
            df_movie[genre]=df_movie['genres'].apply(lambda x: 1 if genre in x else 0)
        return df_movie
    
    def separating_title_year(self, df_movie):
        titles = df_movie['title'].astype(str)
        df_movie['year'] = pd.to_numeric(
            titles.str.extract(r'.*\((\d{4})\)\s*$')[0],
            errors='coerce'
        )
        df_movie['movie_name'] = df_movie['title'].str.replace(r'\s\(\d{4}\)', '', regex=True)
        return df_movie
        

        
    def remove_unnesessary_features_and_sorting(self, df_movie):
        df_movie.drop(['title','genres'],axis=1,inplace=True)
      
        cols = list(df_movie.columns)
        cols.remove('year')
        cols.remove('movie_name')
        cols.remove('movieId')
        cols.insert(0, 'movieId')  
        cols.insert(1, 'movie_name')  
        cols.insert(2, 'year')  
        df_movie = df_movie[cols]
        return df_movie
        
    def remove_null(self,df_movie):
        df_movie=df_movie.dropna()
        return df_movie
    def pushing_cleaned_data_to_sql(self,df_movie):
        movie_clean_table=os.getenv('movie_clean_table')
        engine = create_engine(self.datatransformationconfig.sql_url, pool_pre_ping=True, pool_recycle=3600)
            
        df_movie.to_sql(name=movie_clean_table, con=engine,
            if_exists='replace',
            index=False,
            chunksize=10_000,   
            method="multi",  )
        
    def scaling(self, df_movie):
        scaler = StandardScaler()
        df_movie['year']=scaler.fit_transform(df_movie[['year']])
        df_movie['rating']=scaler.fit_transform(df_movie[['rating']])
        save_object( "final_model/preprocessor.pkl", scaler,)
        return df_movie
    def get_training_data(self,df_movie):
        X = df_movie[['year','rating', 'Drama', 'Comedy', 'Horror', 'Animation',
       'Children', 'War', 'IMAX', 'Romance', 'Film-Noir', 'Musical', 'Fantasy',
       'Adventure', 'Crime', 'Action', 'Thriller', 'Western', 'Mystery',
       'Documentary', 'Sci-Fi']].values
        return X
    
    
    def initiate_data_transformation(self):
        try:
            df_movie=self.datatransformationconfig.df_movies
            df_rating=self.datatransformationconfig.df_rating
            
            df_movie=self.add_rating_feature(df_movie=df_movie,df_ratings=df_rating)
            df_movie=self.genre_separation(df_movie)
            df_movie=self.separating_title_year(df_movie)
            df_movie=self.remove_unnesessary_features_and_sorting(df_movie)
            df_movie=self.remove_null(df_movie)
            self.pushing_cleaned_data_to_sql(df_movie)
            df_movie=self.scaling(df_movie)
            X=self.get_training_data(df_movie)
            
            datatransformationartifact=DataTransformationArtifact(df_movie,X)
            return datatransformationartifact
        except Exception as e:
            raise RecomendationException(e,sys)
        
        
        
