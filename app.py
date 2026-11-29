



from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
    )
import mysql.connector
from config import Config
from werkzeug.security import(
    generate_password_hash,
    check_password_hash
)

from functools import wraps

import os
import uuid
from werkzeug.utils import secure_filename


from flask import send_from_directory



app = Flask(__name__)
app.secret_key = Config.SECRET_KEY
# Dataset upload configuration

UPLOAD_FOLDER = os.path.join(
    app.root_path, "uploads", "datasets"
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Maximum upload size: 100 MB
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    "csv",
    "xlsx",
    "xls",
    "json",
    "parquet"
}

# Create upload directory automatically
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


app.config["SESSION_COOKIE_HTTPONLY"]=True
app.config["SESSION_COOKIE_SAMESITE"]="Lax"


# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host=Config.MYSQL_HOST,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE
    )

def login_required(f):

    @wraps(f)
    def decorated_function(*args, **kwargs):

        if "user_id" not in session:
            flash("Please login to access this page!", "warning")
            return redirect(url_for("login"))

        return f(*args, **kwargs)

    return decorated_function



# Home page
@app.route("/")
def home():
    return render_template("index.html")


# Registration page
@app.route("/register", methods=["GET", "POST"])
def register():

    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        full_name = request.form.get("full_name")
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        # Check password matching
        if password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect(url_for("register"))

        # Hash password
        password_hash = generate_password_hash(password)

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            query = """
                INSERT INTO `user`
                (username, email, password_hash, full_name)
                VALUES (%s, %s, %s, %s)
            """

            values = (
                username,
                email,
                password_hash,
                full_name
            )

            cursor.execute(query, values)
            connection.commit()

            print("Registration successful!")
            print("Rows inserted:", cursor.rowcount)
            print("Database:", connection.database)

            flash("Registration successful!", "success")

        except mysql.connector.Error as error:

            if connection and connection.is_connected():
                connection.rollback()

            print("MYSQL ERROR:", error)

            flash(f"Registration failed: {error}", "danger")

        finally:

            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

        return redirect(url_for("register"))

    return render_template("register.html")


