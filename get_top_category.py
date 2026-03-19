import pymongo

def get_top_categories(limit=40):
    print("Connexion à MongoDB...")
    # 環境に合わせてURIを変更してください
    client = pymongo.MongoClient("mongodb://localhost:27017/")
    db = client["off"]
    collection = db["products"]

    print("Calcul des catégories les plus fréquentes...")
    # categories_tags を展開して集計するパイプライン
    pipeline = [
        {"$unwind": "$categories_tags"},
        # "fr:" または "en:" から始まるタグに絞る（必要に応じて変更）
        {"$match": {"categories_tags": {"$regex": "^(fr:|en:)"}}},
        {"$group": {"_id": "$categories_tags", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}}, # 出現回数順にソート
        {"$limit": limit}
    ]

    results = collection.aggregate(pipeline)

    top_categories = []
    for doc in results:
        # "fr:" や "en:" の接頭辞を削除して純粋なカテゴリ名だけにする
        cat_name = doc['_id'].replace('fr:', '').replace('en:', '')
        # 重複を避けて追加
        if cat_name not in top_categories:
            top_categories.append(cat_name)

    print("\n=== コピー用のカテゴリリスト ===")
    import json
    # プロンプトにそのまま貼り付けられる形式（JSON配列形式）で出力
    print(json.dumps(top_categories, ensure_ascii=False))

if __name__ == "__main__":
    get_top_categories()