import requests
import csv
import json
import os
import random
import time

headers = {
    "accept": "application/json, text/plain, */*",
    "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
    "origin": "https://movie.douban.com",
    "priority": "u=1, i",
    "referer": "https://movie.douban.com/explore",
    "sec-ch-ua": "\"Chromium\";v=\"128\", \"Not;A=Brand\";v=\"24\", \"Microsoft Edge\";v=\"128\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"Windows\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 Edg/128.0.0.0"
}
cookies = {
    "ll": "\"118320\"",
    "bid": "6JVAQfC7chw",
    "__utma": "30149280.1894338782.1772185201.1772185201.1772185201.1",
    "__utmc": "30149280",
    "__utmz": "30149280.1772185201.1.1.utmcsr=cn.bing.com|utmccn=(referral)|utmcmd=referral|utmcct=/",
    "__utmt": "1",
    "ap_v": "0,6.0",
    "_vwo_uuid_v2": "DD7FF7B4093D5ADE9077EB29E513F9D9D|c6484986dd6cdd39283c44be58f6236a",
    "__utmb": "30149280.2.10.1772185201"
}



def get_tmdb_poster(movie_name):
    url = "https://api.themoviedb.org/3/search/movie"

    params = {
        "api_key": "597a79f396349033f63e0b4bffc0617e",
        "query": movie_name,
        "language": "zh-CN"
    }

    try:
        res = requests.get(url, params=params, timeout=5)
        data = res.json()

        if data.get('results'):
            poster_path = data['results'][0].get('poster_path')
            if poster_path:
                return "https://image.tmdb.org/t/p/w500" + poster_path
    except Exception as e:
        print("TMDB错误:", e)

    return ""

def is_valid_image(url):
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://movie.douban.com/"
    }
    try:
        res = requests.get(url, headers=headers, timeout=3)
        return res.status_code == 200
    except:
        return False

def spider(tags, page):
    url = "https://m.douban.com/rexxar/api/v2/movie/recommend"
    selected_categories = '{{"类型":"{}"}}'.format(tags)
    params = {
        "refresh": "0",
        "start": f"{page}",
        "count": "20",
        "selected_categories": selected_categories,
        "uncollect": "false",
        "score_range": "0,10",
        "tags": f"{tags}"
    }
    response = requests.get(url, headers=headers, cookies=cookies, params=params)
    data = json.loads(response.text)
    feeds = data['items']
    csv_file_path= 'movie.csv' #保存路径
    file_exists = os.path.exists(csv_file_path)


    #图片检测机制
    for feed in feeds:
        img_url = get_tmdb_poster(feed['title'] + " " + str(feed['year']))

        if not img_url:
            print("TMDB无图:", feed['title'])

    with open(csv_file_path, mode='a', encoding='utf-8', newline='') as csvfile:
        fieldnames = ['movie_id', 'title', 'subtitle', 'year', 'rating', 'star_count', 'comment_count', 'comment',
                      'poster', 'user_avatar', 'user_name', 'rank']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        if not file_exists:
            writer.writeheader()

        for feed in feeds:
            img_url = get_tmdb_poster(feed['title'] + " " + str(feed['year']))

            # ❗ 没有海报 → 直接跳过
            if not img_url:
                print("跳过无图:", feed['title'])
                continue

            movie_data = {
                'movie_id': feed['id'],
                'title': feed['title'],
                'subtitle': feed['card_subtitle'],
                'year': feed['year'],
                'rating': feed['rating']['value'],
                'star_count': feed['rating']['star_count'],
                'comment_count': feed['rating']['count'],
                'comment': feed['comment']['comment'],
                'poster': img_url,  # ✅ 每个电影独立
                'user_avatar': feed['comment']['user']['avatar'],
                'user_name': feed['comment']['user']['name'],
                'rank': feed['honor_infos'][0]['rank'] if feed['honor_infos'] else None
            }

            writer.writerow(movie_data)

if __name__ == '__main__':
    tags_list = ['动作','科幻','动画','悬疑','犯罪','惊悚','冒险','音乐','历史','奇幻','恐怖','战争','传记','歌舞','武侠','情色','灾难',
                 '西部','记录片','短片']
    #循环爬取，并且防止被ipgank
    for tags in tags_list:
        for page in range(1, 30):
            page = page * 20
            spider(tags, page)
            time.sleep(random.randint(1, 5))
'''
def is_valid_image(url):
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://movie.douban.com/"
    }
    try:
        res = requests.get(url, headers=headers, timeout=3)
        return res.status_code == 200
    except:
        return False

def spider(tags, page):
    url = "https://m.douban.com/rexxar/api/v2/movie/recommend"
    selected_categories = '{{"类型":"{}"}}'.format(tags)
    params = {
        "refresh": "0",
        "start": f"{page}",
        "count": "20",
        "selected_categories": selected_categories,
        "uncollect": "false",
        "score_range": "0,10",
        "tags": f"{tags}"
    }
    response = requests.get(url, headers=headers, cookies=cookies, params=params)
    data = json.loads(response.text)
    feeds = data['items']
    csv_file_path= 'movie.csv' #保存路径
    file_exists = os.path.exists(csv_file_path)


    #图片检测机制
    with open(csv_file_path, mode='a', encoding='utf-8', newline='') as csvfile:
        fieldnames = ['movie_id','title','subtitle','year','rating','star_count','comment_count','comment',
                      'poster','user_avatar','user_name','rank']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        if not file_exists:
            writer.writeheader()

        for feed in feeds:
            img_url = get_tmdb_poster(feed['title'] + " " + str(feed['year']))

            # 可选：检测图片
            if not is_valid_image(img_url):
                print("坏图:", img_url)
                img_url = ''


    with open(csv_file_path, mode='a', encoding='utf-8',newline='') as csvfile:
        filednames = ['movie_id','title','subtitle','year','rating','star_count','comment_count','comment',
                      'poster','user_avatar','user_name','rank']
        writer = csv.DictWriter(csvfile, fieldnames=filednames)
        if not file_exists:
            writer.writeheader()
        for feed in feeds:
            movie_data = {
                'movie_id': feed['id'],
                'title': feed['title'],
                'subtitle': feed['card_subtitle'],
                'year': feed['year'],
                'rating': feed['rating']['value'],
                'star_count': feed['rating']['star_count'],
                'comment_count': feed['rating']['count'],
                'comment': feed['comment']['comment'],
                #'poster': feed['pic']['large'],
                'poster': img_url,
                'user_avatar': feed['comment']['user']['avatar'],
                'user_name': feed['comment']['user']['name'],
                'rank': feed['honor_infos'][0]['rank'] if feed['honor_infos'] else None
            }
            print(movie_data)
            writer.writerow(movie_data)
'''
if __name__ == '__main__':
    tags_list = ['动作','科幻','动画','悬疑','犯罪','惊悚','冒险','音乐','历史','奇幻','恐怖','战争','传记','歌舞','武侠','情色','灾难',
                 '西部','记录片','短片']
    #循环爬取，并且防止被ipgank
    for tags in tags_list:
        for page in range(1, 30):
            page = page * 20
            spider(tags, page)
            time.sleep(random.randint(1, 5))