#login route

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT user_id, username, email,
                       full_name, password_hash
                FROM `user`
                WHERE username = %s OR email = %s
                LIMIT 1
            """

            cursor.execute(query, (identifier, identifier))

            user = cursor.fetchone()

            if user and check_password_hash(
                user["password_hash"], password
            ):

                # Clear old session data
                session.clear()

                # Create new login session
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]
                session["full_name"] = user["full_name"]

                flash("Login successful!", "success")

                return redirect(url_for("dashboard"))

            else:
                flash("Invalid username/email or password!", "danger")

        except mysql.connector.Error as error:

            print("LOGIN DATABASE ERROR:", error)
            flash("Something went wrong. Please try again.", "danger")

        finally:

            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    return render_template("login.html")

#dashboard


@app.route("/dashboard")
@login_required
def dashboard():

    user_id = session["user_id"]

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # 1. Total datasets uploaded
        cursor.execute("""
            SELECT COUNT(*)
            FROM datasets
            WHERE uploaded_by = %s
        """, (user_id,))

        total_datasets = cursor.fetchone()[0]


        # 2. Total competitions joined
        cursor.execute("""
            SELECT COUNT(*)
            FROM participants
            WHERE user_id = %s
        """, (user_id,))

        total_competitions = cursor.fetchone()[0]


        # 3. Total submissions
        cursor.execute("""
            SELECT COUNT(*)
            FROM submissions s
            JOIN participants p
            ON s.participant_id = p.participant_id
            WHERE p.user_id = %s
        """, (user_id,))

        total_submissions = cursor.fetchone()[0]


        # 4. Total downloads
        cursor.execute("""
            SELECT COUNT(*)
            FROM downloads
            WHERE user_id = %s
        """, (user_id,))

        total_downloads = cursor.fetchone()[0]


        return render_template(
            "dashboard.html",
            username=session["username"],
            full_name=session["full_name"],
            total_datasets=total_datasets,
            total_competitions=total_competitions,
            total_submissions=total_submissions,
            total_downloads=total_downloads
        )

    except mysql.connector.Error as error:
        app.logger.exception("Dashboard database error")

        flash("Unable to load dashboard statistics.", "danger")

        return redirect(url_for("home"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# Allowed file extension checker
def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# Dataset upload route
@app.route("/upload-dataset", methods=["GET", "POST"])
@login_required
def upload_dataset():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        visibility = request.form.get("visibility", "public")

        file = request.files.get("dataset_file")

        # Validate title
        if not title:
            flash("Dataset title is required!", "danger")
            return redirect(url_for("upload_dataset"))

        # Validate file selection
        if not file or file.filename == "":
            flash("Please select a dataset file!", "danger")
            return redirect(url_for("upload_dataset"))

        # Validate extension
        if not allowed_file(file.filename):
            flash("Unsupported file format!", "danger")
            return redirect(url_for("upload_dataset"))

        # Validate visibility
        if visibility not in ("public", "private"):
            flash("Invalid dataset visibility!", "danger")
            return redirect(url_for("upload_dataset"))

        # Generate unique filename
        original_filename = secure_filename(file.filename)

        if not original_filename:
            flash("Invalid filename!", "danger")
            return redirect(url_for("upload_dataset"))

        extension = original_filename.rsplit(".", 1)[1].lower()

        unique_filename = f"{uuid.uuid4().hex}.{extension}"

        file_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            unique_filename
        )

        relative_path = os.path.join(
            "uploads", "datasets", unique_filename
        ).replace("\\", "/")

        connection = None
        cursor = None
        file_saved = False

        try:
            # Save actual dataset file
            file.save(file_path)
            file_saved = True

            file_size = os.path.getsize(file_path)

            if file_size == 0:
                os.remove(file_path)
                file_saved = False

                flash("The uploaded file is empty!", "danger")
                return redirect(url_for("upload_dataset"))

            # Insert dataset information into MySQL
            connection = get_db_connection()
            cursor = connection.cursor()

            query = """
                INSERT INTO datasets
                (
                    title,
                    description,
                    file_path,
                    file_size,
                    file_format,
                    uploaded_by,
                    visibility
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """

            values = (
                title,
                description,
                relative_path,
                file_size,
                extension,
                session["user_id"],
                visibility
            )

            cursor.execute(query, values)
            connection.commit()

            flash("Dataset uploaded successfully!", "success")

            return redirect(url_for("dashboard"))

        except (mysql.connector.Error, OSError):
            if connection and connection.is_connected():
                connection.rollback()

            app.logger.exception("Dataset upload failed")

            # Remove file if database insertion failed
            if file_saved and os.path.exists(file_path):
                os.remove(file_path)

            flash("Dataset upload failed. Please try again!", "danger")

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

        return redirect(url_for("upload_dataset"))

    return render_template("upload_dataset.html")



# Explore datasets page



@app.route("/explore")
def explore():

    connection = None
    cursor = None

    # Get search text from the URL
    search = request.args.get("q", "").strip()

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                d.dataset_id,
                d.title,
                d.description,
                d.file_size,
                d.file_format,
                d.created_at,
                u.username
            FROM datasets d
            JOIN `user` u
                ON d.uploaded_by = u.user_id
            WHERE d.visibility = 'public'
        """

        values = []

        # Apply search only when the user enters something
        if search:
            query += """
                AND (
                    d.title LIKE %s
                    OR d.description LIKE %s
                )
            """

            search_term = f"%{search}%"
            values.extend([search_term, search_term])

        query += " ORDER BY d.created_at DESC"

        cursor.execute(query, tuple(values))
        datasets = cursor.fetchall()

        return render_template(
            "explore.html",
            datasets=datasets,
            search=search
        )

    except mysql.connector.Error:
        app.logger.exception("Explore datasets database error")
        flash("Unable to load datasets. Please try again.", "danger")
        return redirect(url_for("home"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()



@app.route("/dataset/<int:dataset_id>")
def dataset_detail(dataset_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                d.dataset_id,
                d.title,
                d.description,
                d.file_path,
                d.file_size,
                d.file_format,
                d.uploaded_by,
                d.visibility,
                d.download_count,
                d.created_at,
                u.username,
                u.full_name,
                u.bio
            FROM datasets d
            JOIN `user` u
                ON d.uploaded_by = u.user_id
            WHERE d.dataset_id = %s
        """

        cursor.execute(query, (dataset_id,))
        dataset = cursor.fetchone()

        if not dataset:
            flash("Dataset not found!", "danger")
            return redirect(url_for("explore"))

        # Private datasets are visible only to their uploader.
        if (
            dataset["visibility"] == "private"
            and session.get("user_id") != dataset["uploaded_by"]
        ):
            flash("You do not have permission to view this dataset.", "danger")
            return redirect(url_for("explore"))
        
# Fetch comments for this dataset
        cursor.execute("""
            SELECT
                c.comment_id,
                c.comment_text,
                c.created_at,
                u.username,
                u.full_name
            FROM comments c
            JOIN `user` u
                ON c.user_id = u.user_id
            WHERE c.dataset_id = %s
            ORDER BY c.created_at DESC
        """, (dataset_id,))

        comments = cursor.fetchall()

        

        return render_template(
            "dataset_detail.html",
            dataset=dataset,
            comments=comments
        )

    except mysql.connector.Error:
        app.logger.exception("Dataset details database error")
        flash("Unable to load dataset details.", "danger")
        return redirect(url_for("explore"))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


@app.route("/dataset/<int:dataset_id>/comment", methods=["POST"])
@login_required
def add_comment(dataset_id):

    comment_text = request.form.get("comment_text", "").strip()

    if not comment_text:
        flash("Comment cannot be empty!", "danger")
        return redirect(url_for(
            "dataset_detail",
            dataset_id=dataset_id
        ))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Check whether dataset exists
        cursor.execute("""
            SELECT dataset_id, visibility, uploaded_by
            FROM datasets
            WHERE dataset_id = %s
        """, (dataset_id,))

        dataset = cursor.fetchone()

        if not dataset:
            flash("Dataset not found!", "danger")
            return redirect(url_for("explore"))

        # Check private dataset permission
        if (
            dataset["visibility"] == "private"
            and session["user_id"] != dataset["uploaded_by"]
        ):
            flash("You cannot comment on this dataset!", "danger")
            return redirect(url_for("explore"))

        # Insert comment
        cursor.execute("""
            INSERT INTO comments
            (user_id, dataset_id, comment_text)
            VALUES (%s, %s, %s)
        """, (
            session["user_id"],
            dataset_id,
            comment_text
        ))

        connection.commit()

        flash("Comment added successfully!", "success")

    except mysql.connector.Error:
        if connection and connection.is_connected():
            connection.rollback()

        app.logger.exception("Comment insertion failed")
        flash("Unable to add comment. Please try again.", "danger")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for(
        "dataset_detail",
        dataset_id=dataset_id
    ))



@app.route("/download-dataset/<int:dataset_id>")
@login_required
def download_dataset(dataset_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Fetch dataset information
        cursor.execute("""
            SELECT dataset_id, title, file_path,
                   file_format, visibility, uploaded_by
            FROM datasets
            WHERE dataset_id = %s
        """, (dataset_id,))

        dataset = cursor.fetchone()

        if not dataset:
            flash("Dataset not found!", "danger")
            return redirect(url_for("explore"))

        # Check private dataset permission
        if (
            dataset["visibility"] == "private"
            and session["user_id"] != dataset["uploaded_by"]
        ):
            flash("You cannot download this private dataset!", "danger")
            return redirect(url_for(
                "dataset_detail",
                dataset_id=dataset_id
            ))

        # Get safe filename
        filename = os.path.basename(dataset["file_path"])
        file_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        # Check whether file exists
        if not os.path.isfile(file_path):
            flash("Dataset file is missing!", "danger")
            return redirect(url_for(
                "dataset_detail",
                dataset_id=dataset_id
            ))

        # Record the download
        cursor.execute("""
            INSERT INTO downloads (user_id, dataset_id)
            VALUES (%s, %s)
        """, (session["user_id"], dataset_id))

        # Increase download count
        cursor.execute("""
            UPDATE datasets
            SET download_count = download_count + 1
            WHERE dataset_id = %s
        """, (dataset_id,))

        connection.commit()

        download_name = (
            secure_filename(dataset["title"])
            or "dataset"
        ) + "." + dataset["file_format"]

        return send_from_directory(
            app.config["UPLOAD_FOLDER"],
            filename,
            as_attachment=True,
            download_name=download_name
        )

    except mysql.connector.Error:
        if connection and connection.is_connected():
            connection.rollback()

        app.logger.exception("Dataset download failed")
        flash("Unable to download dataset. Please try again.", "danger")

        return redirect(url_for(
            "dataset_detail",
            dataset_id=dataset_id
        ))

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()



@app.route("/logout", methods=["POST"])
@login_required
def logout():

    session.clear()

    flash("You have been logged out successfully!", "success")

    return redirect(url_for("login"))



# Test database connection
@app.route("/test-db")
def test_db():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("SHOW TABLES")

        tables = cursor.fetchall()

        return f"Database connected successfully! Tables: {tables}"

    except mysql.connector.Error as error:

        return f"Database connection failed: {error}"

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    app.run(debug=True)
