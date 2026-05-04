import pandas as pd
import numpy as np
import re
import pymysql
from intake import recommend
from param import output
from sqlalchemy import create_engine, text
import tensorflow as tf
from tensorflow.keras.layers import (
    Input, Embedding, Flatten, Dense, Concatenate, Reshape,
    Conv2D, MaxPooling2D, GlobalAveragePooling1D
)
from tensorflow.keras.models import Model
from sklearn.preprocessing import MinMaxScaler
import pickle
from config import Config
#混合推荐算法
class HybridRecommender:
    def __init__(self, db_config, embed_dim=32, max_genres=5, title_length=15):
        # ===== 校验数据库配置 =====
        self._validate_db_config(db_config)
        self.db_config = db_config.copy()
        self.db_config.setdefault('port', 3306)
        self.db_config.setdefault('charset', 'utf8mb4')

        # ===== 基本参数 =====
        self.embed_dim = embed_dim
        self.max_genres = max_genres
        self.title_length = title_length

        # ===== 连接与模型 =====
        self.engine = None
        self.conn = None
        self.model = None
        self.genres2int = None
        self.title2int = None
        self.scaler = MinMaxScaler()

    def _validate_db_config(self, db_config):
        required_keys = ['host', 'user', 'password', 'database']
        for key in required_keys:
            if key not in db_config:
                raise ValueError(f"数据库配置缺少参数: {key}")

    # ====================== 数据库操作 ======================
    def _ensure_connection(self):
        if self.conn is None or not self.conn.open:
            if not self.connect_db():
                raise ConnectionError("无法正确进行数据库连接")

    def close_db(self):
        try:
            if hasattr(self, 'conn') and self.conn is not None and self.conn.open:
                self.conn.close()
                self.conn = None
        except Exception as e:
            print(f"关闭数据库连接失败，出现错误：{str(e)}")

    def connect_db(self):
        try:
            self.close_db()
            self.conn = pymysql.connect(
                host=self.db_config['host'],
                user=self.db_config['user'],
                password=self.db_config['password'],
                database=self.db_config['database'],
                port=self.db_config['port'],
                charset=self.db_config['charset'],
                cursorclass=pymysql.cursors.DictCursor
            )
            self.engine = create_engine(
                f"mysql+pymysql://{self.db_config['user']}:{self.db_config['password']}@"
                f"{self.db_config['host']}:{self.db_config['port']}/{self.db_config['database']}?charset=utf8mb4"
            )
            with self.engine.connect() as test_conn:
                test_conn.execute(text("select 1"))
            print("数据库连接成功")
            return True
        except Exception as e:
            print(f"数据库连接失败: {str(e)}")
            self.close_db()
            return False

    def fetch_data(self):
        self._ensure_connection()
        try:
            movies = pd.read_sql("select * from movie_data", self.engine)
            behaviors = pd.read_sql(
                """
                (select user_id, movie_id, 1 as behavior from user_movie)
                union all
                (select user_id, movie_id, 2 as behavior from comments)
                order by user_id
                """, self.engine
            )
            return movies, behaviors
        except Exception as e:
            print(f"获取数据失败：{str(e)}")
            raise

    # ====================== 数据预处理 ======================
    def _process_genres(self, movie_df):
        genres_set = set()
        for genres in movie_df['movie_type'].str.split(' '):
            if isinstance(genres, list):
                genres_set.update(genres)
        genres_set.add('<PAD>')
        return {val: ii for ii, val in enumerate(genres_set)}

    def _map_genres(self, genres):
        return [self.genres2int[g] for g in genres.split(' ')[:self.max_genres]] + \
               [self.genres2int['<PAD>']] * (self.max_genres - len(genres.split(' ')))

    def _process_titles(self, movies_df):
        title_set = set()
        pattern = re.compile(r'[\w]+')
        for title in movies_df['title']:
            title_set.update(pattern.findall(title.lower()))
        title_set.add('<PAD>')
        return {word: ii for ii, word in enumerate(title_set)}

    def _map_titles(self, title):
        pattern = re.compile(r'[\w]+')
        return [self.title2int.get(word.lower(), self.title2int['<PAD>'])
                for word in pattern.findall(title)[:self.title_length]] + \
               [self.title2int['<PAD>']] * (self.title_length - len(pattern.findall(title)))

    def preprocess_data(self, movies_df):
        self.genres2int = self._process_genres(movies_df)
        self.title2int = self._process_titles(movies_df)

        # ===== padding =====
        def pad_list(lst, max_len, pad_value):
            return lst + [pad_value] * (max_len - len(lst))

        movies_df['genres_map'] = movies_df['movie_type'].apply(self._map_genres).apply(lambda x: pad_list(x, self.max_genres, self.genres2int['<PAD>']))
        movies_df['title_map'] = movies_df['title'].apply(self._map_titles).apply(lambda x: pad_list(x, self.title_length, self.title2int['<PAD>']))
        movies_df['movie_id'] = movies_df['id'].astype(str)
        return movies_df

    # ====================== 嵌入层 ======================
    def _embed_movie_id(self, movie_id, movie_id_max):
        movie_id_embed = Embedding(movie_id_max, self.embed_dim)(movie_id)
        return Dense(self.embed_dim, activation="relu")(Flatten()(movie_id_embed))

    def _embed_genres(self, movie_genres):
        genres_embed = Embedding(len(self.genres2int), self.embed_dim)(movie_genres)
        return GlobalAveragePooling1D()(Dense(self.embed_dim, activation="relu")(genres_embed))

    def _embed_title(self, movie_title):
        title_embed = Embedding(len(self.title2int), self.embed_dim)(movie_title)
        title_reshape = Reshape((self.title_length, self.embed_dim, 1))(title_embed)
        convs = [
            MaxPooling2D((self.title_length - f + 1, 1))(
                Conv2D(64, (f, self.embed_dim), activation="relu")(title_reshape)
            ) for f in [2,3,4]
        ]
        title_conv = Concatenate(axis=3)(convs)
        return Dense(self.embed_dim, activation="relu")(Flatten()(title_conv))

    # ====================== 模型构建 ======================
    def build_model(self, movies_df):
        movie_id_max = len(movies_df)
        user_id = Input(shape=(1,), name='user_id')
        movie_id = Input(shape=(1,), name='movie_id')
        movie_genres = Input(shape=(self.max_genres,), name='movie_genres')
        movie_title = Input(shape=(self.title_length,), name='movie_title')

        movie_id_fc = self._embed_movie_id(movie_id, movie_id_max)
        genres_pool = self._embed_genres(movie_genres)
        title_fc = self._embed_title(movie_title)

        movie_features = Concatenate(axis=1)([movie_id_fc, genres_pool, title_fc])
        movie_features = Dense(128, activation="relu")(movie_features)

        user_embed = Embedding(10000, 128)(user_id)
        user_flatten = Flatten()(user_embed)

        output = Dense(1, activation="sigmoid")(Concatenate()([user_flatten, movie_features]))

        self.model = Model(inputs=[user_id, movie_id, movie_genres, movie_title], outputs=output)
        self.model.compile(optimizer="adam", loss="mse")

    # ====================== 训练 ======================
    def train(self, movies_df, behaviors_df, batch_size=256, epochs=5):
        # ===== 统一类型 =====
        behaviors_df['movie_id'] = behaviors_df['movie_id'].astype(str)
        behaviors_df['user_id'] = behaviors_df['user_id'].astype(int)
        movies_df['movie_id'] = movies_df['movie_id'].astype(str)

        # ===== 过滤 behaviors =====
        valid_ids = set(movies_df['movie_id'])
        behaviors_df = behaviors_df[behaviors_df['movie_id'].isin(valid_ids)]
        if behaviors_df.empty:
            raise ValueError("训练数据为空，请检查 behaviors 与 movies_df 的 movie_id 对应关系")

        # ===== 构建 ratings =====
        movie_data = movies_df.set_index('movie_id')
        ratings = behaviors_df.groupby(['user_id','movie_id']).size().reset_index(name='score')
        ratings['score'] = self.scaler.fit_transform(ratings[['score']])

        # ===== 模型输入 =====
        X = {
            'user_id': ratings['user_id'].values,
            'movie_id': ratings['movie_id'].map(lambda x: movie_data.index.get_loc(x)).values,
            'movie_genres': np.stack([movie_data.loc[m]['genres_map'] for m in ratings['movie_id']]),
            'movie_title': np.stack([movie_data.loc[m]['title_map'] for m in ratings['movie_id']])
        }
        y = ratings['score'].values

        # ===== 判断 validation_split =====
        if len(y) < 2:
            return self.model.fit(X, y, batch_size=batch_size, epochs=epochs)
        else:
            return self.model.fit(X, y, batch_size=batch_size, epochs=epochs, validation_split=0.2)

    # ====================== 单用户推荐 ======================
    def genrate_recommendations(self, user_id, movies_df, top_n=5):
        movie_ids = movies_df['movie_id'].values
        genres = np.array(movies_df['genres_map'].tolist())
        titles = np.array(movies_df['title_map'].tolist())
        X = {
            'user_id': np.full((len(movie_ids),), user_id),
            'movie_id': np.arange(len(movie_ids)),
            'movie_genres': genres,
            'movie_title': titles
        }
        predictions = self.model.predict(X, verbose=0).flatten()
        top_indices = predictions.argsort()[-top_n:][::-1]
        return [(movie_ids[i], predictions[i]) for i in top_indices]

    # ====================== 全用户推荐 ======================
    def genrate_recommendations_for_all_users(self, top_n=5, batch_size=1000):
        self._ensure_connection()
        users = pd.read_sql("select distinct user_id from user_movie union select distinct user_id from comments", self.engine)
        movies_df, behaviors_df = self.fetch_data()
        movies_df = self.preprocess_data(movies_df)

        with self.engine.connect() as conn:
            conn.execute(text("truncate table rec"))
            conn.commit()

        for i in range(0, len(users), batch_size):
            batch_users = users.iloc[i:i+batch_size]
            recommendations = []
            for _, row in batch_users.iterrows():
                uid = row['user_id']
                try:
                    recs = self.genrate_recommendations(uid, movies_df, top_n)
                    recommendations.extend(
                        [{'user_id': int(uid), 'movie_id': int(mid), 'rating': float(score)} for mid, score in recs]
                    )
                except Exception as e:
                    print(f"为用户{uid}生成推荐失败: {e}")

            if recommendations:
                self._save_recommendations(recommendations)
        print("推荐生成完毕")

    def _save_recommendations(self, recommendations):
        try:
            with self.engine.connect() as conn:
                conn.execute(
                    text("insert into rec(user_id, movie_id, rating) values (:user_id, :movie_id, :rating)"),
                    [{'user_id': r['user_id'], 'movie_id': r['movie_id'], 'rating': r['rating']} for r in recommendations]
                )
                conn.commit()
            print(f"成功保存{len(recommendations)}条推荐记录")
        except Exception as e:
            print(f"保存推荐结果失败：{e}")
            raise

if __name__ == "__main__":
    DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '711524',
    'database': 'movie_rec_001',
    'port': 3306,
    }
    recommender = HybridRecommender(db_config=DB_CONFIG)

    recommender.connect_db()

    movies, behaviors = recommender.fetch_data()

    processed_movies = recommender.preprocess_data(movies)
    #模型训练
    recommender.build_model(processed_movies)
    recommender.train(processed_movies, behaviors, epochs=5)

    recommender.genrate_recommendations_for_all_users(top_n=8)

    recommender.close_db()
