import pandas as pd
from dask.dataframe.methods import values
from flask import Flask, render_template, request, jsonify, session, Response, redirect
from sympy.physics.units import years

import until
import requests
import random
import time
app = Flask(__name__)
app.secret_key = 'my'



@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        sql = "select *  from userinfo where username = '%s' and password = '%s'" % (username, password)
        result  = until.query(sql)  #查询信息
        print(result)
        if result:
            session['uid'] = result[0][0] #存储用户id
            return jsonify({'code': 200, 'msg':'登录成功喵'})
        else:
            return jsonify({'code': 500, 'msg':'登录失败喵,您的用户名或密码可能有点错误喵'})
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        sex = request.form.get('sex')
        age = request.form.get('age')
        pwd = request.form.get('pwd')
        pwd2 = request.form.get('pwd2')
        avatar = 'static/images/default.jpg'
        if pwd != pwd2:
            return jsonify({'code': 501, 'msg': '您的两次密码不一致'})
        sql = f"select username from userinfo where username = '{name}'"
        result = until.query(sql)
        if result:
            return jsonify({'code': 502, 'msg': '用户名已存在'})
        sql = f"insert into userinfo(username,password, sex,age,avatar) values ('{name}','{pwd}','{sex}','{age}','{avatar}')"
        until.insert(sql)
        return jsonify({'code': 200, 'msg': '注册成功'})
    return render_template('register.html')

@app.route('/img_proxy')
def img_proxy():
    url = request.args.get('url')

    if not url:
        return "No URL", 400

    # 多UA轮换（防封🔥）
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/17 Safari/605.1.15",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 Mobile Safari/604.1",
    ]

    headers = {
        "User-Agent": random.choice(user_agents),
        "Referer": "https://movie.douban.com/",
        "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
        "Connection": "keep-alive",
    }

    # 🔁 重试机制（关键）
    for i in range(3):   # 最多重试3次
        try:
            res = requests.get(url, headers=headers, timeout=5)

            if res.status_code == 200:
                return Response(
                    res.content,
                    content_type=res.headers.get('Content-Type', 'image/jpeg')
                )

        except Exception as e:
            print(f"图片加载失败，第{i+1}次重试:", e)

        time.sleep(0.5)  # 防止请求过快被封

    # 最终失败 → 返回默认图片
    try:
        with open('static/img/default.jpg', 'rb') as f:
            return Response(f.read(), content_type='image/jpeg')
    except:
        return "Image load failed", 500
@app.route('/index')
def index():
    df = pd.read_csv('data/clean.csv')
    total_movies = df.shape[0]
    df['主演'] = df['主演'].str.replace(r'\s+', ' ', regex=True).str.strip()
    df = df[df['主演'].notna()]
    actors_series = df['主演'].str.split(' ').explode()
    most_frequent_actors = actors_series.value_counts().idxmax()
    most_frequent_country = df['发布地区'].value_counts().idxmax()
    most_frequent_genre = df['电影类型'].value_counts().idxmax()
    all_movies = until.query("select id,title,image,score from movie_data")
    random_movies = all_movies[:8]
    return render_template('index.html',
                           total_movies=total_movies,
                           most_frequent_actors=most_frequent_actors,
                           most_frequent_country=most_frequent_country,
                           most_frequent_genre=most_frequent_genre,
                           random_movies=random_movies
                           )

@app.route('/data_list')
def data_list():
    search = request.args.get('search','')
    page = int(request.args.get('page',1))
    itemsPerPage = 8

    sql = """
    select m.* from movie_data m
    inner join(
        select min(id)  as min_id
        from movie_data
        group by title
    )as unique_movies on m.id = unique_movies.min_id
    """

    if search:
        sql += f" where title like '%{search}%'"   #筛选条件
    sql += " order by m.title asc"
    totalItemsSql = "select count(distinct title) from movie_data"#统计不同电影名称数量
    if search:
        totalItemsSql += f" where title like '%{search}%'"
    totalItems = until.query(totalItemsSql)[0][0]
    offset = (page - 1) * itemsPerPage   #分页逻辑
    sql +=f" limit {itemsPerPage} offset {offset}"
    result = until.query(sql)
    totalPages = (totalItems + itemsPerPage - 1)  // itemsPerPage#计算总页数
    prev_page = page - 1 if page > 1 else 1
    next_page = page + 1 if page < totalPages else totalPages

    return render_template('data_list.html',
                           result=result,
                           current_page=page,
                           total_pages=totalPages,
                           prev_page=prev_page,
                           next_page=next_page,
                           search=search)

