import pandas as pd
from sqlalchemy import create_engine
import os
import sys
from dotenv import load_dotenv
load_dotenv()
SQL_URL=os.getenv('sql_connection_string')
tag_by_users_table=os.getenv('tag_by_users_table')
tag_descriptions_table=os.getenv('tag_descriptions_table')
movie_table=os.getenv('movie_table')
rating_table=os.getenv('rating_table')
tag_scores_table=os.getenv('tag_scores_table')
links_table=os.getenv('links_table')



from recomendation_system.exception.exception import RecomendationException
from recomendation_system.logging.logger import logging

class RecomendationDataStore:
    def __init__(self):
        try:
            print(f'sql string {SQL_URL}') #for testing
        except Exception as e:
            raise RecomendationException(e,sys)
    
    
    
    def export_csv_to_mysql(self,if_exists,

tag_by_users_csv_path,
tag_descriptions_csv_path,
movie_csv_path,
rating_csv_path,
tag_scores_csv_path,
links_csv_path):
    
        
        try:
            df_tag_by_users = pd.read_csv(tag_by_users_csv_path)
            df_tag_descriptions = pd.read_csv(tag_descriptions_csv_path)
            df_movie = pd.read_csv(movie_csv_path)
            df_rating = pd.read_csv(rating_csv_path)
            df_tag_scores = pd.read_csv(tag_scores_csv_path)
            df_links_csv_path = pd.read_csv(links_csv_path)
            print(f"Successfully read")
            if df_tag_by_users.empty  or df_tag_descriptions.empty  or df_movie.empty  or df_rating.empty  or df_tag_scores.empty  or df_links_csv_path.empty:
                print("Warning: The CSV files are empty. No data will be exported.")
                return
        except FileNotFoundError:
            # print(f"Error: CSV file not found at '{csv_file_path}'")
            RecomendationException(e,sys)
            return
        except Exception as e:
            print(f"Error reading CSV file: {e}")
            logging.info(
              "Error reading CSV file: {e}"
            )
            return

    
        

        # 4. Create a SQLAlchemy engine
        try:
            engine = create_engine(SQL_URL, pool_pre_ping=True,  
    pool_recycle=3600 )
            print("SQLAlchemy engine created successfully.")
        except Exception as e:
            print(f"Error creating SQLAlchemy engine. Check your connection details: {e}")
            return

        # 5. Export DataFrame to SQL database
        try:
            df_tag_by_users.to_sql(name=tag_by_users_table, con=engine,
    if_exists=if_exists,
    index=False,
    chunksize=10_000,   
    method="multi",  )
            df_tag_descriptions.to_sql(name=tag_descriptions_table, con=engine, if_exists=if_exists, index=False,  chunksize=10_000,    
    method="multi", )
            df_movie.to_sql(name=movie_table, con=engine, if_exists=if_exists, index=False,  chunksize=10_000,    
    method="multi", )
            df_rating.to_sql(name=rating_table, con=engine, if_exists=if_exists, index=False,  chunksize=10_000,   
    method="multi", )
            df_tag_scores.to_sql(name=tag_scores_table, con=engine, if_exists=if_exists, index=False,  chunksize=10_000,    
    method="multi", )
            df_links_csv_path.to_sql(name=links_table, con=engine, if_exists=if_exists, index=False,  chunksize=10_000,    
    method="multi", )
            print(f"Data successfully exported to MySQL table")
        except Exception as e:
            raise RecomendationException(e,sys)
            # print(f"Error exporting data to SQL table '{table_name}': {e}")
            # # Provide more specific error messages for common issues
            # if "1049 (42000): Unknown database" in str(e):
            #     print("Please ensure the database name is correct and exists on the MySQL server.")
            # elif "2003 (HY000): Can't connect to MySQL server" in str(e):
            #     print("Please ensure MySQL server is running and accessible at the specified host and port.")
            # elif "1045 (28000): Access denied for user" in str(e):
            #     print("Please check your MySQL username and password.")
            # elif "1146 (42S02): Table" in str(e) and if_exists == 'append':
            #     print(f"Table '{table_name}' does not exist. Consider using if_exists='replace' or creating the table manually first.")


if __name__ == "__main__":
   

    IF_EXISTS_OPTION = 'replace'
    tag_by_users_csv_path='data/movielens-20m-dataset/tag.csv'
    tag_descriptions_csv_path='data/movielens-20m-dataset/genome_tags.csv'
    movie_csv_path='data/movielens-20m-dataset/movie.csv'
    rating_csv_path='data/movielens-20m-dataset/rating.csv'
    tag_scores_csv_path='data/movielens-20m-dataset/genome_scores.csv'
    links_csv_path='data/movielens-20m-dataset/link.csv'
    obj= RecomendationDataStore()
    
    
    

    obj.export_csv_to_mysql(
        if_exists=IF_EXISTS_OPTION,
        tag_by_users_csv_path=tag_by_users_csv_path,
        tag_descriptions_csv_path=tag_descriptions_csv_path,
        movie_csv_path=movie_csv_path,
        rating_csv_path=rating_csv_path,
        tag_scores_csv_path=tag_scores_csv_path,
        links_csv_path=links_csv_path
        
    )

    print("\n--- Export process finished ---")
    