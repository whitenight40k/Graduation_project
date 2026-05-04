import pandas as pd

from sqlalchemy import create_engine
from config import Config
engine = create_engine(f'mysql+pymysql://{Config.User}:{Config.Password}@{Config.Host}:{Config.Port}/{Config.Database}')

df = pd.read_csv('clean.csv')
df = df.fillna('')
df['年份'] = df['年份'].astype(int)

#按照不同年份统计电影数量
def part1():
    result = df.groupby('年份')['电影id'].count().reset_index()
    result.columns = ['year','movie_count']
    print(result)
    result.to_sql('part1',engine, if_exists='replace',index=False)
#按照地区统计平均评分
def part2():
    result = df.groupby('发布地区')['评分'].mean().round(2).reset_index()
    result.columns = ['region','avg_rating']
    result =result.sort_values(by='avg_rating',ascending=False )
    print(result)
    result.to_sql('part2', engine, if_exists='replace', index=False)

#按照不同电影类型统计电影分布情况
def part3():
    result = df['电影类型'].value_counts().reset_index()
    result.columns = ['movie_type','count']
    print(result)
    result.to_sql('part3', engine, if_exists='replace', index=False)

#评分与评论数的关系
def part4():
    result = df.groupby('评分')['评论数'].mean().round(0).reset_index()
    result.columns = ['rating','avg_comments']
    print(result)
    result.to_sql('part4', engine, if_exists='replace', index=False)

#不同年份评分最高的电影
def part5():
    idx = df.groupby('年份')['评分'].idxmax()
    result = df.loc[idx,['年份','标题','评分']]
    result.columns = ['year','title','rating']
    print(result)
    result.to_sql('part5', engine, if_exists='replace', index=False)

def part6():
    actors = (
        df['主演'].str.split(r'\s+',expand=True)
        .stack()
        .str.strip()
        .replace('',pd.NA)
        .dropna()
    )
    result = actors.value_counts().head(10).reset_index()
    result.columns = ['actor','count']
    print(result)
    result.to_sql('part6', engine, if_exists='replace', index=False)
if __name__ == '__main__':
    part1()
    part2()
    part3()
    part4()
    part5()
    part6()