'''
@app.route('/detail')
def detail():
    user_id = session.get('uid')
    movie_id = request.args.get('movie_id')
    data = []
    data2 = []
    sql = 'select * from movie_data where movie_id = '+ movie_id+' '
    res = until.query(sql)[0]
    data.append(res)
    sql1 = 'select * from comments where movie_id = '+ movie_id+' '
    res1 = until.query(sql1)[0]
    for i in res1:
        data1 = []
        sql = 'select * from userinfo where id = ' + str(i[1]) + ' '
        username = until.query(sql)[0][1]
        text = i[3]
        data1.append(username)
        data1.append(text)
        data2.append(data1)
    data.append(data2)
    sql = 'select * from user_movie where user_id = %s and movie_id = %s' % (user_id, movie_id)
    res = until.query(sql)
    if res:
        data.append("true")
    else:
        data.append("false")
    return render_template('detail.html', data=data)
@app.route('/collect_movie',methods=['POST'])
def collect_movie():
    user_id = session.get('uid')
    data = request.get_json()
    movie_id = data.get('movie_id')
    print(user_id, movie_id)
    sql = 'select * from user_movie where user_id= %s and movie_id = %s' % (user_id, movie_id)
    res = until.query(sql)
    if res:
        sql = 'delete from user_movie user_id = %s and movie_id = %s' % (user_id, movie_id)
        until.insert(sql)
        return jsonify({'status': 'false'})
    else:
        sql = 'insert into user_movie(user_id, movie_id) values(%s, %s)' % (user_id, movie_id)
        until.insert(sql)
        return jsonify({'status': 'true'})

@app.route('/comment_movie',methods=['POST'])
def comment_movie():
    data = request.get_json()
    sql = 'insert into comments(user_id, movie_id, text) values(%s, %s, %s)' % data(data['user_id'], data['movie_id'], data['commentText'])
    until.insert(sql)
    return "true"
'''

@app.route('/detail')
def detail():
    user_id = session.get('uid')
    movie_id = request.args.get('id')

    if not movie_id:
        return "参数错误", 400

    # 查询电影
    sql = f"select * from movie_data where movie_id = '{movie_id}'"
    result = until.query(sql)
    if not result:
        return "电影不存在", 404

    data = []
    res = result[0]
    data.append(res)

    # 查询评论
    sql1 = f"select * from comments where movie_id = '{movie_id}'"
    res1 = until.query(sql1)

    data2 = []
    if res1:
        for i in res1:
            sql_user = f"select * from userinfo where id = {i[1]}"
            username = until.query(sql_user)[0][1]
            text = i[3]
            data2.append([username, text])

    data.append(data2)

    # 是否收藏
    sql = f"select * from user_movie where user_id = {user_id} and movie_id = '{movie_id}'"
    res = until.query(sql)

    data.append("true" if res else "false")

    return render_template('detail.html', data=data)

'''
@app.route('/collect_movie',methods=['POST'])
def collect_movie():
    user_id = session.get('uid')
    data = request.get_json()
    movie_id = data.get('movie_id')

    print(user_id, movie_id)

    sql = "select * from user_movie where user_id= %s and movie_id = '%s'" % (user_id, movie_id)
    res = until.query(sql)

    if res:
        sql = "delete from user_movie where user_id = %s and movie_id = '%s'" % (user_id, movie_id)
        until.insert(sql)
        return jsonify({'status': 'false'})
    else:
        sql = "insert into user_movie(user_id, movie_id) values(%s, '%s')" % (user_id, movie_id)
        until.insert(sql)
        return jsonify({'status': 'true'})
'''

@app.route('/collect_movie', methods=['POST'])
def collect_movie():
    user_id = session.get('uid')
    data = request.get_json()
    movie_id = data.get('movie_id')

    if not user_id or not movie_id:
        return jsonify({'status': 'error', 'msg': '参数错误'})

    # 是否已收藏
    sql = "select * from user_movie where user_id = %s and movie_id = %s" % (user_id, movie_id)
    res = until.query(sql)

    if res:
        # 取消收藏
        sql = "delete from user_movie where user_id = %s and movie_id = %s" % (user_id, movie_id)
        until.insert(sql)
        return jsonify({'status': 'removed'})   # ⭐ 改这里
    else:
        # 添加收藏
        sql = "insert into user_movie(user_id, movie_id) values(%s, %s)" % (user_id, movie_id)
        until.insert(sql)
        return jsonify({'status': 'added'})

@app.route('/comment_movie', methods=['POST'])
def comment_movie():
    data = request.get_json()

    sql = 'insert into comments(user_id, movie_id, text) values("%s", "%s", "%s")' % (
            data['user_id'],
            data['movie_id'],
            data['commentText']
    )

    until.insert(sql)
    return jsonify({'status': 'true'})

