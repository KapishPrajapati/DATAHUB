CREATE DATABASE IF NOT EXISTS datahub;
use datahub;

CREATE TABLE user(
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username varchar(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100),
    bio TEXT,

    role ENUM('user','admin')
       NOT NULL DEFAULT 'user',

       created_at TIMESTAMP
           DEAULT CURRENT_TIMESTAMP
);

CREATE TABLE datasets(
    dataset_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,

    description TEXT,

    file_path VARCHAR(255) NOT NULL,

    file_size BIGNIT UNSIGNED,

    file_format VARCHAR(20),

    uploaded_by INT NOT NULL,

    visibility ENUM('public', 'private')
        NOT NULL DEFAULT 'public',

    download_count INT UNSIGNED 

        NOT NULL DEFAULT 0,

    created_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(uploaded_by)
        REFERENCES users(user_id)
        ON DELETE CASCADE,

    INDEX idx_dataset_title(title),
    INDEX idx_dataset_visibility(visibility),
    INDEX idx_dataset_uploader(uploaded_by)
);


CREATE TABLE dataset_tags (
    dataset_id INT NOT NULL,

    tag_id INT NOT NULL,

    PRIMARY KEY (dataset_id, tag_id),

    FOREIGN KEY (dataset_id)
        REFERENCES datasets(dataset_id)
        ON DELETE CASCADE,

    FOREIGN KEY (tag_id)
        REFERENCES tags(tag_id)
        ON DELETE CASCADE
);

CREATE TABLE competitions (
    competition_id INT AUTO_INCREMENT PRIMARY KEY,

    title VARCHAR(150) NOT NULL,

    description TEXT,

    dataset_id INT NOT NULL,

    created_by INT NOT NULL,

    evaluation_metric VARCHAR(50) NOT NULL,

    maximize_score BOOLEAN NOT NULL DEFAULT TRUE,

    start_date DATE NOT NULL,

    end_date DATE NOT NULL,

    status ENUM('upcoming', 'active', 'completed')
        NOT NULL DEFAULT 'upcoming',

    created_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (dataset_id)
        REFERENCES datasets(dataset_id),

    FOREIGN KEY (created_by)
        REFERENCES users(user_id)
        ON DELETE CASCADE,

    INDEX idx_competition_status (status)
);

CREATE TABLE participants (
    participant_id INT AUTO_INCREMENT PRIMARY KEY,

    user_id INT NOT NULL,

    competition_id INT NOT NULL,

    joined_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (user_id, competition_id),

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (competition_id)
        REFERENCES competitions(competition_id)
        ON DELETE CASCADE
);

CREATE TABLE submissions (
    submission_id INT AUTO_INCREMENT PRIMARY KEY,

    participant_id INT NOT NULL,

    file_path VARCHAR(255) NOT NULL,

    score DECIMAL(12,6),

    status ENUM('pending', 'completed', 'failed')
        NOT NULL DEFAULT 'pending',

    submitted_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (participant_id)
        REFERENCES participants(participant_id)
        ON DELETE CASCADE,

    INDEX idx_submission_participant (participant_id),

    INDEX idx_submission_score (score)
);

CREATE TABLE comments (
    comment_id INT AUTO_INCREMENT PRIMARY KEY,

    user_id INT NOT NULL,

    dataset_id INT NOT NULL,

    comment_text TEXT NOT NULL,

    created_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (dataset_id)
        REFERENCES datasets(dataset_id)
        ON DELETE CASCADE,

    INDEX idx_comment_dataset (dataset_id)
);


CREATE TABLE downloads (
    download_id INT AUTO_INCREMENT PRIMARY KEY,

    user_id INT NOT NULL,

    dataset_id INT NOT NULL,

    downloaded_at TIMESTAMP
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,

    FOREIGN KEY (dataset_id)
        REFERENCES datasets(dataset_id)
        ON DELETE CASCADE
);


-- =====================================
-- DATABASE CREATED
-- =====================================

SHOW TABLES;