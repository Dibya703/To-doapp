from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import mysql.connector
import os
import time

app = Flask(__name__, static_folder='static')
CORS(app)

# ── MySQL Configuration ───────────────────────────────
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'mysql-db'),  # FIXED (no space)
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', 'root123'),
    'database': os.getenv('DB_NAME', 'tododb'),
    'port': 3306
}

# ── DB Connection ──────────────────────────────────────
def get_db():
    return mysql.connector.connect(**DB_CONFIG)

# ── Initialize DB with retry (IMPORTANT FOR DOCKER) ────
def init_db():
    cfg = DB_CONFIG.copy()
    db_name = cfg.pop('database')

    for i in range(15):
        try:
            conn = mysql.connector.connect(**cfg)
            cur = conn.cursor()

            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
            cur.execute(f"USE `{db_name}`")

            cur.execute("""
                CREATE TABLE IF NOT EXISTS todos (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    completed BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()
            cur.close()
            conn.close()

            print("✅ Database initialized successfully")
            return

        except Exception as e :
            print(f"⏳ Waiting for MySQL... retry {i+1}/15| error: {e}")
            time.sleep(3)
    else:
        raise ConnectionError("❌ Could not connect to MySQL")

# ── Routes ─────────────────────────────────────────────
@app.route('/', methods=['GET'])
def index():
    return send_from_directory('static', 'index.html')


@app.route('/api/todos', methods=['GET'])
def get_todos():
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM todos ORDER BY created_at DESC")
    todos = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(todos)


@app.route('/api/todos', methods=['POST'])
def create_todo():
    data = request.get_json() or {}
    title = data.get('title', '').strip()

    if not title:
        return jsonify({'error': 'Title is required'}), 400

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("INSERT INTO todos (title) VALUES (%s)", (title,))
    conn.commit()

    cur.execute("SELECT * FROM todos WHERE id = %s", (cur.lastrowid,))
    todo = cur.fetchone()

    cur.close()
    conn.close()

    return jsonify(todo), 201


@app.route('/api/todos/<int:todo_id>', methods=['PUT'])
def update_todo(todo_id):
    data = request.get_json() or {}
    completed = data.get('completed')
    title = data.get('title', '').strip()

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if completed is not None and title:
        cur.execute(
            "UPDATE todos SET completed=%s, title=%s WHERE id=%s",
            (completed, title, todo_id)
        )
    elif completed is not None:
        cur.execute(
            "UPDATE todos SET completed=%s WHERE id=%s",
            (completed, todo_id)
        )
    elif title:
        cur.execute(
            "UPDATE todos SET title=%s WHERE id=%s",
            (title, todo_id)
        )

    conn.commit()

    cur.execute("SELECT * FROM todos WHERE id = %s", (todo_id,))
    todo = cur.fetchone()

    cur.close()
    conn.close()

    if not todo:
        return jsonify({'error': 'Not found'}), 404

    return jsonify(todo)


@app.route('/api/todos/<int:todo_id>', methods=['DELETE'])
def delete_todo(todo_id):
    conn = get_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM todos WHERE id = %s", (todo_id,))
    conn.commit()

    deleted = cur.rowcount

    cur.close()
    conn.close()

    if deleted == 0:
        return jsonify({'error': 'Not found'}), 404

    return jsonify({'message': 'Deleted successfully'})


@app.route('/api/todos/clear-completed', methods=['DELETE'])
def clear_completed():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM todos WHERE completed = TRUE")
    conn.commit()

    cur.close()
    conn.close()

    return jsonify({'message': 'Cleared completed todos'})


# ── Start App ──────────────────────────────────────────
if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=False)
