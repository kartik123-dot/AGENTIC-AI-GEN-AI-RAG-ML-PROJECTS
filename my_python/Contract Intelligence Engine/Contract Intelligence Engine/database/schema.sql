-- STEP 2 - MySQL schema (run by init_db.py)

CREATE TABLE IF NOT EXISTS users (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(30)  NOT NULL UNIQUE,
    email           VARCHAR(120) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,          -- bcrypt hash, NEVER the plain password
    failed_attempts INT NOT NULL DEFAULT 0,
    locked_until    DATETIME NULL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login      DATETIME NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS contracts (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT NOT NULL,
    filename     VARCHAR(255) NOT NULL,
    file_hash    CHAR(64) NOT NULL,                  -- SHA-256, blocks duplicate uploads
    num_pages    INT NOT NULL DEFAULT 0,
    num_clauses  INT NOT NULL DEFAULT 0,
    uploaded_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_user_file (user_id, file_hash),
    CONSTRAINT fk_contract_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS clauses (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    contract_id    INT NOT NULL,
    clause_no      VARCHAR(40)  NOT NULL,
    section_title  VARCHAR(255) NOT NULL DEFAULT '',
    heading        VARCHAR(255) NOT NULL DEFAULT '',
    clause_type    VARCHAR(50)  NOT NULL DEFAULT 'general',
    text           MEDIUMTEXT   NOT NULL,
    page_no        INT NOT NULL DEFAULT 1,
    embedding      LONGBLOB     NOT NULL,            -- float32 vector stored as bytes
    INDEX idx_clause_contract (contract_id),
    INDEX idx_clause_type (clause_type),
    CONSTRAINT fk_clause_contract FOREIGN KEY (contract_id) REFERENCES contracts(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS query_logs (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    question    TEXT NOT NULL,
    answer      MEDIUMTEXT NOT NULL,
    sources     JSON NULL,
    latency_ms  INT NOT NULL DEFAULT 0,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_log_user (user_id),
    CONSTRAINT fk_log_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
