# Two-Tier Web Application on AWS

## Summary

This is a two tier web application that accepts user data and stores them into a secured database.
The idea is to store user informations in isolated database tier, where it cannot be accessed directly from the internet.
I could have used AWS RDS which is a managed database for this, but I chose a self managed database because installing the database on EC2 instance and configuring it helps me practice my Linux administration skills.

## Architecture

![Architecture diagram](docs/architecture-overview.png)

## The Working Page

![Working Page Proof](docs/proof-of-successful-test.png)

## Services Used

- VPC

- Subnets

- Route Tables

- Internet Gateway for the public subnet

- S3 Gateway Endpoint for the private subnet

- EC2 Instances

- Security Groups

- Mariadb on ec2 instance

## Security Group Rules

| Source | Destination | Port | Why |
|---|---|---|---|
| Internet | web-sg | 5000 | Users reach the app |
| Your IP | web-sg | 22 | Admin access |
| web-sg | db-sg | 22 | Admin access |
| web-sg | db-sg | 3306 | App writes to the database |

## How It Works

When a user submits data on the webpage, the webapp tier captures and processes the data, hashes the password so no plain password is stored then send it to the database through parameterized queries which stop user data from being run as SQL to avoid SQL injection. Due to the unique constraint on the email column the database will reject the email address if it was previously stored to avoid duplicates.

## Steps To Reproduce

- Note: I used Amazon Linux 2023 for this Project.

- Create the VPC (10.0.0.0/16) with a public and a private subnet.
- Attach an internet gateway, and create public-rtb (0.0.0.0/0 → internet gateway).
- Create private-rtb and associate it with the private-sn.
- Create the S3 gateway endpoint and associate it with private-rtb.
- Create web-sg and db-sg as in the table above.
- Open the private-rtb view the routes and confirm the S3 gateway endpoint is listed.
- Launch both instances. The database one gets no public IP.

### Install and Start the Database Server in the Private-sn

- This section runs on the database instance

```bash
sudo yum update -y
sudo yum install mariadb105-server -y
sudo systemctl start mariadb
sudo systemctl enable mariadb
```

### Set the Environment Variables

```bash
export DB_NAME=<DB_NAME>
export DB_USER=<DB_USER>
export DB_PASSWORD=<DB_PASSWORD>
export DB_ROOT_PASSWORD=<DB_ROOT_PASSWORD>
```

### Create the Database

```bash
echo "CREATE DATABASE IF NOT EXISTS ${DB_NAME};" > /tmp/db.setup
echo "CREATE USER IF NOT EXISTS '${DB_USER}'@'%' IDENTIFIED BY '${DB_PASSWORD}';" >> /tmp/db.setup
echo "GRANT SELECT, INSERT ON ${DB_NAME}.users TO '${DB_USER}'@'%';" >> /tmp/db.setup
echo "FLUSH PRIVILEGES;" >> /tmp/db.setup
```
```sql
sudo mysqladmin -u root password "${DB_ROOT_PASSWORD}"
mysql -u root -p"${DB_ROOT_PASSWORD}" < /tmp/db.setup
```
```bash
rm -f /tmp/db.setup
```

### Login as the new user

```sql
mysql -u "${DB_USER}" -p"${DB_PASSWORD}" ${DB_NAME}
```

### Create Users Table

```sql
USE test_db;
CREATE TABLE IF NOT EXISTS users(
id INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
Name VARCHAR(100) NOT NULL,
Email VARCHAR(100) NOT NULL UNIQUE,
Password_hash VARCHAR(255) NOT NULL
);
```
### Exit MARIADB Prompt and run this within the db instance to verify mariadb is listening on all ports bind-address=0.0.0.0
```bash
grep -rn "bind-address" /etc/my.cnf*
```

### Install the Python Dependencies on the webapp

- This section runs on the web instance

```bash
sudo yum install python3-pip -y
sudo pip3 install flask pymysql werkzeug
```

### Create the Test Web App

```bash
mkdir -p /opt/testapp && cd /opt/testapp

cat << 'EOF' > app.py
from flask import Flask, request, render_template_string
import pymysql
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
    except Exception as e:
        error = f"Database error: {e}"

    return render_template_string(HTML_PAGE, message=message, error=error, users=users)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
EOF
```

### Update DB_CONFIG in app.py into your own prefered informations

```py
import os
DB_CONFIG = {
    "host": os.environ["DB_HOST"],
    "user": os.environ["DB_USER"],
    "password": os.environ["DB_PASSWORD"],
    "database": os.environ["DB_NAME"],
    "cursorclass": pymysql.cursors.DictCursor,
}
```

### Open Port 5000 in AWS Web App EC2 Security Group

- Go to AWS Console: Open EC2 > Instances and select your running instance.
- Edit Inbound Rules: Click the Security tab > click your Security Group > click Edit inbound rules.
- Add Custom TCP Rule: Select Custom TCP, enter Port range 5000, set Source to My IP (or 0.0.0.0/0 for temporary testing), and click Save rules.

### Run and Test the Website

- Start the web server on your EC2 terminal and leave it running

```bash
python3 /opt/testapp/app.py
```

- Open your browser and go to `http://<YOUR-EC2-PUBLIC-IP>:5000`
- Submit a test user in the form, you will immediately see the saved user appear under Stored Users in DB.
- Verify the hashed password in MariaDB using SELECT * FROM test_db.users;

## Challenges and Lessons

Actually it didn't go all successful the first and second time I tried, during the database installation and configuration there were many trial and error. After creating the private subnet and the route table, I created the S3 gateway endpoint for the private subnet I tried to install the mariadb server but I kept getting a timeout until I traced it back to the route table and found out that I didn't associate the s3 Gateway endpoint to the private route table during creation. So I learned that creating the s3 gateway Endpoint does nothing unless it's associated to the route table and also how to troubleshoot issues while Building projects.

## Before the Gateway Endpoint was Associated

![Proof of Failed Install](docs/proof-of-failed-install-1.png)

## After the Gateway Endpoint was Associated

![Proof of Successful Install](docs/proof-of-successful-install-1.png)