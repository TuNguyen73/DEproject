import mysql.connector

DB_CONFIG = {
    "host": "localhost",
    "port": 3307,
    "user": "root",
    "password": "root",
    "database": "db",
}


def main():
    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS test_table (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL
        ) ENGINE=InnoDB;
        """
    )
    cur.execute("INSERT INTO test_table (name) VALUES (%s)", ("hello",))
    conn.commit()
    cur.execute("SELECT id, name FROM test_table")
    rows = cur.fetchall()
    print("Rows:", rows)
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
