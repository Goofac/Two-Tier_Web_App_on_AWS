import pymysql
from flask import Flask, render_template_string, request
from werkzeug.security import generate_password_hash

app = Flask(__name__)

import os

DB_CONFIG = {
    "host": os.environ["DB_HOST"],
    "user": os.environ["DB_USER"],
    "password": os.environ["DB_PASSWORD"],
    "database": os.environ["DB_NAME"],
    "cursorclass": pymysql.cursors.DictCursor,
}


HTML_PAGE = """
<!DOCTYPE html>
<html>
<head><title>EC2 MariaDB Test</title></head>
<body style="font-family: sans-serif; max-width: 450px; margin: 50px auto;">
    <h2>Register Test User</h2>
    {% if message %}<p style="color: green;"><b>{{ message }}</b></p>{% endif %}
    {% if error %}<p style="color: red;"><b>{{ error }}</b></p>{% endif %}
    <form method="POST">
        <label>Name:</label><br>
        <input type="text" name="name" required style="width: 100%; margin-bottom: 10px;"><br>
        <label>Email:</label><br>
        <input type="email" name="email" required style="width: 100%; margin-bottom: 10px;"><br>
        <label>Password:</label><br>
        <input type="password" name="password" required style="width: 100%; margin-bottom: 15px;"><br>
        <button type="submit">Save to MariaDB</button>
    </form>
    <hr>
    <h3>Stored Users in DB</h3>
    <ul>
    {% for u in users %}
        <li>#{{ u.id }} - {{ u.Name }} ({{ u.Email }})</li>
    {% endfor %}
    </ul>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def index():
    message, error, users = None, None, []
    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            if request.method == "POST":
                name = request.form["name"]
                email = request.form["email"]
                hashed_pw = generate_password_hash(request.form["password"])
                sql = "INSERT INTO users (Name, Email, Password_hash) VALUES (%s, %s, %s)"
                cursor.execute(sql, (name, email, hashed_pw))
                conn.commit()
                message = f"Saved {name} to MariaDB!"

            cursor.execute("SELECT id, Name, Email FROM users ORDER BY id DESC")
            users = cursor.fetchall()
        conn.close()
    except pymysql.MySQLError as e:
        error = f"Database error: {e}"

    return render_template_string(HTML_PAGE, message=message, error=error, users=users)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
