import psycopg2

try:
    conn = psycopg2.connect(
        host="evergreen-db-1.c54asw6mk2jf.us-east-2.rds.amazonaws.com",
        database="evergreen-db-1",
        user="evgdata",
        password="5iQoteZv~zV!y$hDG!M?nn8vv*oD",
        port="5432"
    )
    print("Connected to database!")

except Exception as e:
    print(f"Error connecting to database: {e}")
finally:
    if 'conn' in locals() and conn:
        conn.close()