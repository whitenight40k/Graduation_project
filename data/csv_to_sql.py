import pymysql
import pandas as pd

conn = pymysql.connect(host='localhost',user='root',passwd='711524',db='movie_rec_001',charset='utf8mb4',port=3306)
cursor = conn.cursor()

df = pd.read_csv('clean.csv')
df = df.fillna('')
sql = 'insert into movie_data(movie_id,title,pub_date,score,image,actors,regions,movie_type,comment_num,comment) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'

for index, row in df.iterrows():
    cursor.execute(sql,(row['电影id'],row['标题'],row['年份'],row['评分'],row['海报'],row['主演'],row['发布地区'],row['电影类型'],row['评论数'],row['评论']))

conn.commit()

cursor.close()
conn.close()