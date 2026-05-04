import pymysql
from config import Config


def coon():
    con = pymysql.connect(host='localhost', port=3306, user='root', password='711524', db='movie_rec_001')
    cur = con.cursor()
    return con, cur

def close():
    con, cur = coon()       #关闭数据库
    cur.close()
    con.close()

def query(sql):
    con, cur = coon()       #查询数据库
    cur.execute(sql)
    res = cur.fetchall()
    close()
    return res

def insert(sql):
    con, cur = coon()       #删除，修改
    cur.execute(sql)
    con.commit()
    close()