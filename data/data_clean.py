'''import pandas as pd

df = pd.read_csv('movie.csv',names=['电影id','标题','副标题','年份','评分','星级人数','评论数','评论','海报','用户头像','用户名','排名'],skiprows=1)
#副标题处理
subtitle_split = df['副标题'].str.split('/',expand=True)
#副标题分割
n_columns = subtitle_split.shape[1]

if n_columns == 5:
    subtitle_split[3] = subtitle_split[3] + '/' + subtitle_split[4]
    subtitle_split = subtitle_split.drop(columns=[4])
elif n_columns >5:
    subtitle_split[3] = subtitle_split.iloc[:, 4:].apply(lambda row: '/'.join(row.dropna()), axis=1)    #第五列后数据合并
    subtitle_split = subtitle_split.iloc[:, :4]
# 分割列重新统合命名
subtitle_split.columns = ['发布年份','发布地区','电影类型','主演']

df = pd.concat([df,subtitle_split], axis=1)
#删除原来的副标题和斜杠
df.drop(columns=['副标题'], inplace=True)
df['主演'] = df['主演'].replace('/','',regex=True)
df['发布地区'] = df['发布地区'].str.split(' ').str[0]
df['电影类型'] = df['电影类型'].str.split(' ').str[0]
df['排名'] = df['排名'].fillna(0)

df.to_csv('clean.csv')'''

#以上为有bug旧版本
import pandas as pd

# 读取原始数据
df = pd.read_csv('movie.csv', names=['电影id','标题','副标题','年份','评分','星级人数','评论数','评论','海报','用户头像','用户名','排名'], skiprows=1)

# 1. 分割副标题
subtitle_split = df['副标题'].str.split('/', expand=True)

# 2.统一处理列数
# 我们先确保它至少有4列，不足的补None
for i in range(subtitle_split.shape[1], 4):
    subtitle_split[i] = None

# 如果列数超过4列，将多余的合并到最后一列（主演）
if subtitle_split.shape[1] > 4:
    #将第4列及其后的内容合并
    subtitle_split[3] = subtitle_split.iloc[:, 3:].apply(lambda row: '/'.join(row.dropna().astype(str)), axis=1)
    # 只保留前4列
    subtitle_split = subtitle_split.iloc[:, :4]

# 3.重新命名列
subtitle_split.columns = ['发布年份','发布地区','电影类型','主演']

# --- 关键：清洗每一列两端的空格 ---
for col in subtitle_split.columns:
    subtitle_split[col] = subtitle_split[col].astype(str).str.strip()

# 4. 合并到主表
df = pd.concat([df, subtitle_split], axis=1)

# 5. 删除原副标题
df.drop(columns=['副标题'], inplace=True)

# 6. 细化处理（防止 split 产生空值）
df['主演'] = df['主演'].replace('/', '', regex=True)
# 这里先 strip 再取值，防止因为前面的空格导致 split 拿到空内容
df['发布地区'] = df['发布地区'].str.split(' ').str[0]
df['电影类型'] = df['电影类型'].str.split(' ').str[0]

# 7.处理可能产生的'None'字符串（astype(str)产生的副作用）
df['发布地区'] = df['发布地区'].replace('None', '')
df['电影类型'] = df['电影类型'].replace('None', '')
df['排名'] = df['排名'].fillna(0)

# 8.保存
# 建议加上index=False，否则csv会多出一列序号
df.to_csv('clean.csv', index=False, encoding='utf-8-sig')

print("清洗完成，请重新查看 clean.csv")