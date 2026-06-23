import pandas as pd
import pymongo
from pymongo import UpdateOne, ASCENDING, TEXT
import os
import sys
from datetime import datetime

# Add app to path to use mongo_client if needed, or just define it here
from app.config import settings

def get_db():
    client = pymongo.MongoClient(settings.MONGO_URI)
    return client[settings.DB_NAME]

def ingest_medicines(file_path, collection_name, name_col, mapping=None):
    db = get_db()
    coll = db[collection_name]
    
    print(f"Reading {file_path}...")
    try:
        df = pd.read_csv(file_path, low_memory=False)
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return

    if mapping:
        df = df.rename(columns=mapping)
    
    print(f"Ingesting {len(df)} records into {collection_name}...")
    
    batch_size = 5000
    ops = []
    count = 0
    
    for _, row in df.iterrows():
        doc = row.to_dict()
        # Clean up NaN
        doc = {k: (v if not pd.isna(v) else None) for k, v in doc.items()}
        
        # Use name as a unique-ish key for upsert in medicine master
        ops.append(UpdateOne({name_col: doc[name_col]}, {"$set": doc}, upsert=True))
        
        if len(ops) >= batch_size:
            coll.bulk_write(ops)
            ops = []
            count += batch_size
            print(f"Processed {count}...")

    if ops:
        coll.bulk_write(ops)
        print(f"Processed {count + len(ops)}.")

    # Create Indexes
    print(f"Creating indexes for {collection_name}...")
    coll.create_index([(name_col, TEXT)])
    coll.create_index([(name_col, ASCENDING)])
    print("Done.")

if __name__ == "__main__":
    # Use command line arguments or default to current directory
    data_dir = sys.argv[1] if len(sys.argv) > 1 else "."

    # Indian Pharmaceutical Products
    indian_pharma_path = os.path.join(data_dir, "indian_pharmaceutical_products_clean.csv")
    if os.path.exists(indian_pharma_path):
        ingest_medicines(
            indian_pharma_path,
            "medicine_master",
            "brand_name"
        )
    else:
        print(f"Skipping {indian_pharma_path} (not found)")
    
    # All Medicine Databased (Substitutes & Side Effects)
    all_medicine_path = os.path.join(data_dir, "all_medicine databased.csv")
    if os.path.exists(all_medicine_path):
        ingest_medicines(
            all_medicine_path,
            "medicine_substitutes",
            "name"
        )
    else:
        print(f"Skipping {all_medicine_path} (not found)")
