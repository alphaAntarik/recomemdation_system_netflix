from setuptools import find_packages,setup
from typing import  List  


def get_requirements()->List[str]:
 
    requirement_lst:List[str]=[]
    try:
        with open('requirements.txt','r') as file:
            #read lines from the file
            lines=file.readlines()
            #process each line
            for line in lines:
                requirement=line.strip()  #removes empty spaces if any
                #ignore emptylines and -e .
                if requirement and requirement!='-e .':
                    requirement_lst.append(requirement)
            return requirement_lst
    except FileNotFoundError:
        print("requirements.txt file not found!")
        
        



setup(
    name='Recomendation system netflix',
    version='0.0.1',
    author='Antarik',
    packages=find_packages(),
    install_requires=get_requirements(),
    description='A recommendation system using Netflix Prize data.',
    python_requires='>=3.8'
    
)