'''
@app.route('/collect_list',methods=['GET','POST'])
def collect_list():
    uid = session.get('uid')
    sql = f"select * from user_movie where user_id = {uid}"
    res = until.query(sql)
    data = []
    for i in res:
        sql = f"select id, title, image from movie_data where movie_id = {i[2]}"
        res1 = until.query(sql)
        if res1:
            data.append(res1[0])
    print(data)
    return render_template('collect_list.html',data=data)
'''
@app.route('/collect_list')
def collect_list():
    uid = session.get('uid')

    if not uid:
        return redirect('/')

    # 查收藏表
    sql = "select movie_id from user_movie where user_id = %s" % uid
    res = until.query(sql)

    data = []

    for row in res:
        movie_id = row[0]

        # ⚠️ 统一用 movie_id 查
        sql2 = "select movie_id, title, image from movie_data where movie_id = %s" % movie_id
        movie = until.query(sql2)

        if movie:
            data.append(movie[0])

    print("收藏数据：", data)

    return render_template('collect_list.html', data=data)

@app.route('/ksh1')
def ksh1():
    sql = 'select * from part1'
    result = until.query(sql)
    name_list = [i[0] for i in result]
    value_list = [i[1] for i in result]
    return render_template('ksh1.html',**locals())

@app.route('/ksh2')
def ksh2():
    sql = 'select * from part2 limit 10'
    result = until.query(sql)
    name_list = [i[0] for i in result]
    value_list = [i[1] for i in result]
    data_list= []
    for i in result:
        data_list.append({"value":i[1],"name":i[0]})
    return render_template('ksh2.html',**locals())

'''
@app.route('/ksh3')
def ksh3():
    sql = 'select movie_type,count from part3'
    result = until.query(sql)
    data_list= []
    for i in result:
        data_list.append({'name':i[0],'value':i[1]})
    return render_template('ksh3.html',**locals())

@app.route('/ksh4')
def ksh4():
    sql = 'select rating,avg_comments from part4'
    result = until.query(sql)
    data_list=[]
    for i in result:
        data_list.append([i[0],i[1]])
    return render_template('ksh4.html',**locals())

@app.route('/ksh5')
def ksh5():
    sql = 'select * from part5'
    result = until.query(sql)
    years = [i[0] for i in result]
    movies = [i[1] for i in result]
    scores = [i[2] for i in result]
    return render_template('ksh5.html',**locals())

@app.route('/ksh6')
def ksh6():
    sql = 'select * from part6'
    result = until.query(sql)
    name_list = [i[0] for i in result]
    value_list = [i[1] for i in result]
    name_list.reverse()
    value_list.reverse()
    return render_template('ksh6.html',**locals())
'''

@app.route('/ksh3')
def ksh3():
    sql = 'select movie_type,count from part3'
    result = until.query(sql)

    # ECharts 饼图
    data_list = [{'name': i[0], 'value': i[1]} for i in result]
    name_list = [i[0] for i in result]
    value_list = [i[1] for i in result]

    return render_template('ksh3.html', **locals())


@app.route('/ksh4')
def ksh4():
    sql = 'select rating, avg_comments from part4'
    result = until.query(sql)

    # 转成 Python 列表，保证可序列化
    x_list = [i[0] for i in result]  # rating
    y_list = [i[1] for i in result]  # avg_comments
    data_list = [[i[0], i[1]] for i in result]  # 用于散点图

    return render_template('ksh4.html', x_list=x_list, y_list=y_list, data_list=data_list)


@app.route('/ksh5')
def ksh5():
    sql = 'select * from part5'
    result = until.query(sql)

    years = [i[0] for i in result]    # 年份
    movies = [i[1] for i in result]   # 电影名称
    scores = [i[2] for i in result]   # 每年最高评分

    return render_template('ksh5.html',
                           years=years,
                           movies=movies,
                           scores=scores)


@app.route('/ksh6')
def ksh6():
    sql = 'select * from part6'
    result = until.query(sql)

    # 按出演次数排序（value_list），降序
    result_sorted = sorted(result, key=lambda x: x[1], reverse=True)

    name_list = [i[0] for i in result_sorted]
    value_list = [i[1] for i in result_sorted]

    return render_template('ksh6.html', name_list=name_list, value_list=value_list)

    # 倒序
    name_list.reverse()
    value_list.reverse()
    return render_template('ksh6.html', **locals())

if __name__ == '__main__':
    app.run()
